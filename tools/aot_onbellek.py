"""Indirilen AOT karelerini egitim icin tek dosyalik diziler haline getirir.

data/aot/onbellek/{egitim,dogrulama,test}.npy  uint8 (N, 2048, 2448), bellek eslemeli okunur
data/aot/onbellek/{...}.parquet                 kutular; 'sira' sutunu dizideki kare numarasidir
"""

import argparse
import concurrent.futures as cf
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

Y, G = 2048, 2448


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dizin", type=Path, default=Path("data/aot"))
    a = p.parse_args()
    k = pd.read_parquet(a.dizin / "liste.parquet")
    cikti = a.dizin / "onbellek"
    cikti.mkdir(exist_ok=True)
    for bolum, g in k.groupby("bolum"):
        adlar = sorted(g.img_name.unique())
        dizi = np.lib.format.open_memmap(
            cikti / f"{bolum}.npy", "w+", dtype=np.uint8, shape=(len(adlar), Y, G)
        )

        def oku(i, dizi=dizi, adlar=adlar):
            im = cv2.imread(str(a.dizin / "img" / adlar[i]), cv2.IMREAD_GRAYSCALE)
            if im is None or im.shape != (Y, G):
                return adlar[i]
            dizi[i] = im
            return None

        with cf.ThreadPoolExecutor(8) as h:
            bozuk = [x for x in h.map(oku, range(len(adlar))) if x]
        dizi.flush()
        sira = {ad: i for i, ad in enumerate(adlar)}
        g = g.assign(sira=g.img_name.map(sira))
        g = g[~g.img_name.isin(bozuk)]
        g.to_parquet(cikti / f"{bolum}.parquet", index=False)
        print(bolum, len(adlar), "kare", g.flight_id.nunique(), "ucus; bozuk", len(bozuk))


if __name__ == "__main__":
    main()
