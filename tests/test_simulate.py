from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from conftest import P_TRUE, SITE

from gokgoz.camera import project
from gokgoz.geo import apparent_direction
from gokgoz.simulate import (
    DetectorRates,
    SimConfig,
    load_flights,
    observe,
    observe_frames,
    pointing_error,
    wingspan,
)

CLEAN = SimConfig(
    sigma_px=0.0, centroid_frac=0.0, latency=(0.0, 0.0), adsb_sigma_m=0.0, adsb_white_m=0.0,
    p_detect_track=1.0, false_tracks_per_hour=0.0, decimate=1,
)  # fmt: skip


def run(flights, cfg, tau=0.0, seed=0):
    return observe(flights, P_TRUE, tau, 900, 1800, SITE, cfg, np.random.default_rng(seed))


def test_clean_pixels_match_projection_and_tau_sign(flights):
    obs = run(flights, CLEAN, tau=1.5)
    assert len(obs.tracks) >= 10
    by = {f.icao: f for f in flights}
    for trk in obs.tracks:
        pos = by[obs.truth[trk.id]].at(trk.t + 1.5)[0]
        px, _ = project(P_TRUE, apparent_direction(pos, SITE.h))
        np.testing.assert_allclose(trk.px, px, atol=1e-6)


def test_same_seed_same_result(flights):
    a, b = run(flights, SimConfig(), seed=4), run(flights, SimConfig(), seed=4)
    assert len(a.tracks) == len(b.tracks)
    for x, y in zip(a.tracks, b.tracks, strict=True):
        np.testing.assert_array_equal(x.px, y.px)


def test_latency_direction(flights):
    obs = run(flights, replace(CLEAN, latency=(0.3, 0.3)))
    true, rep = flights[0], obs.reported[0]
    np.testing.assert_allclose(rep.at([1000.0])[0], true.at([999.7])[0], atol=1e-6)


def test_spoofed_flight_keeps_claiming_small_sigma(flights):
    obs = run(flights, replace(CLEAN, spoof_frac=1.0))
    for true, rep in zip(flights, obs.reported, strict=True):
        assert np.linalg.norm(rep.enu[0] - true.enu[0]) >= 999
        assert rep.sigma_m.max() <= 1.0


def test_false_tracks_have_no_truth(flights):
    obs = run(flights, replace(CLEAN, false_tracks_per_hour=60, sigma_px=0.5))
    assert sum(v is None for v in obs.truth.values()) >= 3


def test_pointing_error():
    assert pointing_error(P_TRUE, P_TRUE, 3840, 2160).max() < 1e-12
    q = P_TRUE.copy()
    q[1] += 1e-3
    assert np.median(pointing_error(q, P_TRUE, 3840, 2160)) == pytest.approx(1e-3, rel=0.1)


def test_load_flights_cleans(tmp_path):
    n = 12
    t = np.arange(n) * 10.0
    base = {
        "t": t, "tip": "A321", "lat": 40.0 + t * 0.0009 * 2, "lon": 33.0, "yerde": False,
        "alt_baro_m": 9000.0, "alt_geom_m": 9100.0, "hiz_mps": 200.0, "iz_deg": 0.0,
    }  # fmt: skip
    a = pd.DataFrame({**base, "hex": "aaa"})
    a.loc[5, "lat"] += 0.2
    b = pd.DataFrame({**base, "hex": "bbb", "alt_geom_m": np.nan})
    b.loc[:2, "yerde"] = True
    c = pd.DataFrame({**base, "hex": "ccc"}).iloc[:3]
    path = tmp_path / "x.parquet"
    pd.concat([a, b, c]).to_parquet(path)
    got = {f.icao: f for f in load_flights(path, SITE)}
    assert set(got) == {"aaa_0", "bbb_0"}
    assert len(got["aaa_0"].t) == n - 1 and len(got["bbb_0"].t) == n - 3
    assert got["aaa_0"].wingspan_m == wingspan("A321") == 35.8


def run_frames(flights, recall, false_per_frame=0.0, cluster_s=0.0, seed=0, tau=0.0):
    rates = DetectorRates((8.0, 16.0), recall, false_per_frame, cluster_s)
    cfg = replace(CLEAN, dt=1.0)
    r = np.random.default_rng(seed)
    return observe_frames(flights, P_TRUE, tau, 900, 1800, SITE, cfg, rates, r)


def test_recall_by_size():
    r = DetectorRates((8.0, 16.0), (0.1, 0.5, 0.9), 0.0)
    got = r.probability([4, 7.9, 8, 15.9, 16, 80])
    np.testing.assert_allclose(got, [0.1, 0.1, 0.5, 0.5, 0.9, 0.9])


def test_perfect_detector_gives_true_tracks(flights):
    obs = run_frames(flights, (1.0, 1.0, 1.0), tau=1.5)
    assert len(set(obs.truth.values()) - {None}) >= 10
    by = {f.icao: f for f in flights}
    for trk in obs.tracks:
        if obs.truth[trk.id] is None:
            continue
        pos = by[obs.truth[trk.id]].at(trk.t + 1.5)[0]
        px, _ = project(P_TRUE, apparent_direction(pos, SITE.h))
        assert np.median(np.linalg.norm(trk.px - px, axis=1)) < 1e-3


def test_blind_detector_sees_passes_but_makes_no_track(flights):
    obs = run_frames(flights, (0.0, 0.0, 0.0))
    assert len(obs.passes) >= 10 and not obs.tracks


def test_weak_detector_loses_aircraft(flights):
    full = run_frames(flights, (1.0, 1.0, 1.0))
    weak = run_frames(flights, (0.1, 0.1, 0.1))
    assert len(weak.tracks) < len(full.tracks) / 2


def test_clustered_detection_keeps_whole_stretches(flights):
    """Ayni ortalama oranla kumeli tespit, bagimsiz tespitten cok iz birakir."""
    alone = sum(len(run_frames(flights, (0.15,) * 3, seed=i).tracks) for i in range(5))
    grouped = sum(len(run_frames(flights, (0.15,) * 3, 0.0, 30.0, i).tracks) for i in range(5))
    assert grouped > alone


def test_false_detections_have_no_truth(flights):
    obs = run_frames(flights, (0.0, 0.0, 0.0), false_per_frame=3.0)
    assert all(v is None for v in obs.truth.values())
