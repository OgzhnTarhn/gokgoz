"""gokgoz.field: tespitlerden guven kararina."""

import json

import numpy as np

from gokgoz.adsb import Trajectory
from gokgoz.camera import in_image, project
from gokgoz.field import detect_frames, process
from gokgoz.geo import apparent_direction
from gokgoz.simulate import pointing_error

P = np.array([0.05, 0.5, 0.01, 3014.0, 1920.0, 1080.0, -0.02, 0.0])
T0, TAU = 1.7e9, 0.4


def scene(n_flights=8, seconds=2400):
    r = np.random.default_rng(5)
    flights, frames = [], [[] for _ in range(seconds)]
    s = np.arange(seconds, dtype=float)
    for i in range(n_flights):
        az, el = P[0] + r.uniform(-0.2, 0.2), P[1] + r.uniform(-0.12, 0.12)
        height = r.uniform(6e3, 11e3)
        mid = np.array([np.sin(az), np.cos(az), np.tan(el)]) * height / np.tan(el)
        head = r.uniform(0, 2 * np.pi)
        vel = 220 * np.array([np.sin(head), np.cos(head), 0.0])
        when = 150 + i * (seconds - 300) / n_flights
        t = np.arange(-300.0, 301.0, 10.0)
        flights.append(
            Trajectory(T0 + when + t, mid + t[:, None] * vel, np.tile(vel, (len(t), 1)),
                       np.full(len(t), 30.0), f"F{i}")
        )  # fmt: skip
        pos = mid + (s + TAU - when)[:, None] * vel
        px, seen = project(P, apparent_direction(pos, 900.0))
        seen &= in_image(px, 3840, 2160, 5) & (np.abs(s + TAU - when) < 295)
        for k in np.flatnonzero(seen):
            frames[k].append([*(px[k] + r.normal(0, 0.7, 2)), 0.9])
    for f in frames:
        f.extend([r.uniform(0, 3840), r.uniform(0, 2160), 0.4] for _ in range(2))
    return flights, [(float(k), np.array(f)) for k, f in enumerate(frames)]


def test_process_gives_trusted_calibration():
    flights, det = scene()
    d = np.pi / 180
    hfov = 2 * np.arctan(1920 / 3014)
    r = process(det, T0, 3840, 2160, P[0] + 5 * d, P[1] - 2 * d, hfov, flights, 900.0)
    assert r.trusted and len(r.calibration.used) >= 3
    assert np.median(pointing_error(r.calibration.p, P, 3840, 2160)) < 2.5e-3
    text = json.dumps(r.report())
    assert not any(k in text for k in ("lat", "lon", "konum"))


def test_empty_recording_is_not_trusted():
    r = process([], T0, 3840, 2160, 0.0, 0.5, 1.1, [], 900.0)
    assert not r.trusted
    assert "daha uzun" in r.report()["karar"]


def test_detect_frames_uses_score_and_mask():
    mask = np.ones((100, 100), bool)
    mask[50:] = False
    det = np.array([[10, 10, 0.9], [10, 80, 0.9], [20, 20, 0.1]])
    out = detect_frames([(0.0, np.zeros((100, 100), np.uint8))], lambda g: det, mask)
    assert out[0][1].tolist() == [[10, 10, 0.9]]
