"""adsb.lol gunluk arsivinden bir nokta cevresindeki ucus izlerini suzer.

Arsiv (yaklasik 3,5 GB/gun) diske yazilmaz; akis halinde okunur, yalniz yaricap icindeki
noktalar parquet olarak data/adsb/ altina kaydedilir. Veri lisansi ODbL 1.0 (adsb.lol).

Ornek: uv run python tools/trafik_indir.py 2026-12-23 --lat 39.93 --lon 32.86
"""

import argparse
import gzip
import json
import tarfile
import time
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO = "adsblol/globe_history_{y}"
FT = 0.3048


class Birlesik:
    """Bolunmus arsivi tek akis gibi sunar; araliklari paralel indirir, sirayla verir."""

    def __init__(self, dosyalar, parca=8 << 20, is_sayisi=16):
        araliklar = [
            (url, i, min(i + parca, boyut) - 1)
            for url, boyut in dosyalar
            for i in range(0, boyut, parca)
        ]
        self.havuz = ThreadPoolExecutor(is_sayisi)
        self.kalan = iter(araliklar)
        self.sira = deque()
        for _ in range(is_sayisi * 2):
            self._ekle()
        self.tampon, self.yer = b"", 0

    def _ekle(self):
        aralik = next(self.kalan, None)
        if aralik:
            self.sira.append(self.havuz.submit(aralik_indir, *aralik))

    def read(self, n):
        cikti = []
        while n > 0:
            if self.yer >= len(self.tampon):
                if not self.sira:
                    break
                self.tampon, self.yer = self.sira.popleft().result(), 0
                self._ekle()
            b = self.tampon[self.yer : self.yer + n]
            self.yer += len(b)
            n -= len(b)
            cikti.append(b)
        return b"".join(cikti)


def aralik_indir(url, bas, son, deneme=5):
    for k in range(deneme):
        try:
            istek = urllib.request.Request(url, headers={"Range": f"bytes={bas}-{son}"})
            with urllib.request.urlopen(istek, timeout=60) as r:
                veri = r.read()
            if len(veri) == son - bas + 1:
                return veri
        except OSError:
            pass
        time.sleep(2**k)
    raise RuntimeError(f"aralik indirilemedi: {bas}-{son}")


def surum_dosyalari(gun: str) -> list[tuple[str, int]]:
    y, m, d = gun.split("-")
    etiket = f"v{y}.{m}.{d}-planes-readsb-prod-0"
    api = f"https://api.github.com/repos/{REPO.format(y=y)}/releases/tags/{etiket}"
    with urllib.request.urlopen(api, timeout=60) as r:
        varliklar = json.load(r)["assets"]
    return sorted((a["browser_download_url"], a["size"]) for a in varliklar if ".tar" in a["name"])


def uzaklik_km(lat, lon, lat0, lon0):
    a, b = np.radians(lat), np.radians(lat0)
    h = np.sin((a - b) / 2) ** 2 + np.cos(a) * np.cos(b) * np.sin(np.radians(lon - lon0) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(h))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gun")
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--yaricap", type=float, default=150.0)
    p.add_argument("--cikti", default="data/adsb")
    a = p.parse_args()

    tablolar, sayac = [], 0
    with tarfile.open(fileobj=Birlesik(surum_dosyalari(a.gun)), mode="r|") as t:
        for uye in t:
            if "trace_full_" not in uye.name:
                continue
            sayac += 1
            ham = t.extractfile(uye).read()
            veri = json.loads(gzip.decompress(ham) if ham[:2] == b"\x1f\x8b" else ham)
            iz = veri.get("trace") or []
            if not iz:
                continue
            lat = np.array([n[1] for n in iz], float)
            lon = np.array([n[2] for n in iz], float)
            ic = np.flatnonzero(uzaklik_km(lat, lon, a.lat, a.lon) <= a.yaricap)
            if ic.size == 0:
                continue
            sec = [iz[i] for i in ic]
            tablolar.append(
                pd.DataFrame(
                    {
                        "t": [veri["timestamp"] + n[0] for n in sec],
                        "hex": veri["icao"],
                        "tip": veri.get("t") or "",
                        "lat": lat[ic],
                        "lon": lon[ic],
                        "yerde": [n[3] == "ground" for n in sec],
                        "alt_baro_m": [
                            n[3] * FT if isinstance(n[3], (int, float)) else np.nan for n in sec
                        ],
                        "alt_geom_m": [
                            n[10] * FT if len(n) > 10 and n[10] is not None else np.nan for n in sec
                        ],
                        "hiz_mps": [n[4] * 0.514444 if n[4] is not None else np.nan for n in sec],
                        "iz_deg": [n[5] if n[5] is not None else np.nan for n in sec],
                        "bayrak": [n[6] for n in sec],
                        "kaynak": [n[9] if len(n) > 9 else None for n in sec],
                    }
                )
            )
    if not tablolar:
        raise SystemExit("yaricap icinde ucus bulunamadi")
    df = pd.concat(tablolar, ignore_index=True).sort_values(["hex", "t"])
    yol = Path(a.cikti) / f"{a.gun}.parquet"
    yol.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(yol, index=False)
    print(f"{a.gun}: {sayac} iz tarandi, {df.hex.nunique()} ucak, {len(df)} nokta -> {yol}")


if __name__ == "__main__":
    main()
