"""Seyrek tespitlerden iz: bir cisim her yedi karede bir bulunsa da duzgun yolu ele verir.

Iki noktadan baslayan yol iki yone uzatilir. Yolun gercek sayilmasi icin, yanlis noktalar kareye
duzgun dagilmis olsa tesadufen bu kadar iyi dizilmis yol beklenmemelidir (a contrario sinama).
"""

from collections.abc import Iterable

import numpy as np
from scipy.stats import binom

from gokgoz.calibrate import Track
from gokgoz.pixtrack import _travel

SEED_S = (2.0, 8.0)  # baslangic noktalarinin zaman araligi
LOCAL = 8  # yolun ucunu tahmin eden nokta sayisi
MAX_TOL_PX = 40.0
MAX_ACC = 0.3  # px/s^2, dogru parcasindan izin verilen sapma


class _Points:
    """Butun kayittaki noktalar, zamana gore sirali."""

    def __init__(self, frames, width, height, sigma_px, max_gap_s):
        frames = [(float(t), np.asarray(d, dtype=float).reshape(-1, 3)) for t, d in frames]
        self.frame_t = np.array([t for t, _ in frames])
        self.t = np.repeat(self.frame_t, [len(d) for _, d in frames])
        self.xy = np.concatenate([d[:, :2] for _, d in frames]) if frames else np.zeros((0, 2))
        self.free = np.ones(len(self.t), dtype=bool)
        self.sigma_px, self.max_gap_s = sigma_px, max_gap_s
        # Bir karede, 1 piksel yaricapli dairede tesaduf nokta bulunma beklentisi.
        self.chance = np.pi * len(self.t) / max(len(frames), 1) / (width * height)

    def predict(self, idx, tq):
        """Yolun tq anlarindaki yeri ve oraya kabul edilecek uzaklik."""
        ts = self.t[idx]
        span = float(ts.max() - ts.min())
        degree = 2 if len(idx) >= 5 and span >= 10.0 else 1
        mid, scale = (ts.max() + ts.min()) / 2, span / 2
        a = np.vander((ts - mid) / scale, degree + 1)
        q = np.vander((tq - mid) / scale, degree + 1)
        inv = np.linalg.inv(a.T @ a)
        pos = q @ (inv @ (a.T @ self.xy[idx]))
        tol = 3.5 * self.sigma_px * np.sqrt(1.0 + np.einsum("ij,jk,ik->i", q, inv, q))
        if degree == 1:
            away = np.maximum(np.maximum(tq - ts.max(), ts.min() - tq), 0.0)
            tol = tol + 0.5 * MAX_ACC * away * (away + span)
        return pos, tol

    def _ahead(self, t, sign, times):
        """times icinde t'den sonraki (sign=-1: onceki) en cok max_gap_s'lik dilim."""
        if sign > 0:
            return np.searchsorted(times, [t, t + self.max_gap_s], side="right")
        return np.searchsorted(times, [t - self.max_gap_s, t], side="left")

    def grow(self, seed):
        """Yolu uzatir; (nokta dizinleri, bakilan kare sayisi, tesaduf olasiliklarinin toplami)."""
        idx, looked, chance = list(seed), 0, 0.0
        for sign in (1, -1, 1):
            while True:
                edge = idx[-1] if sign > 0 else idx[0]
                local = np.array(idx[-LOCAL:] if sign > 0 else idx[:LOCAL])
                a, b = self._ahead(self.t[edge], sign, self.t)
                near = np.arange(a, b)[self.free[a:b]]
                pos, tol = self.predict(local, self.t[near])
                dist = np.linalg.norm(self.xy[near] - pos, axis=1)
                hit = (dist <= tol) & (tol <= MAX_TOL_PX)
                a, b = self._ahead(self.t[edge], sign, self.frame_t)
                seen = self.frame_t[a:b]
                if hit.any():
                    when = self.t[near][hit]
                    first = when.min() if sign > 0 else when.max()
                    seen = seen[seen <= first] if sign > 0 else seen[seen >= first]
                if len(seen):
                    room = self.predict(local, seen)[1]
                    room = room[room <= MAX_TOL_PX]
                    looked += len(room)
                    chance += float(np.minimum(self.chance * room**2, 1.0).sum())
                if not hit.any():
                    break
                same = np.flatnonzero(hit & (self.t[near] == first))
                best = int(near[same[np.argmin(dist[same] / tol[same])]])
                idx.append(best) if sign > 0 else idx.insert(0, best)
        return np.array(idx), looked, chance

    def seeds(self, max_speed):
        """Bir ucagin gidebilecegi uzakliktaki nokta ciftleri."""
        lo = np.searchsorted(self.t, self.t + SEED_S[0], side="left")
        hi = np.searchsorted(self.t, self.t + SEED_S[1], side="right")
        out = []
        for i, (a, b) in enumerate(zip(lo, hi, strict=True)):
            step = np.linalg.norm(self.xy[a:b] - self.xy[i], axis=1)
            j = a + np.flatnonzero(step <= max_speed * (self.t[a:b] - self.t[i]))
            out.append(np.column_stack([np.full(len(j), i), j]))
        return np.concatenate(out) if out else np.zeros((0, 2), dtype=int)


def link_weak(
    frames: Iterable[tuple[float, np.ndarray]],
    width: int,
    height: int,
    sigma_px: float = 1.5,
    max_gap_s: float = 20.0,
    max_speed: float = 150.0,
    expected_false: float = 0.1,
    min_hits: int = 6,
    min_travel_px: float = 40.0,
) -> list[Track]:
    """Kare kare (x, y, puan) tespitlerinden iz; build_tracks ile ayni girdi ve cikti.

    expected_false: butun kayitta tesadufen beklenen en cok yol sayisi.
    """
    points = _Points(frames, width, height, sigma_px, max_gap_s)
    seeds = points.seeds(max_speed)
    limit = np.log(expected_false) - np.log(max(len(seeds), 1))
    found = []
    for i, j in seeds:
        if not (points.free[i] and points.free[j]):
            continue
        idx, looked, chance = points.grow((i, j))
        extra = len(idx) - 2  # ilk iki nokta kanit sayilmaz, yolu onlar tanimladi
        if len(idx) < min_hits:
            continue
        # Olasiliklar kareden kareye degisir; ortalamali binom kuyrugu ust sinirdir (Hoeffding).
        if binom.logsf(extra - 1, looked, chance / looked) > limit:
            continue
        points.free[idx] = False
        t, px = points.t[idx], points.xy[idx]
        # Kipirdamayan nokta (direk, sicak piksel) da duzgun yoldur; noktalari harcanir, iz olmaz.
        if _travel(t, px) >= min_travel_px:
            found.append((t, px))
    found.sort(key=lambda f: float(f[0][0]))
    return [Track(f"V{n:04d}", t, px, 1.0) for n, (t, px) in enumerate(found, start=1)]
