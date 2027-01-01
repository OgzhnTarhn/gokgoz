"""Arayuz icin oynatilabilir bir oturum uretir.

Yorungeler gercek (adsb.lol, ODbL), kamera ve tespitler benzetimdir. Kalibrasyon, izleme, kimlik
ve saglik sonuclari gercek modullerden gelir; ekranda gorunen hicbir karar elle yazilmaz.
Senaryoya bilerek uc olay konur: ADS-B yayinlamayan bir cisim, bir ADS-B kesintisi ve 0,5
derecelik kamera kaymasi. Referans nokta sehir merkezidir, gercek kamera konumu degildir.

Ornek: PYTHONPATH=tools uv run python tools/demo_uret.py
"""

import json
from collections import Counter
from pathlib import Path

import numpy as np
from kalibrasyon_olcum import DER, GUNLER, YER, G, Y, ucuslar

from gokgoz.calibrate import (
    MAX_GAP,
    Prior,
    Track,
    associate,
    calibrate,
    trustworthy,
)
from gokgoz.camera import focal_from_hfov, in_image, project
from gokgoz.geo import apparent_direction, azel_to_unit, enu_to_azel
from gokgoz.health import HealthMonitor, flight_offset
from gokgoz.session import LATENCY_S, Engine, header
from gokgoz.simulate import SimConfig, observe, pointing_error, report

SAAT, SURE, DT, YAZ = 13.0, 45 * 60, 0.5, 4  # baslangic saati, sn, sn, kac adimda bir yazilir
KESINTI, KAYMA_T = (840.0, 930.0), 1380.0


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

    motor, saglik = Engine(cal, DT), HealthMonitor(cal)
    kareler, olaylar, gecmis, son_gor, son_adsb = [], [], {}, {}, None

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
        if sapma is not None:
            saglik.update(sapma)

    for k, simdi in enumerate(t):
        kamera = q if simdi >= KAYMA_T else p
        nokta = []
        for d, gor, yan in ucak:
            if gor[k] and r.random() < 0.9:
                px, ok = project(kamera, d[k : k + 1])
                if ok[0] and in_image(px, G, Y, 5)[0]:
                    nokta.append(px[0] + yan + r.normal(0, 0.8, 2))
        nokta += list(r.uniform(0, [G, Y], (r.poisson(0.3), 2)))
        nokta = np.array(nokta).reshape(-1, 2)
        kesinti = KESINTI[0] <= simdi < KESINTI[1]
        if not kesinti:
            son_adsb = simdi
        yakin = []
        for tr in yayin:
            enu, _, sig, ok = tr.at(np.array([simdi + t0 + cal.tau + LATENCY_S]), MAX_GAP)
            if ok[0]:
                yakin.append({"icao": tr.icao, "enu": enu[0], "sigma_m": max(float(sig[0]), 45.0)})
        h = saglik.state
        durum = [h.status, round(float(np.degrees(h.shift_rad)), 3), h.n_flights]
        kare, yeni = motor.step(simdi, np.column_stack([nokta, np.ones(len(nokta))]), yakin,
                                son_adsb, not kesinti, durum)  # fmt: skip
        olaylar += yeni
        for i in motor.tracks:
            z, _ = project(cal.p, azel_to_unit(i.x[0], i.x[1])[None])
            if i.last_t == simdi:
                j = int(np.argmin(np.hypot(*(nokta - z[0]).T)))
                gecmis.setdefault(i.id, []).append((simdi, nokta[j]))
            son_gor[i.id] = simdi
        for kimlik in [a for a in gecmis if simdi - son_gor[a] > 3.5]:
            bitir(kimlik)
        if k % YAZ == 0:
            kareler.append(kare)
    veri = header(cal, G, Y, "13:00", DT * YAZ, 3) | {
        "benzetim": True, "sure": SURE, "kare": kareler, "olay": olaylar,
    }  # fmt: skip
    yol = Path("ui/public/oturum.json")
    yol.write_text(json.dumps(veri, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(yol, round(yol.stat().st_size / 1e6, 2), "MB,", len(kareler), "kare")
    for e in olaylar:
        print(e)
    print(Counter(i[8] for k in kareler for i in k["iz"]), "iz sayisi", len(son_gor))


if __name__ == "__main__":
    main()
