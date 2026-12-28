"""Tests for gokgoz.labels: label error simulation and peak snapping."""

import numpy as np
import pytest

from gokgoz.labels import drop_flights, flight_shift, snap_to_peak

# ---------------------------------------------------------------------------
# flight_shift
# ---------------------------------------------------------------------------


def test_fixed_mode_exact_length_and_one_direction():
    ids = np.array([1, 2, 3, 1, 2, 3])
    mag = 7.5
    shift = flight_shift(ids, mag, "fixed", seed=0)
    assert shift.shape == (len(ids), 2)
    np.testing.assert_allclose(np.linalg.norm(shift, axis=1), mag, rtol=1e-9)
    # same direction for the whole dataset
    np.testing.assert_allclose(shift, np.tile(shift[0], (len(ids), 1)), atol=1e-9)
    # direction is drawn from the seed
    other = flight_shift(ids, mag, "fixed", seed=1)
    assert not np.allclose(shift[0], other[0], atol=1e-3)


def test_random_mode_per_flight_and_exact_length():
    ids = np.array([10, 20, 30, 10, 20, 30])
    mag = 5.0
    shift = flight_shift(ids, mag, "random", seed=3)
    assert shift.shape == (len(ids), 2)
    np.testing.assert_allclose(np.linalg.norm(shift, axis=1), mag, rtol=1e-9)
    # same within a flight
    np.testing.assert_allclose(shift[0], shift[3], atol=1e-12)
    np.testing.assert_allclose(shift[1], shift[4], atol=1e-12)
    np.testing.assert_allclose(shift[2], shift[5], atol=1e-12)
    # different between flights
    for a, b in ((0, 1), (0, 2), (1, 2)):
        assert np.linalg.norm(shift[a] - shift[b]) > 0.5


def test_random_mode_stable_and_order_independent():
    ids = np.array([5, 6, 7, 8])
    mag = 4.0
    a = flight_shift(ids, mag, "random", seed=11)
    b = flight_shift(ids, mag, "random", seed=11)
    np.testing.assert_allclose(a, b, atol=1e-12)
    # permuting the input permutes the output identically
    perm = np.array([2, 0, 3, 1])
    c = flight_shift(ids[perm], mag, "random", seed=11)
    np.testing.assert_allclose(c, a[perm], atol=1e-12)
    # a different seed changes the shifts
    d = flight_shift(ids, mag, "random", seed=12)
    assert not np.allclose(a, d, atol=1e-3)


def test_gauss_mode_rms_and_per_axis_sigma():
    ids = np.arange(4000)
    mag = 10.0
    shift = flight_shift(ids, mag, "gauss", seed=7)
    assert shift.shape == (len(ids), 2)
    rms = np.sqrt(np.mean(np.sum(shift**2, axis=1)))
    assert rms == pytest.approx(mag, rel=0.08)
    sigma = mag / np.sqrt(2.0)
    assert np.std(shift[:, 0]) == pytest.approx(sigma, rel=0.08)
    assert np.std(shift[:, 1]) == pytest.approx(sigma, rel=0.08)
    # per flight: repeated ids get the same shift
    rep = flight_shift(np.array([1, 1, 2, 2]), mag, "gauss", seed=7)
    np.testing.assert_allclose(rep[0], rep[1], atol=1e-12)
    np.testing.assert_allclose(rep[2], rep[3], atol=1e-12)


# ---------------------------------------------------------------------------
# drop_flights
# ---------------------------------------------------------------------------


def test_drop_flights_nested_and_fraction():
    ids = np.arange(2000)
    keep_10 = drop_flights(ids, 0.10, seed=0)
    keep_30 = drop_flights(ids, 0.30, seed=0)
    assert keep_10.dtype == bool and keep_10.shape == (len(ids),)
    assert keep_30.dtype == bool and keep_30.shape == (len(ids),)
    # kept set for a larger fraction is a subset of the smaller one
    assert np.all(keep_10 | ~keep_30)
    # fraction roughly right
    assert keep_10.mean() == pytest.approx(0.90, abs=0.05)
    assert keep_30.mean() == pytest.approx(0.70, abs=0.05)
    # stable for the same seed
    np.testing.assert_array_equal(keep_30, drop_flights(ids, 0.30, seed=0))
    # decided per flight id
    dup = np.array([4, 4, 9, 9, 4])
    k = drop_flights(dup, 0.5, seed=2)
    assert k[0] == k[1] == k[4]
    assert k[2] == k[3]


# ---------------------------------------------------------------------------
# snap_to_peak
# ---------------------------------------------------------------------------


def _blob_scene(seed=0, noise=2.0):
    rng = np.random.default_rng(seed)
    img = 100.0 + rng.normal(0.0, noise, size=(128, 128))
    # 4x4 dark blob, pixel centres 58.5..61.5 -> centre (60.0, 60.0)
    img[58:62, 58:62] -= 80.0
    return img


def test_snap_moves_label_back_to_blob():
    img = _blob_scene(seed=0)
    point = np.array([70.0, 60.0])  # 10 px off
    snapped, contrast = snap_to_peak(img, point, radius_px=15.0)
    assert snapped.shape == (2,)
    assert np.isfinite(snapped).all()
    assert contrast > 0
    assert np.hypot(snapped[0] - 60.0, snapped[1] - 60.0) < 1.0


def test_snap_flat_noise_stays_unchanged():
    point = np.array([64.0, 64.0])
    unchanged = 0
    for seed in range(50):
        rng = np.random.default_rng(seed)
        img = 100.0 + rng.normal(0.0, 3.0, size=(128, 128))
        snapped, _ = snap_to_peak(img, point, radius_px=10.0)
        if np.allclose(snapped, point, atol=1e-9):
            unchanged += 1
    assert unchanged >= 40


def test_snap_near_border():
    rng = np.random.default_rng(1)
    img = 100.0 + rng.normal(0.0, 2.0, size=(128, 128))
    # 4x4 dark blob at the top-left corner, centre (3.0, 3.0)
    img[1:5, 1:5] -= 80.0
    point = np.array([11.0, 3.0])
    snapped, contrast = snap_to_peak(img, point, radius_px=12.0)
    assert snapped.shape == (2,)
    assert np.isfinite(snapped).all()
    assert contrast > 0
    assert np.hypot(snapped[0] - 3.0, snapped[1] - 3.0) < 1.5
