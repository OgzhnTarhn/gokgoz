"""tools/dizi_kimlik.py testleri."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from dizi_kimlik import kimlik  # noqa: E402

N = 30


def _izler(ids, x=0.0, y=0.0, skor=0.9):
    return [np.array([[i, x, y, skor] for i in ids], dtype=float) for _ in range(N)]


def test_kusursuz_iz():
    hedefler = [{1: (0.0, 0.0)} for _ in range(N)]
    assert kimlik(hedefler, _izler([7]), 0.5) == {"gorunen": 1, "izlenen": 1, "tek_kimlik": 1}


def test_kimlik_degisimi():
    izler = [np.array([[7 if t < N // 2 else 8, 0.0, 0.0, 0.9]]) for t in range(N)]
    hedefler = [{1: (0.0, 0.0)} for _ in range(N)]
    assert kimlik(hedefler, izler, 0.5) == {"gorunen": 1, "izlenen": 1, "tek_kimlik": 0}


def test_yuzde_kirk_eslesme():
    izler = [np.array([[7, 0.0, 0.0, 0.9]]) if t < 12 else np.empty((0, 4)) for t in range(N)]
    hedefler = [{1: (0.0, 0.0)} for _ in range(N)]
    assert kimlik(hedefler, izler, 0.5) == {"gorunen": 1, "izlenen": 0, "tek_kimlik": 0}


def test_az_kare_gorunen():
    hedefler = [{1: (0.0, 0.0)} if t < 10 else {} for t in range(N)]
    izler = [np.array([[7, 0.0, 0.0, 0.9]]) if t < 10 else np.empty((0, 4)) for t in range(N)]
    assert kimlik(hedefler, izler, 0.5) == {"gorunen": 0, "izlenen": 0, "tek_kimlik": 0}


def test_dusuk_skor_yok_sayilir():
    hedefler = [{1: (0.0, 0.0)} for _ in range(N)]
    assert kimlik(hedefler, _izler([7], skor=0.1), 0.5) == {
        "gorunen": 1,
        "izlenen": 0,
        "tek_kimlik": 0,
    }


def test_bos_kareler():
    assert kimlik([{}, {}], [np.empty((0, 4)), np.empty((0, 4))], 0.5) == {
        "gorunen": 0,
        "izlenen": 0,
        "tek_kimlik": 0,
    }


def test_yaricap_disi_reddedilir():
    hedefler = [{1: (0.0, 0.0)} for _ in range(N)]
    assert kimlik(hedefler, _izler([7], x=50.0), 0.5, yaricap=8.0)["izlenen"] == 0
