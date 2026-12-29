"""ADR 8: duragan manzaradan kayma olcumunu SkyFinder kameralarinda sinar.

Goruntuler gercek, kayma yapaydir. Birden cok --blok / --yanit verilirse yalniz tablo basar.
Ornek: uv run python tools/manzara_olcum.py ayar --blok 64 96 128 --yanit 0.05 0.08 0.12
"""

import argparse
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from gokgoz.scene import SceneMonitor, SceneReference

KOK = Path("data/skyfinder")
REFERANS, GUN, GUNDUZ = 20, 120, 60.0
KAYMA, ILK = 5.0, 5


class Kayitli:
    """Onceden olculmus kaymayi SceneMonitor'a verir."""

    def measure(self, kayma):
        return kayma


def izleyici():
    return SceneMonitor(Kayitli(), limit_px=2.0, need=3, window=5)


def manzara(gok):
    """Ufkun altindaki dar serit; tarih yazisi yuzunden kenarlar disarida."""
    y, g = gok.shape
    n = int(0.25 * y)
    birikim = np.cumsum(np.vstack([np.zeros((n, g), int), gok]), axis=0)
    alt = (birikim[n:] - birikim[:-n]) > 0
    alt &= ~gok
    ky, kg = int(0.06 * y), int(0.06 * g)
    alt[:ky] = alt[y - ky :] = alt[:, :kg] = alt[:, g - kg :] = False
    return alt


def oteleme(im, v):
    m = np.float32([[1, 0, v[0]], [0, 1, v[1]]])
    return cv2.warpAffine(im, m, im.shape[::-1], borderMode=cv2.BORDER_REPLICATE)


def yukle(kamera):
    gok = cv2.imread(str(KOK / "skyfinder_masks" / f"{kamera}.png"), 0) > 127
    m, zaman, kareler = manzara(gok), [], []
    for f in sorted((KOK / kamera).glob("*.jpg")):
        im = cv2.imread(str(f), 0)
        if im is not None and im.shape == gok.shape:
            zaman.append(datetime.strptime(f.stem, "%Y%m%d_%H%M%S").timestamp() / 3600)
            kareler.append(im)
    return m, np.array(zaman), kareler


def tek_kamera(arg):
    kamera, ayarlar = arg
    cv2.setNumThreads(1)
    m, saat, kareler = yukle(kamera)
    isik = np.array([k[m].mean() for k in kareler])
    ref = np.flatnonzero(isik >= GUNDUZ)[:REFERANS]
    if len(ref) < REFERANS or ref[-1] + 1 >= len(kareler):
        # Kurulamayan kamera basarisiz sayilir; esik test verisine gore degistirilmez.
        yok = {"kamera": kamera, "kare": len(kareler), "uygun": False, "neden": "gunduz karesi az"}
        return [yok | {"gunduz_kare": len(ref)} for _ in ayarlar]
    akis = np.arange(ref[-1] + 1, len(kareler))
    akis = akis[saat[akis] <= saat[ref[-1]] + 24 * GUN]
    return [olc(kamera, m, saat, kareler, isik, ref, akis, *a) for a in ayarlar]


def olc(kamera, m, saat, kareler, isik, ref, akis, blok, yanit):
    r = np.random.default_rng(int(kamera))
    ref = SceneReference([kareler[i] for i in ref], m, block=blok)
    d = {"kamera": kamera, "kare": len(akis), "blok": len(ref.blocks), "_blok": blok,
         "_yanit": yanit}  # fmt: skip
    if len(ref.blocks) < 3:
        return d | {"uygun": False}
    dogal = [ref.measure(kareler[i], yanit) for i in akis]
    gecerli = np.array([s.valid for s in dogal])
    gunduz = isik[akis] >= GUNDUZ
    gun = (saat[akis[-1]] - saat[akis[0]]) / 24
    d |= {"uygun": True, "gun": round(gun, 1), "gecerli": gecerli.mean(),
          "gecerli_gunduz": gecerli[gunduz].mean()}  # fmt: skip

    mon, alarm = izleyici(), 0
    for s in dogal:
        if mon.update(s).status == "shifted":
            alarm += 1
            mon.rebase()
    d["alarm_30_gun"] = alarm * 30 / gun
    iyi = np.flatnonzero(gecerli)
    if len(iyi) < 20:
        return d | {"uygun": False}
    buyuk = np.array([np.hypot(dogal[i].dx, dogal[i].dy) for i in iyi])
    d["dogal_medyan_px"], d["dogal_p95_px"] = np.percentile(buyuk, [50, 95])

    hata = []
    for i in iyi[np.unique(np.linspace(0, len(iyi) - 1, 60).astype(int))]:
        v = r.uniform(-8, 8, 2)
        s = ref.measure(oteleme(kareler[akis[i]], v), yanit)
        if s.valid:
            hata.append(np.hypot(s.dx - dogal[i].dx - v[0], s.dy - dogal[i].dy - v[1]))
    d["_hata"] = hata

    # Yon basina bir kez olculur; baslangiclar ayni kaymis akisi paylasir.
    bulundu, gecikme = [], []
    for yon in r.uniform(0, 2 * np.pi, 2):
        v = KAYMA * np.array([np.cos(yon), np.sin(yon)])
        kaymis = [ref.measure(oteleme(kareler[i], v), yanit) for i in akis]
        for b in np.linspace(iyi[4], iyi[-ILK - 1], 40).astype(int):
            mon, n = izleyici(), 0
            for s in [dogal[i] for i in iyi[iyi < b][-5:]]:
                mon.update(s)
            mon.rebase()
            var = False
            for j in range(b, len(akis)):
                n += kaymis[j].valid
                var = mon.update(kaymis[j]).status == "shifted"
                if var or n >= ILK:
                    break
            bulundu.append(var)
            if var:
                gecikme.append(saat[akis[j]] - saat[akis[b]])
    d["bulma"] = float(np.mean(bulundu))
    d["gecikme_saat"] = float(np.median(gecikme)) if gecikme else None
    return d


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bolum", choices=["ayar", "test"])
    p.add_argument("--blok", type=int, nargs="+", default=[128])
    p.add_argument("--yanit", type=float, nargs="+", default=[0.08])
    a = p.parse_args()
    ayarlar = list(itertools.product(a.blok, a.yanit))
    kameralar = json.loads((KOK / "bolum.json").read_text())[a.bolum]
    with ProcessPoolExecutor(6) as h:
        hepsi = list(h.map(tek_kamera, [(k, ayarlar) for k in kameralar]))
    for i, (blok, yanit) in enumerate(ayarlar):
        satir = [x[i] for x in hepsi]
        uygun = [x for x in satir if x["uygun"]]
        hata = np.concatenate([x["_hata"] for x in uygun])
        hepsi_uygun = len(uygun) == len(satir)
        ozet = {
            "blok_px": blok, "yanit": yanit,
            "kayma_hatasi_medyan_px": np.median(hata),
            "kayma_hatasi_p90_px": np.percentile(hata, 90),
            "bulma_en_dusuk": min(x["bulma"] for x in uygun),
            "alarm_30_gun_en_cok": max(x["alarm_30_gun"] for x in uygun),
            "gecerli_gunduz": np.mean([x["gecerli_gunduz"] for x in uygun]),
            "M-a": bool(np.median(hata) <= 0.5),
            "M-b": hepsi_uygun and all(x["bulma"] >= 0.95 for x in uygun),
            "M-c": hepsi_uygun and all(x["alarm_30_gun"] <= 1 for x in uygun),
        }  # fmt: skip
        satir = [
            {k: v for k, v in x.items() if k[0] != "_"}
            | ({"hata_medyan_px": np.median(x["_hata"])} if x["uygun"] else {})
            for x in satir
        ]
        sonuc = json.loads(
            json.dumps({"ozet": ozet, "kameralar": satir}, default=float),
            parse_float=lambda v: round(float(v), 4),
        )
        print(sonuc["ozet"])
        for x in sonuc["kameralar"]:
            print("  ", x)
    if len(ayarlar) == 1:
        yol = Path(f"docs/sonuclar/manzara_{a.bolum}.json")
        yol.write_text(json.dumps(sonuc, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
