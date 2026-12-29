"""tools/dizi_izle.py testleri."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from dizi_izle import izle  # noqa: E402

N = 50
DT = 0.1


def _donusum(dx, dy):
    return np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]])


def test_hareketli_hedef_tek_kimlik():
    rng = np.random.default_rng(42)
    gercek = np.array([1000.0, 800.0]) + np.outer(np.arange(N) * 3.0, [1.0, 0.0])
    kayma = rng.uniform(-15.0, 15.0, (N, 2))
    donusumler = [_donusum(0.0, 0.0)] + [_donusum(*kayma[k]) for k in range(1, N)]
    # Kare k'deki piksel = ilk kare + kayma birikimi.
    birikim = np.cumsum(kayma, axis=0)
    tespitler = []
    for k in range(N):
        if rng.random() < 0.2:
            tespitler.append(np.empty((0, 3)))
            continue
        xy = gercek[k] + birikim[k] + rng.normal(0.0, 0.5, 2)
        tespitler.append(np.array([[xy[0], xy[1], 0.9]]))
    zamanlar = np.arange(N) * DT
    izler = izle(tespitler, zamanlar, donusumler, 0.5, 1.0, 2e-8)
    kimlikler = {int(r[0]) for k in izler for r in k}
    assert len(kimlikler) == 1
    son = izler[-1]
    assert len(son) == 1
    beklenen = gercek[-1] + birikim[-1]
    assert np.hypot(son[0, 1] - beklenen[0], son[0, 2] - beklenen[1]) < 4.0
    assert 0.0 < son[0, 3] <= 1.0


def test_tek_karelik_sahte_tespit_cikmaz():
    tespitler = [np.empty((0, 3)) for _ in range(10)]
    tespitler[4] = np.array([[1200.0, 900.0, 0.95]])
    zamanlar = np.arange(10) * DT
    donusumler = [_donusum(0.0, 0.0)] * 10
    izler = izle(tespitler, zamanlar, donusumler, 0.5, 1.0, 2e-8)
    assert all(len(k) == 0 for k in izler)


def test_puan_baslangicta_seyrelmez_kacan_kare_dusurur():
    tespitler = [np.array([[1000.0, 800.0, 0.8]])] * 12 + [np.empty((0, 3))] * 5
    n = len(tespitler)
    izler = izle(tespitler, np.arange(n) * DT, [_donusum(0.0, 0.0)] * n, 0.5, 1.0, 2e-8)
    dolu = [k for k in izler if len(k)]
    assert dolu[0][0, 3] == 0.8
    assert np.isclose(izler[-1][0, 3], 0.4)
