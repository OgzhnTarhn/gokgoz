"""Kameranin hala kalibre edildigi yere bakip bakmadigini gecen ucaklarla izler.

Her ucus, beklenen yonden iki bilesenli bir sapma ve bunun kovaryansini verir. Son ucuslara ortak
kucuk bir donme oturtulur; donme belirsizligine gore buyukse kamera kaymistir. Tek bir ucusun
buyuk sapmasi alarm vermez, cunku yanlis konum yayini (GNSS karismasi) da ayni gorunur.
"""

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from gokgoz.adsb import Trajectory
from gokgoz.calibrate import (
    MAX_GAP,
    Calibration,
    NuisanceSigma,
    Track,
    direction_jacobian,
    horizontal_sigma,
    tangent_basis,
)
from gokgoz.camera import unproject
from gokgoz.geo import apparent_direction


@dataclass
class FlightOffset:
    """Olculen eksi beklenen yon; (capraz yukseklik, yukseklik), radyan."""

    t: float
    icao: str
    direction: np.ndarray
    offset: np.ndarray
    cov: np.ndarray


@dataclass
class HealthState:
    """status: no_data | ok | suspect | shifted. shift_vec kameranin ENU donme vektorudur."""

    status: str = "no_data"
    shift_rad: float = 0.0
    shift_vec: np.ndarray = field(default_factory=lambda: np.zeros(3))
    statistic: float = 0.0
    n_flights: int = 0
    last_t: float = -np.inf


def flight_offset(
    track: Track, traj: Trajectory, cal: Calibration, nuisance=None, site_h=0.0
) -> FlightOffset | None:
    """Bir gecisin ortalama yon sapmasi; bes ortak ornekten azsa None."""
    nu = nuisance or NuisanceSigma()
    k = np.unique(np.linspace(0, len(track.t) - 1, min(len(track.t), 25)).astype(int))
    tq = np.asarray(track.t)[k] + cal.tau + nu.latency_mean
    pos, vel, _, ok = traj.at(tq, MAX_GAP)
    if ok.sum() < 5:
        return None
    pos, vel = pos[ok], vel[ok]
    pred = apparent_direction(pos, site_h)
    obs = unproject(cal.p, np.asarray(track.px)[k][ok])
    ce, el = tangent_basis(pred)
    diff = obs - pred
    off = np.column_stack([(diff * ce).sum(1), (diff * el).sum(1)])
    rng = np.linalg.norm(pos, axis=1)
    rate = np.column_stack([(vel * ce).sum(1), (vel * el).sum(1)]) / rng[:, None]
    r, w, f = np.median(rng), rate.mean(0), cal.p[3]
    sh, sin_el = horizontal_sigma(traj, nu), np.mean(pred[:, 2])
    s_lat2 = nu.latency**2 + cal.cov[8, 8]
    white = (track.sigma_px / f) ** 2 + (nu.jitter_m / r) ** 2
    cov = np.outer(w, w) * s_lat2 + np.eye(2) * ((nu.centroid_px / f) ** 2 + white / ok.sum())
    cov[0, 0] += (sh / r) ** 2
    cov[1, 1] += ((sin_el * sh) ** 2 + (1 - sin_el**2) * nu.vertical**2) / r**2
    mid = pred.mean(0)
    return FlightOffset(
        float(track.t[-1]), traj.icao, mid / np.linalg.norm(mid), np.median(off, axis=0), cov
    )


def _rotation_design(d: np.ndarray) -> np.ndarray:
    """Kamera theta kadar donunce olculen sapma = B @ theta (eski kalibrasyonla okundugunda)."""
    ce, el = tangent_basis(d)
    return -np.stack([np.cross(d, ce), np.cross(d, el)], axis=-2)


def rotation_covariance(cal: Calibration) -> np.ndarray:
    """Kalibrasyon belirsizliginin esdeger donme kovaryansi (3,3), goruntu izgarasindan."""
    w, h = 2 * cal.p[4], 2 * cal.p[5]
    u, v = np.meshgrid(np.linspace(0.15, 0.85, 4) * w, np.linspace(0.15, 0.85, 4) * h)
    px = np.column_stack([u.ravel(), v.ravel()])
    b = _rotation_design(unproject(cal.p, px)).reshape(-1, 3)
    m = np.linalg.pinv(b) @ direction_jacobian(cal.p, px).reshape(-1, 8)
    return m @ cal.cov[:8, :8] @ m.T


class HealthMonitor:
    """Son ucuslardan ortak donmeyi sinar; alarm reset edilene kadar acik kalir."""

    def __init__(
        self, cal: Calibration, window=12, min_flights=3, threshold=25.0, min_shift_rad=0.0015
    ):
        self.window, self.min_flights = window, min_flights
        self.threshold, self.min_shift = threshold, min_shift_rad
        self.reset(cal)

    def reset(self, cal: Calibration) -> None:
        """Yeni kalibrasyonla sifirdan baslar."""
        self.cal_cov = rotation_covariance(cal)
        self.items: deque[FlightOffset] = deque(maxlen=self.window)
        self.state = HealthState()

    def _test(self, items) -> tuple[float, np.ndarray, int]:
        """Ortak donme icin (istatistik, theta, uyumlu ucus); uyum yoksa istatistik 0."""
        b = np.stack([_rotation_design(o.direction) for o in items])
        info = np.linalg.inv(np.stack([o.cov for o in items]))
        y = np.stack([o.offset for o in items])
        on = np.ones(len(items), dtype=bool)
        weak = np.eye(3) / np.radians(5.0) ** 2
        for _ in range(len(items) // 3 + 1):
            btw = np.einsum("nji,njk->nik", b[on], info[on])
            cov = np.linalg.inv(weak + (btw @ b[on]).sum(0))
            theta = cov @ np.einsum("nij,nj->i", btw, y[on])
            res = y - b @ theta
            m2 = np.where(on, np.einsum("ni,nij,nj->n", res, info, res), -1.0)
            if m2.max() < 13.8:
                stat = float(theta @ np.linalg.solve(cov + self.cal_cov, theta))
                return stat, theta, int(on.sum())
            if on.sum() <= max(self.min_flights, np.ceil(2 * len(items) / 3)):
                break
            on[int(np.argmax(m2))] = False
        return 0.0, np.zeros(3), 0

    def update(self, offset: FlightOffset) -> HealthState:
        """Yeni gecisi ekler ve guncel durumu dondurur."""
        self.items.append(offset)
        old, n = self.state, len(self.items)
        if n < self.min_flights:
            self.state = HealthState(old.status, n_flights=n, last_t=offset.t)
            return self.state
        best = (0.0, np.zeros(3), 0)
        items = list(self.items)
        for k in range(self.min_flights, n + 1):
            got = self._test(items[-k:])
            if got[2] >= self.min_flights and got[0] > best[0]:
                best = got
        stat, theta, _ = best
        size = float(np.linalg.norm(theta))
        status = "ok"
        if stat > self.threshold and size > self.min_shift:
            status = "shifted"
        elif stat > self.threshold / 2 and size > self.min_shift:
            status = "suspect"
        if old.status == "shifted":
            status = "shifted"
        self.state = HealthState(status, size, theta, stat, n, offset.t)
        return self.state

    def status_at(self, now: float, max_age_s: float = 6 * 3600) -> str:
        """Uzun suredir ucak gecmediyse 'ok' denmez, 'no_data' denir."""
        if self.state.status != "shifted" and now - self.state.last_t > max_age_s:
            return "no_data"
        return self.state.status
