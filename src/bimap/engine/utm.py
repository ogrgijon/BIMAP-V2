"""UTM → WGS84 conversion (no external dependency).

Supported systems:

* ETRS89 (EPSG:25828-25838) and WGS84 (EPSG:32601-32660 north, 32701-32760
  south): identical within a metre, plain projection inverse.
* ED50 (EPSG:23028-23038): the old European datum still used by many Spanish
  datasets.  It differs from WGS84 by ~200 m, so a datum shift (7-parameter
  Helmert, the Spanish-mainland set) is applied after the projection inverse.

Projection: Krüger series, well under a millimetre inside a zone.
"""

from __future__ import annotations

import math

_WGS84 = (6378137.0, 1 / 298.257223563)
_INTL1924 = (6378388.0, 1 / 297.0)          # ED50 ellipsoid (Hayford)
_K0 = 0.9996

# ED50 → ETRS89 (Spain mainland, position-vector convention): dx, dy, dz [m], rx, ry, rz [arcsec], scale [ppm]
_ED50_TO_WGS84 = (-131.032, -100.251, -163.354, -1.2438, -0.0195, -1.1436, -9.39)


def zone_of_epsg(epsg: int | str) -> tuple[int, bool]:
    """(zone, northern hemisphere) of a UTM EPSG code; ValueError when it is not UTM."""
    code = _code(epsg)
    if 25828 <= code <= 25838:
        return code - 25800, True
    if 23028 <= code <= 23038:
        return code - 23000, True
    if 32601 <= code <= 32660:
        return code - 32600, True
    if 32701 <= code <= 32760:
        return code - 32700, False
    raise ValueError(f"EPSG:{code} is not a supported UTM system")


def _code(epsg: int | str) -> int:
    return int(str(epsg).upper().replace("EPSG:", "").strip())


def _utm_inverse(easting: float, northing: float, zone: int, north: bool,
                 a: float, f: float) -> tuple[float, float]:
    """Latitude, longitude (radians) on the given ellipsoid."""
    n = f / (2 - f)
    big_a = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    beta = (n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96 - n**4 / 360,
            n**2 / 48 + n**3 / 15 - 437 * n**4 / 1440,
            17 * n**3 / 480 - 37 * n**4 / 840,
            4397 * n**4 / 161280)
    delta = (2 * n - 2 * n**2 / 3 - 2 * n**3,
             7 * n**2 / 3 - 8 * n**3 / 5,
             56 * n**3 / 15)
    xi = (northing - (0 if north else 10_000_000)) / (_K0 * big_a)
    eta = (easting - 500_000) / (_K0 * big_a)
    xi_p, eta_p = xi, eta
    for j, b in enumerate(beta, start=1):
        xi_p -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        eta_p -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = chi
    for j, d in enumerate(delta, start=1):
        lat += d * math.sin(2 * j * chi)
    lon = math.radians((zone - 1) * 6 - 180 + 3) + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return lat, lon


def _geodetic_to_xyz(lat: float, lon: float, a: float, f: float) -> tuple[float, float, float]:
    e2 = f * (2 - f)
    nu = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    return (nu * math.cos(lat) * math.cos(lon), nu * math.cos(lat) * math.sin(lon),
            nu * (1 - e2) * math.sin(lat))


def _xyz_to_geodetic(x: float, y: float, z: float, a: float, f: float) -> tuple[float, float]:
    e2 = f * (2 - f)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - e2))
    for _ in range(8):
        nu = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        lat = math.atan2(z + e2 * nu * math.sin(lat), p)
    return lat, math.atan2(y, x)


def _ed50_to_wgs84(lat: float, lon: float) -> tuple[float, float]:
    dx, dy, dz, rx, ry, rz, ppm = _ED50_TO_WGS84
    sec = math.pi / 180 / 3600
    rx, ry, rz = rx * sec, ry * sec, rz * sec
    s = 1 + ppm * 1e-6
    x, y, z = _geodetic_to_xyz(lat, lon, *_INTL1924)
    return _xyz_to_geodetic(
        dx + s * (x - rz * y + ry * z),
        dy + s * (rz * x + y - rx * z),
        dz + s * (-ry * x + rx * y + z),
        *_WGS84)


def utm_to_latlon(easting: float, northing: float, zone: int, north: bool = True) -> tuple[float, float]:
    """Latitude and longitude (degrees, WGS84/ETRS89) of a UTM point given in WGS84/ETRS89."""
    lat, lon = _utm_inverse(easting, northing, zone, north, *_WGS84)
    return math.degrees(lat), math.degrees(lon)


def epsg_to_latlon(x: float, y: float, epsg: int | str = 25830) -> tuple[float, float]:
    """Convert a coordinate pair given in a UTM EPSG system to WGS84 (lat, lon)."""
    zone, north = zone_of_epsg(epsg)
    if 23028 <= _code(epsg) <= 23038:
        lat, lon = _utm_inverse(x, y, zone, north, *_INTL1924)
        lat, lon = _ed50_to_wgs84(lat, lon)
        return math.degrees(lat), math.degrees(lon)
    return utm_to_latlon(x, y, zone, north)
