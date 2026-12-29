from dataclasses import replace

import numpy as np
import pytest
from conftest import P_TRUE, SITE, make_flights
from test_simulate import CLEAN

from gokgoz.calibrate import (
    NuisanceSigma,
    Prior,
    Track,
    associate,
    bootstrap,
    calibrate,
    direction_covariance,
    refine,
    reported_sigma,
    trustworthy,
)
from gokgoz.simulate import SimConfig, observe, pointing_error

DEG = np.pi / 180
NOISY = SimConfig(false_tracks_per_hour=0, p_detect_track=1.0)


def scene(flights, cfg, tau=0.0, seed=0):
    obs = observe(flights, P_TRUE, tau, 900, 1800, SITE, cfg, np.random.default_rng(seed))
    by = {f.icao: f for f in obs.reported}
    return obs, [(t, by[obs.truth[t.id]]) for t in obs.tracks if obs.truth[t.id]]


def prior(dyaw=1.0, dpitch=1.0):
    return Prior.rough(P_TRUE[0] + dyaw * DEG, P_TRUE[1] + dpitch * DEG, 3100, 3840, 2160)


def test_perfect_data_recovers_direction(flights):
    _, pairs = scene(flights, replace(CLEAN, sigma_px=0.0))
    small = NuisanceSigma(0.0, 1e-3, 0.1, 0.1, 1e-2)
    cal = refine(pairs, prior(), small, SITE.h)
    assert cal.converged and not cal.rejected
    assert pointing_error(cal.p, P_TRUE, 3840, 2160).max() < 5e-5
    assert cal.p[3] == pytest.approx(3000, rel=1e-3)


def test_noisy_error_and_covariance_are_consistent(flights):
    centre = np.array([[1920.0, 1080.0]])
    err, nees = [], []
    for seed in range(25):
        _, pairs = scene(flights, NOISY, seed=seed)
        cal = refine(pairs, prior(), site_h=SITE.h)
        err.append(np.median(pointing_error(cal.p, P_TRUE, 3840, 2160)))
        # Merkez pikselin yon hatasi, bildirilen 2x2 kovaryansla olculur; beklenen ortalama 2.
        d = cal_offset(cal.p, centre)
        nees.append(d @ np.linalg.solve(direction_covariance(cal, centre)[0], d))
    assert np.median(err) < 2e-3
    assert 0.8 < np.mean(nees) < 3.5


def cal_offset(p, px):
    from gokgoz.calibrate import tangent_basis
    from gokgoz.camera import unproject

    a, b = unproject(p, px), unproject(P_TRUE, px)
    ce, el = tangent_basis(b)
    return np.array([((a - b) * ce).sum(), ((a - b) * el).sum()])


def test_spoofed_flight_is_rejected(flights):
    _, pairs = scene(flights, NOISY, seed=1)
    bad = pairs[3][1]
    bad.enu[:, 0] += 5000
    cal = refine(pairs, prior(), site_h=SITE.h)
    assert (pairs[3][0].id, bad.icao) in cal.rejected
    assert len(cal.rejected) <= 2
    assert np.median(pointing_error(cal.p, P_TRUE, 3840, 2160)) < 3e-3


def test_clock_offset_recovered_and_degenerate_when_parallel(flights):
    _, pairs = scene(flights, NOISY, tau=1.5)
    varied = refine(pairs, prior(), site_h=SITE.h)
    assert varied.tau == pytest.approx(1.5, abs=0.3)
    _, same = scene(make_flights([1.0] * 14), NOISY, tau=1.5)
    parallel = refine(same, prior(), site_h=SITE.h)
    assert parallel.cov[8, 8] > 2 * varied.cov[8, 8]


def test_fewer_flights_mean_larger_uncertainty(flights):
    _, pairs = scene(flights, NOISY)
    many, few = refine(pairs, prior(), site_h=SITE.h), refine(pairs[:3], prior(), site_h=SITE.h)
    assert few.cov[0, 0] > 2 * many.cov[0, 0]


def test_unknown_association_with_false_tracks(flights):
    cfg = SimConfig(false_tracks_per_hour=16)
    for seed in range(4):
        obs, _ = scene(flights, cfg, tau=0.8, seed=seed)
        cal = calibrate(obs.tracks, obs.reported, prior(12, 5), site_h=SITE.h)
        assert cal is not None and cal.converged
        assert np.median(pointing_error(cal.p, P_TRUE, 3840, 2160)) < 4e-3
        assert all(obs.truth[t] == icao for t, icao in cal.used)


def test_ambiguous_track_is_left_unmatched(flights):
    obs, pairs = scene(flights, replace(CLEAN, sigma_px=0.0))
    twin = replace_icao(pairs[0][1])
    got = associate([pairs[0][0]], [pairs[0][1], twin], P_TRUE, 0.0, 1 * DEG, SITE.h)
    assert got == []
    assert len(associate([pairs[0][0]], obs.reported, P_TRUE, 0.0, 1 * DEG, SITE.h)) == 1


def replace_icao(tr):
    from gokgoz.adsb import Trajectory

    return Trajectory(tr.t, tr.enu + [5.0, 0, 0], tr.vel, tr.sigma_m, "twin")


def test_too_little_data(flights):
    _, pairs = scene(flights, NOISY)
    assert not refine(pairs[:1], prior()).converged
    junk = [Track("x", np.arange(10.0), np.zeros((10, 2)))]
    assert bootstrap(junk, [], prior()) is None


def test_trustworthy_needs_aircraft_and_small_sigma(flights):
    _, pairs = scene(flights, NOISY)
    cal = refine(pairs, prior(), site_h=SITE.h)
    assert trustworthy(cal)
    assert not trustworthy(None)
    assert not trustworthy(replace(cal, converged=False))
    assert not trustworthy(replace(cal, used=cal.used[:2]))
    assert not trustworthy(replace(cal, cov=cal.cov * (3e-3 / reported_sigma(cal)) ** 2))
