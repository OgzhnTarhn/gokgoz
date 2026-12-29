"""Ardisik goruntuler arasinda benzerlik donusumu (donme + olcek + oteleme) kestirir.

Yarim cozunurlukte ozellik izlenir, RANSAC ile model kurulur, tam cozunurluge geri olceklenir.
"""

import cv2
import numpy as np

KIMLIK = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)


def hizala(onceki, simdi):
    """onceki goruntunun piksel koordinatlarini simdi goruntusune esleyen 2x3 benzerlik matrisi."""
    yarim_onceki = cv2.resize(onceki, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    yarim_simdi = cv2.resize(simdi, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    koseler = cv2.goodFeaturesToTrack(
        yarim_onceki, maxCorners=600, qualityLevel=0.01, minDistance=12
    )
    if koseler is None or len(koseler) < 12:
        return KIMLIK.copy()
    izlenen, durum, _ = cv2.calcOpticalFlowPyrLK(
        yarim_onceki, yarim_simdi, koseler, None, winSize=(31, 31), maxLevel=4
    )
    if izlenen is None or durum is None:
        return KIMLIK.copy()
    gecerli = durum.reshape(-1) == 1
    if int(gecerli.sum()) < 12:
        return KIMLIK.copy()
    model, _ = cv2.estimateAffinePartial2D(
        koseler.reshape(-1, 2)[gecerli],
        izlenen.reshape(-1, 2)[gecerli],
        method=cv2.RANSAC,
        ransacReprojThreshold=1.5,
    )
    if model is None:
        return KIMLIK.copy()
    # Yarim piksel merkezi: x_y = (x_t - 0.5) / 2, tersi x_t = 2 * x_y + 0.5.
    a = model[:, :2]
    t = model[:, 2]
    tam = np.zeros((2, 3), dtype=np.float64)
    tam[:, :2] = a
    tam[:, 2] = 2.0 * t + 0.5 - 0.5 * a @ np.ones(2)
    return tam
