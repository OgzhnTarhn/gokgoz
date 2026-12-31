"""Izin hareketinden ipucu: ucaga gore keskin mi donuyor? (ADR 13)

Ivmenin hiza orani uzakliktan bagimsizdir; tek kamerayla uzaklik bilinmese de karsilastirilir.
"""

from collections import deque
from collections.abc import Iterable

import numpy as np

from gokgoz.calibrate import tangent_basis
from gokgoz.geo import azel_to_unit

WINDOW_S = 8.0
MIN_SPAN_S = 6.0
MIN_SAMPLES = 6
# Olagan donus (saniyede 3 derece) 0,052/s; kalani pay.
SHARP_PER_S = 0.08
# Her iz yuzlerce pencerede sinanir; 3 sigma payla gurultu er gec isaret alirdi.
NOISE_SIGMAS = 4.5


def turn_ratio(t, az, el, sigma_rad) -> tuple[float, float, float]:
    """Pencerede (ivme / hiz, bunun 1 sigma hatasi, acisal hiz); birimler 1/s, 1/s, rad/s."""
    d = azel_to_unit(np.asarray(az, dtype=float), np.asarray(el, dtype=float))
    mid = d.mean(axis=0)
    ce, up = tangent_basis(mid / np.linalg.norm(mid))
    xy = np.column_stack([d @ ce, d @ up])
    u = np.asarray(t, dtype=float) - (t[0] + t[-1]) / 2
    a = np.vander(u, 3)
    inv = np.linalg.inv(a.T @ a)
    coef = inv @ (a.T @ xy)
    speed = float(np.linalg.norm(coef[1]))
    # Askida duran cisimde hiz sifira gider; oran hizin olcum hatasindan kucuk paydayla sismez.
    base = max(speed, 3.0 * sigma_rad * np.sqrt(inv[1, 1]))
    acc = 2.0 * float(np.linalg.norm(coef[0]))
    return acc / base, 2.0 * sigma_rad * float(np.sqrt(inv[0, 0])) / base, speed


class MotionHint:
    """Iz basina son saniyeleri tutar. Keskin donus bir kez gorulurse iz boyunca hatirlanir."""

    def __init__(self):
        self._recent: dict = {}
        self._hint: dict = {}

    def update(self, t: float, tracks: Iterable) -> dict:
        """Iz numarasi -> "keskin" | "duz" | None (karar icin erken)."""
        tracks = list(tracks)
        alive = {trk.id for trk in tracks}
        self._recent = {k: v for k, v in self._recent.items() if k in alive}
        self._hint = {k: v for k, v in self._hint.items() if k in alive}
        for trk in tracks:
            if trk.last_t != t:  # bu karede gorulmedi; tahmin edilen yer olcum sayilmaz
                continue
            q = self._recent.setdefault(trk.id, deque())
            sigma = float(np.sqrt(max(trk.P[0, 0] * np.cos(trk.x[1]) ** 2, trk.P[1, 1])))
            q.append((t, float(trk.x[0]), float(trk.x[1]), sigma))
            while t - q[0][0] > WINDOW_S:
                q.popleft()
            if len(q) < MIN_SAMPLES or t - q[0][0] < MIN_SPAN_S:
                continue
            when, az, el, sig = np.array(q).T
            ratio, error, speed = turn_ratio(when, az, el, float(np.median(sig)))
            # Bize dogru ucan cismin hizi basik gorunur, donusu gorunmez; oran 1/sin(el) buyur.
            limit = SHARP_PER_S / max(np.sin(np.median(el)), 0.05) + speed
            if ratio - NOISE_SIGMAS * error > limit:
                self._hint[trk.id] = "keskin"
            else:
                self._hint.setdefault(trk.id, "duz")
        return {trk.id: self._hint.get(trk.id) for trk in tracks}
