"""Gercek goruntude Python ve C++ motorunu karsilastirir, C++ suresini olcer (ADR 1, C-a ve C-b).

Goruntuler dogrulama bolumundendir. Konteynere 4 islemci verilir.
Ornek: uv run python tools/cpp_esitlik.py --model runs/etiket/temiz_s0/model.pt --kare 60
"""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import torch

from gokgoz.detector import PointNet, decode, export_onnx

KOK = Path(__file__).resolve().parents[1]


def karsilastir(py, cpp):
    """En yakin eslesmeyle en buyuk konum ve puan farki; sayi tutmazsa eslesmeyenleri doner."""
    if len(py) == 0 or len(cpp) == 0:
        return 0.0, 0.0, len(py) + len(cpp)
    u = np.hypot(*(py[:, None, :2] - cpp[None, :, :2]).transpose(2, 0, 1))
    j = u.argmin(1)
    iyi = u[np.arange(len(py)), j] < 1.0
    tek = len(set(j[iyi].tolist()))
    if not iyi.any():
        return 0.0, 0.0, len(py) + len(cpp)
    return (
        float(u[np.arange(len(py)), j][iyi].max()),
        float(np.abs(py[iyi, 2] - cpp[j[iyi], 2]).max()),
        int((~iyi).sum()) + len(cpp) - tek,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--genislik", type=int, default=16)
    p.add_argument("--veri", type=Path, default=Path("data/aot/onbellek/dogrulama.npy"))
    p.add_argument("--kare", type=int, default=60)
    p.add_argument("--tekrar", type=int, default=3)
    p.add_argument("--cikti", type=Path, default=Path("docs/sonuclar/cpp.json"))
    a = p.parse_args()
    torch.set_num_threads(4)
    d = np.load(a.veri, mmap_mode="r")
    sec = np.linspace(0, len(d) - 1, a.kare).astype(int)
    m = PointNet(a.genislik)
    m.load_state_dict(torch.load(a.model, weights_only=True, map_location="cpu"))
    m.eval()
    with tempfile.TemporaryDirectory() as gecici:
        g = Path(gecici)
        (g / "kare").mkdir()
        export_onnx(m, str(g / "model.onnx"))
        for i in sec:
            cv2.imwrite(str(g / "kare" / f"{i:05d}.png"), np.asarray(d[i]))
        f = 3012.0  # demo kamerasiyla ayni mertebede; tespit karsilastirmasini etkilemez
        (g / "kalib.json").write_text(
            json.dumps({"p": [0.0, 0.5, 0.0, f, 1224.0, 1024.0, 0.0, 0.0]})
        )
        komut = (
            "cmake -S /src/cpp -B /tmp/b -G Ninja >/dev/null && ninja -C /tmp/b gokgoz_run >/dev/null"
            " && /tmp/b/gokgoz_run --model /is/model.onnx --calib /is/kalib.json"
            f" --images /is/kare --out /is/cikti.jsonl --threads 4 --repeat {a.tekrar}"
        )
        s = subprocess.run(
            ["docker", "run", "--rm", "--cpus", "4", "-v", f"{KOK.as_posix()}:/src:ro",
             "-v", f"{g.as_posix()}:/is", "gokgoz-cpp", "sh", "-c", komut],
            capture_output=True, text=True, env={**os.environ, "MSYS_NO_PATHCONV": "1"},
        )  # fmt: skip
        if s.returncode:
            raise SystemExit(s.stdout + s.stderr)
        sure = json.loads(s.stdout.strip().splitlines()[-1])
        satir = [json.loads(x) for x in (g / "cikti.jsonl").read_text().splitlines()]
    konum, puan, eksik, toplam = 0.0, 0.0, 0, 0
    for i, r in zip(sec, satir, strict=True):
        with torch.no_grad():
            x = torch.from_numpy(np.array(d[i]))[None, None].float() / 255
            t = decode(m(x), k=50)[0]
        k, q, e = karsilastir(t, np.array(r["detections"], float).reshape(-1, 3))
        konum, puan, eksik, toplam = max(konum, k), max(puan, q), eksik + e, toplam + len(t)
    cikti = {
        "kare": int(a.kare),
        "boyut": list(d.shape[1:]),
        "tespit": toplam,
        "eslesmeyen": eksik,
        "en_buyuk_konum_farki_px": round(konum, 6),
        "en_buyuk_puan_farki": round(puan, 8),
        "sure": sure,
    }
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text(json.dumps(cikti, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(cikti, indent=1))


if __name__ == "__main__":
    main()
