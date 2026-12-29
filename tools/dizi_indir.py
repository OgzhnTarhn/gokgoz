"""AOT'tan ardisik kare dizileri secer ve indirir (CDLA-Permissive-1.0, hesap gerekmez).

Her ucus icin uzunlugu sabit, kare numaralari ardisik ve en az 20 karesinde aday kutu
bulunan bir pencere secilir. Secim yalnizca tohum ve ucus kimligine baglidir, sonuca gore
yapilmaz. Kareler data/aot/dizi altina, liste data/aot/dizi.parquet dosyasina gider.
"""

import argparse
import concurrent.futures as cf
import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd
from aot_indir import KOK, bolum, indir

KOLONLAR = [
    "time",
    "flight_id",
    "img_name",
    "frame",
    "id",
    "is_above_horizon",
    "gt_left",
    "gt_top",
    "gt_right",
    "gt_bottom",
    "parca",
    "cap",
    "bolum",
]


def _ozet(tohum: int, ucus: str) -> str:
    """Tohum ve ucus kimliginden belirli siralama/rastgelelik ozeti."""
    return hashlib.sha256(f"{tohum}:{ucus}".encode()).hexdigest()


def sec(
    dizin: Path,
    uzunluk: int = 50,
    dogrulama: int = 16,
    test: int = 40,
    tohum: int = 0,
) -> pd.DataFrame:
    """Dogrulama ve test ucuslarindan ardisik kare pencereleri secer."""
    tum = []
    for p in (1, 2, 3):
        d = pd.read_csv(dizin / f"gt{p}.csv", low_memory=False)
        d["parca"] = p
        tum.append(d)
    d = pd.concat(tum, ignore_index=True)
    d["cap"] = np.hypot(d.gt_right - d.gt_left, d.gt_bottom - d.gt_top)
    d["frame"] = pd.to_numeric(d.frame, errors="coerce")
    hava = d.id.astype(str).str.match(r"^(Airplane|Helicopter)")
    ust = pd.to_numeric(d.is_above_horizon, errors="coerce") > 0
    aday = d[hava & ust & d.cap.between(3, 80)]
    aday_kare = set(zip(aday.flight_id, aday.frame, strict=False))

    # Ucus basina ayrik kare numaralari (kutusuz karelerin satirlari da vardir).
    kareler = {
        ucus: np.sort(g.frame.dropna().unique()) for ucus, g in d.groupby("flight_id", sort=False)
    }

    secilen = []
    for b, n in (("dogrulama", dogrulama), ("test", test)):
        ucuslar = [u for u in kareler if bolum(u) == b]
        ucuslar.sort(key=lambda u: _ozet(tohum, u))
        alinan = 0
        for ucus in ucuslar:
            if alinan >= n:
                break
            f = kareler[ucus]
            if len(f) < uzunluk:
                continue
            # Ardisik pencere baslangiclari: son - ilk == uzunluk - 1.
            ardisik = np.flatnonzero(f[uzunluk - 1 :] - f[: len(f) - uzunluk + 1] == uzunluk - 1)
            gecerli = []
            for i in ardisik:
                pencere = f[i : i + uzunluk]
                if sum((ucus, int(k)) in aday_kare for k in pencere) >= 20:
                    gecerli.append(i)
            if not gecerli:
                continue
            rng = np.random.default_rng(int(_ozet(tohum, ucus), 16))
            i = gecerli[int(rng.integers(len(gecerli)))]
            secilen.append((ucus, f[i : i + uzunluk]))
            alinan += 1

    parcalar = []
    for ucus, pencere in secilen:
        g = d[(d.flight_id == ucus) & d.frame.isin(pencere)].copy()
        g["bolum"] = bolum(ucus)
        parcalar.append(g)
    if not parcalar:
        return pd.DataFrame(columns=KOLONLAR)
    return pd.concat(parcalar, ignore_index=True)[KOLONLAR]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dizin", type=Path, default=Path("data/aot"))
    p.add_argument("--is-sayisi", type=int, default=24)
    p.add_argument("--yalniz-liste", action="store_true")
    a = p.parse_args()
    k = sec(a.dizin)
    k.to_parquet(a.dizin / "dizi.parquet", index=False)
    u = k.drop_duplicates("img_name")
    print(u.bolum.value_counts().to_dict(), "kare;", len(k), "kutu", flush=True)
    if a.yalniz_liste:
        return
    isler = [
        (f"{KOK}/part{r.parca}/Images/{r.flight_id}/{r.img_name}", a.dizin / "dizi" / r.img_name)
        for r in u.itertuples()
    ]
    t, top = time.time(), 0
    with cf.ThreadPoolExecutor(a.is_sayisi) as h:
        for i, n in enumerate(h.map(indir, isler), 1):
            top += n
            if i % 250 == 0:
                hiz = top / 1e6 / (time.time() - t)
                print(f"{i}/{len(isler)} {top / 1e9:.1f} GB {hiz:.0f} MB/s", flush=True)


if __name__ == "__main__":
    main()
