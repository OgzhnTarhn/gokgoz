"""gokgoz.field: tespitlerden guven kararina."""

import json

import cv2
import numpy as np

from gokgoz.adsb import Trajectory
from gokgoz.calibrate import Calibration, Prior
from gokgoz.camera import in_image, project
from gokgoz.field import SceneWatch, detect_frames, held_out_check, process
from gokgoz.geo import apparent_direction
from gokgoz.session import build_session, sky_grid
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
    assert r.trusted
    # Yaklasan ucagin izi goruntude hizlanir; bu egrilik yuzunden atilmamali.
    assert sorted(f for _, f in r.calibration.used) == [f"F{i}" for i in range(8)]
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


def calibrated(moved_at=None, **kw):
    flights, det = scene(**kw)
    hfov = 2 * np.arctan(1920 / 3014)
    r = process(det, T0, 3840, 2160, P[0] + 0.05, P[1] - 0.02, hfov, flights, 900.0, moved_at)
    return flights, det, r


def test_session_for_the_screen():
    flights, det, r = calibrated()
    s = build_session(det, T0, "10:00:05", 3840, 2160, r.calibration, flights, 1.0)
    json.dumps(s, allow_nan=False)
    assert s["benzetim"] is False and len(s["kare"]) == len(det)
    names = {row[9] for k in s["kare"] for row in k["iz"] if row[8] == "known"}
    assert len(names) >= 3 and names <= {f"F{i}" for i in range(8)}
    assert {k["saglik"][0] for k in s["kare"]} == {"no_data"}
    hints = {row[11] for k in s["kare"] for row in k["iz"] if row[8] == "known"}
    assert "duz" in hints and "keskin" not in hints


def test_session_makes_no_claim_after_the_camera_moved():
    flights, det, r = calibrated(moved_at=1860.0)
    assert r.used_until == 1800.0 and r.trusted
    s = build_session(det, T0, "10:00:05", 3840, 2160, r.calibration, flights, 1.0, 1800.0, 5.0)
    late = [k for k in s["kare"] if k["t"] >= 1800]
    assert all(k["saglik"][0] == "shifted" for k in late)
    assert "unknown" not in {row[8] for k in late for row in k["iz"]}
    assert sum(e["tur"] == "saglik" for e in s["olay"]) == 1


def test_grid_across_north():
    grid = sky_grid(P, 3840, 2160)
    az = {g["derece"] for g in grid if g["tur"] == "az"}
    assert {0, 10, 350} <= az and max(az) < 360


def test_scene_watch_finds_a_moved_camera():
    r = np.random.default_rng(3)
    texture = cv2.GaussianBlur(r.normal(0, 1, (480, 640)).astype(np.float32), (0, 0), 3)
    base = np.clip(120 + 60 * texture / texture.std() / 2, 0, 255).astype(np.uint8)
    moved = cv2.warpAffine(base, np.float32([[1, 0, 5], [0, 1, 0]]), (640, 480), borderMode=1)
    mask = np.ones((480, 640), bool)

    def frames(shift_from):
        return ((float(t), moved if t >= shift_from else base) for t in range(0, 300, 5))

    still = SceneWatch(mask)
    assert len(list(still.watch(frames(1e9)))) == 60
    assert still.moved_at is None and still.note() == "kamera oynamadı"
    bumped = SceneWatch(mask)
    list(bumped.watch(frames(150)))
    assert 150 < bumped.moved_at <= 210 and abs(bumped.shift_px - 5) < 0.5
    dull = SceneWatch(np.zeros((480, 640), bool))
    list(dull.watch(frames(150)))
    assert dull.moved_at is None and "denetlenemedi" in dull.note()


def test_held_out_aircraft_agree_with_the_reported_uncertainty():
    _, _, r = calibrated(n_flights=16, seconds=4800)
    h = r.report()["ayrilan_ucak"]
    assert h, r.report()
    assert h["ucak"] >= 4 and h["bolge_icinde"] >= 0.8 * h["ucak"]
    assert 0 < h["hata_medyan_mrad"] < 5
    assert r.report()["eslesmeyen_iz"] >= 0


def test_held_out_check_does_not_hide_a_wrong_aircraft():
    """Konumu 3 km kaymis ucak, kalibrasyon onu atsa bile en buyuk hatada gorunur."""
    flights, _, r = calibrated(n_flights=16, seconds=4800)
    c = r.calibration
    prior = Prior.rough(*c.p[:2], c.p[3], 3840, 2160)
    icao = c.used[0][1]
    bad = [
        Trajectory(f.t, f.enu + [3000.0, 3000.0, 0.0], f.vel, f.sigma_m, f.icao)
        if f.icao == icao else f for f in flights
    ]  # fmt: skip
    moved = Calibration(c.p, c.tau, c.cov, c.used[1:], [*c.rejected, c.used[0]], converged=True)
    before = held_out_check(r.tracks, flights, moved, prior, 900.0)
    assert before, r.report()
    after = held_out_check(r.tracks, bad, moved, prior, 900.0)
    assert after["ucak"] == before["ucak"]
    assert after["hata_en_buyuk_mrad"] > 50 > before["hata_en_buyuk_mrad"]
    assert after["bolge_icinde"] < before["bolge_icinde"]


def test_held_out_check_needs_enough_aircraft():
    flights, _, r = calibrated()
    c = r.calibration
    few = Calibration(c.p, c.tau, c.cov, c.used[:3], [], converged=True)
    prior = Prior.rough(*c.p[:2], c.p[3], 3840, 2160)
    assert held_out_check(r.tracks, flights, few, prior, 900.0) is None


def test_weak_linker_also_calibrates():
    flights, det = scene(n_flights=16, seconds=4800)
    r = np.random.default_rng(9)
    # Tespitlerin ucte ikisi atilir: ardisik izleyicinin zorlandigi seyreklik.
    det = [(t, d[r.random(len(d)) < 0.35]) for t, d in det]
    hfov = 2 * np.arctan(1920 / 3014)
    got = process(det, T0, 3840, 2160, P[0] + 0.05, P[1] - 0.02, hfov, flights, 900.0,
                  linker="seyrek")  # fmt: skip
    assert got.trusted, got.report()
    assert np.median(pointing_error(got.calibration.p, P, 3840, 2160)) < 2.5e-3
