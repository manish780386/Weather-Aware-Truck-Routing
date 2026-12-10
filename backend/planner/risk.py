LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]

WIND_EDGES = (25, 35, 45, 55)
RAIN_EDGES = (0.10, 0.25, 0.50, 1.00)
SNOW_EDGES = (0.5, 1.0, 2.0, 3.0)


def _band(value, edges, strict_top):
    level = 0
    for i, edge in enumerate(edges):
        top = i == len(edges) - 1
        passed = value > edge if (top and strict_top) else value >= edge
        if passed:
            level = i + 1
    return level


def classify(wind_mph, rain_in_hr, snow_in_hr, load_lbs):
    wind = _band(wind_mph, WIND_EDGES, False)
    rain = _band(rain_in_hr, RAIN_EDGES, True)
    snow = _band(snow_in_hr, SNOW_EDGES, True)
    reasons = []

    if wind_mph >= 55:
        wind = 4
        reasons.append("Wind ≥55 mph: no travel for any load")
    elif wind_mph >= 45 and load_lbs > 30000:
        wind = 4
        reasons.append("Wind 45–54 mph with load >30,000 lb")
    elif wind_mph >= 35 and wind_mph < 45 and load_lbs > 40000:
        wind = max(wind, 3)
        reasons.append("Wind 35–44 mph with load >40,000 lb")

    level = max(wind, rain, snow)
    if wind == level and wind > 0 and not reasons:
        reasons.append("Wind")
    if rain == level and rain > 0:
        reasons.append("Rain")
    if snow == level and snow > 0:
        reasons.append("Snow")

    return {
        "level": level,
        "label": LEVELS[level],
        "wind_level": wind,
        "rain_level": rain,
        "snow_level": snow,
        "reasons": reasons,
    }
