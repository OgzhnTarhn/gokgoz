"""Tests for gokgoz.evaluate: point detection metrics."""

import time

import numpy as np
import pytest

from gokgoz.evaluate import (
    ImageResult,
    bootstrap_ci,
    match,
    paired_diff_ci,
    recall_at_fppi,
)


def _result(flight="f0", detections=(), targets=(), sizes=None, ignore=()):
    det = np.asarray(detections, dtype=float).reshape(-1, 3)
    tgt = np.asarray(targets, dtype=float).reshape(-1, 2)
    if sizes is None:
        sizes = np.full(len(tgt), 10.0)
    ign = np.asarray(ignore, dtype=float).reshape(-1, 3)
    return ImageResult(flight, det, tgt, np.asarray(sizes, dtype=float), ign)


def test_match_hand_example():
    r = _result(
        detections=[(10.5, 10.5, 0.95), (80, 80, 0.9), (50, 50, 0.8)],
        targets=[(10, 10), (50, 50), (90, 90)],
    )
    is_tp, target_score = match(r, 3.0)
    assert is_tp.dtype.kind == "i"
    assert is_tp.tolist() == [1, 0, 1]
    assert target_score[0] == pytest.approx(0.95)
    assert target_score[1] == pytest.approx(0.8)
    assert target_score[2] == -np.inf


def test_match_radius_tuple_uses_target_size():
    r = _result(
        detections=[(15, 0, 0.9), (15, 100, 0.8)],
        targets=[(0, 0), (0, 100)],
        sizes=[40.0, 10.0],
    )
    is_tp, _ = match(r, (8, 0.5))
    assert is_tp.tolist() == [1, 0]


def test_recall_at_fppi_hand_example():
    r = _result(
        detections=[(10.5, 10.5, 0.95), (80, 80, 0.9), (50, 50, 0.8)],
        targets=[(10, 10), (50, 50), (90, 90)],
    )
    recall, thr = recall_at_fppi([r], 3.0, fppi=0.1)
    assert thr == pytest.approx(0.95)
    assert recall == pytest.approx(1 / 3)
    recall, thr = recall_at_fppi([r], 3.0, fppi=1.0)
    assert thr == pytest.approx(0.8)
    assert recall == pytest.approx(2 / 3)


def test_threshold_ties_are_kept_or_dropped_together():
    r = _result(
        detections=[(80, 80, 0.9), (10, 10, 0.8), (85, 85, 0.8), (50, 50, 0.7)],
        targets=[(10, 10), (50, 50)],
    )
    recall, thr = recall_at_fppi([r], 3.0, fppi=1.0)
    assert thr == pytest.approx(0.9)
    assert recall == pytest.approx(0.0)


def test_ignore_discs():
    r = _result(
        detections=[(10, 10, 0.9), (30, 30, 0.7), (80, 80, 0.5), (95, 95, 0.4)],
        targets=[(10, 10), (30, 30)],
        ignore=[(80, 80, 5.0), (30, 30, 5.0)],
    )
    is_tp, _ = match(r, 3.0)
    assert is_tp.tolist() == [1, 1, -1, 0]
    recall, thr = recall_at_fppi([r], 3.0, fppi=0.1)
    assert thr == pytest.approx(0.5)
    assert recall == pytest.approx(1.0)


def test_duplicate_detections_on_one_target_count_one_fp():
    r = _result(detections=[(10, 10, 0.9), (10.5, 10, 0.8)], targets=[(10, 10)])
    is_tp, target_score = match(r, 3.0)
    assert is_tp.tolist() == [1, 0]
    assert target_score.tolist() == pytest.approx([0.9])
    recall, thr = recall_at_fppi([r], 3.0, fppi=0.1)
    assert thr == pytest.approx(0.9)
    assert recall == pytest.approx(1.0)


def test_size_bins():
    r = _result(
        detections=[(10, 10, 0.9), (90, 90, 0.8)],
        targets=[(10, 10), (50, 50), (90, 90)],
        sizes=[5.0, 15.0, 25.0],
    )
    assert recall_at_fppi([r], 3.0, fppi=0.1)[0] == pytest.approx(2 / 3)
    assert recall_at_fppi([r], 3.0, fppi=0.1, size_range=(10, 20))[0] == pytest.approx(0.0)
    assert recall_at_fppi([r], 3.0, fppi=0.1, size_range=(0, 10))[0] == pytest.approx(1.0)
    assert recall_at_fppi([r], 3.0, fppi=0.1, size_range=(15, 25))[0] == pytest.approx(0.0)
    assert np.isnan(recall_at_fppi([r], 3.0, fppi=0.1, size_range=(100, 200))[0])


def _perfect(n=10):
    results = []
    for i in range(n):
        targets = [(10 + 20 * j, 10) for j in range(4)]
        dets = [(x, y, 0.9 - 0.01 * j) for j, (x, y) in enumerate(targets)]
        results.append(_result(f"f{i}", dets, targets))
    return results


def test_perfect_detector_ci_is_one():
    results = _perfect()
    recall, _ = recall_at_fppi(results, 3.0, fppi=0.1)
    assert recall == pytest.approx(1.0)
    lo, hi = bootstrap_ci(results, 3.0, fppi=0.1, n=200, seed=0)
    assert lo == pytest.approx(1.0)
    assert hi == pytest.approx(1.0)


def _mixed(n=20):
    results = []
    for i in range(n):
        targets = [(10 + 20 * j, 10) for j in range(5)]
        n_match = 4 if i % 2 == 0 else 3
        dets = [(x, y, 0.9 - 0.01 * j) for j, (x, y) in enumerate(targets[:n_match])]
        if i % 3 == 0:
            dets.append((200, 200, 0.5))
        results.append(_result(f"f{i}", dets, targets))
    return results


def test_bootstrap_ci_contains_point_estimate():
    results = _mixed()
    recall, _ = recall_at_fppi(results, 3.0, fppi=0.1)
    assert recall == pytest.approx(0.7)
    lo, hi = bootstrap_ci(results, 3.0, fppi=0.1, n=300, seed=0)
    assert lo <= recall <= hi
    assert lo < hi


def test_paired_diff_identical_is_zero():
    results = _mixed()
    diff, lo, hi = paired_diff_ci(results, results, 3.0, fppi=0.1, n=200, seed=0)
    assert diff == pytest.approx(0.0)
    assert lo == pytest.approx(0.0)
    assert hi == pytest.approx(0.0)


def test_paired_diff_mismatched_flights_raises():
    a = _mixed(4)
    b = _mixed(4)
    b[0] = _result("other", b[0].detections, b[0].targets)
    with pytest.raises(ValueError):
        paired_diff_ci(a, b, 3.0)
    with pytest.raises(ValueError):
        paired_diff_ci(a, a[:3], 3.0)


def test_bootstrap_speed_800_images():
    rng = np.random.default_rng(0)
    results = []
    for i in range(800):
        targets = rng.uniform(0, 500, size=(10, 2))
        dets = np.column_stack([rng.uniform(0, 500, size=(50, 2)), rng.uniform(0, 1, size=50)])
        results.append(_result(f"f{i}", dets, targets))
    t0 = time.perf_counter()
    lo, hi = bootstrap_ci(results, 5.0, fppi=0.1, n=1000, seed=0)
    elapsed = time.perf_counter() - t0
    assert elapsed < 20.0
    assert lo <= hi


def test_bootstrap_resamples_flights_not_images():
    """Tek ucusun kopyalari yeni bilgi sayilmaz: aralik daralmamali."""

    def image(flight, found):
        det = np.array([[5.0, 5.0, 0.9]]) if found else np.zeros((0, 3))
        return ImageResult(flight, det, np.array([[5.0, 5.0]]), np.array([4.0]), np.zeros((0, 3)))

    one = [image(f"f{i}", i % 2 == 0) for i in range(20)]
    many = [image(f"f{i}", i % 2 == 0) for i in range(20) for _ in range(10)]
    a, b = bootstrap_ci(one, 8.0), bootstrap_ci(many, 8.0)
    assert abs((a[1] - a[0]) - (b[1] - b[0])) < 0.05
