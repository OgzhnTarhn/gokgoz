"""Tests for gokgoz.camera: pinhole camera with radial distortion."""

import numpy as np
import pytest

from gokgoz.camera import (
    PARAM_NAMES,
    angular_error,
    focal_from_hfov,
    in_image,
    project,
    rotation,
    unproject,
)

F, CX, CY = 3000.0, 1920.0, 1080.0
NORTH = np.array([0.0, 1.0, 0.0])
EAST = np.array([1.0, 0.0, 0.0])
UP = np.array([0.0, 0.0, 1.0])


def make_p(yaw=0.0, pitch=0.0, roll=0.0, f=F, cx=CX, cy=CY, k1=0.0, k2=0.0):
    return np.array([yaw, pitch, roll, f, cx, cy, k1, k2], dtype=np.float64)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def test_param_names():
    assert isinstance(PARAM_NAMES, tuple)
    assert PARAM_NAMES == ("yaw", "pitch", "roll", "f", "cx", "cy", "k1", "k2")


def test_rotation_orthonormal_det_plus_one():
    rng = np.random.default_rng(42)
    for _ in range(20):
        p = make_p(
            yaw=rng.uniform(-np.pi, np.pi),
            pitch=rng.uniform(-1.2, 1.2),
            roll=rng.uniform(-np.pi, np.pi),
        )
        R = rotation(p)
        assert R.shape == (3, 3)
        np.testing.assert_allclose(R @ R.T, np.eye(3), atol=1e-12)
        np.testing.assert_allclose(R.T @ R, np.eye(3), atol=1e-12)
        assert np.linalg.det(R) == pytest.approx(1.0, abs=1e-12)


def test_rotation_axis_conventions():
    R0 = rotation(make_p())
    # yaw=0, pitch=0, roll=0: right=east, down=-up, forward=north
    np.testing.assert_allclose(R0 @ EAST, [1, 0, 0], atol=1e-12)
    np.testing.assert_allclose(R0 @ UP, [0, -1, 0], atol=1e-12)
    np.testing.assert_allclose(R0 @ NORTH, [0, 0, 1], atol=1e-12)
    # yaw=90 deg: forward = east
    np.testing.assert_allclose(rotation(make_p(yaw=np.pi / 2)) @ EAST, [0, 0, 1], atol=1e-12)


def test_project_north_maps_to_principal_point():
    px, ok = project(make_p(), NORTH[None, :])
    assert ok.shape == (1,) and bool(ok[0])
    np.testing.assert_allclose(px[0], [CX, CY], atol=1e-9)


def test_project_slightly_east_gives_u_gt_cx():
    px, ok = project(make_p(), unit(NORTH + 0.01 * EAST)[None, :])
    assert bool(ok[0])
    assert px[0, 0] > CX
    assert px[0, 1] == pytest.approx(CY, abs=1e-6)


def test_project_slightly_up_gives_v_lt_cy():
    px, ok = project(make_p(), unit(NORTH + 0.01 * UP)[None, :])
    assert bool(ok[0])
    assert px[0, 1] < CY
    assert px[0, 0] == pytest.approx(CX, abs=1e-6)


def test_project_yaw_90_east_maps_to_principal_point():
    px, ok = project(make_p(yaw=np.pi / 2), EAST[None, :])
    assert bool(ok[0])
    np.testing.assert_allclose(px[0], [CX, CY], atol=1e-9)


def test_positive_roll_target_above_appears_left():
    # Camera turned clockwise (seen from behind): a target directly above the
    # optical axis appears to the LEFT of the principal point.
    px, ok = project(make_p(roll=0.1), unit(NORTH + 0.1 * UP)[None, :])
    assert bool(ok[0])
    np.testing.assert_allclose(
        px[0], [CX - F * 0.1 * np.sin(0.1), CY - F * 0.1 * np.cos(0.1)], atol=1e-9
    )


def test_project_behind_camera_is_nan_and_not_ok():
    px, ok = project(make_p(), np.array([[0.0, -1.0, 0.0]]))  # south, behind
    assert not bool(ok[0])
    assert np.all(np.isnan(px[0]))


def test_project_non_monotonic_distortion_is_not_ok():
    # k1=-1, k2=0: derivative 1 + 3*k1*r2 <= 0 for r2 >= 1/3.
    px, ok = project(make_p(k1=-1.0, k2=0.0), unit(NORTH + EAST)[None, :])
    assert not bool(ok[0])
    assert np.all(np.isnan(px[0]))


def test_project_unproject_round_trip():
    p = make_p(k1=-0.12, k2=0.03)
    rng = np.random.default_rng(7)
    px = np.column_stack([rng.uniform(0.0, 3840.0, 200), rng.uniform(0.0, 2160.0, 200)])
    dirs = unproject(p, px)
    assert dirs.shape == (200, 3)
    np.testing.assert_allclose(np.linalg.norm(dirs, axis=1), 1.0, atol=1e-12)
    px2, ok = project(p, dirs)
    assert ok.all()
    err = angular_error(dirs, unproject(p, px2))
    assert np.all(err < 1e-9)


def test_unproject_center_is_optical_axis():
    p = make_p(yaw=0.3, pitch=0.2, roll=-0.4, k1=-0.12, k2=0.03)
    d = unproject(p, np.array([[CX, CY]]))
    expected = rotation(p).T @ np.array([0.0, 0.0, 1.0])
    np.testing.assert_allclose(d[0], expected, atol=1e-12)


def test_angular_error_tiny_angle():
    d1 = np.array([1.0, 0.0, 0.0])
    d2 = unit(np.array([1.0, 1e-9, 0.0]))
    assert angular_error(d1, d2) == pytest.approx(1e-9, rel=0.01)


def test_angular_error_known_angles():
    x = np.array([1.0, 0.0, 0.0])
    assert angular_error(x, x) == pytest.approx(0.0, abs=1e-15)
    assert angular_error(x, np.array([0.0, 1.0, 0.0])) == pytest.approx(np.pi / 2, abs=1e-12)
    assert angular_error(x, np.array([-1.0, 0.0, 0.0])) == pytest.approx(np.pi, abs=1e-12)


def test_in_image_nan_safe_and_margin():
    px = np.array(
        [
            [100.0, 100.0],
            [5.0, 5.0],
            [3839.0, 2159.0],
            [np.nan, 100.0],
            [100.0, np.nan],
            [-1.0, 100.0],
            [3840.0, 100.0],
        ]
    )
    mask = in_image(px, 3840, 2160)
    assert mask.dtype == bool
    assert mask.tolist() == [True, True, True, False, False, False, False]
    mask_margin = in_image(px, 3840, 2160, margin=10)
    assert mask_margin.tolist() == [True, False, False, False, False, False, False]


def test_focal_from_hfov():
    assert focal_from_hfov(3840, np.deg2rad(65.0)) == pytest.approx(3013.8, abs=1.0)
