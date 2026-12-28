"""Tests for gokgoz.geo: WGS84 conversions, ENU frames, az/el and refraction."""

import dataclasses
import math

import numpy as np
import pytest

from gokgoz.geo import (
    Site,
    apparent_direction,
    azel_to_unit,
    ecef_to_geodetic,
    enu_rotation,
    enu_to_azel,
    enu_to_geodetic,
    geodetic_to_ecef,
    geodetic_to_enu,
    refraction,
)

WGS84_A = 6378137.0
WGS84_B = 6356752.314245179
H_ATM = 8500.0
N0_SEA = 2.77e-4
R_MEAN = 6371000.0


def _offset_deg(site, dn, de):
    """Approximate geodetic offset (metres north/east) from a site, in degrees."""
    dlat = math.degrees(dn / R_MEAN)
    dlon = math.degrees(de / (R_MEAN * math.cos(math.radians(site.lat))))
    return site.lat + dlat, site.lon + dlon


def test_site_is_frozen_dataclass():
    site = Site(40.0, 33.0, 100.0)
    assert (site.lat, site.lon, site.h) == (40.0, 33.0, 100.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        site.h = 0.0


def test_geodetic_to_ecef_known_points():
    xyz = geodetic_to_ecef(0.0, 0.0, 0.0)
    assert xyz.shape == (3,)
    np.testing.assert_allclose(xyz, [WGS84_A, 0.0, 0.0], atol=1e-6)
    np.testing.assert_allclose(geodetic_to_ecef(90.0, 0.0, 0.0), [0.0, 0.0, WGS84_B], atol=1e-6)
    # Broadcasting over leading axes.
    out = geodetic_to_ecef(np.array([0.0, 90.0]), np.array([0.0, 0.0]), np.array([0.0, 0.0]))
    assert out.shape == (2, 3)
    np.testing.assert_allclose(out, [[WGS84_A, 0.0, 0.0], [0.0, 0.0, WGS84_B]], atol=1e-6)


def test_ecef_geodetic_round_trip():
    cases = [(0.0, 0.0, 0.0), (40.0, 33.0, 0.0), (-33.5, 151.2, 50000.0), (89.9, -120.0, -1.0)]
    for lat, lon, h in cases:
        xyz = geodetic_to_ecef(lat, lon, h)
        lat2, lon2, h2 = ecef_to_geodetic(xyz)
        assert np.linalg.norm(geodetic_to_ecef(lat2, lon2, h2) - xyz) < 1e-3
        assert abs(h2 - h) < 1e-3


def test_enu_rotation_matches_geodetic_to_enu():
    site = Site(40.0, 33.0, 500.0)
    rot = enu_rotation(site)
    assert rot.shape == (3, 3)
    np.testing.assert_allclose(rot @ rot.T, np.eye(3), atol=1e-12)
    assert np.linalg.det(rot) == pytest.approx(1.0, abs=1e-12)
    lat, lon = _offset_deg(site, 20000.0, -15000.0)
    xyz = geodetic_to_ecef(lat, lon, 3000.0)
    xyz_site = geodetic_to_ecef(site.lat, site.lon, site.h)
    np.testing.assert_allclose(
        geodetic_to_enu(lat, lon, 3000.0, site), rot @ (xyz - xyz_site), atol=1e-6
    )


def test_geodetic_enu_round_trip_up_to_150km():
    site = Site(40.0, 33.0, 0.0)
    cases = [
        (0.0, 0.0, 0.0),
        (150000.0, 0.0, 0.0),
        (0.0, 150000.0, 0.0),
        (100000.0, 100000.0, 10000.0),
        (-120000.0, 80000.0, 50000.0),
    ]
    for dn, de, h in cases:
        lat, lon = _offset_deg(site, dn, de)
        enu = geodetic_to_enu(lat, lon, h, site)
        lat2, lon2, h2 = enu_to_geodetic(enu, site)
        dlat_m = math.radians(lat2 - lat) * R_MEAN
        dlon_m = math.radians(lon2 - lon) * R_MEAN * math.cos(math.radians(lat))
        assert abs(dlat_m) < 1e-3
        assert abs(dlon_m) < 1e-3
        assert abs(h2 - h) < 1e-3


def test_enu_to_azel_cardinal_directions():
    az, el, rng = enu_to_azel(np.array([0.0, 1000.0, 0.0]))  # due north
    assert az == pytest.approx(0.0, abs=1e-12)
    assert el == pytest.approx(0.0, abs=1e-12)
    assert rng == pytest.approx(1000.0, abs=1e-9)
    az, el, rng = enu_to_azel(np.array([1000.0, 0.0, 0.0]))  # due east
    assert az == pytest.approx(math.pi / 2, abs=1e-12)
    assert el == pytest.approx(0.0, abs=1e-12)
    az, el, rng = enu_to_azel(np.array([0.0, 0.0, 1000.0]))  # up
    assert el == pytest.approx(math.pi / 2, abs=1e-12)
    # Azimuth is wrapped into [0, 2pi).
    az, el, rng = enu_to_azel(np.array([-1.0, -1.0, 0.0]))
    assert 0.0 <= az < 2 * math.pi
    assert az == pytest.approx(5 * math.pi / 4, abs=1e-12)
    assert rng == pytest.approx(math.sqrt(2.0), abs=1e-12)


def test_azel_to_unit_round_trip():
    for az, el in [(0.0, 0.0), (math.pi / 2, 0.0), (math.pi, 0.3), (3 * math.pi / 2, -0.2)]:
        u = azel_to_unit(az, el)
        assert u.shape == (3,)
        assert np.linalg.norm(u) == pytest.approx(1.0, abs=1e-12)
        az2, el2, rng = enu_to_azel(u)
        assert az2 == pytest.approx(az % (2 * math.pi), abs=1e-12)
        assert el2 == pytest.approx(el, abs=1e-12)
        assert rng == pytest.approx(1.0, abs=1e-12)


def test_earth_curvature_drop_100km_north():
    site = Site(40.0, 33.0, 0.0)
    lat, lon = _offset_deg(site, 100000.0, 0.0)
    enu = geodetic_to_enu(lat, lon, 0.0, site)
    assert enu[1] == pytest.approx(100000.0, abs=1000.0)
    assert enu[2] == pytest.approx(-785.0, abs=10.0)


def test_refraction_long_range_limit_and_growth():
    el = math.radians(10.0)
    delta = refraction(el, 1e9, site_h=0.0)
    assert delta > 0.0
    assert delta == pytest.approx(N0_SEA / math.tan(el), rel=0.01)
    d10 = refraction(el, 10000.0, site_h=0.0)
    d100 = refraction(el, 100000.0, site_h=0.0)
    assert d10 >= 0.0 and d100 >= 0.0
    assert d10 < d100
    assert refraction(math.pi / 2, 100000.0, site_h=0.0) == pytest.approx(0.0, abs=1e-15)


def test_refraction_series_branch_continuous():
    el = math.radians(5.0)
    a = math.sin(el) / H_ATM
    rng = 1e-4 / a  # |a * rng| == 1e-4, the branch boundary
    k = (N0_SEA / H_ATM) * math.cos(el)

    def full(r):
        return k * (1.0 / a - (1.0 - math.exp(-a * r)) / (a * a * r))

    # Series limit and full formula agree at the boundary.
    assert k * rng / 2.0 == pytest.approx(full(rng), rel=1e-4)
    below = refraction(el, rng * 0.999, site_h=0.0)
    above = refraction(el, rng * 1.001, site_h=0.0)
    assert below == pytest.approx(k * rng * 0.999 / 2.0, rel=1e-4)
    assert above == pytest.approx(full(rng * 1.001), rel=1e-4)
    assert abs(above - below) < 1e-9


def test_apparent_direction_unit_norm_and_azimuth_preserved():
    az = math.radians(135.0)
    el = math.radians(10.0)
    rng = 100000.0
    enu = azel_to_unit(az, el) * rng
    app = apparent_direction(enu, site_h=0.0)
    assert app.shape == (3,)
    assert np.linalg.norm(app) == pytest.approx(1.0, abs=1e-12)
    az2, el2, rng2 = enu_to_azel(app)
    assert az2 == pytest.approx(az, abs=1e-12)
    assert rng2 == pytest.approx(1.0, abs=1e-12)
    assert el2 == pytest.approx(el + refraction(el, rng, site_h=0.0), abs=1e-9)
    assert el2 > el
