"""ADR 1 faz 5 olcutleri: gercek Ankara yorungeleri, benzetim kamerasi, 10 kare/sn.

Surec gurultusu 20 Aralik trafiginde secilir (ayar), sonuc 23 Aralik trafiginde olculur (olc).

Ornek: uv run python tools/izleme_olcum.py olc
"""

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from kalibrasyon_olcum import DER, GUNLER, YER, G, Y, ucuslar  # noqa: E402
from scipy.stats import beta, chi2  # noqa: E402

from gokgoz.calibrate import MAX_GAP  # noqa: E402
from gokgoz.camera import focal_from_hfov, in_image, project  # noqa: E402
from gokgoz.geo import apparent_direction, enu_to_azel  # noqa: E402
from gokgoz.tracker import Tracker, TrackerConfig, nees  # noqa: E402

DT, SURE = 0.1, 180.0


def gercek(tr, t):
    """Gorunen az, el ve hizlari; kapsama disinda nan."""
    pos, _, _, ok = tr.at(t, MAX_GAP)
    pos = np.where(ok[:, None], pos, [0.0, 0.0, -1.0])
    az, el, rng = enu_to_azel(apparent_direction(pos, YER.h))
    mesafe = enu_to_azel(pos)[2]
    # Bosluktaki yer tutucu deger turevi bozmasin: gecersiz noktalar nan olur.
    e, n = np.where(ok, np.cos(az), np.nan), np.where(ok, np.sin(az), np.nan)
    hiz_az = e * np.gradient(n, DT) - n * np.gradient(e, DT)
    x = np.column_stack([az, el, hiz_az, np.gradient(np.where(ok, el, np.nan), DT)])
    return pos, x, mesafe, ok


def sahne(arg):
    gun, tohum, pd, yanlis, ayar = arg
    r = np.random.default_rng([11, tohum, int(pd * 100), int(yanlis * 10)])
    f, gece = ucuslar(GUNLER[gun])
    p = np.array(
        [
            r.uniform(-20, 40) * DER,
            29 * DER,
            0.0,
            focal_from_hfov(G, 65 * DER),
            G / 2,
            Y / 2,
            -0.05,
            0.0,
        ]
    )
    t0 = gece + r.uniform(8, 18) * 3600
    t = np.arange(0, SURE, DT) + t0
    hedef = []
    for tr in f:
        if tr.t[-1] < t[0] or tr.t[0] > t[-1]:
            continue
        pos, x, mesafe, ok = gercek(tr, t)
        px, gor = project(p, apparent_direction(pos, YER.h))
        gor &= ok & in_image(px, G, Y, 5) & (p[3] * tr.wingspan_m / mesafe >= 4.0)
        if gor.sum() >= 10 / DT:
            hedef.append((px, x, gor))
    if not hedef:
        return None
    iz = Tracker(p, ayar)
    eslesen = [[] for _ in hedef]
    ne, sahte, toplam_onayli = [], 0, 0
    for k in range(len(t)):
        gorunen = [h[0][k] for h in hedef if h[2][k] and r.random() < pd]
        tespit = np.array(gorunen).reshape(-1, 2)
        tespit = tespit + r.normal(0, ayar.sigma_px, tespit.shape)
        tespit = np.vstack([tespit, r.uniform(0, [G, Y], (r.poisson(yanlis), 2))])
        izler = iz.step(t[k] - t0 + 1.0, tespit)
        toplam_onayli += len(izler)
        if izler:
            q = np.array([i.x for i in izler])
        dolu = set()
        for h, (_, x, gor) in enumerate(hedef):
            if not gor[k] or not izler:
                eslesen[h].append(0 if gor[k] else -1)
                continue
            fark = np.hypot(
                (np.mod(q[:, 0] - x[k, 0] + np.pi, 2 * np.pi) - np.pi) * np.cos(x[k, 1]),
                q[:, 1] - x[k, 1],
            )
            j = int(np.argmin(fark))
            if fark[j] * p[3] < 10:
                eslesen[h].append(izler[j].id)
                dolu.add(j)
                if izler[j].age * DT > 5 and k % 10 == 0 and np.isfinite(x[k]).all():
                    ne.append(nees(izler[j], x[k]))
            else:
                eslesen[h].append(0)
        sahte += len(izler) - len(dolu)
    s = []
    for e in map(np.array, eslesen):
        gorunur = e[e >= 0]
        kimlik = gorunur[gorunur > 0]
        s.append((len(np.unique(kimlik)), float((gorunur > 0).mean())))
    return s, ne, sahte, len(t)


def olc(havuz, gun, n, pd, yanlis, ayar):
    R = [
        x
        for x in havuz.map(sahne, [(gun, i, pd, yanlis, ayar) for i in range(n)], chunksize=2)
        if x
    ]
    s = np.array([q for x in R for q in x[0]])
    ne = np.concatenate([x[1] for x in R])
    tek, izlenen = int((s[:, 0] == 1).sum()), int((s[:, 0] >= 1).sum())
    return {
        "sahne": len(R), "ucak": len(s), "izlenen": izlenen, "tek_kimlik": tek,
        "tek_kimlik_orani": round(tek / max(izlenen, 1), 4),
        "tek_kimlik_araligi": [round(float(beta.ppf(0.025, tek, izlenen - tek + 1)), 4),
                               round(float(beta.ppf(0.975, tek + 1, izlenen - tek)), 4) if tek < izlenen else 1.0],
        "izlenen_sure_orani": round(float(s[:, 1].mean()), 4),
        "nees_bolu_sd": round(float(ne.mean() / 4), 3),
        "nees_95_disi": round(float((ne > chi2.ppf(0.95, 4)).mean()), 4),
        "karede_sahte_iz": round(sum(x[2] for x in R) / sum(x[3] for x in R), 5),
    }  # fmt: skip


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("kip", choices=["ayar", "olc"])
    a.add_argument("--sahne", type=int, default=100)
    a.add_argument("--is", dest="is_", type=int, default=8)
    a = a.parse_args()
    with ProcessPoolExecutor(a.is_) as h:
        if a.kip == "ayar":
            for q in (1e-9, 3e-9, 1e-8, 3e-8):
                s = olc(h, 1, a.sahne // 2, 0.8, 1, replace(TrackerConfig(), q_acc=q))
                print(q, s, flush=True)
            return
        cikti = {
            f"pd{pd}_yanlis{y}": olc(h, 0, a.sahne, pd, y, TrackerConfig())
            for pd, y in ((0.8, 1), (0.6, 1), (0.8, 5), (0.5, 5))
        }
    Path("docs/sonuclar/izleme.json").write_text(
        json.dumps(cikti, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(cikti, indent=1))


if __name__ == "__main__":
    main()
