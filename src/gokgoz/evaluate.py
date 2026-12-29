"""Nokta tespiti metrikleri: eslestirme, FPPI'de recall, bootstrap guven araligi."""

from dataclasses import dataclass

import numpy as np

Radius = float | tuple[float, float]


@dataclass
class ImageResult:
    """Tek bir goruntu icin tespit, hedef ve yoksayma bilgisi."""

    flight: str
    detections: np.ndarray
    targets: np.ndarray
    target_size: np.ndarray
    ignore: np.ndarray


def match(result: ImageResult, radius_px: Radius) -> tuple[np.ndarray, np.ndarray]:
    """Tespitleri hedeflerle acgozlu eslestirir; is_tp (1/0/-1) ve hedef skorlarini dondurur."""
    det = np.asarray(result.detections, dtype=np.float64).reshape(-1, 3)
    tgt = np.asarray(result.targets, dtype=np.float64).reshape(-1, 2)
    ign = np.asarray(result.ignore, dtype=np.float64).reshape(-1, 3)
    n = det.shape[0]
    k = tgt.shape[0]
    is_tp = np.zeros(n, dtype=np.int64)
    target_score = np.full(k, -np.inf, dtype=np.float64)
    if n == 0:
        return is_tp, target_score

    if isinstance(radius_px, tuple):
        min_px, fraction = radius_px
        sizes = np.asarray(result.target_size, dtype=np.float64).reshape(-1)
        r2 = np.maximum(float(min_px), float(fraction) * sizes) ** 2
    else:
        r2 = float(radius_px) ** 2
    if k:
        d2 = (det[:, None, 0] - tgt[None, :, 0]) ** 2 + (det[:, None, 1] - tgt[None, :, 1]) ** 2
    else:
        d2 = np.empty((n, 0), dtype=np.float64)
    if ign.shape[0]:
        ig2 = (det[:, None, 0] - ign[None, :, 0]) ** 2 + (det[:, None, 1] - ign[None, :, 1]) ** 2
        in_ignore = np.any(ig2 <= ign[None, :, 2] ** 2, axis=1)
    else:
        in_ignore = np.zeros(n, dtype=bool)

    order = np.argsort(-det[:, 2], kind="stable")
    used = np.zeros(k, dtype=bool)
    for i in order:
        if k:
            row = d2[i]
            cand = np.where((row <= r2) & (~used))[0]
            if cand.size:
                j = int(cand[np.argmin(row[cand])])
                used[j] = True
                is_tp[i] = 1
                target_score[j] = det[i, 2]
                continue
        is_tp[i] = -1 if in_ignore[i] else 0
    return is_tp, target_score


@dataclass
class _Prepared:
    """Bootstrap icin onceden hesaplanmis eslestirme verisi."""

    grid: np.ndarray
    det_idx: np.ndarray
    det_fp: np.ndarray
    det_off: np.ndarray
    det_cnt: np.ndarray
    tgt_scores: np.ndarray
    tgt_off: np.ndarray
    tgt_cnt: np.ndarray


def _prepare(
    results: list[ImageResult],
    radius_px: Radius,
    size_range: tuple[float, float] | None,
) -> _Prepared:
    """Tum goruntuler icin eslestirmeleri bir kez hesaplar ve duz dizilere yazar."""
    scores_list: list[np.ndarray] = []
    fp_list: list[np.ndarray] = []
    tgt_list: list[np.ndarray] = []
    for r in results:
        is_tp, tscore = match(r, radius_px)
        det = np.asarray(r.detections, dtype=np.float64).reshape(-1, 3)
        scores_list.append(det[:, 2])
        fp_list.append((is_tp == 0).astype(np.float64))
        if size_range is None:
            tgt_list.append(tscore)
        else:
            lo, hi = size_range
            sizes = np.asarray(r.target_size, dtype=np.float64)
            mask = (sizes >= lo) & (sizes < hi)
            tgt_list.append(tscore[mask])

    all_scores = np.concatenate(scores_list) if scores_list else np.empty(0, dtype=np.float64)
    grid = np.unique(all_scores)
    det_idx_list = [np.searchsorted(grid, s) for s in scores_list]

    det_cnt = np.array([len(a) for a in det_idx_list], dtype=np.int64)
    det_off = np.concatenate([[0], np.cumsum(det_cnt)[:-1]]) if det_cnt.size else np.empty(0, int)
    det_idx = np.concatenate(det_idx_list) if det_idx_list else np.empty(0, dtype=np.int64)
    det_fp = np.concatenate(fp_list) if fp_list else np.empty(0, dtype=np.float64)

    tgt_cnt = np.array([len(a) for a in tgt_list], dtype=np.int64)
    tgt_off = np.concatenate([[0], np.cumsum(tgt_cnt)[:-1]]) if tgt_cnt.size else np.empty(0, int)
    tgt_scores = np.concatenate(tgt_list) if tgt_list else np.empty(0, dtype=np.float64)

    return _Prepared(grid, det_idx, det_fp, det_off, det_cnt, tgt_scores, tgt_off, tgt_cnt)


def _gather_blocks(
    flat: np.ndarray,
    offsets: np.ndarray,
    counts: np.ndarray,
    sample: np.ndarray,
) -> np.ndarray:
    """Orneklenen goruntu bloklarini duz diziden toplar."""
    lengths = counts[sample]
    total = int(lengths.sum())
    if total == 0:
        return flat[:0]
    starts = offsets[sample]
    block_start = np.cumsum(lengths) - lengths
    base = np.repeat(starts - block_start, lengths)
    pos = base + np.arange(total)
    return flat[pos]


def _recall_threshold(
    prep: _Prepared,
    sample: np.ndarray,
    fppi: float,
) -> tuple[float, float]:
    """Orneklenen goruntuler icin recall ve esik degerini hesaplar."""
    n_img = int(sample.size)
    det_idx = _gather_blocks(prep.det_idx, prep.det_off, prep.det_cnt, sample)
    det_fp = _gather_blocks(prep.det_fp, prep.det_off, prep.det_cnt, sample)
    g = prep.grid.size
    if g == 0:
        thr = np.inf
    else:
        hist = np.bincount(det_idx, weights=det_fp, minlength=g)
        fp_at = np.cumsum(hist[::-1])[::-1]
        valid = fp_at <= fppi * n_img + 1e-9
        if valid.any():
            thr = float(prep.grid[int(np.argmax(valid))])
        else:
            thr = np.inf
    tgt = _gather_blocks(prep.tgt_scores, prep.tgt_off, prep.tgt_cnt, sample)
    if tgt.size == 0:
        return np.nan, thr
    return float(np.mean(tgt >= thr)), thr


def recall_at_fppi(
    results: list[ImageResult],
    radius_px: Radius,
    fppi: float = 0.1,
    size_range: tuple[float, float] | None = None,
) -> tuple[float, float]:
    """FPPI sinirini saglayan en dusuk esikte recall ve esik degerini dondurur."""
    prep = _prepare(results, radius_px, size_range)
    sample = np.arange(len(results), dtype=np.int64)
    return _recall_threshold(prep, sample, fppi)


def _flight_sampler(results: list[ImageResult]):
    """Ucuslari yerine koyarak ceken ve o ucuslarin butun karelerini donduren islev."""
    _, inv = np.unique([r.flight for r in results], return_inverse=True)
    order = np.argsort(inv, kind="stable")
    cnt = np.bincount(inv)
    off = np.cumsum(cnt) - cnt

    def draw(rng: np.random.Generator) -> np.ndarray:
        return _gather_blocks(order, off, cnt, rng.integers(0, len(cnt), size=len(cnt)))

    return draw


def bootstrap_ci(
    results: list[ImageResult],
    radius_px: Radius,
    fppi: float = 0.1,
    size_range: tuple[float, float] | None = None,
    n: int = 1000,
    seed: int = 0,
) -> tuple[float, float]:
    """Ucuslari yerine koyarak ornekleyip recall icin %95 yuzdelik aralik dondurur."""
    n_img = len(results)
    if n_img == 0:
        return np.nan, np.nan
    prep = _prepare(results, radius_px, size_range)
    rng = np.random.default_rng(seed)
    draw = _flight_sampler(results)
    recalls = np.empty(n, dtype=np.float64)
    for k in range(n):
        sample = draw(rng)
        recalls[k], _ = _recall_threshold(prep, sample, fppi)
    if np.all(np.isnan(recalls)):
        return np.nan, np.nan
    lo, hi = np.nanpercentile(recalls, [2.5, 97.5])
    return float(lo), float(hi)


def paired_diff_ci(
    a: list[ImageResult],
    b: list[ImageResult],
    radius_px: Radius,
    fppi: float = 0.1,
    n: int = 1000,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Ayni orneklenen ucuslar uzerinde recall(a)-recall(b) farki ve %95 araligi."""
    if len(a) != len(b) or any(ra.flight != rb.flight for ra, rb in zip(a, b, strict=False)):
        raise ValueError("ucus listeleri ayni degil")
    n_img = len(a)
    if n_img == 0:
        return np.nan, np.nan, np.nan
    prep_a = _prepare(a, radius_px, None)
    prep_b = _prepare(b, radius_px, None)
    all_idx = np.arange(n_img, dtype=np.int64)
    ra, _ = _recall_threshold(prep_a, all_idx, fppi)
    rb, _ = _recall_threshold(prep_b, all_idx, fppi)
    diff = ra - rb
    rng = np.random.default_rng(seed)
    draw = _flight_sampler(a)
    diffs = np.empty(n, dtype=np.float64)
    for k in range(n):
        sample = draw(rng)
        ra_k, _ = _recall_threshold(prep_a, sample, fppi)
        rb_k, _ = _recall_threshold(prep_b, sample, fppi)
        diffs[k] = ra_k - rb_k
    if np.all(np.isnan(diffs)):
        return float(diff), np.nan, np.nan
    lo, hi = np.nanpercentile(diffs, [2.5, 97.5])
    return float(diff), float(lo), float(hi)
