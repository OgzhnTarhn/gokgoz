"""Açısal uzayda çoklu hedef takibi: genişletilmiş Kalman filtresi."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike
from scipy.optimize import linear_sum_assignment

from gokgoz.camera import rotation, unproject
from gokgoz.geo import azel_to_unit, enu_to_azel

_GATE_COST = 1e6


@dataclass(frozen=True)
class TrackerConfig:
    """Takipçi ayarları."""

    q_acc: float = 2e-8
    sigma_px: float = 1.0
    gate: float = 13.8
    confirm_hits: int = 3
    confirm_window: int = 5
    max_coast_s: float = 3.0
    init_rate_sigma: float = 0.02
    init_max_rate: float = 0.05


@dataclass
class EkfTrack:
    """Açısal uzayda tek bir iz."""

    id: int
    x: np.ndarray
    P: np.ndarray
    hits: int
    age: int
    last_t: float
    status: Literal["tentative", "confirmed"]
    nis: float = float("nan")


def measurement(p: ArrayLike, az: float, el: float) -> tuple[np.ndarray, np.ndarray]:
    """(az, el) için piksel ölçümü ve analitik Jacobian'ı; kamera arkası için nan döndürür."""
    p = np.asarray(p, dtype=float)
    f, cx, cy, k1, k2 = p[3:8]
    rot = rotation(p)
    c = rot @ azel_to_unit(az, el)
    if c[2] <= 1e-6:
        return np.full(2, np.nan), np.full((2, 4), np.nan)
    x = c[0] / c[2]
    y = c[1] / c[2]
    r2 = x * x + y * y
    s = 1.0 + k1 * r2 + k2 * r2 * r2
    z = np.array([f * s * x + cx, f * s * y + cy])
    ds = k1 + 2.0 * k2 * r2
    j_px = f * np.array(
        [
            [s + 2.0 * x * x * ds, 2.0 * x * y * ds],
            [2.0 * x * y * ds, s + 2.0 * y * y * ds],
        ]
    )
    j_proj = np.array([[1.0, 0.0, -x], [0.0, 1.0, -y]]) / c[2]
    ca, sa = np.cos(az), np.sin(az)
    ce, se = np.cos(el), np.sin(el)
    j_ang = np.array(
        [
            [ce * ca, -se * sa],
            [-ce * sa, -se * ca],
            [0.0, ce],
        ]
    )
    H = np.zeros((2, 4))
    H[:, :2] = j_px @ j_proj @ rot @ j_ang
    return z, H


def nees(track: EkfTrack, true_state: ArrayLike) -> float:
    """İz kestirimi ile gerçek durum arasındaki normalize hata karesi."""
    e = np.asarray(track.x, dtype=float) - np.asarray(true_state, dtype=float)
    e[0] = (e[0] + np.pi) % (2.0 * np.pi) - np.pi
    return float(e @ np.linalg.solve(track.P, e))


class Tracker:
    """Açısal uzayda çoklu hedef takipçisi."""

    def __init__(self, p: ArrayLike, config: TrackerConfig | None = None) -> None:
        self.p = np.asarray(p, dtype=float)
        self.config = TrackerConfig() if config is None else config
        self._tracks: list[EkfTrack] = []
        self._next_id = 1
        self._last_t: float | None = None

    def step(
        self, t: float, detections: ArrayLike, scores: ArrayLike | None = None
    ) -> list[EkfTrack]:
        """Bir kareyi işler ve onaylı izleri döndürür."""
        t = float(t)
        if self._last_t is not None and t <= self._last_t:
            raise ValueError("t must be strictly increasing")
        det = np.asarray(detections, dtype=float).reshape(-1, 2)
        dt = 0.0 if self._last_t is None else t - self._last_t
        self._last_t = t

        for trk in self._tracks:
            self._predict(trk, dt)
            trk.age += 1

        confirmed = [trk for trk in self._tracks if trk.status == "confirmed"]
        tentative = [trk for trk in self._tracks if trk.status == "tentative"]
        used = np.zeros(len(det), dtype=bool)
        for group in (confirmed, tentative):
            idx = np.flatnonzero(~used)
            if not group or len(idx) == 0:
                continue
            cost = self._cost_matrix(group, det[idx])
            rows, cols = linear_sum_assignment(cost)
            for r, c in zip(rows, cols, strict=True):
                if cost[r, c] < _GATE_COST:
                    self._update(group[r], t, det[idx[c]])
                    used[idx[c]] = True

        kept: list[EkfTrack] = []
        for trk in self._tracks:
            if trk.status == "tentative":
                if trk.hits >= self.config.confirm_hits:
                    trk.status = "confirmed"
                elif trk.hits + (self.config.confirm_window - trk.age) < self.config.confirm_hits:
                    continue
            elif t - trk.last_t > self.config.max_coast_s:
                continue
            kept.append(trk)
        self._tracks = kept

        new_idx = np.flatnonzero(~used)
        if scores is not None and len(new_idx):
            sc = np.asarray(scores, dtype=float).reshape(-1)
            new_idx = new_idx[np.argsort(-sc[new_idx], kind="stable")]
        for i in new_idx:
            self._tracks.append(self._init_track(t, det[i]))

        return [trk for trk in self._tracks if trk.status == "confirmed"]

    def _predict(self, trk: EkfTrack, dt: float) -> None:
        """İzi dt kadar ileri taşır."""
        if dt <= 0.0:
            return
        F = np.eye(4)
        F[0, 2] = dt
        F[1, 3] = dt
        q1 = self.config.q_acc * np.array([[dt**3 / 3.0, dt**2 / 2.0], [dt**2 / 2.0, dt]])
        Q = np.zeros((4, 4))
        Q[np.ix_([0, 2], [0, 2])] = q1 / np.cos(trk.x[1]) ** 2
        Q[np.ix_([1, 3], [1, 3])] = q1
        trk.x = F @ trk.x
        trk.x[0] = trk.x[0] % (2.0 * np.pi)
        trk.P = F @ trk.P @ F.T + Q

    def _cost_matrix(self, tracks: list[EkfTrack], det: np.ndarray) -> np.ndarray:
        """Mahalanobis karesi maliyet matrisi; kapı dışı 1e6."""
        cost = np.full((len(tracks), len(det)), _GATE_COST)
        R = self.config.sigma_px**2 * np.eye(2)
        for i, trk in enumerate(tracks):
            z_pred, H = measurement(self.p, trk.x[0], trk.x[1])
            if not np.all(np.isfinite(z_pred)):
                continue
            S = H @ trk.P @ H.T + R
            y = det - z_pred
            d2 = np.einsum("ni,ij,nj->n", y, np.linalg.inv(S), y)
            ok = np.isfinite(d2) & (d2 <= self.config.gate)
            cost[i, ok] = d2[ok]
        return cost

    def _update(self, trk: EkfTrack, t: float, z: np.ndarray) -> None:
        """Ölçümle Joseph formunda günceller."""
        z_pred, H = measurement(self.p, trk.x[0], trk.x[1])
        R = self.config.sigma_px**2 * np.eye(2)
        y = z - z_pred
        S = H @ trk.P @ H.T + R
        Sinv = np.linalg.inv(S)
        K = trk.P @ H.T @ Sinv
        trk.x = trk.x + K @ y
        trk.x[0] = trk.x[0] % (2.0 * np.pi)
        A = np.eye(4) - K @ H
        trk.P = A @ trk.P @ A.T + K @ R @ K.T
        trk.nis = float(y @ Sinv @ y)
        trk.hits += 1
        trk.last_t = t

    def _init_track(self, t: float, z: np.ndarray) -> EkfTrack:
        """Eşleşmeyen ölçümden yeni bir iz başlatır."""
        d = unproject(self.p, z[None, :])[0]
        az, el, _ = enu_to_azel(d)
        az = float(az) % (2.0 * np.pi)
        el = float(el)
        _, H = measurement(self.p, az, el)
        H2_inv = np.linalg.inv(H[:, :2])
        P = np.zeros((4, 4))
        P[:2, :2] = self.config.sigma_px**2 * H2_inv @ H2_inv.T
        P[2, 2] = P[3, 3] = self.config.init_rate_sigma**2
        trk = EkfTrack(
            id=self._next_id,
            x=np.array([az, el, 0.0, 0.0]),
            P=P,
            hits=1,
            age=1,
            last_t=t,
            status="tentative",
        )
        self._next_id += 1
        return trk
