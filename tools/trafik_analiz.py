"""Suzulmus gunluk trafikten kameranin gorebilecegi gecisleri sayar.

Kabul edilen gorunurluk: yuksekligi >= 10 derece ve kanat acikligi >= --min-piksel.
Bulut, pus ve gunes hesaba katilmaz; sonuc ust sinirdir.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

# Tip onekine gore kaba kanat acikligi (m). Bilinmeyen tip icin dar govdeli varsayilir.
KANAT = {
    "A3": 35.8,
    "A2": 35.8,
    "B7": 35.8,
    "B3": 35.8,
    "B77": 64.8,
    "B74": 64.4,
    "B78": 60.1,
    "A33": 60.3,
    "A35": 64.8,
    "A34": 63.5,
    "A38": 79.8,
    "B76": 50.9,
    "E1": 28.7,
    "E2": 35.1,
    "AT7": 27.1,
    "C1": 11.0,
}


def kanat(tip: str) -> float:
    for n in (3, 2):
        if tip[:n] in KANAT:
            return KANAT[tip[:n]]
    return 34.0


def enu(lat, lon, h, lat0, lon0, h0):
    a, e2 = 6378137.0, 6.69437999014e-3

    def ecef(la, lo, hh):
        la, lo = np.radians(la), np.radians(lo)
        n = a / np.sqrt(1 - e2 * np.sin(la) ** 2)
        return np.stack(
            [
                (n + hh) * np.cos(la) * np.cos(lo),
                (n + hh) * np.cos(la) * np.sin(lo),
                (n * (1 - e2) + hh) * np.sin(la),
            ],
            -1,
        )

    p0, r = ecef(lat0, lon0, h0), np.radians
    s, c, sl, cl = np.sin(r(lat0)), np.cos(r(lat0)), np.sin(r(lon0)), np.cos(r(lon0))
    m = np.array([[-sl, cl, 0], [-s * cl, -s * sl, c], [c * cl, c * sl, s]])
    return (ecef(lat, lon, h) - p0) @ m.T


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--alt", type=float, default=900.0)
    p.add_argument("--hfov", type=float, default=65.0)
    p.add_argument("--vfov", type=float, default=40.0)
    p.add_argument("--genislik", type=int, default=3840)
    p.add_argument("--min-piksel", type=float, default=4.0)
    a = p.parse_args()
    odak = a.genislik / 2 / np.tan(np.radians(a.hfov / 2))
    ozet = {}
    for yol in a.dosyalar:
        d = pd.read_parquet(yol)
        d = d[~d.yerde].copy()
        d["h"] = d.alt_geom_m.fillna(d.alt_baro_m)
        d = d[d.h.notna()]
        e = enu(d.lat, d.lon, d.h.to_numpy(), a.lat, a.lon, a.alt)
        d["mesafe"] = np.linalg.norm(e, axis=1)
        d["yukseklik"] = np.degrees(np.arcsin(e[:, 2] / d.mesafe))
        d["yon"] = np.degrees(np.arctan2(e[:, 0], e[:, 1])) % 360
        d["piksel"] = d.tip.map(kanat) / d.mesafe * odak
        # 15 dakikadan uzun bosluk yeni gecis sayilir.
        d = d.sort_values(["hex", "t"])
        yeni = (d.hex != d.hex.shift()) | (d.t.diff() > 900)
        d["gecis"] = yeni.cumsum()
        g = d[(d.yukseklik >= 10) & (d.piksel >= a.min_piksel)]
        saat = pd.to_datetime(g.t, unit="s", utc=True).dt.tz_convert("Europe/Istanbul").dt.hour
        satir = {
            "yaricaptaki_gecis": int(d.gecis.nunique()),
            "tum_gokyuzunde_gorunebilir": int(g.gecis.nunique()),
            "gorunebilir_08_18": int(g[saat.between(8, 17)].gecis.nunique()),
            "medyan_piksel": round(float(g.groupby("gecis").piksel.max().median()), 1),
            "medyan_en_yakin_km": round(float(g.groupby("gecis").mesafe.min().median()) / 1e3, 1),
            "geom_irtifa_orani": round(float(d.alt_geom_m.notna().mean()), 3),
            "yon_basina_gecis": {},
            "yon_basina_08_18": {},
        }
        gunduz = saat.between(8, 17)
        for yon in range(0, 360, 45):
            fark = (g.yon - yon + 180) % 360 - 180
            ic = (fark.abs() <= a.hfov / 2) & (g.yukseklik <= 10 + a.vfov)
            satir["yon_basina_gecis"][yon] = int(g[ic].gecis.nunique())
            satir["yon_basina_08_18"][yon] = int(g[ic & gunduz].gecis.nunique())
        ozet[yol.stem] = satir
    print(json.dumps(ozet, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
