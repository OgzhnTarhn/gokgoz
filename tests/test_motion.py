"""gokgoz.motion: ucak duz, keskin donen cisim keskin; uzaklik sonucu degistirmez."""

from types import SimpleNamespace

import numpy as np
import pytest

from gokgoz.geo import enu_to_azel
from gokgoz.motion import MotionHint, turn_ratio

SIGMA = 3e-4  # yaklasik 1 piksel


def circle(t, distance, speed, rate, height=0.6):
    """Yatay dairede donen (rate rad/s) ya da duz giden (rate=0) cisim; ENU metre."""
    t = np.asarray(t, dtype=float)
    if rate:
        r = speed / rate
        x, y = r * np.sin(rate * t), r * (1 - np.cos(rate * t))
    else:
        x, y = speed * t, 0 * t
    return np.stack([x, distance + y, np.full_like(t, height * distance)], axis=-1)


def run(enu, noise=SIGMA, seed=0, skip=()):
    r, hint, out = np.random.default_rng(seed), MotionHint(), None
    az, el, _ = enu_to_azel(enu)
    for k in range(len(enu)):
        x = np.array([az[k] + r.normal(0, noise), el[k] + r.normal(0, noise), 0, 0])
        trk = SimpleNamespace(
            id=1, x=x, P=np.eye(4) * SIGMA**2, last_t=float(-1 if k in skip else k)
        )
        out = hint.update(float(k), [trk])[1]
    return out


T = np.arange(30)


def test_airliner_is_not_sharp_even_in_a_standard_turn():
    for seed in range(20):
        assert run(circle(T, 12e3, 230.0, 0.0), seed=seed) == "duz"
        assert run(circle(T, 6e3, 120.0, np.radians(3)), seed=seed) == "duz"


def test_low_airliner_turning_while_approaching_is_not_sharp():
    """Alcakta bize dogru ucarken donen ucak: basik gorunen hiz orani buyutur."""
    e = circle(T, 0.0, 120.0, np.radians(3))
    toward = np.stack([e[:, 1], 9e3 - e[:, 0], np.full(len(T), 1500.0)], axis=-1)
    assert all(run(toward, seed=s) == "duz" for s in range(20))


def test_low_straight_pass_is_not_sharp():
    assert run(circle(T - 15, 600.0, 80.0, 0.0)) == "duz"


def test_circling_bird_is_sharp():
    assert run(circle(T, 400.0, 12.0, 0.45)) == "keskin"


def test_ratio_does_not_depend_on_distance():
    t = np.arange(7.0)
    got = []
    for d in (300.0, 9e3):
        az, el, _ = enu_to_azel(circle(t - 3, d, d / 40, 0.3))
        got.append(turn_ratio(t, az, el, 0.0)[0])
    assert got[0] == pytest.approx(got[1], rel=1e-6)
    assert 0.08 < got[0] < 0.6


def test_hovering_noise_is_not_a_turn():
    still = np.tile([0.0, 5000.0, 3000.0], (30, 1))
    assert all(run(still, seed=s) == "duz" for s in range(20))


def test_short_or_unseen_track_gives_no_hint():
    assert run(circle(T[:6], 400.0, 12.0, 0.45)) is None
    assert run(circle(T, 400.0, 12.0, 0.45), skip=set(range(30))) is None


def test_dead_tracks_are_forgotten():
    h = MotionHint()
    trk = SimpleNamespace(id=1, x=np.zeros(4), P=np.eye(4), last_t=0.0)
    h.update(0.0, [trk])
    assert h.update(1.0, []) == {} and not h._recent
