from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from django.core.cache import cache

from .errors import PlanError

URL = "https://api.open-meteo.com/v1/forecast"
BATCH = 40
CACHE_SECONDS = 1800


def grid_key(lat, lon):
    return (round(lat, 1), round(lon, 1))


def _request(keys, start_day, end_day):
    params = {
        "latitude": ",".join(str(k[0]) for k in keys),
        "longitude": ",".join(str(k[1]) for k in keys),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "UTC",
        "start_date": start_day.isoformat(),
        "end_date": end_day.isoformat(),
    }
    try:
        resp = requests.get(URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlanError(f"Weather service unavailable: {exc}", 502)
    items = data if isinstance(data, list) else [data]
    start_ts = datetime.combine(start_day, datetime.min.time(), tzinfo=timezone.utc).timestamp()
    out = {}
    for key, item in zip(keys, items):
        h = item["hourly"]
        zero = lambda arr: [v or 0.0 for v in arr]
        rain = [a + b for a, b in zip(zero(h["rain"]), zero(h["showers"]))]
        out[key] = {
            "start": start_ts,
            "wind": zero(h["wind_speed_10m"]),
            "rain": rain,
            "snow": zero(h["snowfall"]),
        }
    return out


def fetch(points, start_day, end_day):
    keys = sorted({grid_key(la, lo) for la, lo in points})
    result, missing = {}, []
    for key in keys:
        cached = cache.get(f"wx:{key}:{start_day}:{end_day}")
        if cached:
            result[key] = cached
        else:
            missing.append(key)
    batches = [missing[i:i + BATCH] for i in range(0, len(missing), BATCH)]
    if batches:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for chunk in pool.map(lambda b: _request(b, start_day, end_day), batches):
                for key, value in chunk.items():
                    cache.set(f"wx:{key}:{start_day}:{end_day}", value, CACHE_SECONDS)
                    result[key] = value
    return result


def sample(wx, lat, lon, ts):
    d = wx[grid_key(lat, lon)]
    idx = round((ts - d["start"]) / 3600)
    idx = max(0, min(idx, len(d["wind"]) - 1))
    return {"wind": d["wind"][idx], "rain": d["rain"][idx], "snow": d["snow"][idx]}
