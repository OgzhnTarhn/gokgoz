"""Gercek ADS-B yorungelerinden yari sentetik kamera gozlemi.

Uretici, kestiriciden bilerek zengindir: kestiriciye seyreltilmis, gecikmeli, yanli ve bazen
tamamen yanlis konumlu yorungeler verilir; kamera izlerine uydurma izler karisir.
"""

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from gokgoz.adsb import Trajectory, outlier_mask, split_flights
from gokgoz.calibrate import MAX_GAP, Track
from gokgoz.camera import angular_error, in_image, project, unproject
from gokgoz.geo import Site, apparent_direction, enu_to_azel, geodetic_to_enu
from gokgoz.pixtrack import build_tracks

WINGSPAN_M = {
    "A33": 60.3, "A35": 64.8, "A34": 63.5, "A38": 79.8, "B77": 64.8, "B78": 60.1, "B74": 64.4,
    "B76": 50.9, "A3": 35.8, "A2": 35.8, "B7": 35.8, "B3": 35.8, "E1": 28.7, "AT7": 27.1,
}  # fmt: skip


def wingspan(kind: str) -> float:
    """Tip kodundan kaba kanat acikligi (m)."""
    return WINGSPAN_M.get(kind[:3], WINGSPAN_M.get(kind[:2], 34.0))


def load_flights(path, site: Site, max_range_m: float = 150e3) -> list[Trajectory]:
    """tools/trafik_indir.py ciktisini temiz yorungelere cevirir."""
    df = pd.read_parquet(path)
    df = df[~df.yerde.astype(bool)].copy()
    df["h"] = df.alt_geom_m.fillna(df.alt_baro_m)
    df = df[df.h.notna()].sort_values(["hex", "t"])
    out = []
    for hex_, g in df.groupby("hex"):
        for n, q in g.groupby(split_flights(g.t.to_numpy())):
            enu = geodetic_to_enu(q.lat.to_numpy(), q.lon.to_numpy(), q.h.to_numpy(), site)
            keep = outlier_mask(q.t.to_numpy(), enu)
            keep &= np.linalg.norm(enu, axis=1) <= max_range_m
            q = q[keep]
            if len(q) < 5:
                continue
            tr = Trajectory.from_geodetic(
                q.t.to_numpy(), q.lat.to_numpy(), q.lon.to_numpy(), q.h.to_numpy(), site,
                icao=f"{hex_}_{n}", speed_mps=q.hiz_mps.to_numpy(), track_deg=q.iz_deg.to_numpy(),
            )  # fmt: skip
            tr.wingspan_m = wingspan(str(q.tip.iloc[0]))
            out.append(tr)
    return out


@dataclass
class SimConfig:
    width: int = 3840
    height: int = 2160
    min_size_px: float = 4.0
    min_el_deg: float = 8.0
    dt: float = 2.0
    min_samples: int = 8
    sigma_px: float = 0.7
    centroid_frac: float = 0.1
    latency: tuple = (-0.2, 0.4)
    adsb_sigma_m: float = 30.0
    adsb_white_m: float = 5.0
    decimate: int = 2
    spoof_frac: float = 0.0
    spoof_m: tuple = (1000.0, 20000.0)
    p_detect_track: float = 0.8
    false_tracks_per_hour: float = 4.0


@dataclass
class Observed:
    tracks: list
    reported: list
    truth: dict
    passes: list = field(default_factory=list)  # (icao, medyan boyut px, gorunen kare sayisi)


@dataclass
class DetectorRates:
    """Dedektorun olculmus basarisi: boyut araligina gore bulma orani, kare basina yanlis.

    cluster_s: bir ucagin bulunma sansi bu sure boyunca aynidir; 0 ise her kare bagimsizdir.
    """

    upper_px: tuple
    recall: tuple
    false_per_frame: float
    cluster_s: float = 0.0

    def probability(self, size) -> np.ndarray:
        """Boyuta karsilik gelen tek kare bulma orani."""
        return np.asarray(self.recall)[np.searchsorted(self.upper_px, size, side="right")]


def report(tr: Trajectory, cfg: SimConfig, rng) -> Trajectory:
    """Gercek yorungeyi, yayinlanan (gecikmeli, yanli, seyrek) haline cevirir."""
    # Bildirilen konum(t) = gercek konum(t - gecikme)
    late = rng.uniform(*cfg.latency)
    k = np.unique(np.append(np.arange(0, len(tr.t), cfg.decimate), len(tr.t) - 1))
    bias = np.append(rng.normal(0, cfg.adsb_sigma_m, 2), rng.normal(0, cfg.adsb_sigma_m / 2))
    if rng.random() < cfg.spoof_frac:
        a, m = rng.uniform(0, 2 * np.pi), rng.uniform(*cfg.spoof_m)
        bias[:2] += m * np.cos(a), m * np.sin(a)
    white = rng.normal(0, cfg.adsb_white_m, (len(k), 3)) if cfg.adsb_white_m else 0.0
    out = Trajectory(
        tr.t[k] + late, tr.enu[k] + bias + white, tr.vel[k],
        np.full(len(k), max(cfg.adsb_sigma_m, 1.0)), tr.icao,
    )  # fmt: skip
    out.wingspan_m = getattr(tr, "wingspan_m", 34.0)
    return out


def _view(tr, s, p_true, tau_true, site: Site, cfg: SimConfig):
    """Yorungenin s anlarindaki pikseli, piksel boyutu ve gorunurlugu."""
    pos, _, _, ok = tr.at(s + tau_true, MAX_GAP)
    pos = np.where(ok[:, None], pos, [0.0, 0.0, -1.0])
    _, el, rng_m = enu_to_azel(pos)
    px, seen = project(p_true, apparent_direction(pos, site.h))
    size = p_true[3] * getattr(tr, "wingspan_m", 34.0) / rng_m
    seen &= ok & in_image(px, cfg.width, cfg.height, 5)
    seen &= (el >= np.radians(cfg.min_el_deg)) & (size >= cfg.min_size_px)
    return px, size, seen


def _segments(seen):
    """Kesintisiz gorunen araliklarin (bas, son) dizinleri."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], seen.astype(int), [0]])))
    return zip(edges[::2], edges[1::2], strict=True)


def observe(flights, p_true, tau_true, t0, t1, site: Site, cfg: SimConfig, rng) -> Observed:
    """[t0, t1] araliginda kameranin gorecegi izleri uretir. Gercek zaman = kamera zamani + tau."""
    t_cam = np.arange(t0, t1, cfg.dt) - tau_true
    tracks, reported, truth = [], [], {}
    for tr in flights:
        if tr.t[-1] < t0 - 60 or tr.t[0] > t1 + 60:
            continue
        reported.append(report(tr, cfg, rng))
        s = t_cam[(t_cam + tau_true >= tr.t[0]) & (t_cam + tau_true <= tr.t[-1])]
        if len(s) < cfg.min_samples:
            continue
        px, size, seen = _view(tr, s, p_true, tau_true, site, cfg)
        for a, b in _segments(seen):
            if b - a < cfg.min_samples or rng.random() > cfg.p_detect_track:
                continue
            bias = rng.normal(0, 1, 2) * cfg.centroid_frac * np.median(size[a:b])
            q = px[a:b] + bias + rng.normal(0, 1, (b - a, 2)) * cfg.sigma_px
            tid = f"T{len(tracks):04d}"
            tracks.append(Track(tid, s[a:b], q, max(cfg.sigma_px, 0.05)))
            truth[tid] = tr.icao
    for _ in range(rng.poisson(cfg.false_tracks_per_hour * (t1 - t0) / 3600)):
        n = int(rng.uniform(20, 200) / cfg.dt)
        s = rng.uniform(t0, t1) - tau_true + np.arange(n) * cfg.dt
        head = rng.uniform(0, 2 * np.pi) + rng.normal(0, 0.02) * np.arange(n)
        step = np.column_stack([np.cos(head), np.sin(head)]) * rng.uniform(2, 40) * cfg.dt
        q = rng.uniform([0, 0], [cfg.width, cfg.height]) + np.cumsum(step, axis=0)
        inside = in_image(q, cfg.width, cfg.height)
        q = q + rng.normal(0, 1, (n, 2)) * cfg.sigma_px
        if inside.sum() >= cfg.min_samples:
            tid = f"T{len(tracks):04d}"
            tracks.append(Track(tid, s[inside], q[inside], max(cfg.sigma_px, 0.05)))
            truth[tid] = None
    return Observed(tracks, reported, truth)


def observe_frames(
    flights, p_true, tau_true, t0, t1, site: Site, cfg: SimConfig, rates: DetectorRates, rng,
    link=build_tracks,
) -> Observed:  # fmt: skip
    """observe gibi, ama iz yerine kare kare tespit uretir ve saha izleyicisinden gecirir.

    Bir izin gercegi, orneklerinin cogunu veren ucustur; cogunluk yoksa None.
    """
    t_cam = np.arange(t0, t1, cfg.dt) - tau_true
    # Izleyici kayit basindan saniye ile calisir; unix zamani burada gereksiz yuvarlanir.
    clock = t_cam - t_cam[0]
    frames = [[] for _ in t_cam]
    source, reported, passes = {}, [], []
    for tr in flights:
        if tr.t[-1] < t0 - 60 or tr.t[0] > t1 + 60:
            continue
        reported.append(report(tr, cfg, rng))
        k = np.flatnonzero((t_cam + tau_true >= tr.t[0]) & (t_cam + tau_true <= tr.t[-1]))
        if not len(k):
            continue
        px, size, seen = _view(tr, t_cam[k], p_true, tau_true, site, cfg)
        block = np.arange(len(k))
        if rates.cluster_s > 0:
            block = ((clock[k] - clock[k[0]]) / rates.cluster_s + rng.random()).astype(int)
        found = seen & (rng.random(block[-1] + 1)[block] < rates.probability(size))
        for a, b in _segments(seen):
            middle = float(np.median(size[a:b]))
            passes.append((tr.icao, middle, int(b - a)))
            bias = rng.normal(0, 1, 2) * cfg.centroid_frac * middle
            q = px[a:b] + bias + rng.normal(0, 1, (b - a, 2)) * cfg.sigma_px
            for i in np.flatnonzero(found[a:b]):
                x, y = float(q[i, 0]), float(q[i, 1])
                frames[k[a + i]].append((x, y, 1.0))
                source[x, y] = tr.icao
    for i, n in enumerate(rng.poisson(rates.false_per_frame, len(frames))):
        for x, y in rng.uniform([0, 0], [cfg.width, cfg.height], (n, 2)):
            frames[i].append((float(x), float(y), 1.0))
    found = link(
        ((t, np.array(d).reshape(-1, 3)) for t, d in zip(clock, frames, strict=True)),
        cfg.width, cfg.height,
    )  # fmt: skip
    truth = {}
    for trk in found:
        names = [source.get((float(x), float(y))) for x, y in trk.px]
        best = max(set(names), key=names.count)
        truth[trk.id] = best if names.count(best) > len(names) / 2 else None
    tracks = [replace(trk, t=trk.t + t_cam[0]) for trk in found]
    return Observed(tracks, reported, truth, passes)


def pointing_error(p_est, p_true, width: int, height: int, grid: int = 9) -> np.ndarray:
    """Ayni pikselin kestirilen ve gercek kamerada gosterdigi yonler arasindaki aci (rad)."""
    u, v = np.meshgrid(np.linspace(0, width, grid), np.linspace(0, height, grid))
    px = np.column_stack([u.ravel(), v.ravel()])
    return angular_error(unproject(p_est, px), unproject(p_true, px))
