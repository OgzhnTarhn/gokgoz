"""Tests for gokgoz.tracker: angular EKF multi-target tracker."""

import numpy as np
import pytest

from gokgoz.camera import project, rotation
from gokgoz.geo import azel_to_unit, enu_to_azel
from gokgoz.tracker import Tracker, TrackerConfig, measurement, nees

P0 = np.array([0.0, 0.0, 0.0, 3000.0, 1920.0, 1080.0, 0.0, 0.0])
P1 = np.array([0.0, 0.0, 0.0, 3000.0, 1920.0, 1080.0, 0.05, -0.02])
P2 = np.array([0.4, 0.15, -0.2, 2500.0, 1920.0, 1080.0, -0.08, 0.02])
DT = 0.1


def azel_of(p, az, el):
    px, ok = project(p, azel_to_unit(az, el)[None, :])
    assert bool(ok[0])
    return px[0]


def test_measurement_jacobian_matches_central_differences():
    offsets = [(-0.3, -0.2), (0.0, 0.0), (0.25, 0.15), (0.4, -0.1), (-0.15, 0.35)]
    eps = 1e-6
    for p in (P0, P1, P2):
        az0, el0, _ = enu_to_azel(rotation(p).T @ np.array([0.0, 0.0, 1.0]))
        for daz, del_ in offsets:
            az, el = float(az0) + daz, float(el0) + del_
            z, H = measurement(p, az, el)
            np.testing.assert_allclose(z, azel_of(p, az, el), rtol=1e-12, atol=1e-9)
            assert H.shape == (2, 4)
            np.testing.assert_allclose(H[:, 2:], 0.0, atol=1e-12)
            d_az = (azel_of(p, az + eps, el) - azel_of(p, az - eps, el)) / (2.0 * eps)
            d_el = (azel_of(p, az, el + eps) - azel_of(p, az, el - eps)) / (2.0 * eps)
            fd = np.column_stack([d_az, d_el])
            np.testing.assert_allclose(H[:, :2], fd, rtol=1e-5, atol=1e-6)


def truth_sequence(rng, x0, q_acc, n, dt=DT):
    F = np.eye(4)
    F[0, 2] = F[1, 3] = dt
    q1 = q_acc * np.array([[dt**3 / 3.0, dt**2 / 2.0], [dt**2 / 2.0, dt]])
    xs = [np.array(x0, dtype=float)]
    for _ in range(n - 1):
        Q = np.zeros((4, 4))
        Q[np.ix_([0, 2], [0, 2])] = q1 / np.cos(xs[-1][1]) ** 2
        Q[np.ix_([1, 3], [1, 3])] = q1
        xs.append(F @ xs[-1] + rng.multivariate_normal(np.zeros(4), Q))
    return xs


def run_single(rng, cfg, x0, n):
    xs = truth_sequence(rng, x0, cfg.q_acc, n)
    tr, tracks = Tracker(P0, cfg), []
    for k, x in enumerate(xs):
        px, ok = project(P0, azel_to_unit(x[0], x[1])[None, :])
        assert bool(ok[0])
        tracks = tr.step(k * DT, (px + rng.normal(0.0, cfg.sigma_px, 2))[None, :])
    return xs, tracks


def test_single_target_position_error():
    cfg = TrackerConfig()
    assert (cfg.q_acc, cfg.sigma_px, cfg.gate, cfg.confirm_hits, cfg.confirm_window) == (
        2e-8,
        1.0,
        13.8,
        3,
        5,
    )
    assert (cfg.max_coast_s, cfg.init_rate_sigma, cfg.init_max_rate) == (3.0, 0.02, 0.05)
    xs, tracks = run_single(np.random.default_rng(12345), cfg, [0.0, 0.3, 0.01, 0.0], 50)
    assert len(tracks) == 1
    err = tracks[0].x[:2] - xs[-1][:2]
    err[0] = (err[0] + np.pi) % (2.0 * np.pi) - np.pi
    assert np.hypot(err[0], err[1]) < 0.5e-3


def test_single_target_nees_consistency():
    cfg = TrackerConfig()
    rng = np.random.default_rng(2024)
    vals = []
    for _ in range(40):
        xs, tracks = run_single(rng, cfg, [0.0, 0.3, 0.01, 0.0], 50)
        assert len(tracks) == 1
        vals.append(nees(tracks[0], xs[-1]))
    assert 0.7 < float(np.mean(vals)) / 4.0 < 1.3


def test_crossing_targets_keep_ids():
    tr, n, ids = Tracker(P0, TrackerConfig()), 60, {}
    for k in range(n):
        t = k * DT
        xa = np.array([-0.02 + 0.01 * t, 0.3])
        xb = np.array([0.0, 0.285 + 0.01 * t])
        tracks = tr.step(t, np.vstack([azel_of(P0, *xa), azel_of(P0, *xb)]))
        if k == 2:
            assert len(tracks) == 2
            for trk in tracks:
                da = abs((trk.x[0] - xa[0] + np.pi) % (2.0 * np.pi) - np.pi)
                db = abs((trk.x[0] - xb[0] + np.pi) % (2.0 * np.pi) - np.pi)
                ids["a" if da < db else "b"] = trk.id
    assert len(tracks) == 2 and {trk.id for trk in tracks} == {ids["a"], ids["b"]}
    by_id = {trk.id: trk for trk in tracks}
    assert np.hypot(*(by_id[ids["a"]].x[:2] - xa)) < 2e-3
    assert np.hypot(*(by_id[ids["b"]].x[:2] - xb)) < 2e-3


def test_gap_2s_bridged_and_4s_new_id():
    for gap_frames, same in ((19, True), (39, False)):
        tr = Tracker(P0, TrackerConfig())
        tracks = []
        for k in range(11):
            tracks = tr.step(k * DT, azel_of(P0, 0.01 * k * DT, 0.3)[None, :])
        last_id = tracks[0].id
        for k in range(11, 11 + gap_frames):
            tracks = tr.step(k * DT, np.empty((0, 2)))
        assert (len(tracks) == 1 and tracks[0].id == last_id) if same else tracks == []
        for k in range(11 + gap_frames, 14 + gap_frames):
            tracks = tr.step(k * DT, azel_of(P0, 0.01 * k * DT, 0.3)[None, :])
        assert len(tracks) == 1 and (tracks[0].id == last_id) == same


def test_confirmation_needs_three_hits():
    tr, z = Tracker(P0, TrackerConfig()), azel_of(P0, 0.0, 0.3)[None, :]
    assert tr.step(0.0, z) == []
    assert tr.step(0.1, z) == []
    tracks = tr.step(0.2, z)
    assert len(tracks) == 1
    assert tracks[0].status == "confirmed"
    assert tracks[0].hits == 3


def test_clutter_does_not_confirm_many_false_tracks():
    tr, rng, confirmed_ids = Tracker(P0, TrackerConfig()), np.random.default_rng(777), set()
    for k in range(100):
        det = np.column_stack([rng.uniform(0.0, 3840.0, 3), rng.uniform(0.0, 2160.0, 3)])
        for trk in tr.step(k * DT, det):
            confirmed_ids.add(trk.id)
    assert len(confirmed_ids) <= 2


def test_azimuth_wrap_through_north():
    tr, n = Tracker(P0, TrackerConfig()), 40
    for k in range(n):
        t = k * DT
        tracks = tr.step(t, azel_of(P0, -0.02 + 0.01 * t, 0.3)[None, :])
    assert len(tracks) == 1
    trk = tracks[0]
    assert 0.0 <= trk.x[0] < 2.0 * np.pi
    az_true = -0.02 + 0.01 * (n - 1) * DT
    err = (trk.x[0] - az_true + np.pi) % (2.0 * np.pi) - np.pi
    assert abs(err) < 1e-3
    assert abs(trk.x[2] - 0.01) < 5e-3
    true_state = np.array([az_true, 0.3, 0.01, 0.0])
    assert nees(trk, true_state) == pytest.approx(nees(trk, true_state + [2 * np.pi, 0, 0, 0]))


def test_non_increasing_time_raises():
    tr, z = Tracker(P0, TrackerConfig()), azel_of(P0, 0.0, 0.3)[None, :]
    tr.step(1.0, z)
    with pytest.raises(ValueError):
        tr.step(1.0, z)
    with pytest.raises(ValueError):
        tr.step(0.9, z)


def test_measurement_behind_camera_is_nan():
    z, H = measurement(P0, np.pi, 0.0)  # kamera kuzeye bakar, yon guney
    assert np.isnan(z).all() and np.isnan(H).all()
