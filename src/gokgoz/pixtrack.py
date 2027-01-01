"""Kalibre edilmemis sabit kameradan piksel izleri cikarir."""

from collections.abc import Iterable

import numpy as np

from gokgoz.calibrate import Track
from gokgoz.tracker import Tracker, TrackerConfig, measurement

_MAD_SCALE = 1.4826


def _virtual_camera(width: int, height: int) -> np.ndarray:
    """Dar gorunumlu sanal kamera; piksel uzayinda takip icin."""
    return np.array([0.0, 0.5, 0.0, 20000.0, width / 2.0, height / 2.0, 0.0, 0.0])


def _fit_residuals(t: np.ndarray, px: np.ndarray, degree: int) -> np.ndarray:
    """Zamani [-1, 1]'e olcekleyip x ve y'ye polinom uydurur; ornek basina artik dondurur."""
    span = t[-1] - t[0]
    u = np.zeros_like(t) if span <= 0.0 else 2.0 * (t - t[0]) / span - 1.0
    A = np.vander(u, degree + 1)
    coef_x, *_ = np.linalg.lstsq(A, px[:, 0], rcond=None)
    coef_y, *_ = np.linalg.lstsq(A, px[:, 1], rcond=None)
    rx = px[:, 0] - A @ coef_x
    ry = px[:, 1] - A @ coef_y
    return np.hypot(rx, ry)


def _degree(t: np.ndarray) -> int:
    """Egri derecesi: yaklasan ucagin yolu goruntude uzadikca daha cok bukulur."""
    return int(min(2 + (t[-1] - t[0]) // 20.0, 9, max(2, len(t) // 8)))


def _smooth(
    t: np.ndarray, px: np.ndarray, min_samples: int
) -> tuple[np.ndarray, np.ndarray] | None:
    """Duzgun olmayan izi eler; kalan ornekleri dondurur, reddedilirse None."""
    degree = _degree(t)
    res = _fit_residuals(t, px, degree)
    mad = float(np.median(np.abs(res - np.median(res))))
    keep = res <= max(4.0 * _MAD_SCALE * mad, 3.0)
    t, px = t[keep], px[keep]
    if len(t) < min_samples:
        return None
    res = _fit_residuals(t, px, degree)
    rms = float(np.sqrt(np.mean(res**2)))
    if rms > 3.0:
        return None
    return t, px


def _travel(t: np.ndarray, px: np.ndarray) -> float:
    """Ilk 3 ve son 3 konumun medyanlari arasindaki uzaklik."""
    first = np.median(px[:3], axis=0)
    last = np.median(px[-3:], axis=0)
    return float(np.hypot(*(last - first)))


def build_tracks(
    frames: Iterable[tuple[float, np.ndarray]],
    width: int,
    height: int,
    min_samples: int = 8,
    min_travel_px: float = 40.0,
    sigma_px: float = 1.0,
    max_coast_s: float = 4.0,
) -> list[Track]:
    """Kare kare tespitlerden kalibrasyon icin piksel izleri uretir."""
    p = _virtual_camera(width, height)
    config = TrackerConfig(
        sigma_px=2.0,
        q_acc=1e-8,
        init_rate_sigma=0.002,
        init_max_rate=0.02,
        max_coast_s=max_coast_s,
        confirm_hits=3,
        confirm_window=5,
    )
    tracker = Tracker(p, config)
    active: dict[int, list[tuple[float, float, float]]] = {}
    finished: list[list[tuple[float, float, float]]] = []

    for t, detections in frames:
        t = float(t)
        det = np.asarray(detections, dtype=float).reshape(-1, 3)
        confirmed = tracker.step(t, det[:, :2])
        alive = set()
        for trk in confirmed:
            alive.add(trk.id)
            samples = active.setdefault(trk.id, [])
            if trk.last_t != t or len(det) == 0:
                continue
            z_pred, _ = measurement(p, trk.x[0], trk.x[1])
            if not np.all(np.isfinite(z_pred)):
                continue
            d2 = np.sum((det[:, :2] - z_pred) ** 2, axis=1)
            i = int(np.argmin(d2))
            samples.append((t, float(det[i, 0]), float(det[i, 1])))
        for tid in [tid for tid in active if tid not in alive]:
            finished.append(active.pop(tid))

    finished.extend(active.values())

    tracks: list[Track] = []
    for samples in finished:
        if len(samples) < min_samples:
            continue
        arr = np.asarray(samples, dtype=float)
        t = arr[:, 0]
        px = arr[:, 1:3]
        if _travel(t, px) < min_travel_px:
            continue
        smoothed = _smooth(t, px, min_samples)
        if smoothed is None:
            continue
        t, px = smoothed
        tracks.append(Track(id="", t=t, px=px, sigma_px=sigma_px))

    tracks.sort(key=lambda trk: float(trk.t[0]))
    for i, trk in enumerate(tracks, start=1):
        trk.id = f"V{i:04d}"
    return tracks
