"""ADR 6: gercek ardisik karelerde tek kare dedektoru ile dedektor + takibi karsilastirir.

Ayar yalniz dogrulama dizilerinde secilir; test o ayarla bir kez kosulur.
Ornek: dizi_olcum.py tespit; dizi_olcum.py olc --bolum dogrulama; dizi_olcum.py olc --bolum test
"""

import argparse
import itertools
import json
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from dizi_izle import izle  # noqa: E402
from dizi_kimlik import kimlik  # noqa: E402

from gokgoz.evaluate import (  # noqa: E402
    ImageResult,
    bootstrap_ci,
    match,
    paired_diff_ci,
    recall_at_fppi,
)

AOT, SONUC = Path("data/aot"), Path("docs/sonuclar")
MODEL = Path("runs/etiket/temiz_w8_s0/model.pt")
IZGARA = list(itertools.product((0.05, 0.1, 0.3), (2, 4, 8), (1e-6, 1e-5, 1e-4)))
YARICAP, FPPI = 8, 0.1


def liste():
    """Kutular, dizi kimligi ile. Ayni ucusun iki parcasi iki ayri dizidir."""
    k = pd.read_parquet(AOT / "dizi.parquet")
    k["dizi"] = k.flight_id + "-" + k.parca.astype(str)
    return k.sort_values(["dizi", "time"], kind="stable")


def tespit(cikti):
    import cv2
    import torch
    from dizi_hizala import hizala

    from gokgoz.detector import PointNet, decode

    aygit = "cuda" if torch.cuda.is_available() else "cpu"
    m = PointNet(8)
    m.load_state_dict(torch.load(MODEL, map_location="cpu", weights_only=True))
    m.eval().to(aygit)
    kare = liste().drop_duplicates("img_name")
    oku = lambda ad: cv2.imread(str(AOT / "dizi" / ad), cv2.IMREAD_GRAYSCALE)  # noqa: E731
    tum, donusum, onceki, onceki_dizi = [], [], None, None
    with ThreadPoolExecutor(6) as h, torch.no_grad():
        for bas in range(0, len(kare), 48):
            blok = kare.iloc[bas : bas + 48]
            resim = list(h.map(oku, blok.img_name))
            eksik = [a for a, r in zip(blok.img_name, resim, strict=True) if r is None]
            if eksik:
                raise SystemExit(f"okunamayan kare: {eksik[:3]}")
            cift = []
            for dizi, r in zip(blok.dizi, resim, strict=True):
                cift.append((onceki, r) if dizi == onceki_dizi else None)
                onceki, onceki_dizi = r, dizi
            donusum += h.map(lambda c: np.eye(2, 3) if c is None else hizala(*c), cift)
            for i, r in enumerate(resim, bas):
                x = torch.from_numpy(r).to(aygit)[None, None].float() / 255
                d = np.asarray(decode(m(x), k=50)[0])
                tum.append(np.column_stack([np.full(len(d), i), d]))
    cikti.parent.mkdir(parents=True, exist_ok=True)
    ad = kare.img_name.to_numpy(str)
    np.savez(cikti, ad=ad, tespit=np.concatenate(tum), donusum=np.array(donusum))
    print(len(ad), "kare")


def diziler(bolum, kaynak):
    """Dizi basina: ucus, zaman, tespit, donusum, hedef, boyut, yoksay."""
    z = np.load(kaynak)
    sira = {a: i for i, a in enumerate(z["ad"])}
    t = z["tespit"]
    sinir = np.searchsorted(t[:, 0], np.arange(len(sira) + 1))
    k = liste()
    k = k[k.bolum == bolum]
    k["x"], k["y"] = (k.gt_left + k.gt_right) / 2, (k.gt_top + k.gt_bottom) / 2
    k["hedef"] = k.id.astype(str).str.match(r"(?:Airplane|Helicopter)") & k.x.notna()
    cikti = []
    for _, g in k.groupby("dizi"):
        d = dict(ucus=g.flight_id.iloc[0], t=[], tespit=[], donusum=[], hedef=[], cap=[], yok=[])
        for ad, s in g.groupby("img_name", sort=False):
            i, h = sira[ad], s[s.hedef]
            o = s[~s.hedef & s.x.notna()]
            d["t"].append((s.time.iloc[0] - g.time.iloc[0]) / 1e9)
            d["tespit"].append(t[sinir[i] : sinir[i + 1], 1:])
            d["donusum"].append(z["donusum"][i])
            d["hedef"].append({a: (x, y) for a, x, y in zip(h.id, h.x, h.y, strict=True)})
            d["cap"].append(h.drop_duplicates("id", keep="last").cap.to_numpy(float))
            d["yok"].append(np.column_stack([o[["x", "y"]], np.maximum(o.cap, 8.0) + 8]))
        cikti.append(d)
    return cikti


def sonuclar(veri, izler=None):
    """Kare sonuclari; izler verilirse tespit yerine takip ciktisi puanlanir."""
    cikti = []
    for j, d in enumerate(veri):
        for i, h in enumerate(d["hedef"]):
            tes = d["tespit"][i] if izler is None else izler[j][i][:, 1:]
            hedef = np.array(list(h.values()), float).reshape(-1, 2)
            cikti.append(ImageResult(d["ucus"], tes, hedef, d["cap"][i], d["yok"][i]))
    return cikti


def isinmis(sonuc, esik, uzunluk=50, bas=15):
    """Dizinin ilk `bas` karesi disinda kalan hedeflerde recall."""
    puan = [match(r, YARICAP)[1] for i, r in enumerate(sonuc) if i % uzunluk >= bas]
    return round(float(np.mean(np.concatenate(puan) >= esik)), 4)


def takip(veri, ayar):
    return [izle(d["tespit"], d["t"], d["donusum"], *ayar) for d in veri]


def dene(arg):
    veri, ayar = arg
    return recall_at_fppi(sonuclar(veri, takip(veri, ayar)), YARICAP, FPPI)[0]


def hareket(veri):
    """Hedefin kareler arasi medyan hareketi: ham ve hizalanmis."""
    ham, hiz = [], []
    for d in veri:
        for a, b, m in zip(d["hedef"], d["hedef"][1:], d["donusum"][1:], strict=False):
            for k in a.keys() & b.keys():
                p, q = np.array(a[k]), np.array(b[k])
                ham.append(np.hypot(*(q - p)))
                hiz.append(np.hypot(*(q - m[:, :2] @ p - m[:, 2])))
    return [round(float(np.median(v)), 2) for v in (ham, hiz)]


def olc(bolum, kaynak):
    veri, secim_yolu = diziler(bolum, kaynak), SONUC / "dizi_dogrulama.json"
    if bolum == "dogrulama":
        with ProcessPoolExecutor(8) as h:
            puan = list(h.map(dene, [(veri, a) for a in IZGARA]))
        ayar = IZGARA[int(np.argmax(puan))]
    else:
        ayar = json.loads(secim_yolu.read_text(encoding="utf-8"))["secim"]
    izler = takip(veri, ayar)
    tek, tak = sonuclar(veri), sonuclar(veri, izler)
    r_tek, esik_tek = recall_at_fppi(tek, YARICAP, FPPI)
    r_tak, esik = recall_at_fppi(tak, YARICAP, FPPI)
    fark, alt, ust = paired_diff_ci(tak, tek, YARICAP, FPPI)
    say = [kimlik(d["hedef"], iz, esik) for d, iz in zip(veri, izler, strict=True)]
    yuvarla = lambda v: [round(float(x), 4) for x in v]  # noqa: E731
    s = {
        "kare": len(tek),
        "dizi": len(veri),
        "ucus": len({d["ucus"] for d in veri}),
        "secim": list(ayar),
        "dedektor_recall": round(r_tek, 4),
        "dedektor_aralik": yuvarla(bootstrap_ci(tek, YARICAP, FPPI)),
        "takip_recall": round(r_tak, 4),
        "takip_aralik": yuvarla(bootstrap_ci(tak, YARICAP, FPPI)),
        "fark": round(fark, 4),
        "fark_aralik": yuvarla((alt, ust)),
        "isinmis_dedektor_takip": [isinmis(tek, esik_tek), isinmis(tak, esik)],
        "kimlik": {k: sum(x[k] for x in say) for k in say[0]},
        "medyan_hareket_px": hareket(veri),
    }
    if bolum == "dogrulama":
        s["izgara"] = [[*a, round(p, 4)] for a, p in zip(IZGARA, puan, strict=True)]
    yol = secim_yolu if bolum == "dogrulama" else SONUC / "dizi_test.json"
    yol.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in s.items() if k != "izgara"}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("adim", choices=["tespit", "olc"])
    p.add_argument("--bolum", choices=["dogrulama", "test"], default="dogrulama")
    p.add_argument("--kaynak", type=Path, default=Path("runs/dizi/tespit.npz"))
    a = p.parse_args()
    if a.adim == "tespit":
        tespit(a.kaynak)
    else:
        olc(a.bolum, a.kaynak)


if __name__ == "__main__":
    main()
