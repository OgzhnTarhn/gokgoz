"""Tests for gokgoz.identify: ADS-B aircraft identification of tracked objects."""

import dataclasses
from types import SimpleNamespace

import numpy as np

from gokgoz.geo import apparent_direction, enu_to_azel
from gokgoz.identify import Identifier, Identity

GATE = 13.8
MIN_UPDATES = 5
STALE_S = 10.0


def _azel(enu):
    az, el, _ = enu_to_azel(apparent_direction(np.asarray(enu, dtype=float)))
    return float(az), float(el)


def _track(track_id, az, el, az_rate=0.0, el_rate=0.0):
    x = np.array([az, el, az_rate, el_rate], dtype=float)
    P = np.diag([1e-8, 1e-8, 1e-6, 1e-6])
    return SimpleNamespace(id=track_id, x=x, P=P)


def _aircraft(icao, enu, vel=(0.0, 0.0, 0.0), sigma_m=30.0):
    return {
        "icao": icao,
        "enu": np.asarray(enu, dtype=float),
        "vel": np.asarray(vel, dtype=float),
        "sigma_m": sigma_m,
    }


def test_identity_dataclass_fields():
    assert dataclasses.is_dataclass(Identity)
    names = {f.name for f in dataclasses.fields(Identity)}
    assert {"status", "icao", "distance", "updates"} <= names


def test_matching_aircraft_becomes_known_after_min_updates():
    ident = Identifier()
    enu = np.array([0.0, 10000.0, 1000.0])
    az, el = _azel(enu)
    track = _track("T1", az, el)
    aircraft = [_aircraft("ABC123", enu)]
    for k in range(1, MIN_UPDATES):
        t = 100.0 + k
        out = ident.update(t, [track], aircraft, adsb_time=t - 9.0)
        assert out["T1"].status == "pending"
        assert out["T1"].icao is None
        assert out["T1"].updates == k
    t = 100.0 + MIN_UPDATES
    out = ident.update(t, [track], aircraft, adsb_time=t - 9.0)
    result = out["T1"]
    assert result.status == "known"
    assert result.icao == "ABC123"
    assert 0.0 <= result.distance < GATE
    assert result.updates == MIN_UPDATES


def test_object_without_aircraft_is_unknown_not_dropped():
    ident = Identifier()
    enu = np.array([0.0, 10000.0, 1000.0])
    az, el = _azel(enu)
    track = _track("T1", az, el)
    for k in range(1, MIN_UPDATES + 1):
        out = ident.update(float(k), [track], [], adsb_time=float(k))
        assert "T1" in out
    assert out["T1"].status == "unknown"
    assert out["T1"].icao is None
    assert out["T1"].updates == MIN_UPDATES


def test_stale_or_missing_adsb_gives_no_adsb_for_all():
    enu = np.array([0.0, 10000.0, 1000.0])
    az, el = _azel(enu)
    tracks = [_track("T1", az, el), _track("T2", az + 0.5, el - 0.1)]
    aircraft = [_aircraft("ABC123", enu)]
    for adsb_time in (None, 0.0):
        ident = Identifier()
        for k in range(1, MIN_UPDATES + 2):
            t = 100.0 + k
            out = ident.update(t, tracks, aircraft, adsb_time=adsb_time)
            assert set(out) == {"T1", "T2"}
            for result in out.values():
                assert result.status == "no_adsb"
                assert result.icao is None


def test_two_aircraft_same_direction_gives_no_known():
    ident = Identifier()
    enu_a = np.array([0.0, 10000.0, 1000.0])
    az_a, el_a = _azel(enu_a)
    enu_b = np.array([np.sin(0.002) * 10000.0, np.cos(0.002) * 10000.0, 1000.0])
    track = _track("T1", az_a + 0.001, el_a)
    aircraft = [_aircraft("AAA", enu_a), _aircraft("BBB", enu_b)]
    for k in range(1, MIN_UPDATES + 1):
        out = ident.update(float(k), [track], aircraft, adsb_time=float(k))
    result = out["T1"]
    assert result.status == "ambiguous"
    assert result.icao is None


def test_latency_on_fast_close_aircraft_still_matched():
    ident = Identifier()
    enu = np.array([0.0, 1000.0, 0.0])
    az, el = _azel(enu)
    track = _track("T1", az + 0.3, el, az_rate=0.3, el_rate=0.0)
    aircraft = [_aircraft("FAST", enu, vel=(300.0, 0.0, 0.0))]
    for k in range(1, MIN_UPDATES + 1):
        out = ident.update(float(k), [track], aircraft, adsb_time=float(k))
    assert out["T1"].status == "known"
    assert out["T1"].icao == "FAST"


def test_aircraft_assigned_to_only_one_track():
    ident = Identifier()
    enu = np.array([0.0, 10000.0, 1000.0])
    az, el = _azel(enu)
    worse = _track("WORSE", az + 0.008, el)
    best = _track("BEST", az, el)
    aircraft = [_aircraft("ABC123", enu)]
    for k in range(1, MIN_UPDATES + 1):
        out = ident.update(float(k), [worse, best], aircraft, adsb_time=float(k))
    assert out["BEST"].status == "known"
    assert out["BEST"].icao == "ABC123"
    assert out["WORSE"].status == "ambiguous"
    assert out["WORSE"].icao is None
    assert sum(r.status == "known" for r in out.values()) == 1


def test_track_leaving_gate_stops_being_known():
    ident = Identifier()
    enu = np.array([0.0, 10000.0, 1000.0])
    az, el = _azel(enu)
    aircraft = [_aircraft("ABC123", enu)]
    track = _track("T1", az, el)
    for k in range(1, MIN_UPDATES + 1):
        out = ident.update(float(k), [track], aircraft, adsb_time=float(k))
    assert out["T1"].status == "known"
    far = _track("T1", az + 0.5, el)
    for k in range(MIN_UPDATES + 1, MIN_UPDATES + 4):
        out = ident.update(float(k), [far], aircraft, adsb_time=float(k))
    assert out["T1"].status == "unknown"
    assert out["T1"].icao is None


def test_dead_tracks_are_forgotten():
    ident = Identifier()
    aircraft = [_aircraft("ABC123", [0.0, 10000.0, 1000.0])]
    for k in range(50):
        ident.update(float(k), [_track(k, 0.0, 0.1)], aircraft, adsb_time=float(k))
    assert len(ident._updates) == 1 and len(ident._avg) == 1


def test_no_unknown_claim_while_camera_is_shifted():
    ident = Identifier()
    far = _aircraft("abc123", [0.0, 10000.0, 1000.0])
    track = _track(1, 1.0, 0.5)
    for k in range(MIN_UPDATES):
        good = ident.update(k * 1.0, [track], [far], k * 1.0)
    assert good[1].status == "unknown"
    bad = ident.update(9.0, [track], [far], 9.0, calibrated=False)
    assert bad[1].status == "unverified"
