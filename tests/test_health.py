import numpy as np
import pytest
from conftest import P_TRUE, SITE
from test_calibrate import NOISY, prior, scene

from gokgoz.calibrate import Calibration, refine
from gokgoz.camera import project, rotation, unproject
from gokgoz.health import FlightOffset, HealthMonitor, _rotation_design, flight_offset

DEG = np.pi / 180
CAL = Calibration(P_TRUE, 0.0, np.diag([1e-4, 1e-4, 1e-4, 0, 0, 0, 0, 0, 1e-2]) ** 2)


def offsets(n, seed, theta=(0, 0, 0), sigma=1e-3):
    rng = np.random.default_rng(seed)
    d = unproject(P_TRUE, rng.uniform([200, 200], [3600, 1900], (n, 2)))
    y = _rotation_design(d) @ np.asarray(theta, float) + rng.normal(0, sigma, (n, 2))
    return [FlightOffset(float(i), str(i), d[i], y[i], np.eye(2) * sigma**2) for i in range(n)]


def test_healthy_camera_stays_quiet():
    mon = HealthMonitor(CAL)
    assert mon.state.status == "no_data"
    seen = {mon.update(o).status for o in offsets(200, 0)}
    assert "shifted" not in seen


@pytest.mark.parametrize("seed", range(5))
def test_half_degree_yaw_shift_is_found_quickly(seed):
    mon = HealthMonitor(CAL)
    for o in offsets(20, seed):
        mon.update(o)
    # Kamera saat yonunde (dogu) 0,5 derece donuyor: ENU'da -yukari ekseni.
    states = [mon.update(o) for o in offsets(5, seed + 100, theta=(0, 0, -0.5 * DEG))]
    assert states[-1].status == "shifted"
    assert states[-1].shift_vec[2] == pytest.approx(-0.5 * DEG, rel=0.35)


def test_spoofed_flights_do_not_alarm():
    mon = HealthMonitor(CAL)
    items = offsets(60, 3)
    for i in (10, 11, 30, 45):
        items[i].offset = np.array([10 * DEG, -3 * DEG * (-1) ** i])
    assert all(mon.update(o).status != "shifted" for o in items)


def test_alarm_latches_until_reset_and_staleness():
    mon = HealthMonitor(CAL)
    for o in offsets(6, 1, theta=(0.02, 0, 0)):
        mon.update(o)
    for o in offsets(30, 2):
        mon.update(o)
    assert mon.state.status == "shifted" and mon.status_at(1e9) == "shifted"
    mon.reset(CAL)
    assert mon.state.status == "no_data"
    for o in offsets(5, 2):
        mon.update(o)
    assert mon.status_at(10) == "ok"
    assert mon.status_at(10 + 7 * 3600) == "no_data"


def test_design_matches_a_rotated_camera():
    """Sapma isareti: donmus kameranin pikseli eski kalibrasyonla okunur."""
    moved = P_TRUE.copy()
    moved[0] += 0.2 * DEG
    moved[1] += 0.1 * DEG
    d = unproject(P_TRUE, np.array([[1000.0, 700.0], [3000.0, 1500.0]]))
    px, _ = project(moved, d)
    seen = unproject(P_TRUE, px)
    rot = rotation(moved).T @ rotation(P_TRUE)
    theta = 0.5 * np.array([rot[2, 1] - rot[1, 2], rot[0, 2] - rot[2, 0], rot[1, 0] - rot[0, 1]])
    from gokgoz.calibrate import tangent_basis

    ce, el = tangent_basis(d)
    got = np.column_stack([((seen - d) * ce).sum(1), ((seen - d) * el).sum(1)])
    np.testing.assert_allclose(_rotation_design(d) @ theta, got, atol=2e-5)


def test_flight_offsets_from_noisy_scene_are_calibrated(flights):
    m2 = []
    for seed in range(12):
        _, pairs = scene(flights, NOISY, seed=seed)
        cal = refine(pairs, prior(), site_h=SITE.h)
        _, fresh = scene(flights, NOISY, seed=seed + 50)
        for trk, tr in fresh:
            o = flight_offset(trk, tr, cal, site_h=SITE.h)
            m2.append(o.offset @ np.linalg.solve(o.cov, o.offset))
    assert 0.8 < np.mean(m2) < 3.0
