import math
import re
from bisect import bisect_right

import requests

from .errors import PlanError

OSRM = "https://router.project-osrm.org/route/v1/driving"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "weather-truck-router/1.0"}
COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


def haversine(a, b):
    r = 3958.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = p2 - p1
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def cumulative(coords):
    cum = [0.0]
    for a, b in zip(coords, coords[1:]):
        cum.append(cum[-1] + haversine(a, b))
    return cum


def point_at(coords, cum, mile):
    if mile >= cum[-1]:
        return coords[-1]
    i = min(bisect_right(cum, mile) - 1, len(coords) - 2)
    seg = cum[i + 1] - cum[i]
    t = 0 if seg == 0 else (mile - cum[i]) / seg
    a, b = coords[i], coords[i + 1]
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def geocode(query):
    m = COORD_RE.match(query)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    try:
        resp = requests.get(
            NOMINATIM,
            params={"q": query, "format": "json", "limit": 1},
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        hits = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlanError(f"Geocoding unavailable: {exc}", 502)
    if not hits:
        raise PlanError(f"Could not find location: {query}")
    return (float(hits[0]["lat"]), float(hits[0]["lon"]))


def _osrm(points, alternatives):
    path = ";".join(f"{lon},{lat}" for lat, lon in points)
    try:
        resp = requests.get(
            f"{OSRM}/{path}",
            params={
                "alternatives": "3" if alternatives else "false",
                "overview": "full",
                "geometries": "geojson",
            },
            headers=HEADERS,
            timeout=30,
        )
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlanError(f"Routing service unavailable: {exc}", 502)
    if data.get("code") != "Ok":
        return []
    return [
        {
            "coords": [(lat, lon) for lon, lat in r["geometry"]["coordinates"]],
            "distance_m": r["distance"],
            "duration_s": r["duration"],
        }
        for r in data["routes"]
    ]


def _is_new(route, existing):
    return all(
        abs(route["distance_m"] - r["distance_m"]) / max(r["distance_m"], 1) > 0.015
        for r in existing
    )


def get_routes(origin, dest, count=3):
    routes = []
    for r in _osrm([origin, dest], True):
        if _is_new(r, routes):
            routes.append(r)
    if not routes:
        raise PlanError("No drivable route found between these locations")

    base = routes[0]["coords"]
    mid = base[len(base) // 2]
    dlat, dlon = dest[0] - origin[0], dest[1] - origin[1]
    norm = math.hypot(dlat, dlon) or 1.0
    perp = (-dlon / norm, dlat / norm)
    for factor in (0.12, -0.12, 0.25, -0.25):
        if len(routes) >= count:
            break
        via = (mid[0] + perp[0] * norm * factor, mid[1] + perp[1] * norm * factor)
        for r in _osrm([origin, via, dest], False):
            if _is_new(r, routes) and r["distance_m"] < routes[0]["distance_m"] * 1.8:
                routes.append(r)
    return routes[:count]
