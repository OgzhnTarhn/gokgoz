"""ADS-B noktalarindan surekli zamanli ENU yorungesi."""

import numpy as np
from numpy.typing import ArrayLike

from gokgoz.geo import Site, enu_rotation, geodetic_to_enu

NACP_EPU_M = {11: 3, 10: 10, 9: 30, 8: 92.6, 7: 185.2, 6: 555.6, 5: 926, 4: 1852}


def nacp_sigma(nac_p: ArrayLike) -> np.ndarray:
    """NACp degerinden eksen basina 1 sigma (m); bilinmeyen nan."""
    n = np.atleast_1d(np.asarray(nac_p, dtype=float))
    out = np.full(n.shape, np.nan)
    for k, epu in NACP_EPU_M.items():
        out[n == k] = epu / 2.45
    return out


def split_flights(t: ArrayLike, gap: float = 900.0) -> np.ndarray:
    """Zaman boslugu gap degerini asinca artan ucus numarasi."""
    t = np.asarray(t, dtype=float)
    return np.concatenate([[0], np.cumsum(np.diff(t) > gap)]).astype(int)[: len(t)]


def outlier_mask(t: ArrayLike, enu: ArrayLike, max_speed: float = 400.0) -> np.ndarray:
    """Ardisik hizi max_speed altinda kalan en uzun nokta zincirini korur."""
    t, enu = np.asarray(t, dtype=float), np.asarray(enu, dtype=float)
    n = len(t)
    keep = np.zeros(n, dtype=bool)
    if n == 0:
        return keep
    length, prev = np.ones(n, dtype=int), np.full(n, -1)
    for i in range(1, n):
        lo = max(0, i - 200)
        dist = np.linalg.norm(enu[lo:i] - enu[i], axis=1)
        reach = np.where(dist <= max_speed * (t[i] - t[lo:i]), length[lo:i], 0)
        j = len(reach) - 1 - int(np.argmax(reach[::-1]))
        if reach[j] > 0:
            length[i], prev[i] = reach[j] + 1, lo + j
    i = int(np.argmax(length))
    while i >= 0:
        keep[i] = True
        i = prev[i]
    return keep


def site_velocity(lat, lon, speed_mps, track_deg, vrate_mps, site: Site) -> np.ndarray:
    """Tek ucagin hizini kendi yerel eksenlerinden istasyonun ENU eksenlerine cevirir."""
    trk = np.radians(track_deg)
    up = vrate_mps if np.isfinite(vrate_mps) else 0.0
    local = np.array([speed_mps * np.sin(trk), speed_mps * np.cos(trk), up])
    return enu_rotation(site) @ (enu_rotation(Site(lat, lon, 0.0)).T @ local)


class Trajectory:
    """Bir ucagin kubik Hermite ile ara degerlenen ENU yorungesi."""

    def __init__(self, t, enu, vel, sigma_m=None, icao: str = ""):
        t = np.asarray(t, dtype=float)
        enu, vel = np.asarray(enu, dtype=float), np.asarray(vel, dtype=float)
        sigma = np.full(len(t), np.nan) if sigma_m is None else np.asarray(sigma_m, dtype=float)
        order = np.argsort(t, kind="stable")
        order = order[np.isfinite(t[order]) & np.isfinite(enu[order]).all(axis=1)]
        ts = t[order]
        order = order[np.append(np.diff(ts) > 0, True)] if len(ts) else order
        if len(order) < 2:
            raise ValueError("yorunge icin en az iki gecerli nokta gerekir")
        self.t, self.enu, self.vel = t[order], enu[order], vel[order].copy()
        self.sigma_m, self.icao = sigma[order], icao
        bad = ~np.isfinite(self.vel).all(axis=1)
        if bad.any():
            self.vel[bad] = np.gradient(self.enu, self.t, axis=0)[bad]

    @classmethod
    def from_geodetic(
        cls,
        t,
        lat,
        lon,
        h,
        site: Site,
        sigma_m=None,
        icao: str = "",
        speed_mps=None,
        track_deg=None,
        vrate_mps=None,
    ) -> "Trajectory":
        """Jeodezik noktalardan kurar; hiz, ucagin yerel eksenlerinden istasyona dondurulur."""
        enu = geodetic_to_enu(lat, lon, h, site)
        vel = np.full(enu.shape, np.nan)
        if speed_mps is not None and track_deg is not None:
            up = np.zeros(len(vel)) if vrate_mps is None else np.asarray(vrate_mps, dtype=float)
            rows = zip(lat, lon, speed_mps, track_deg, up, strict=True)
            vel = np.array([site_velocity(*map(float, row), site) for row in rows]).reshape(-1, 3)
        return cls(t, enu, vel, sigma_m, icao)

    def at(self, tq: ArrayLike, max_gap: float = 30.0):
        """Istenen anlarda (konum, hiz, sigma, ok) dondurur."""
        tq = np.atleast_1d(np.asarray(tq, dtype=float))
        i = np.clip(np.searchsorted(self.t, tq, side="right") - 1, 0, len(self.t) - 2)
        t0, dt = self.t[i], self.t[i + 1] - self.t[i]
        exact0, exact1 = tq == self.t[i], tq == self.t[i + 1]
        inside = (tq > t0) & (tq < self.t[i + 1]) & (dt <= max_gap)
        ok = inside | exact0 | exact1
        s = np.where(ok, (tq - t0) / dt, 0.0)[:, None]
        h = dt[:, None]
        p0, p1, v0, v1 = self.enu[i], self.enu[i + 1], self.vel[i], self.vel[i + 1]
        s2, s3 = s * s, s * s * s
        pos = (2 * s3 - 3 * s2 + 1) * p0 + (3 * s2 - 2 * s3) * p1
        pos = pos + h * ((s3 - 2 * s2 + s) * v0 + (s3 - s2) * v1)
        vel = (6 * s2 - 6 * s) / h * (p0 - p1)
        vel = vel + (3 * s2 - 4 * s + 1) * v0 + (3 * s2 - 2 * s) * v1
        a, b = self.sigma_m[i], self.sigma_m[i + 1]
        sigma = np.where(exact0, a, np.where(exact1, b, np.maximum(a, b)))
        pos[~ok], vel[~ok], sigma = np.nan, np.nan, np.where(ok, sigma, np.nan)
        return pos, vel, sigma, ok
