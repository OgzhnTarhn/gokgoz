import numpy as np
import pytest

from gokgoz.adsb import Trajectory
from gokgoz.camera import unproject
from gokgoz.geo import Site

SITE = Site(40.0, 33.0, 900.0)
P_TRUE = np.array([np.radians(10), np.radians(25), np.radians(1), 3000, 1920, 1080, -0.05, 0.0])


def make_flights(headings, seed=0, p=P_TRUE):
    """Goruntuden gecen, 230 m/s hizli duz ucuslar; her biri 40 sn arayla baslar."""
    rng = np.random.default_rng(seed)
    out = []
    for i, h in enumerate(headings):
        px = rng.uniform([900, 500], [2900, 1700], (1, 2))
        d = unproject(p, px)[0]
        mid = d * (rng.uniform(8000, 10000) / d[2])
        v = 230 * np.array([np.sin(h), np.cos(h), 0.0])
        t = np.arange(-120.0, 121.0, 10.0)
        tr = Trajectory(t + 1000 + 40 * i, mid + v * t[:, None], np.tile(v, (len(t), 1)))
        tr.icao, tr.wingspan_m = f"f{i:02d}", 36.0
        out.append(tr)
    return out


@pytest.fixture(scope="session")
def flights():
    return make_flights(np.random.default_rng(3).uniform(0, 2 * np.pi, 14))
