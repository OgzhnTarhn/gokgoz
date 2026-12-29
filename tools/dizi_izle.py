"""Kare dizisindeki tespitleri ilk kare koordinatlarinda takip eder.

tespitler: kare basina (N, 3) x, y, skor.
zamanlar: artan saniye.
donusumler: kare basina (2, 3) onceki kareden bu kareye esleme; ilki birim.
"""

from collections import deque

import numpy as np

from gokgoz.tracker import Tracker, TrackerConfig, measurement

P = np.array([0.0, 0.5, 0.0, 20000.0, 1224.0, 1024.0, 0.0, 0.0])
GENISLIK, YUKSEKLIK = 2448.0, 2048.0
PENCERE = 10


def _homojen(m):
    """(2, 3) afin matrisi 3x3 homojen matrise cevirir."""
    h = np.eye(3)
    h[:2] = np.asarray(m, dtype=float)
    return h


def _uygula(h, xy):
    """3x3 homojen matrisi (N, 2) noktalara uygular."""
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    return xy @ h[:2, :2].T + h[:2, 2]


def izle(tespitler, zamanlar, donusumler, esik, sigma_px, q_acc):
    """Kare basina onayli izleri (M, 4) id, x, y, skor olarak dondurur."""
    ayar = TrackerConfig(sigma_px=sigma_px, q_acc=q_acc, init_rate_sigma=0.015, max_coast_s=1.0)
    takip = Tracker(P, ayar)
    birikim = np.eye(3)
    gecmis = {}
    sonuc = []
    for tespit, t, donusum in zip(tespitler, zamanlar, donusumler, strict=True):
        birikim = _homojen(donusum) @ birikim
        ters = np.linalg.inv(birikim)
        tespit = np.asarray(tespit, dtype=float).reshape(-1, 3)
        secili = tespit[tespit[:, 2] >= esik]
        ilk = _uygula(ters, secili[:, :2])
        tt = float(t)
        izler = takip.step(tt, ilk)

        satirlar = []
        for trk in izler:
            z = measurement(P, trk.x[0], trk.x[1])[0]
            skor = 0.0
            if trk.last_t == tt and len(ilk):
                j = int(np.argmin(np.hypot(*(ilk - z).T)))
                skor = float(secili[j, 2])
            gecmis.setdefault(trk.id, deque(maxlen=PENCERE)).append(skor)
            if not np.all(np.isfinite(z)):
                continue
            px = _uygula(birikim, z[None, :])[0]
            if not (0.0 <= px[0] <= GENISLIK and 0.0 <= px[1] <= YUKSEKLIK):
                continue
            satirlar.append([trk.id, px[0], px[1], sum(gecmis[trk.id]) / len(gecmis[trk.id])])

        gecerli = {trk.id for trk in izler}
        for kimlik in list(gecmis):
            if kimlik not in gecerli:
                del gecmis[kimlik]
        sonuc.append(np.array(satirlar, dtype=float).reshape(-1, 4))
    return sonuc
