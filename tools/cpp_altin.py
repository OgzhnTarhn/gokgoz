"""C++ motorunun esitlik testleri icin Python'dan referans degerler uretir.

Ornek: uv run python tools/cpp_altin.py
"""

import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from gokgoz.camera import project, rotation, unproject
from gokgoz.geo import enu_to_azel
from gokgoz.tracker import Tracker, TrackerConfig, measurement

YER = Path("cpp/tests/data")
KAMERALAR = [
    [0.0, 0.5, 0.0, 3000.0, 1920.0, 1080.0, 0.0, 0.0],
    [2.4, 0.45, -0.03, 2900.0, 1912.0, 1088.0, -0.09, 0.0],
    [6.2, 0.6, 0.05, 1500.0, 1224.0, 1024.0, 0.05, -0.02],
]


def yaz(ad, veri):
    YER.mkdir(parents=True, exist_ok=True)
    (YER / ad).write_text(json.dumps(veri, separators=(",", ":")) + "\n", encoding="utf-8")


def sayi(a):
    """nan yerine None koyarak listeye cevirir."""
    return [None if not np.isfinite(v) else float(v) for v in np.ravel(a)]


def kamera(r):
    cikti = []
    for p in map(np.array, KAMERALAR):
        px = np.column_stack([r.uniform(0, 2 * p[4], 12), r.uniform(0, 2 * p[5], 12)])
        d = np.vstack([unproject(p, px), -unproject(p, px[:2])])
        geri, ok = project(p, d)
        olcum = []
        for v in d:
            az, el, _ = enu_to_azel(v)
            z, h = measurement(p, float(az), float(el))
            olcum.append({"az": float(az), "el": float(el), "z": sayi(z), "h": sayi(h[:, :2])})
        cikti.append(
            {"p": p.tolist(), "rot": sayi(rotation(p)), "px": px.tolist(), "dir": d.tolist(),
             "proj": [sayi(g) if o else None for g, o in zip(geri, ok, strict=True)],
             "measure": olcum}
        )  # fmt: skip
    yaz("camera.json", cikti)


def atama(r):
    cikti = []
    for n, m in [(1, 1), (3, 3), (2, 5), (6, 3), (8, 8), (20, 25), (0, 3), (4, 0)]:
        c = np.round(r.uniform(0, 20, (n, m)), 3)
        c[r.random((n, m)) < 0.4] = 1e6
        i, j = linear_sum_assignment(c)
        cikti.append(
            {"rows": n, "cols": m, "cost": c.ravel().tolist(), "total": float(c[i, j].sum())}
        )
    yaz("assignment.json", cikti)


def izleyici(r):
    cikti = []
    for s, p in enumerate(map(np.array, KAMERALAR)):
        ayar = TrackerConfig()
        iz, t, adimlar = Tracker(p, ayar), 0.0, []
        w, h = 2 * p[4], 2 * p[5]
        x = np.column_stack([r.uniform(0.2 * w, 0.8 * w, 4), r.uniform(0.2 * h, 0.8 * h, 4)])
        v = r.uniform(-25, 25, (4, 2))
        for k in range(80):
            dt = 0.1 if k % 17 else 0.35
            t += dt
            x = x + v * dt
            det = np.empty((0, 2)) if k == 40 else None
            if det is None:
                gor = r.random(4) < (0.85 if not 45 <= k < 50 else 0.0)
                det = x[gor] + r.normal(0, 0.8, (int(gor.sum()), 2))
                det = np.vstack([det, r.uniform(0, [w, h], (int(r.poisson(1.0)), 2))])
            cik = iz.step(t, det)
            adimlar.append(
                {"t": t, "det": np.asarray(det).reshape(-1, 2).tolist(),
                 "tracks": [{"id": q.id, "x": q.x.tolist(), "P": q.P.ravel().tolist(), "hits": q.hits,
                             "age": q.age, "last_t": q.last_t, "nis": sayi(q.nis)[0]} for q in cik]}
            )  # fmt: skip
        assert any(len(a["tracks"]) >= 3 for a in adimlar), s
        cikti.append({"p": p.tolist(), "steps": adimlar})
    yaz("tracker.json", cikti)


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    kamera(rng)
    atama(rng)
    izleyici(rng)
