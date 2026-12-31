"""Canli ucus verisi: seyrek gelen konumlari istenen ana tasir, belirsizligini yasiyla buyutur.

Ucretsiz kaynak en sik 15 saniyede bir sorgulanir; o arada ucak 3-4 km gider. Son konumu oldugu
gibi kullanmak taninan ucagi "bilinmeyen" gosterir, veriyi bayat saymak ise "ucus verisi yok".
"""

from collections import deque
from dataclasses import dataclass

import numpy as np

from gokgoz.adsb import Trajectory, nacp_sigma, site_velocity
from gokgoz.geo import Site, geodetic_to_enu
from gokgoz.identify import Identifier

# Kalibrasyondaki MAX_GAP ile ayni: bundan yasli konumla karsilastirma yapilmaz.
MAX_AGE_S = 45.0
# Asagidaki buyukler muhendislik secimidir, gercek trafikte olculmedi.
HISTORY_S = 1800.0  # biten izi ucusla karsilastirmak icin saklanan gecmis
SIGMA_FLOOR_M = 30.0
SIGMA_DEFAULT_M = 60.0
SIGMA_BARO_M = 150.0  # basinc yuksekligi gercek yukseklikten sapar
SIGMA_SPEED = 3.0  # m/s, yayinlanan hizin hatasi
SIGMA_NO_SPEED = 250.0  # m/s, hiz hic bilinmiyorsa
SIGMA_ACC = 1.0  # m/s^2, duz ucustaki kucuk manevralar


@dataclass
class _Report:
    t: float
    enu: np.ndarray
    vel: np.ndarray
    sigma: float
    sigma_speed: float
    acc: float


class LiveTraffic:
    """Ucak basina son raporu tutar."""

    def __init__(self, site: Site, max_age_s: float = MAX_AGE_S):
        self.site, self.max_age_s = site, max_age_s
        self.received_t: float | None = None  # son basarili yanitin zamani
        self._last: dict[str, _Report] = {}
        self._history: dict[str, deque] = {}

    def identifier(self, **kw) -> Identifier:
        """Bayatlama siniri bu kaynakla uyumlu kimliklendirici."""
        return Identifier(stale_s=self.max_age_s, **kw)

    def add(self, rows: list[dict], received_t: float) -> None:
        """record.normalize_adsblol satirlarini isler; bos liste de basarili yanittir."""
        self.received_t = received_t
        for row in rows:
            old = self._last.get(row["icao"])
            if old is None or row["t"] > old.t:
                new = self._last[row["icao"]] = self._report(row, old)
                self._history.setdefault(row["icao"], deque()).append(new)
        oldest = received_t - self.max_age_s
        self._last = {k: r for k, r in self._last.items() if r.t >= oldest}
        for icao, q in list(self._history.items()):
            while q and q[0].t < received_t - HISTORY_S:
                q.popleft()
            if not q:
                del self._history[icao]

    def trajectories(self) -> list[Trajectory]:
        """Saklanan raporlardan yorungeler; en az iki raporu olan ucaklar."""
        return [
            Trajectory([r.t for r in q], [r.enu for r in q], [r.vel for r in q],
                       [r.sigma for r in q], icao)
            for icao, q in self._history.items() if len(q) >= 2
        ]  # fmt: skip

    def _report(self, row, old):
        enu = np.asarray(
            geodetic_to_enu([row["lat"]], [row["lon"]], [row["h"]], self.site), dtype=float
        )[0]
        sigma = float(nacp_sigma(np.nan if row.get("nac_p") is None else row["nac_p"])[0])
        sigma = max(sigma, SIGMA_FLOOR_M) if np.isfinite(sigma) else SIGMA_DEFAULT_M
        if row.get("baro_only"):
            sigma = float(np.hypot(sigma, SIGMA_BARO_M))
        vel = site_velocity(
            row["lat"], row["lon"], row["gs_mps"], row["track_deg"], row["vrate_mps"], self.site
        )
        dt = row["t"] - old.t if old is not None else np.inf
        sigma_speed = SIGMA_SPEED
        if not np.isfinite(vel).all():
            if dt <= self.max_age_s:
                vel, sigma_speed = (enu - old.enu) / dt, np.hypot(SIGMA_SPEED, 2 * sigma / dt)
            else:
                vel, sigma_speed = np.zeros(3), SIGMA_NO_SPEED
        # Donen ucak duz cizgiden cabuk ayrilir; son hiz degisimi kadar ivme beklenir.
        acc = SIGMA_ACC
        if dt <= self.max_age_s and old.sigma_speed < SIGMA_NO_SPEED:
            acc = max(acc, float(np.linalg.norm(vel - old.vel)) / max(dt, 1.0))
        return _Report(row["t"], enu, vel, sigma, float(sigma_speed), acc)

    def at(self, t: float) -> list[dict]:
        """t anindaki ucaklar; Identifier.update'in bekledigi sozlukler."""
        out = []
        for icao, r in self._last.items():
            age = t - r.t
            if abs(age) > self.max_age_s:
                continue
            grow = (r.sigma, r.sigma_speed * age, 0.5 * r.acc * age**2)
            out.append({
                "icao": icao, "enu": r.enu + r.vel * age, "vel": r.vel,
                "sigma_m": float(np.linalg.norm(grow)), "age_s": float(age),
            })  # fmt: skip
        return out
