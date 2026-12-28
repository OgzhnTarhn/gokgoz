"""AOT'tan ufuk ustu uzak ucak kareleri secer ve indirir (CDLA-Permissive-1.0, hesap gerekmez).

Her ucustan en cok iki kare alinir (biri rastgele, biri hedefin en kucuk oldugu an);
egitim/dogrulama/test ayrimi ucus kimligine gore yapilir.
Secim tohumla belirlidir. Kareler data/aot/img altina, liste data/aot/liste.parquet dosyasina gider.
"""

import argparse
import concurrent.futures as cf
import hashlib
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

KOK = "https://airborne-obj-detection-challenge-training.s3.amazonaws.com"


def bolum(ucus: str) -> str:
    """Ucus kimliginin ozetinden sabit bolum: %70 egitim, %10 dogrulama, %20 test."""
    x = int(hashlib.sha256(ucus.encode()).hexdigest()[:8], 16) % 100
    return "egitim" if x < 70 else "dogrulama" if x < 80 else "test"


def sec(dizin: Path, tohum: int) -> pd.DataFrame:
    tum = []
    for p in (1, 2, 3):
        d = pd.read_csv(dizin / f"gt{p}.csv", low_memory=False)
        d["parca"] = p
        tum.append(d)
    d = pd.concat(tum, ignore_index=True)
    hava = d.id.astype(str).str.match(r"(Airplane|Helicopter)") & d.gt_left.notna()
    ust = pd.to_numeric(d.is_above_horizon, errors="coerce") > 0
    d["cap"] = np.hypot(d.gt_right - d.gt_left, d.gt_bottom - d.gt_top)
    aday = d[hava & ust & d.cap.between(3, 80)]
    # Iki secim: rastgele bir kare (genel dagilim) ve hedefin en kucuk oldugu kare (uzak hedef).
    karisik = aday.sample(frac=1, random_state=tohum)
    rastgele = karisik.drop_duplicates("flight_id").assign(secim="rastgele")
    kucuk = karisik.sort_values("cap", kind="stable").drop_duplicates("flight_id")
    kare = pd.concat([rastgele, kucuk.assign(secim="kucuk")]).drop_duplicates("img_name")
    anahtar = kare[["flight_id", "img_name", "secim"]]
    kutu = d[d.gt_left.notna()].merge(anahtar, on=["flight_id", "img_name"])
    kutu["bolum"] = kutu.flight_id.map(bolum)
    return kutu.reset_index(drop=True)


def indir(is_):
    url, yol = is_
    if yol.exists():
        return 0
    yol.parent.mkdir(parents=True, exist_ok=True)
    for k in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                veri = r.read()
            if len(veri) == int(r.headers["Content-Length"]):
                gecici = yol.with_suffix(".part")
                gecici.write_bytes(veri)
                gecici.replace(yol)
                return len(veri)
        except OSError:
            pass
        time.sleep(2**k)
    print("indirilemedi:", url, flush=True)
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dizin", type=Path, default=Path("data/aot"))
    p.add_argument("--tohum", type=int, default=0)
    p.add_argument("--is-sayisi", type=int, default=24)
    p.add_argument("--yalniz-liste", action="store_true")
    a = p.parse_args()
    k = sec(a.dizin, a.tohum)
    k.to_parquet(a.dizin / "liste.parquet", index=False)
    u = k.drop_duplicates("img_name")
    print(u.bolum.value_counts().to_dict(), "kare;", len(k), "kutu", flush=True)
    h = k[k.id.str.match(r"(Airplane|Helicopter)")]
    print("cap yuzdelikleri", h.cap.quantile([0.1, 0.5, 0.9]).round(1).tolist(), flush=True)
    print(k.id.str.extract(r"^([A-Za-z]+)")[0].value_counts().to_dict(), flush=True)
    if a.yalniz_liste:
        return
    isler = [
        (f"{KOK}/part{r.parca}/Images/{r.flight_id}/{r.img_name}", a.dizin / "img" / r.img_name)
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
