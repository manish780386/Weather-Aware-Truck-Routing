from datetime import datetime, timedelta, timezone

from . import risk, routing, weather
from .errors import PlanError

TRUCK_SPEED_FACTOR = 1.15
HEAT_STEP_MILES = 15
HEAT_HOURS = 48
MAX_FORECAST_DAYS = 15
MAX_GEOMETRY_POINTS = 1200
RANK_LABELS = ["No Travel miles", "Severe miles", "High miles", "average risk", "travel time"]


def checkpoint_miles(total, interval):
    miles = [float(m) for m in range(0, int(total) + 1, interval) if m < total]
    if not miles:
        miles = [0.0]
    miles.append(round(total, 1))
    return miles


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z")


def simplify(coords):
    step = max(1, len(coords) // MAX_GEOMETRY_POINTS)
    out = coords[::step]
    if out[-1] != coords[-1]:
        out.append(coords[-1])
    return [[round(la, 5), round(lo, 5)] for la, lo in out]


def prepare(route, interval):
    coords = route["coords"]
    cum = routing.cumulative(coords)
    total = cum[-1]
    miles = checkpoint_miles(total, interval)
    positions = [(m, *routing.point_at(coords, cum, m)) for m in miles]
    heat = [routing.point_at(coords, cum, m) for m in checkpoint_miles(total, HEAT_STEP_MILES)]
    return {
        "coords": coords,
        "total": total,
        "duration_s": route["duration_s"] * TRUCK_SPEED_FACTOR,
        "positions": positions,
        "heat": heat,
    }


def analyze(prep, dep_ts, load, wx):
    cps, by_level = [], [0.0] * 5
    positions = prep["positions"]
    for i, (mile, lat, lon) in enumerate(positions):
        frac = mile / prep["total"] if prep["total"] else 0
        eta = dep_ts + prep["duration_s"] * frac
        w = weather.sample(wx, lat, lon, eta)
        c = risk.classify(w["wind"], w["rain"], w["snow"], load)
        seg = positions[i + 1][0] - mile if i + 1 < len(positions) else 0.0
        by_level[c["level"]] += seg
        cps.append({
            "mile": round(mile, 1),
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "eta": iso(eta),
            "wind_mph": round(w["wind"], 1),
            "rain_in_hr": round(w["rain"], 2),
            "snow_in_hr": round(w["snow"], 2),
            "level": c["level"],
            "label": c["label"],
            "reasons": c["reasons"],
            "segment_miles": round(seg, 1),
        })
    total = prep["total"]
    avg = sum(i * m for i, m in enumerate(by_level)) / total if total else 0.0
    stats = {
        "miles_by_level": [round(m, 1) for m in by_level],
        "low_miles": round(by_level[0], 1),
        "moderate_miles": round(by_level[1], 1),
        "high_miles": round(by_level[2], 1),
        "severe_miles": round(by_level[3], 1),
        "no_travel_miles": round(by_level[4], 1),
        "avg_risk": round(avg, 3),
        "max_level": max(c["level"] for c in cps),
    }
    return cps, stats


def rank_key(route):
    s = route["stats"]
    return (
        s["no_travel_miles"],
        s["severe_miles"],
        s["high_miles"],
        round(s["avg_risk"], 2),
        route["duration_s"],
    )


def _fmt(idx, value):
    if idx == 4:
        return f"{value / 3600:.1f} h"
    if idx == 3:
        return f"{value:.2f}"
    return f"{value:.0f} mi"


def rank(routes):
    order = sorted(range(len(routes)), key=lambda i: rank_key(routes[i]))
    for pos, i in enumerate(order):
        routes[i]["rank"] = pos + 1
        routes[i]["recommended"] = pos == 0
    best = order[0]
    if len(order) == 1:
        reason = "Only one route was available."
    else:
        a, b = rank_key(routes[best]), rank_key(routes[order[1]])
        reason = "All criteria are tied; the first route was chosen."
        for idx, (x, y) in enumerate(zip(a, b)):
            if x != y:
                reason = (
                    f"Lowest {RANK_LABELS[idx]} ({_fmt(idx, x)}) versus "
                    f"{_fmt(idx, y)} on the next-best route."
                )
                break
    return best, reason


def plan(origin, destination, departure, load_lbs, interval):
    o, d = routing.geocode(origin), routing.geocode(destination)
    raw = routing.get_routes(o, d)
    preps = [prepare(r, interval) for r in raw]

    dep_ts = departure.timestamp()
    hour0 = dep_ts - dep_ts % 3600
    latest = max(dep_ts + p["duration_s"] for p in preps)
    start_day = datetime.fromtimestamp(hour0, timezone.utc).date()
    limit = datetime.now(timezone.utc).date() + timedelta(days=MAX_FORECAST_DAYS)
    if start_day > limit:
        raise PlanError(f"Departure must be within {MAX_FORECAST_DAYS} days (forecast horizon)")
    end_ts = max(latest, hour0 + HEAT_HOURS * 3600)
    end_day = min(datetime.fromtimestamp(end_ts, timezone.utc).date(), limit)

    heat_cells = {}
    for p in preps:
        for lat, lon in p["heat"]:
            heat_cells.setdefault(weather.grid_key(lat, lon), (lat, lon))
    all_points = list(heat_cells.values()) + [(la, lo) for p in preps for _, la, lo in p["positions"]]
    wx = weather.fetch(all_points, start_day, end_day)

    routes = []
    for i, (r, p) in enumerate(zip(raw, preps)):
        cps, stats = analyze(p, dep_ts, load_lbs, wx)
        routes.append({
            "id": i,
            "label": f"Route {chr(65 + i)}",
            "distance_mi": round(p["total"], 1),
            "duration_s": round(p["duration_s"]),
            "arrival": iso(dep_ts + p["duration_s"]),
            "coords": simplify(p["coords"]),
            "checkpoints": cps,
            "stats": stats,
        })
    best, reason = rank(routes)

    heat = []
    for (lat, lon) in heat_cells.values():
        levels = []
        for h in range(HEAT_HOURS + 1):
            w = weather.sample(wx, lat, lon, hour0 + h * 3600)
            levels.append(risk.classify(w["wind"], w["rain"], w["snow"], load_lbs)["level"])
        heat.append({"lat": round(lat, 4), "lon": round(lon, 4), "levels": levels})

    warning = None
    if routes[best]["stats"]["no_travel_miles"] > 0:
        warning = "Every route has No Travel conditions at departure time. Consider delaying."
    return {
        "origin": {"query": origin, "lat": o[0], "lon": o[1]},
        "destination": {"query": destination, "lat": d[0], "lon": d[1]},
        "departure": iso(dep_ts),
        "load_lbs": load_lbs,
        "interval_miles": interval,
        "routes": routes,
        "recommended": best,
        "reason": reason,
        "warning": warning,
        "heat_start": iso(hour0),
        "heat": heat,
    }
