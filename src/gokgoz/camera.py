"""Sabit konumlu igne deligi kamera modeli, radyal bozulmali."""

import numpy as np
from numpy.typing import ArrayLike

PARAM_NAMES = ("yaw", "pitch", "roll", "f", "cx", "cy", "k1", "k2")


def rotation(p: ArrayLike) -> np.ndarray:
    """ENU yonunu kamera eksenlerine (x sag, y asagi, z ileri) ceviren matris."""
    yaw, pitch, roll = np.asarray(p, dtype=float)[:3]
    sy, cy = np.sin(yaw), np.cos(yaw)
    sp, cp = np.sin(pitch), np.cos(pitch)
    sr, cr = np.sin(roll), np.cos(roll)
    right = np.array([cy, -sy, 0.0])
    down = np.array([sy * sp, cy * sp, -cp])
    forward = np.array([sy * cp, cy * cp, sp])
    # Kamera saat yonunde donunce kendi sag ekseni asagiya dogru doner.
    return np.stack([cr * right + sr * down, -sr * right + cr * down, forward])


def project(p: ArrayLike, d_enu: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    """ENU yonlerini piksele dusurur; gorunmeyenler nan ve ok=False olur."""
    p = np.asarray(p, dtype=float)
    f, cx, cy, k1, k2 = p[3:8]
    c = np.asarray(d_enu, dtype=float) @ rotation(p).T
    ok = c[:, 2] > 1e-6
    z = np.where(ok, c[:, 2], 1.0)
    x, y = c[:, 0] / z, c[:, 1] / z
    r2 = x * x + y * y
    ok &= 1.0 + 3.0 * k1 * r2 + 5.0 * k2 * r2 * r2 > 0.0
    s = 1.0 + k1 * r2 + k2 * r2 * r2
    px = np.column_stack([f * s * x + cx, f * s * y + cy])
    px[~ok] = np.nan
    return px, ok


def undistort_radius(rd: np.ndarray, k1: float, k2: float) -> np.ndarray:
    """Bozulmus yaricaptan bozulmamis yaricapi Newton ile bulur."""
    r = rd.copy()
    for _ in range(50):
        r2 = r * r
        slope = np.maximum(1.0 + 3.0 * k1 * r2 + 5.0 * k2 * r2 * r2, 1e-3)
        step = (r * (1.0 + k1 * r2 + k2 * r2 * r2) - rd) / slope
        r = r - step
        if not np.any(np.abs(step) > 1e-14):
            break
    return r


def unproject(p: ArrayLike, px: ArrayLike) -> np.ndarray:
    """Pikselleri ENU birim yonlerine cevirir."""
    p = np.asarray(p, dtype=float)
    f, cx, cy, k1, k2 = p[3:8]
    q = (np.asarray(px, dtype=float) - [cx, cy]) / f
    rd = np.hypot(q[:, 0], q[:, 1])
    r = undistort_radius(rd, k1, k2)
    q = q * np.where(rd > 0.0, r / np.where(rd > 0.0, rd, 1.0), 1.0)[:, None]
    c = np.column_stack([q, np.ones(len(q))])
    c /= np.linalg.norm(c, axis=1, keepdims=True)
    return c @ rotation(p)


def in_image(px: ArrayLike, width: int, height: int, margin: float = 0) -> np.ndarray:
    """Goruntu icindeki pikselleri isaretler; nan disarida sayilir."""
    u, v = np.asarray(px, dtype=float).T
    return (u >= margin) & (u < width - margin) & (v >= margin) & (v < height - margin)


def angular_error(d1: ArrayLike, d2: ArrayLike) -> np.ndarray:
    """Birim vektorler arasindaki aci (radyan); cok kucuk acilarda da kararli."""
    d1, d2 = np.asarray(d1, dtype=float), np.asarray(d2, dtype=float)
    return np.arctan2(np.linalg.norm(np.cross(d1, d2), axis=-1), np.sum(d1 * d2, axis=-1))


def focal_from_hfov(width: float, hfov_rad: float) -> float:
    """Yatay gorus acisindan piksel cinsinden odak uzakligi."""
    return width / 2.0 / np.tan(hfov_rad / 2.0)
