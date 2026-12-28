"""Tests for gokgoz.adsb: ENU trajectory interpolation and ADS-B helpers."""

import numpy as np
import pytest

from gokgoz.adsb import (
    NACP_EPU_M,
    Trajectory,
    nacp_sigma,
    outlier_mask,
    split_flights,
)


def test_nacp_table_and_sigma():
    assert NACP_EPU_M == {11: 3, 10: 10, 9: 30, 8: 92.6, 7: 185.2, 6: 555.6, 5: 926, 4: 1852}
    nacp = np.array([11, 10, 9, 8, 7, 6, 5, 4, 3, 2, np.nan])
    sigma = nacp_sigma(nacp)
    expected = np.array([3, 10, 30, 92.6, 185.2, 555.6, 926, 1852]) / 2.45
    np.testing.assert_allclose(sigma[:8], expected, rtol=1e-12)
    assert np.all(np.isnan(sigma[8:]))


def test_constant_velocity_interpolation_exact():
    t = np.array([0.0, 10.0, 20.0, 30.0])
    vel = np.tile(np.array([30.0, -20.0, 5.0]), (len(t), 1))
    traj = Trajectory(t, vel * t[:, None], vel)
    tq = np.array([5.0, 12.5, 25.0])
    pos, v, sigma, ok = traj.at(tq)
    assert ok.all()
    np.testing.assert_allclose(pos, vel[0] * tq[:, None], atol=1e-6)
    np.testing.assert_allclose(v, np.tile(vel[0], (len(tq), 1)), atol=1e-6)
    assert np.all(np.isnan(sigma))


def test_constant_turn_interpolation_within_5m():
    speed, omega = 230.0, np.radians(1.5)
    radius = speed / omega
    t = np.arange(0.0, 65.0, 5.0)
    enu = np.column_stack(
        [radius * np.sin(omega * t), radius * (1.0 - np.cos(omega * t)), np.zeros_like(t)]
    )
    vel = np.column_stack([speed * np.cos(omega * t), speed * np.sin(omega * t), np.zeros_like(t)])
    traj = Trajectory(t, enu, vel)
    tq = t[:-1] + 2.5
    pos, _, _, ok = traj.at(tq)
    assert ok.all()
    truth = np.column_stack(
        [radius * np.sin(omega * tq), radius * (1.0 - np.cos(omega * tq)), np.zeros_like(tq)]
    )
    assert np.linalg.norm(pos - truth, axis=1).max() < 5.0


def test_gaps_and_ends():
    t = np.array([0.0, 10.0, 100.0, 110.0])
    vel = np.tile(np.array([10.0, 0.0, 0.0]), (len(t), 1))
    enu = vel * t[:, None]
    traj = Trajectory(t, enu, vel)

    pos, v, sigma, ok = traj.at(np.array([-5.0, 115.0]))
    assert not ok.any()
    assert np.all(np.isnan(pos)) and np.all(np.isnan(v)) and np.all(np.isnan(sigma))

    pos, _, _, ok = traj.at(np.array([50.0]))
    assert not ok[0] and np.all(np.isnan(pos[0]))

    # Exact sample time is ok even next to a big gap.
    pos, _, _, ok = traj.at(np.array([10.0, 100.0]))
    assert ok.all()
    np.testing.assert_allclose(pos, enu[[1, 2]], atol=1e-9)

    # A gap below max_gap is interpolated.
    pos, _, _, ok = traj.at(np.array([50.0]), max_gap=100.0)
    assert ok[0]
    np.testing.assert_allclose(pos[0], [500.0, 0.0, 0.0], atol=1e-6)


def test_sigma_is_larger_of_neighbours():
    t = np.array([0.0, 10.0])
    vel = np.tile(np.array([10.0, 0.0, 0.0]), (2, 1))
    enu = vel * t[:, None]
    _, _, sigma, ok = Trajectory(t, enu, vel, sigma_m=np.array([2.0, 5.0])).at(np.array([5.0]))
    assert ok[0] and sigma[0] == pytest.approx(5.0)
    _, _, sigma, _ = Trajectory(t, enu, vel, sigma_m=np.array([2.0, np.nan])).at(np.array([5.0]))
    assert np.isnan(sigma[0])


def test_duplicates_and_invalid_rows():
    t = np.array([0.0, 5.0, 5.0, 10.0])
    enu = np.array([[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [55.0, 0.0, 0.0], [100.0, 0.0, 0.0]])
    vel = np.tile(np.array([10.0, 0.0, 0.0]), (4, 1))
    pos, _, _, ok = Trajectory(t, enu, vel).at(np.array([5.0]))
    assert ok[0]
    np.testing.assert_allclose(pos[0], [55.0, 0.0, 0.0], atol=1e-9)

    enu_bad = enu.copy()
    enu_bad[1, 0] = np.nan
    pos, _, _, ok = Trajectory(t, enu_bad, vel).at(np.array([5.0]))
    assert ok[0]
    np.testing.assert_allclose(pos[0], [55.0, 0.0, 0.0], atol=1e-9)

    with pytest.raises(ValueError):
        Trajectory(np.array([0.0]), np.zeros((1, 3)), np.zeros((1, 3)))
    with pytest.raises(ValueError):
        Trajectory(
            np.array([0.0, 5.0]),
            np.array([[0.0, 0.0, 0.0], [np.nan, 0.0, 0.0]]),
            np.zeros((2, 3)),
        )


def test_nan_velocity_fallback():
    t = np.array([0.0, 10.0, 20.0])
    enu = np.column_stack([10.0 * t, np.zeros_like(t), np.zeros_like(t)])
    traj = Trajectory(t, enu, np.full((3, 3), np.nan))
    pos, v, _, ok = traj.at(np.array([5.0, 15.0]))
    assert ok.all()
    np.testing.assert_allclose(pos, [[50.0, 0.0, 0.0], [150.0, 0.0, 0.0]], atol=1e-6)
    np.testing.assert_allclose(v, np.tile([10.0, 0.0, 0.0], (2, 1)), atol=1e-6)


def test_outlier_mask_middle_jump():
    t = np.arange(0.0, 21.0, 1.0)
    enu = np.column_stack([100.0 * t, np.zeros_like(t), np.zeros_like(t)])
    enu[10, 0] += 20000.0
    keep = outlier_mask(t, enu)
    assert keep.dtype == bool and keep.shape == (len(t),)
    expected = np.ones(len(t), dtype=bool)
    expected[10] = False
    np.testing.assert_array_equal(keep, expected)


def test_outlier_mask_first_point_jump():
    t = np.arange(0.0, 11.0, 1.0)
    enu = np.column_stack([100.0 * t, np.zeros_like(t), np.zeros_like(t)])
    enu[0, 0] += 20000.0
    keep = outlier_mask(t, enu)
    expected = np.ones(len(t), dtype=bool)
    expected[0] = False
    np.testing.assert_array_equal(keep, expected)


def test_split_flights():
    t = np.array([0.0, 100.0, 200.0, 1200.0, 1300.0, 3000.0])
    idx = split_flights(t)
    np.testing.assert_array_equal(idx, [0, 0, 0, 1, 1, 2])
    assert np.issubdtype(idx.dtype, np.integer)
    # A gap exactly equal to the threshold does not split.
    np.testing.assert_array_equal(split_flights(np.array([0.0, 900.0, 1800.0])), [0, 0, 0])
