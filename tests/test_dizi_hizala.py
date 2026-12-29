"""tools/dizi_hizala: bilinen donme + oteleme geri kazanilir."""

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from dizi_hizala import hizala  # noqa: E402


def doku(h=512, w=640, seed=0):
    """Bulanik rastgele doku (uint8 gri)."""
    rng = np.random.default_rng(seed)
    img = rng.integers(0, 256, size=(h, w), dtype=np.uint8)
    return cv2.GaussianBlur(img, (9, 9), 2.0)


def test_donme_ve_oteleme():
    onceki = doku()
    aci = np.deg2rad(1.0)
    c, s = np.cos(aci), np.sin(aci)
    m = np.array([[c, -s, 14.0], [s, c, -9.0]], dtype=np.float64)
    simdi = cv2.warpAffine(onceki, m, (onceki.shape[1], onceki.shape[0]))
    tahmin = hizala(onceki, simdi)
    merkez = np.array([onceki.shape[1] / 2.0, onceki.shape[0] / 2.0, 1.0])
    beklenen = m @ merkez
    bulunan = tahmin @ merkez
    assert np.linalg.norm(beklenen - bulunan) < 0.3


def test_sabit_goruntu_kimlik():
    sabit = np.full((512, 640), 128, dtype=np.uint8)
    tahmin = hizala(sabit, sabit.copy())
    assert np.allclose(tahmin, [[1, 0, 0], [0, 1, 0]])
