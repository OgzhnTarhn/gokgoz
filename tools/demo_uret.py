"""Arayuz icin oynatilabilir bir oturum uretir.

Yorungeler gercek (adsb.lol, ODbL), kamera ve tespitler benzetimdir. Kalibrasyon, izleme, kimlik
ve saglik sonuclari gercek modullerden gelir; ekranda gorunen hicbir karar elle yazilmaz.
Senaryoya bilerek uc olay konur: ADS-B yayinlamayan bir cisim, bir ADS-B kesintisi ve 0,5
derecelik kamera kaymasi. Referans nokta sehir merkezidir, gercek kamera konumu degildir.

Ornek: PYTHONPATH=tools uv run python tools/demo_uret.py
"""

import json
from pathlib import Path

import numpy as np
from kalibrasyon_olcum import DER, GUNLER, YER, G, Y, ucuslar

from gokgoz.calibrate import (
    MAX_GAP,
    Prior,
    Track,
    associate,
    calibrate,
    direction_covariance,
    trustworthy,
)
from gokgoz.camera import focal_from_hfov, in_image, project, unproject
from gokgoz.geo import apparent_direction, azel_to_unit, enu_to_azel
from gokgoz.health import HealthMonitor, flight_offset
from gokgoz.identify import Identifier
from gokgoz.simulate import SimConfig, observe, pointing_error, report
from gokgoz.tracker import Tracker

SAAT, SURE, DT, YAZ = 13.0, 45 * 60, 0.5, 4  # baslangic saati, sn, sn, kac adimda bir yazilir
KESINTI, KAYMA_T = (840.0, 930.0), 1380.0


def yuvarla(a, n):
    return [round(float(v), n) for v in np.ravel(a)]


def main():
    r = np.random.default_rng(4)
    f, gece = ucuslar(GUNLER[0])
    p = np.array(
        [
            8 * DER,
            29 * DER,
            0.8 * DER,
            focal_from_hfov(G, 65 * DER),
            G / 2 + 6,
            Y / 2 - 5,
            -0.06,
            0.0,
        ]
    )
    tau = 0.4
    on = Prior.rough(p[0] + 6 * DER, p[1] - 2 * DER, p[3] * 1.03, G, Y)
    t0 = gece + SAAT * 3600
    o = observe(f, p, tau, t0 - 3 * 3600, t0, YER, SimConfig(), r)
    cal = calibrate(o.tracks, o.reported, on, site_h=YER.h)
    if not trustworthy(cal):
        raise SystemExit("kalibrasyon guvenilir degil, daha uzun kayit gerekli")
    hata = float(np.median(pointing_error(cal.p, p, G, Y)) * 1e3)
    print("kalibrasyon", len(cal.used), "ucak, gercek hata", round(hata, 3), "mrad")

    cfg, t = SimConfig(), np.arange(0, SURE, DT)
    q = p.copy()  # kaymis kamera
    q[0] += 0.4 * DER / np.cos(p[1])
    q[1] -= 0.3 * DER
    ucak, yayin = [], []
    for tr in f:
        if tr.t[-1] < t0 or tr.t[0] > t0 + SURE:
            continue
        pos, _, _, ok = tr.at(t + t0 + tau, MAX_GAP)
        pos = np.where(ok[:, None], pos, [0.0, 0.0, -1.0])
        boy = p[3] * tr.wingspan_m / enu_to_azel(pos)[2]
        d = apparent_direction(pos, YER.h)
        if not ok.any():
            continue
        ucak.append((d, ok & (boy >= cfg.min_size_px), r.normal(0, 0.1, 2) * np.median(boy[ok])))
        yayin.append(report(tr, cfg, r))
    # ADS-B yayinlamayan cisim: 2,5 km oteden 25 m/sn ile gecen kucuk bir nokta.
    s = t - 420.0
    yol = np.column_stack([-1500 + 9.0 * s, 2300 - 1.5 * s, 900 + 60 * np.sin(s / 40)])
    ucak.append((apparent_direction(yol, YER.h), (s > 0) & (s < 330), np.zeros(2)))

    iz, kim, saglik = Tracker(cal.p), Identifier(sigma_latency=0.35), HealthMonitor(cal)
    kareler, olaylar, gecmis, ilk, son_gor = [], [], {}, {}, {}
    son_adsb, onceki_kesinti, kaymis = None, False, False

    def olay(zaman, tur, **ek):
        olaylar.append({"t": round(float(zaman), 1), "tur": tur, **ek})

    def bitir(kimlik):
        """Biten izi saglik izleyicisine verir."""
        tt, px = map(np.array, zip(*gecmis.pop(kimlik), strict=True))
        if len(tt) < 20:
            return
        cift = associate(
            [Track(str(kimlik), tt + t0, px, 1.0)], yayin, cal.p, cal.tau, 3 * DER, YER.h
        )
        if not cift:
            return
        sapma = flight_offset(*cift[0], cal, site_h=YER.h)
        if sapma is None:
            return
        eski = saglik.state.status
        yeni = saglik.update(sapma)
        if yeni.status != eski:
            olay(
                simdi,
                "saglik",
                durum=yeni.status,
                kayma_derece=round(float(np.degrees(yeni.shift_rad)), 3),
                ucak=yeni.n_flights,
            )

    for k, simdi in enumerate(t):
        kaymis = simdi >= KAYMA_T
        kamera = q if kaymis else p
        nokta = []
        for d, gor, yan in ucak:
            if gor[k] and r.random() < 0.9:
                px, ok = project(kamera, d[k : k + 1])
                if ok[0] and in_image(px, G, Y, 5)[0]:
                    nokta.append(px[0] + yan + r.normal(0, 0.8, 2))
        nokta += list(r.uniform(0, [G, Y], (r.poisson(0.3), 2)))
        nokta = np.array(nokta).reshape(-1, 2)
        izler = iz.step(simdi + 1.0, nokta)
        kesinti = KESINTI[0] <= simdi < KESINTI[1]
        if kesinti != onceki_kesinti:
            olay(simdi, "adsb", durum="koptu" if kesinti else "geldi")
            onceki_kesinti = kesinti
        if not kesinti:
            son_adsb = simdi
        ac = []
        for tr in yayin:
            enu, _, sig, ok = tr.at(np.array([simdi + t0 + cal.tau + 0.1]), MAX_GAP)
            if ok[0]:
                ac.append({"icao": tr.icao, "enu": enu[0], "sigma_m": max(float(sig[0]), 45.0)})
        kov = float(np.trace(direction_covariance(cal, [[G / 2, Y / 2]])[0]) / 2)
        sonuc = kim.update(
            simdi,
            izler,
            ac,
            son_adsb,
            dir_cov=max(kov, 1e-7),
            calibrated=saglik.state.status != "shifted",
        )
        uzak = {a["icao"]: float(np.linalg.norm(a["enu"])) for a in ac}
        satir = []
        for i in izler:
            z, _ = project(cal.p, azel_to_unit(i.x[0], i.x[1])[None])
            if i.last_t == simdi + 1.0:
                j = int(np.argmin(np.hypot(*(nokta - z[0]).T)))
                gecmis.setdefault(i.id, []).append((simdi, nokta[j]))
            son_gor[i.id] = simdi
            s_ = sonuc[i.id]
            if i.id not in ilk:
                ilk[i.id] = {"durum": None}
            if s_.status != ilk[i.id]["durum"] and s_.status in (
                "known",
                "unknown",
                "ambiguous",
                "unverified",
            ):
                if s_.status == "unknown" or ilk[i.id]["durum"] == "unknown":
                    olay(simdi, "kimlik", iz=i.id, durum=s_.status)
                ilk[i.id]["durum"] = s_.status
            if k % YAZ == 0:
                satir.append([i.id, *yuvarla(z[0], 1), *yuvarla(np.degrees(i.x[:2]), 2),
                              *yuvarla(np.degrees(i.x[2:]), 4),
                              round(float(np.sqrt(np.trace(i.P[:2, :2])) * cal.p[3]), 1), s_.status,
                              (s_.icao or "").split("_")[0] or None,
                              round(uzak[s_.icao] / 1000, 1) if s_.icao in uzak else None])  # fmt: skip
        for kimlik in [a for a in gecmis if simdi - son_gor[a] > 3.5]:
            bitir(kimlik)
        if k % YAZ == 0:
            h = saglik.state
            kareler.append({"t": round(float(simdi), 1), "iz": satir, "adsb": not kesinti,
                            "saglik": [h.status, round(np.degrees(h.shift_rad), 3), h.n_flights]})  # fmt: skip
    # Gorus alani izgarasi: kestirilen kamerayla azimut ve yukseklik cizgileri
    u = unproject(cal.p, np.array([[0, 0], [G, 0], [0, Y], [G, Y], [G / 2, 0], [G / 2, Y]], float))
    az, el, _ = enu_to_azel(u)
    az = np.degrees(np.mod(az + np.pi, 2 * np.pi) - np.pi)
    izgara = []
    for tur, degerler, aralik in (
        ("az", range(int(az.min() // 10) * 10, int(az.max()) + 10, 10), np.arange(0, 75, 1.0)),
        ("el", range(10, 70, 10), np.arange(az.min() - 5, az.max() + 5, 1.0)),
    ):
        for v in degerler:
            a, e = (
                (np.full(len(aralik), v), aralik)
                if tur == "az"
                else (aralik, np.full(len(aralik), v))
            )
            px, ok = project(cal.p, azel_to_unit(np.radians(a), np.radians(e)))
            ok &= in_image(px, G, Y)
            if ok.sum() > 2:
                izgara.append({"tur": tur, "derece": int(v) % 360 if tur == "az" else int(v),
                               "px": [yuvarla(c, 0) for c in px[ok]]})  # fmt: skip
    veri = {
        "benzetim": True, "genislik": G, "yukseklik": Y, "sure": SURE, "adim": DT * YAZ,
        "baslangic": "13:00", "kare": kareler, "olay": olaylar, "izgara": izgara,
        "kalibrasyon": {"ucak": len(cal.used), "sure_saat": 3,
                        "belirsizlik_derece": round(float(np.degrees(np.sqrt(np.trace(direction_covariance(cal, [[G / 2, Y / 2]])[0])))), 4)},
    }  # fmt: skip
    yol = Path("ui/public/oturum.json")
    yol.write_text(json.dumps(veri, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(yol, round(yol.stat().st_size / 1e6, 2), "MB,", len(kareler), "kare")
    for e in olaylar:
        print(e)
    from collections import Counter

    print(Counter(i[8] for k in kareler for i in k["iz"]), "iz sayisi", len(ilk))


if __name__ == "__main__":
    main()
