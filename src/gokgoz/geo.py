"""WGS84 jeodezik/ECEF/ENU donusumleri, az/el ve atmosferik kirilma."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_B = WGS84_A * (1.0 - WGS84_F)
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)

H_ATM = 8500.0
N0_SEA = 2.77e-4


@dataclass(frozen=True)
class Site:
    """WGS84 elipsoidal yukseklikle gozlem noktasi (derece, metre)."""

    lat: float
    lon: float
    h: float


def geodetic_to_ecef(lat: ArrayLike, lon: ArrayLike, h: ArrayLike) -> np.ndarray:
    """Jeodezik (derece, metre) koordinatlari ECEF xyz'ye cevirir."""
    lat_r = np.radians(np.asarray(lat, dtype=float))
    lon_r = np.radians(np.asarray(lon, dtype=float))
    h_arr = np.asarray(h, dtype=float)
    lat_r, lon_r, h_arr = np.broadcast_arrays(lat_r, lon_r, h_arr)
    sin_lat = np.sin(lat_r)
    cos_lat = np.cos(lat_r)
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sin_lat * sin_lat)
    x = (n + h_arr) * cos_lat * np.cos(lon_r)
    y = (n + h_arr) * cos_lat * np.sin(lon_r)
    z = (n * (1.0 - WGS84_E2) + h_arr) * sin_lat
    return np.stack([x, y, z], axis=-1)


def ecef_to_geodetic(xyz: ArrayLike) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ECEF xyz'yi jeodezik (lat, lon, h) degerlerine cevirir (iteratif)."""
    xyz_arr = np.asarray(xyz, dtype=float)
    x, y, z = xyz_arr[..., 0], xyz_arr[..., 1], xyz_arr[..., 2]
    p = np.hypot(x, y)
    lon = np.arctan2(y, x)
    lat = np.arctan2(z, p * (1.0 - WGS84_E2))
    for _ in range(20):
        sin_lat = np.sin(lat)
        n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sin_lat * sin_lat)
        lat_new = np.arctan2(z + WGS84_E2 * n * sin_lat, p)
        converged = np.all(np.abs(lat_new - lat) < 1e-15)
        lat = lat_new
        if converged:
            break
    sin_lat = np.sin(lat)
    h = p * np.cos(lat) + z * sin_lat - WGS84_A * np.sqrt(1.0 - WGS84_E2 * sin_lat * sin_lat)
    return np.degrees(lat), np.degrees(lon), h


def enu_rotation(site: Site) -> np.ndarray:
    """Site icin ECEF farkini ENU'ya ceviren (3,3) donme matrisi."""
    lat = np.radians(site.lat)
    lon = np.radians(site.lon)
    sin_lat, cos_lat = np.sin(lat), np.cos(lat)
    sin_lon, cos_lon = np.sin(lon), np.cos(lon)
    return np.array(
        [
            [-sin_lon, cos_lon, 0.0],
            [-sin_lat * cos_lon, -sin_lat * sin_lon, cos_lat],
            [cos_lat * cos_lon, cos_lat * sin_lon, sin_lat],
        ]
    )


def geodetic_to_enu(lat: ArrayLike, lon: ArrayLike, h: ArrayLike, site: Site) -> np.ndarray:
    """Jeodezik koordinatlari site'a gore ENU (dogu, kuzey, yukari) vektorune cevirir."""
    xyz = geodetic_to_ecef(lat, lon, h)
    xyz_site = geodetic_to_ecef(site.lat, site.lon, site.h)
    rot = enu_rotation(site)
    return (xyz - xyz_site) @ rot.T


def enu_to_geodetic(enu: ArrayLike, site: Site) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Site'a gore ENU vektorunu jeodezik (lat, lon, h) degerlerine cevirir."""
    enu_arr = np.asarray(enu, dtype=float)
    rot = enu_rotation(site)
    xyz_site = geodetic_to_ecef(site.lat, site.lon, site.h)
    xyz = enu_arr @ rot + xyz_site
    return ecef_to_geodetic(xyz)


def enu_to_azel(enu: ArrayLike) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ENU vektorunu (az, el, rng) degerlerine cevirir; az kuzeyden saat yonunde."""
    enu_arr = np.asarray(enu, dtype=float)
    e, n, u = enu_arr[..., 0], enu_arr[..., 1], enu_arr[..., 2]
    rng = np.sqrt(e * e + n * n + u * u)
    az = np.mod(np.arctan2(e, n), 2.0 * np.pi)
    el = np.arctan2(u, np.hypot(e, n))
    return az, el, rng


def azel_to_unit(az: ArrayLike, el: ArrayLike) -> np.ndarray:
    """(az, el) acilarindan ENU birim vektoru uretir."""
    az_arr = np.asarray(az, dtype=float)
    el_arr = np.asarray(el, dtype=float)
    az_arr, el_arr = np.broadcast_arrays(az_arr, el_arr)
    cos_el = np.cos(el_arr)
    e = cos_el * np.sin(az_arr)
    n = cos_el * np.cos(az_arr)
    u = np.sin(el_arr)
    return np.stack([e, n, u], axis=-1)


def refraction(el: ArrayLike, rng: ArrayLike, site_h: ArrayLike = 0.0) -> np.ndarray:
    """Ustel atmosferde gorunen eksi geometrik yukseklik acisi (radyan, >=0)."""
    el_arr = np.asarray(el, dtype=float)
    rng_arr = np.asarray(rng, dtype=float)
    site_h_arr = np.asarray(site_h, dtype=float)
    n0 = N0_SEA * np.exp(-site_h_arr / H_ATM)
    a = np.sin(el_arr) / H_ATM
    k = (n0 / H_ATM) * np.cos(el_arr)
    x = a * rng_arr
    small = np.abs(x) < 1e-4
    safe_a = np.where(a == 0.0, 1.0, a)
    safe_rng = np.where(rng_arr == 0.0, 1.0, rng_arr)
    full = k * (1.0 / safe_a - (1.0 - np.exp(-x)) / (safe_a * safe_a * safe_rng))
    series = k * rng_arr / 2.0
    return np.where(small, series, full)


def apparent_direction(enu: ArrayLike, site_h: ArrayLike = 0.0) -> np.ndarray:
    """ENU vektorunun kirilma ile yukseltilmis gorunen birim yonunu dondurur."""
    az, el, rng = enu_to_azel(enu)
    el_app = el + refraction(el, rng, site_h=site_h)
    return azel_to_unit(az, el_app)
