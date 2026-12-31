"""gokgoz.weaklink: seyrek tespitten iz, gurultuden iz degil."""

import numpy as np
import pytest

from gokgoz.pixtrack import build_tracks
from gokgoz.weaklink import link_weak

W, H = 3840, 2160


def path(t):
    """Hafif kavisli, saniyede yaklasik 9 piksel giden uzak ucak."""
    return np.stack([600 + 8.0 * t, 500 + 4.0 * t - 0.004 * t**2], axis=-1)


def make(seed, n=240, recall=0.15, false=1.0, where=path):
    r = np.random.default_rng(seed)
    out = []
    for k in range(n):
        d = [[*r.uniform([0, 0], [W, H]), 0.4] for _ in range(r.poisson(false))]
        if where is not None and r.random() < recall:
            d.append([*(where(np.float64(k)) + r.normal(0, 1.0, 2)), 0.4])
        out.append((float(k), np.array(d, dtype=float).reshape(-1, 3)))
    return out


def follows(track):
    return np.mean(np.linalg.norm(track.px - path(track.t), axis=1) < 6) > 0.9


def test_finds_aircraft_the_usual_tracker_misses():
    runs = [make(s) for s in range(6)]
    new = sum(any(follows(t) for t in link_weak(f, W, H)) for f in runs)
    old = sum(any(follows(t) for t in build_tracks(f, W, H)) for f in runs)
    assert new >= 5 and old <= 2


def test_noise_alone_makes_no_track():
    assert sum(len(link_weak(make(s, false=2.0, where=None), W, H)) for s in range(4)) == 0


def test_static_point_is_not_a_track():
    f = make(1, recall=0.5, where=lambda t: np.array([700.0, 900.0]))
    assert link_weak(f, W, H) == []


def test_two_dense_crossing_aircraft_stay_apart():
    r = np.random.default_rng(2)
    a = lambda t: np.array([300 + 8.0 * t, 400 + 3.0 * t])  # noqa: E731
    b = lambda t: np.array([1700 - 10.0 * t, 500 + 2.0 * t])  # noqa: E731
    frames = [
        (float(k), np.array([[*(p(k) + r.normal(0, 0.7, 2)), 0.9] for p in (a, b)]))
        for k in range(120)
    ]
    tracks = link_weak(frames, W, H)
    assert [t.id for t in tracks] == ["V0001", "V0002"]
    for t in tracks:
        err = min(
            np.median(np.linalg.norm(t.px - np.array([p(k) for k in t.t]), axis=1)) for p in (a, b)
        )
        assert len(t.t) >= 100 and err < 3


def test_times_increase_and_points_come_from_the_input():
    frames = make(3, recall=0.4)
    given = {(t, x, y) for t, d in frames for x, y, _ in d}
    tracks = link_weak(frames, W, H)
    assert tracks
    for t in tracks:
        assert (np.diff(t.t) > 0).all()
        assert {(a, x, y) for a, (x, y) in zip(t.t, t.px, strict=True)} <= given


@pytest.mark.parametrize("frames", [[], [(0.0, np.zeros((0, 3)))], [(0.0, np.ones((1, 3)))]])
def test_almost_empty_recordings(frames):
    assert link_weak(frames, W, H) == []
