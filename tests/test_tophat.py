"""Tests for gokgoz.tophat: classical top-hat blob detector."""

import numpy as np
import pytest

from gokgoz.tophat import tophat_detect

H, W = 128, 128


def add_blob(img, cx, cy, amp, size=4):
    """Add a square blob centred at pixel coordinate (cx, cy) (pixel centre = +0.5)."""
    x0 = int(round(cx - size / 2))
    y0 = int(round(cy - size / 2))
    patch = img[y0 : y0 + size, x0 : x0 + size].astype(np.float32) + amp
    img[y0 : y0 + size, x0 : x0 + size] = np.clip(patch, 0, 255).astype(img.dtype)


def make_scene(blobs=(), seed=0, noise=3.0):
    """Smooth gradient background + Gaussian noise + (cx, cy, amplitude) blobs."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = 100.0 + 20.0 * (xx / (W - 1)) + 10.0 * (yy / (H - 1))
    img = img + rng.normal(0.0, noise, size=(H, W)).astype(np.float32)
    for cx, cy, amp in blobs:
        add_blob(img, cx, cy, amp)
    return np.clip(img, 0, 255).astype(np.uint8)


BRIGHT = (40.0, 40.0, 90.0)
DARK = (90.0, 90.0, -90.0)


def test_bright_and_dark_blobs_are_top_two():
    det = tophat_detect(make_scene([BRIGHT, DARK]))
    assert isinstance(det, np.ndarray)
    assert det.ndim == 2 and det.shape[1] == 3
    assert det.shape[0] >= 2
    # top k by score: scores are sorted descending
    assert np.all(np.diff(det[:, 2]) <= 1e-6)
    top2 = det[:2]
    assert np.all(top2[:, 2] > 0)
    for cx, cy, _ in (BRIGHT, DARK):
        dist = np.hypot(top2[:, 0] - cx, top2[:, 1] - cy)
        assert dist.min() < 1.0
    # the two blobs are two distinct detections
    assert np.hypot(*(top2[0, :2] - top2[1, :2])) > 10.0


def test_empty_noise_scores_much_lower_than_blobs():
    blobs = tophat_detect(make_scene([BRIGHT, DARK]))
    empty = tophat_detect(make_scene([]))
    assert empty.ndim == 2 and empty.shape[1] == 3
    assert empty.shape[0] >= 1
    blob_min = blobs[:2, 2].min()
    empty_max = empty[:, 2].max()
    assert empty_max < 0.5 * blob_min
    assert empty_max < 10.0


def test_k_limit():
    img = make_scene([BRIGHT, DARK])
    assert tophat_detect(img, k=1).shape == (1, 3)
    assert tophat_detect(img, k=2).shape[0] <= 2
    assert tophat_detect(img, k=3).shape[0] <= 3
    assert tophat_detect(img).shape[0] <= 50
    # k=1 keeps the strongest detection
    full = tophat_detect(img)
    one = tophat_detect(img, k=1)
    np.testing.assert_allclose(one[0], full[0], atol=1e-6)


def test_border_blob_does_not_crash():
    img = make_scene([(2.0, 2.0, 90.0), (W - 2.0, H - 2.0, -90.0)])
    det = tophat_detect(img)
    assert det.ndim == 2 and det.shape[1] == 3
    assert det.shape[0] >= 1
    assert np.all(np.isfinite(det))
    dist = np.hypot(det[:, 0] - 2.0, det[:, 1] - 2.0)
    assert dist.min() < 2.5


def test_coordinate_convention_pixel_centre_is_half():
    img = np.full((64, 64), 100, dtype=np.uint8)
    add_blob(img, 30.5, 20.5, 90.0, size=3)
    det = tophat_detect(img)
    assert det.shape[0] >= 1
    x, y, score = det[0]
    assert score > 0
    assert x == pytest.approx(30.5, abs=0.25)
    assert y == pytest.approx(20.5, abs=0.25)


def test_float_input_matches_uint8():
    img = make_scene([BRIGHT, DARK])
    a = tophat_detect(img)
    b = tophat_detect(img.astype(np.float32))
    assert b.shape == a.shape
    np.testing.assert_allclose(b, a, atol=1e-3)
