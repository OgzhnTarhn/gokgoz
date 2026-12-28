"""Klasik top-hat tabanli kucuk leke dedektoru (OpenCV + numpy)."""

import cv2
import numpy as np


def _block_median(response: np.ndarray, block: int = 64) -> np.ndarray:
    """Yanitin 64 px blok medyanlarini (bh, bw) izgarasi olarak hesaplar."""
    h, w = response.shape
    bh = -(-h // block)
    bw = -(-w // block)
    padded = np.pad(
        response,
        ((0, bh * block - h), (0, bw * block - w)),
        mode="edge",
    )
    blocks = padded.reshape(bh, block, bw, block).transpose(0, 2, 1, 3)
    return np.median(blocks.reshape(bh, bw, block * block), axis=2).astype(np.float32)


def tophat_detect(
    gray: np.ndarray,
    kernel: int = 15,
    blur: float = 1.0,
    k: int = 50,
    min_dist: int = 6,
) -> np.ndarray:
    """Parlak ve karanlik kucuk lekeleri bulur; (N, 3) x, y, skor dondurur."""
    img = np.asarray(gray, dtype=np.float32)
    if img.ndim != 2:
        raise ValueError("gray 2 boyutlu olmali")
    h, w = img.shape
    if blur > 0.0:
        img = cv2.GaussianBlur(img, (0, 0), sigmaX=float(blur), sigmaY=float(blur))

    ksize = max(1, int(kernel))
    if ksize % 2 == 0:
        ksize += 1
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    white = cv2.morphologyEx(img, cv2.MORPH_TOPHAT, se)
    black = cv2.morphologyEx(img, cv2.MORPH_BLACKHAT, se)
    response = np.maximum(white, black)

    # Yerel gurultu seviyesi: 64 px blok medyani * 1.4826, bilineer buyutulmus.
    noise = 1.4826 * _block_median(response)
    noise = cv2.resize(noise, (w, h), interpolation=cv2.INTER_LINEAR)
    score_map = response / (noise + 1.0)

    # Yerel maksimumlar: (2*min_dist+1) penceresiyle dilate edilmis yanit.
    win = 2 * max(0, int(min_dist)) + 1
    dilated = cv2.dilate(response, np.ones((win, win), dtype=np.uint8))
    peaks = np.flatnonzero(response.ravel() >= dilated.ravel())
    if peaks.size == 0 or k <= 0:
        return np.zeros((0, 3), dtype=np.float64)

    scores = score_map.ravel()[peaks]
    order = np.argsort(-scores, kind="stable")[: int(k)]
    peaks = peaks[order]
    scores = scores[order]

    # Alt piksel merkez: 7x7 pencerede yanit agirlikli agirlik merkezi.
    half = 3
    padded = np.pad(response, half, mode="constant")
    ys, xs = np.divmod(peaks, w)
    off = np.arange(-half, half + 1)
    wy = ys[:, None, None] + half + off[None, :, None]
    wx = xs[:, None, None] + half + off[None, None, :]
    patch = padded[wy, wx]
    total = patch.sum(axis=(1, 2))
    safe = np.where(total > 0.0, total, 1.0)
    gx = xs[:, None, None] + off[None, None, :] + 0.5
    gy = ys[:, None, None] + off[None, :, None] + 0.5
    cx = np.where(total > 0.0, (patch * gx).sum(axis=(1, 2)) / safe, xs + 0.5)
    cy = np.where(total > 0.0, (patch * gy).sum(axis=(1, 2)) / safe, ys + 0.5)

    return np.column_stack([cx, cy, scores]).astype(np.float64)
