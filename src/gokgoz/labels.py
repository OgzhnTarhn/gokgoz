"""Etiket hata simulasyonu: ADS-B etiket kaymalari, ucus dusurme ve tepe yakalama."""

import hashlib

import numpy as np

_TWO_PI = 2.0 * np.pi
_U64 = float(1 << 64)


def _stable_u64(seed: int, flight_id: object, salt: int = 0) -> int:
    """(seed, ucus kimligi, salt) icin kararli 64 bit hash dondurur."""
    key = f"{int(seed)}:{flight_id}:{int(salt)}".encode()
    return int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "little")


def _unique_ids(flight_ids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Benzersiz ucus kimliklerini ve her satirin ters indeksini dondurur."""
    ids = np.asarray(flight_ids)
    uniq, inverse = np.unique(ids, return_inverse=True)
    return uniq, inverse.ravel()


def flight_shift(
    flight_ids: np.ndarray,
    magnitude_px: float,
    mode: str,
    seed: int,
) -> np.ndarray:
    """Her etiket icin (N, 2) kayma vektorunu uretir."""
    ids = np.asarray(flight_ids)
    n = ids.shape[0]
    mag = float(magnitude_px)
    if mode == "fixed":
        rng = np.random.default_rng(int(seed))
        angle = float(rng.uniform(0.0, _TWO_PI))
        vec = np.array([np.cos(angle), np.sin(angle)], dtype=np.float64) * mag
        return np.tile(vec, (n, 1))
    if mode == "random":
        uniq, inverse = _unique_ids(ids)
        angles = np.array(
            [_TWO_PI * (_stable_u64(seed, fid, 0) / _U64) for fid in uniq],
            dtype=np.float64,
        )
        dirs = np.stack([np.cos(angles), np.sin(angles)], axis=1) * mag
        return dirs[inverse]
    if mode == "gauss":
        uniq, inverse = _unique_ids(ids)
        sigma = mag / np.sqrt(2.0)
        shifts = np.empty((uniq.shape[0], 2), dtype=np.float64)
        for i, fid in enumerate(uniq):
            u1 = (_stable_u64(seed, fid, 1) + 0.5) / _U64
            u2 = _stable_u64(seed, fid, 2) / _U64
            r = np.sqrt(-2.0 * np.log(u1))
            shifts[i, 0] = r * np.cos(_TWO_PI * u2) * sigma
            shifts[i, 1] = r * np.sin(_TWO_PI * u2) * sigma
        return shifts[inverse]
    raise ValueError(f"bilinmeyen mod: {mode!r}")


def drop_flights(flight_ids: np.ndarray, fraction: float, seed: int) -> np.ndarray:
    """Ucuslari kararli hash ile dusurur; kalanlar icin bool maske dondurur."""
    ids = np.asarray(flight_ids)
    uniq, inverse = _unique_ids(ids)
    u = np.array(
        [_stable_u64(seed, fid, 3) / _U64 for fid in uniq],
        dtype=np.float64,
    )
    keep_unique = u >= float(fraction)
    return keep_unique[inverse]


def _gaussian_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    """Kenar kopyalamali ayrilabilir Gauss bulaniklastirmasi."""
    if sigma <= 0.0:
        return img
    radius = max(1, int(np.ceil(3.0 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    h, w = img.shape
    padded = np.pad(img, radius, mode="edge")
    out = np.zeros_like(img, dtype=np.float64)
    for i, weight in enumerate(kernel):
        out += weight * padded[radius : radius + h, i : i + w]
    padded = np.pad(out, radius, mode="edge")
    out2 = np.zeros_like(img, dtype=np.float64)
    for i, weight in enumerate(kernel):
        out2 += weight * padded[i : i + h, radius : radius + w]
    return out2


def _box_mean(img: np.ndarray, size: int) -> np.ndarray:
    """Kenar kopyalamali kare pencere ortalamasi."""
    r = size // 2
    h, w = img.shape
    padded = np.pad(img, ((r, r), (0, 0)), mode="edge")
    cs = np.cumsum(padded, axis=0)
    cs = np.vstack([np.zeros((1, w)), cs])
    out = (cs[size : size + h] - cs[:h]) / size
    padded = np.pad(out, ((0, 0), (r, r)), mode="edge")
    cs = np.cumsum(padded, axis=1)
    cs = np.hstack([np.zeros((h, 1)), cs])
    return (cs[:, size : size + w] - cs[:, :w]) / size


def snap_to_peak(
    gray: np.ndarray,
    point: np.ndarray,
    radius_px: float,
    blur: float = 1.0,
) -> tuple[np.ndarray, float]:
    """Etiketi yaricap icindeki en guclu yerel kontrast tepesine oturtur."""
    img = np.asarray(gray, dtype=np.float64)
    if img.ndim != 2:
        raise ValueError("gray 2 boyutlu olmali")
    h, w = img.shape
    pt = np.asarray(point, dtype=np.float64).ravel()
    radius = float(radius_px)

    blurred = _gaussian_blur(img, float(blur))
    local_mean = _box_mean(blurred, 21)
    signed = blurred - local_mean
    contrast = np.abs(signed)

    # Arama penceresi: yaricap icindeki piksel merkezleri.
    c0 = max(0, int(np.floor(pt[0] - radius)))
    c1 = min(w - 1, int(np.ceil(pt[0] + radius)))
    r0 = max(0, int(np.floor(pt[1] - radius)))
    r1 = min(h - 1, int(np.ceil(pt[1] + radius)))
    if c0 > c1 or r0 > r1:
        return pt.copy(), 0.0
    xs = np.arange(c0, c1 + 1, dtype=np.float64) + 0.5
    ys = np.arange(r0, r1 + 1, dtype=np.float64) + 0.5
    dx = xs[None, :] - pt[0]
    dy = ys[:, None] - pt[1]
    d2 = dx * dx + dy * dy
    inside = d2 <= radius * radius
    if not inside.any():
        return pt.copy(), 0.0
    weight = np.exp(-d2 / (2.0 * (radius / 2.0) ** 2))
    sub = contrast[r0 : r1 + 1, c0 : c1 + 1]
    score = np.where(inside, sub * weight, -np.inf)
    flat = int(np.argmax(score))
    br, bc = divmod(flat, score.shape[1])
    best_row = r0 + br
    best_col = c0 + bc
    best_contrast = float(contrast[best_row, best_col])

    # Yerel gurultu: yaricap+16 penceresinde kontrastin MAD'i.
    half = int(round(radius)) + 16
    px = int(np.floor(pt[0]))
    py = int(np.floor(pt[1]))
    nr0 = max(0, py - half)
    nr1 = min(h, py + half + 1)
    nc0 = max(0, px - half)
    nc1 = min(w, px + half + 1)
    region = signed[nr0:nr1, nc0:nc1]
    med = float(np.median(region))
    noise = 1.4826 * float(np.median(np.abs(region - med)))
    if best_contrast <= 0.0 or best_contrast < 3.0 * noise:
        return pt.copy(), best_contrast

    # 5x5 pencerede kontrast agirlikli alt-piksel merkez.
    wr0 = max(0, best_row - 2)
    wr1 = min(h, best_row + 3)
    wc0 = max(0, best_col - 2)
    wc1 = min(w, best_col + 3)
    win = contrast[wr0:wr1, wc0:wc1]
    total = float(win.sum())
    if total <= 0.0:
        return np.array([best_col + 0.5, best_row + 0.5]), best_contrast
    cols = np.arange(wc0, wc1, dtype=np.float64) + 0.5
    rows = np.arange(wr0, wr1, dtype=np.float64) + 0.5
    cx = float((win.sum(axis=0) * cols).sum() / total)
    cy = float((win.sum(axis=1) * rows).sum() / total)
    return np.array([cx, cy], dtype=np.float64), best_contrast
