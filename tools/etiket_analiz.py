"""Etiket hatasi deneyinin sonuclarini ADR 1 ve 2'deki olcutlerle degerlendirir.

Test etiketi her zaman temizdir. Aralik ucus bazli bootstrap, tohum sacilmasi ayri verilir.

Ornek: uv run python tools/etiket_analiz.py --bolum dogrulama
"""

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from gokgoz.evaluate import (
    ImageResult,
    bootstrap_ci,
    match,
    paired_diff_ci,
    recall_at_fppi,
)
from gokgoz.labels import flight_shift
from gokgoz.tophat import tophat_detect

ONBELLEK, KOSULAR = Path("data/aot/onbellek"), Path("runs/etiket")
YARICAP, FPPI = (4, 8, 16, 32), 0.1
BOYUT = {"0-8": (0, 8), "8-16": (8, 16), "16+": (16, 1e9)}


def hedefler(bolum):
    k = pd.read_parquet(ONBELLEK / f"{bolum}.parquet")
    k["x"], k["y"] = (k.gt_left + k.gt_right) / 2, (k.gt_top + k.gt_bottom) / 2
    k["hedef"] = k.id.str.match(r"(?:Airplane|Helicopter)")
    cikti = []
    for _, g in k.sort_values("sira").groupby("sira"):
        h, o = g[g.hedef], g[~g.hedef]
        cikti.append(
            (
                g.flight_id.iloc[0],
                h[["x", "y"]].to_numpy(float),
                h.cap.to_numpy(float),
                np.column_stack([o[["x", "y"]].to_numpy(float), np.maximum(o.cap, 8.0) + 8]),
            )
        )
    return cikti


def birlestir(hedef, tespit, kaydir=None):
    """(kare, x, y, puan) satirlarini kare sonuclarina cevirir."""
    sinir = np.searchsorted(tespit[:, 0], np.arange(len(hedef) + 1))
    sonuc = []
    for i, (ucus, h, cap, yok) in enumerate(hedef):
        t = tespit[sinir[i] : sinir[i + 1], 1:].astype(float)
        if kaydir is not None:
            t = t - np.array([*kaydir[i], 0.0])
        sonuc.append(ImageResult(ucus, t, h, cap, yok))
    return sonuc


def _tophat(arg):
    bolum, i = arg
    d = np.load(ONBELLEK / f"{bolum}.npy", mmap_mode="r")
    t = tophat_detect(np.asarray(d[i]), kernel=9)  # dogrulama setinde secildi
    return np.column_stack([np.full(len(t), i), t])


def tophat(bolum, n):
    yol = KOSULAR / f"tophat_{bolum}.npy"
    if not yol.exists():
        with ProcessPoolExecutor(6) as h:
            t = np.concatenate(list(h.map(_tophat, [(bolum, i) for i in range(n)], chunksize=8)))
        KOSULAR.mkdir(parents=True, exist_ok=True)
        np.save(yol, t.astype(np.float32))
    return np.load(yol)


def yer_hatasi(sonuc, yaricap=32):
    """Eslesen tespitlerin hedefe gore ortalama kaymasi ve medyan uzakligi."""
    fark = []
    _, esik = recall_at_fppi(sonuc, yaricap, FPPI)
    for s in sonuc:
        t = ImageResult(
            s.flight, s.detections[s.detections[:, 2] >= esik], s.targets, s.target_size, s.ignore
        )
        tp, _ = match(t, yaricap)
        for d in t.detections[tp == 1]:
            f = d[:2] - s.targets
            fark.append(f[np.argmin(np.hypot(*f.T))])
    fark = np.array(fark).reshape(-1, 2)
    return [round(float(v), 2) for v in fark.mean(0)], round(float(np.median(np.hypot(*fark.T))), 2)


def degerlendir(arg):
    ad, yollar, bolum = arg
    hedef = hedefler(bolum)
    tohumlar = [birlestir(hedef, np.load(y)) for y in yollar]
    s = {"tohum": len(tohumlar)}
    for r in YARICAP:
        v = [recall_at_fppi(t, r, FPPI)[0] for t in tohumlar]
        s[f"recall_{r}px"] = round(float(np.mean(v)), 4)
        s[f"recall_{r}px_tohumlar"] = [round(x, 4) for x in v]
    for q in (0.01, 1, 10):
        v = [recall_at_fppi(t, 8, q)[0] for t in tohumlar]
        s[f"recall_8px_fppi_{q}"] = round(float(np.mean(v)), 4)
    s["recall_8px_aralik"] = [round(x, 4) for x in bootstrap_ci(tohumlar[0], 8, FPPI)]
    for b, sinir in BOYUT.items():
        s[f"recall_8px_boyut_{b}"] = round(
            float(np.mean([recall_at_fppi(t, 8, FPPI, sinir)[0] for t in tohumlar])), 4
        )
    m = re.fullmatch(r"sabit(\d+)", ad)
    if m:  # ADR 2 kontrolu (d): etikete eklenen kayma biliniyor olsaydi
        geri = []
        for y in yollar:
            tohum = int(re.search(r"_s(\d+)$", y.parent.name).group(1))
            v = flight_shift(np.array(["u"]), float(m.group(1)), "fixed", tohum)[0]
            geri.append(birlestir(hedef, np.load(y), [v] * len(hedef)))
        v = [recall_at_fppi(t, 8, FPPI)[0] for t in geri]
        s["recall_8px_kayma_geri_alinmis"] = round(float(np.mean(v)), 4)
    s["ortalama_kayma_px"], s["medyan_uzaklik_px"] = yer_hatasi(tohumlar[0])
    return ad, s


def fark(arg):
    ad, a, b, bolum = arg
    hedef = hedefler(bolum)
    f = [paired_diff_ci(birlestir(hedef, np.load(x)), birlestir(hedef, np.load(y)), 8, FPPI)
         for x, y in zip(a, b, strict=False)]  # fmt: skip
    return ad, {
        "fark_puan": round(100 * float(np.mean([x[0] for x in f])), 2),
        "tohum_farklari": [round(100 * x[0], 2) for x in f],
        "aralik_tohum_ortalamasi": [
            round(100 * float(np.mean([x[i] for x in f])), 2) for i in (1, 2)
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bolum", default="dogrulama", choices=["dogrulama", "test"])
    p.add_argument("--cikti", type=Path, default=Path("docs/sonuclar"))
    a = p.parse_args()
    n = len(hedefler(a.bolum))
    tophat(a.bolum, n)
    kosul = {"tophat": [KOSULAR / f"tophat_{a.bolum}.npy"]}
    for y in sorted(KOSULAR.glob(f"*_s*/tespit_{a.bolum}.npy")):
        kosul.setdefault(re.sub(r"_s\d+$", "", y.parent.name), []).append(y)
    temiz = kosul.get("temiz", [])
    with ProcessPoolExecutor(6) as h:
        tablo = dict(h.map(degerlendir, [(k, v, a.bolum) for k, v in kosul.items()]))
        is_ = [(k, temiz, v if k != "tophat" else v * len(temiz), a.bolum)
               for k, v in kosul.items() if k != "temiz" and temiz]  # fmt: skip
        farklar = dict(h.map(fark, is_))
    cikti = {
        "bolum": a.bolum,
        "kare": n,
        "fppi": FPPI,
        "kosullar": tablo,
        "temizden_kayip": farklar,
    }
    a.cikti.mkdir(parents=True, exist_ok=True)
    yol = a.cikti / f"etiket_{a.bolum}.json"
    yol.write_text(json.dumps(cikti, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{'kosul':16s} r4    r8    r16   r32   0-8  8-16  16+   aralik          kayma  uzaklik")
    for k, s in tablo.items():
        r = " ".join(f"{100 * s[f'recall_{q}px']:5.1f}" for q in YARICAP)
        b = " ".join(f"{100 * s[f'recall_8px_boyut_{q}']:5.1f}" for q in BOYUT)
        print(
            f"{k:16s} {r} {b} {s['recall_8px_aralik']} {s['ortalama_kayma_px']} {s['medyan_uzaklik_px']}"
            f" geri={s.get('recall_8px_kayma_geri_alinmis')}"
        )
    for k, f in farklar.items():
        print(
            f"temiz - {k:14s} {f['fark_puan']:6.2f} {f['aralik_tohum_ortalamasi']} {f['tohum_farklari']}"
        )


if __name__ == "__main__":
    main()
