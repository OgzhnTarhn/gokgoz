"""ADS-B ucak kimliklendirme: izlenen nesneleri bilinen ucaklarla eslestirir."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

from gokgoz import geo


@dataclass
class Identity:
    """status: known | unknown | ambiguous | unverified | pending | no_adsb.

    unverified: kamera kaymis; eslesmemek artik cismin bilinmedigini gostermez.
    """

    status: str
    icao: str | None
    distance: float
    updates: int


class Identifier:
    """Izleri ADS-B ucaklariyla Mahalanobis kapisiyla eslestirir.

    stale_s, konumlari t anina tasinmis surekli kaynak icindir. Seyrek sorgulanan canli kaynakta
    LiveTraffic.identifier() kullanilir; yoksa her sorgu arasinda "no_adsb" gorunur.
    """

    def __init__(
        self,
        gate: float = 13.8,
        min_updates: int = 5,
        stale_s: float = 10.0,
        sigma_pos_default: float = 60.0,
        sigma_latency: float = 0.3,
    ) -> None:
        self.gate = gate
        self.min_updates = min_updates
        self.stale_s = stale_s
        self.sigma_pos_default = sigma_pos_default
        self.sigma_latency = sigma_latency
        self._avg: dict[tuple[str, str], float] = {}
        self._updates: dict[str, int] = {}
        self._named: dict[str, str] = {}  # izin son taninan ucagi

    def update(
        self,
        t: float,
        tracks: Iterable[Any],
        aircraft: list[dict[str, Any]],
        adsb_time: float | None,
        dir_cov: float = 1e-6,
        calibrated: bool = True,
    ) -> dict[str, Identity]:
        """Izleri gunceller ve her iz icin kimlik sonucunu dondurur."""
        track_list = list(tracks)
        ids = [tr.id for tr in track_list]
        n = len(track_list)
        # Olen izlerin gecmisi tutulmaz; yoksa uzun calismada bellek surekli buyur.
        alive = set(ids)
        self._updates = {k: v for k, v in self._updates.items() if k in alive}
        self._avg = {k: v for k, v in self._avg.items() if k[0] in alive}
        self._named = {k: v for k, v in self._named.items() if k in alive}
        stale = adsb_time is None or (t - adsb_time) > self.stale_s
        if stale:
            aircraft = []  # Bayat konumla kanit biriktirilmez.
        m = len(aircraft)
        if n == 0:
            return {}

        x = np.array([tr.x for tr in track_list], dtype=float)
        p_pos = np.array([tr.P[:2, :2] for tr in track_list], dtype=float)

        if m > 0:
            enu = np.array([ac["enu"] for ac in aircraft], dtype=float)
            sigma = np.array(
                [ac.get("sigma_m", self.sigma_pos_default) for ac in aircraft], dtype=float
            )
            icaos = [ac["icao"] for ac in aircraft]
            pred = geo.apparent_direction(enu)
            az_p, el_p, _ = geo.enu_to_azel(pred)
            rng = np.linalg.norm(enu, axis=-1)
            rng = np.where(rng > 0.0, rng, 1.0)

            az = x[:, 0]
            el = x[:, 1]
            cos_el = np.cos(el)
            d_az = np.mod(az[:, None] - az_p[None, :] + np.pi, 2.0 * np.pi) - np.pi
            d_el = el[:, None] - el_p[None, :]
            diff = np.stack([d_az * cos_el[:, None], d_el], axis=-1)

            # P azimut acisindadir; fark ise yay uzunlugunda (cos el ile kisalir).
            olcek = np.stack([cos_el, np.ones_like(cos_el)], axis=-1)
            p_pos = p_pos * olcek[:, :, None] * olcek[:, None, :]
            eye = np.eye(2)
            cov = (
                p_pos[:, None, :, :]
                + dir_cov * eye
                + ((sigma / rng) ** 2)[None, :, None, None] * eye
            )
            omega = np.stack([x[:, 2] * cos_el, x[:, 3]], axis=-1)
            lat_cov = (self.sigma_latency**2) * omega[:, :, None] * omega[:, None, :]
            cov = cov + lat_cov[:, None, :, :]

            sol = np.linalg.solve(cov, diff[..., None])
            d2 = np.sum(diff * sol[..., 0], axis=-1)
        else:
            icaos = []
            d2 = np.zeros((n, 0))

        for i, tid in enumerate(ids):
            self._updates[tid] = self._updates.get(tid, 0) + 1
            for j, icao in enumerate(icaos):
                key = (tid, icao)
                val = float(d2[i, j])
                prev = self._avg.get(key)
                self._avg[key] = val if prev is None else 0.8 * prev + 0.2 * val

        candidates: list[tuple[float, int, int]] = []
        best_avg: list[float] = []
        for i, tid in enumerate(ids):
            if m == 0:
                best_avg.append(float("inf"))
                continue
            avgs = np.array([self._avg[(tid, icao)] for icao in icaos], dtype=float)
            order = np.argsort(avgs)
            best = float(avgs[order[0]])
            best_avg.append(best)
            if self._updates[tid] < self.min_updates:
                continue
            if best >= self.gate:
                continue
            if m >= 2 and float(avgs[order[1]]) < 2.0 * best:
                continue
            candidates.append((best, i, int(order[0])))

        candidates.sort(key=lambda item: item[0])
        assigned: dict[int, tuple[str, float]] = {}
        used: set[str] = set()
        for best, i, j in candidates:
            icao = icaos[j]
            if icao in used:
                continue
            used.add(icao)
            assigned[i] = (icao, best)

        result: dict[str, Identity] = {}
        for i, tid in enumerate(ids):
            updates = self._updates[tid]
            if stale:
                result[tid] = Identity("no_adsb", None, best_avg[i], updates)
            elif updates < self.min_updates:
                result[tid] = Identity("pending", None, best_avg[i], updates)
            elif i in assigned:
                icao, dist = assigned[i]
                result[tid] = Identity("known", icao, dist, updates)
                self._named[tid] = icao
            elif best_avg[i] < self.gate:
                # Aday var ama hangisi oldugu belli degil: bilinmeyen cisim iddiasi yapilmaz.
                result[tid] = Identity("ambiguous", None, best_avg[i], updates)
            elif tid in self._named and self._named[tid] not in icaos:
                # Taninan ucagin kendi verisi kesildi; cisim bilinmeyene donusmedi.
                result[tid] = Identity("no_adsb", None, best_avg[i], updates)
            else:
                status = "unknown" if calibrated else "unverified"
                result[tid] = Identity(status, None, best_avg[i], updates)
        return result
