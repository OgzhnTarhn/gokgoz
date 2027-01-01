"""Tests for gokgoz.pixtrack: pixel tracks from uncalibrated detections."""

import numpy as np

from gokgoz.pixtrack import build_tracks

W, H = 3840, 2160


def make_frames(seed, n=120, noise=0.7, miss=0.15, false=3):
    rng = np.random.default_rng(seed)
    frames = []
    truth = []
    for k in range(n):
        t = float(k)
        dets = []
        pts = []
        for x0, y0, vx, vy in ((300.0, 400.0, 8.0, 3.0), (3400.0, 1800.0, -20.0, -5.0)):
            x = x0 + vx * t
            y = y0 + vy * t
            pts.append((x, y))
            if rng.random() >= miss:
                dets.append((x + rng.normal(0, noise), y + rng.normal(0, noise), 0.9))
        for _ in range(false):
            dets.append((rng.uniform(0, W), rng.uniform(0, H), 0.2))
        rng.shuffle(dets)
        frames.append((t, np.array(dets, dtype=float)))
        truth.append(pts)
    return frames, np.array(truth)


def test_two_crossing_aircraft():
    frames, truth = make_frames(7)
    tracks = build_tracks(frames, W, H)
    assert len(tracks) == 2
    assert [trk.id for trk in tracks] == ["V0001", "V0002"]
    for trk in tracks:
        assert len(trk.t) >= 80
        assert trk.px.shape == (len(trk.t), 2)
        # her ornegi en yakin gercek konuma esle
        errs = []
        for t, (x, y) in zip(trk.t, trk.px, strict=True):
            k = int(round(t))
            d = [np.hypot(x - tx, y - ty) for tx, ty in truth[k]]
            errs.append(min(d))
        assert max(errs) < 4.0


def test_static_hot_spot_rejected():
    rng = np.random.default_rng(3)
    frames = []
    for k in range(60):
        dets = [(1000.0 + rng.normal(0, 0.5), 800.0 + rng.normal(0, 0.5), 0.9)]
        frames.append((float(k), np.array(dets)))
    assert build_tracks(frames, W, H) == []


def test_erratic_motion_is_still_rejected():
    rng = np.random.default_rng(2)
    head = np.cumsum(rng.normal(0, 0.35, 200))
    px = [1900, 1000] + np.cumsum(np.column_stack([np.cos(head), np.sin(head)]) * 12, axis=0)
    frames = [(float(k), np.array([[*q, 0.9]])) for k, q in enumerate(px)]
    assert all(len(trk.t) < 60 for trk in build_tracks(frames, W, H))


def test_empty_input():
    assert build_tracks([], W, H) == []
