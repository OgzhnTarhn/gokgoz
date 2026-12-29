"""Tests for gokgoz.scene: static scenery shift measurement."""

import cv2
import numpy as np

from gokgoz.scene import SceneMonitor, SceneReference, SceneShift, edges

H, W = 480, 640


def make_scene(seed=0, noise=2.0):
    """Blurred random texture in the lower half, smooth sky above."""
    rng = np.random.default_rng(seed)
    img = np.full((H, W), 120.0, dtype=np.float32)
    texture = rng.random((H // 2, W)).astype(np.float32) * 255.0
    texture = cv2.GaussianBlur(texture, (0, 0), 2.0)
    img[H // 2 :] = texture
    img += rng.normal(0.0, noise, size=(H, W)).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def lower_mask():
    mask = np.zeros((H, W), dtype=bool)
    mask[H // 2 :] = True
    return mask


def shift_image(img, dx, dy, gain=1.0, offset=0.0, seed=1, noise=3.0):
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    out = cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    rng = np.random.default_rng(seed)
    out = out.astype(np.float32) * gain + offset
    out += rng.normal(0.0, noise, size=(H, W)).astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def make_reference(seed=0, n=3):
    mask = lower_mask()
    images = [make_scene(seed + i) for i in range(n)]
    return SceneReference(images, mask)


def test_edges_shape_and_range():
    img = make_scene(0)
    e = edges(img, lower_mask())
    assert e.shape == img.shape and e.dtype == np.float32
    assert e.min() >= 0.0 and e.max() <= 4.0


def test_shift_measured_with_gain_offset_noise():
    ref = make_reference()
    cur = shift_image(make_scene(0), 2.3, -1.4, gain=1.3, offset=20.0)
    s = ref.measure(cur)
    assert isinstance(s, SceneShift)
    assert s.valid
    assert abs(s.dx - 2.3) < 0.25
    assert abs(s.dy + 1.4) < 0.25


def test_unrelated_and_constant_images_invalid():
    ref = make_reference()
    rng = np.random.default_rng(99)
    unrelated = rng.integers(0, 256, size=(H, W), dtype=np.uint8)
    assert not ref.measure(unrelated).valid
    constant = np.full((H, W), 128, dtype=np.uint8)
    s = ref.measure(constant)
    assert not s.valid
    assert np.isnan(s.dx) and np.isnan(s.dy)


def test_moving_clouds_do_not_matter():
    ref = make_reference()
    base = make_scene(0)
    cur = base.copy()
    rng = np.random.default_rng(7)
    clouds = rng.random((H // 2, W)).astype(np.float32) * 255.0
    clouds = cv2.GaussianBlur(clouds, (0, 0), 8.0)
    cur[: H // 2] = np.clip(clouds, 0, 255).astype(np.uint8)
    s = ref.measure(cur)
    assert s.valid
    assert abs(s.dx) < 0.25 and abs(s.dy) < 0.25


def test_monitor_ok_then_shifted():
    ref = make_reference()
    mon = SceneMonitor(ref, limit_px=2.0, need=3, window=5)
    base = make_scene(0)
    for i in range(4):
        st = mon.update(shift_image(base, 0.0, 0.0, seed=10 + i))
        assert st.status == ("unknown" if i < 2 else "ok")
    # single shifted image is not enough
    st = mon.update(shift_image(base, 5.0, 0.0, seed=20))
    assert st.status != "shifted"
    for i in range(2):
        st = mon.update(shift_image(base, 5.0, 0.0, seed=21 + i))
    assert st.status == "shifted"
    mon.reset()
    st = mon.update(shift_image(base, 0.0, 0.0, seed=30))
    assert st.status == "unknown"


def test_rebase_reports_a_lasting_shift_once():
    class Fixed:
        def measure(self, dx):
            return SceneShift(dx, 0.0, 0.1, 9, True)

    mon = SceneMonitor(Fixed(), limit_px=2.0, need=3, window=5)
    assert [mon.update(5.0).status for _ in range(3)][-1] == "shifted"
    mon.rebase()
    assert "shifted" not in [mon.update(5.2).status for _ in range(5)]
    assert "shifted" in [mon.update(0.0).status for _ in range(5)]
