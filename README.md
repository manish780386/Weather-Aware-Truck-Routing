# Weather-Aware Truck Routing

A React + Django web app that helps a truck driver choose the safest route based on weather, load weight and travel time.

It generates three driving routes, samples weather at the truck's estimated arrival time along each one, scores risk using the wind / rain / snow and load rules, recommends the best route, and shows a 0–48 hour weather heatmap along the corridor.

- **Live app:** https://weather-aware-truck-routing-seven-murex.vercel.app
- **Backend API:** https://weather-aware-truck-routing-e23x.onrender.com/api/health/
- **Loom walkthrough:** <add link></add>

> The backend runs on a free Render instance and sleeps when idle. The first request can take 30–60 seconds.

## Features

- Inputs: origin, destination, departure date/time, load weight, checkpoint interval (10 / 25 / 50 miles)
- Three route options from a routing API
- Weather sampled at each checkpoint using that checkpoint's ETA
- Per-checkpoint risk: Low, Moderate, High, Severe, No Travel
- Recommended route with the reason it won
- Map with all routes, risk-coloured checkpoints (popups with ETA and weather), and route summaries
- Weather heatmap with a 0–48 hour forecast slider

## Stack

| Part      | Choice                                                            |
| --------- | ----------------------------------------------------------------- |
| Frontend  | React 18, Vite, Leaflet, leaflet.heat                             |
| Backend   | Django 5 (plain JSON views), django-cors-headers, gunicorn        |
| Routing   | OSRM public API (`alternatives=3`)                              |
| Geocoding | Nominatim (also accepts `lat,lon`)                              |
| Weather   | Open-Meteo hourly wind (mph), rain + showers and snowfall (in/hr) |

No API keys are required.

## Project structure

```
backend/
  config/            Django settings, urls, wsgi
  planner/
    risk.py          threshold + load-rule classification
    routing.py       geocoding, OSRM routes, geometry helpers
    weather.py       batched, cached Open-Meteo fetch and sampling
    planning.py      checkpoints, ETAs, stats, ranking, heatmap data
    views.py         request validation and endpoints
    tests.py         unit tests
frontend/
  src/
    App.jsx          form, route cards, checkpoint table, heatmap slider
    MapView.jsx      Leaflet map, route/checkpoint/heat layers
    api.js, risk.js  API client, colours and formatting
```

## Run locally

Backend:

```
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver
```

Frontend:

```
cd frontend
cp .env.example .env             # Windows: copy .env.example .env
npm install
npm run dev
```

The frontend reads the backend URL from `VITE_API_URL` (default `http://localhost:8000`).

## API

`POST /api/plan/`

```json
{
  "origin": "Indianapolis, IN",
  "destination": "Denver, CO",
  "departure": "2026-12-10T20:00:00Z",
  "load_lbs": 35000,
  "interval": 25
}
```

Returns:

- `routes[]`: geometry, distance, duration, arrival, checkpoints (ETA, wind, rain, snow, risk level), and miles per risk level
- `recommended`: index of the best route, plus `reason` and an optional `warning`
- `heat[]`: points along the corridor, each with 49 risk levels (hours 0–48 from the departure hour)

`GET /api/health/` returns `{"status": "ok"}`.

## Risk logic

Implemented in `backend/planner/risk.py`. A checkpoint's level is the worst of wind, rain and snow, after the load rules are applied.

| Level     | Wind (mph) | Rain (in/hr) | Snow (in/hr) |
| --------- | ---------- | ------------ | ------------ |
| Low       | < 25       | < 0.10       | < 0.5        |
| Moderate  | 25–34     | 0.10–0.25   | 0.5–1.0     |
| High      | 35–44     | 0.25–0.50   | 1.0–2.0     |
| Severe    | 45–54     | 0.50–1.00   | 2.0–3.0     |
| No Travel | ≥ 55      | > 1.00       | > 3.0        |

Load rules:

- Wind ≥ 55 mph: No Travel for any load
- Wind 45–54 mph and load > 30,000 lb: No Travel
- Wind 35–44 mph and load > 40,000 lb: Severe

Boundary choice: a value on a shared edge (for example 0.25 in/hr) falls in the higher band. The top edge for rain and snow is strict (`> 1.00`, `> 3.0`), so exactly 1.00 in/hr is Severe.

## Route recommendation

Routes are compared in this order, lowest wins:

1. No Travel miles
2. Severe miles
3. High miles
4. Mile-weighted average risk (0–4, rounded to 2 decimals)
5. Travel time

Travel time only decides when the weather criteria tie, so a slower but safer route is preferred. The response states which criterion decided the choice.

Each checkpoint owns the miles from itself to the next checkpoint. The destination owns none.

## Assumptions and limitations

- ETA at a checkpoint = departure + route duration × 1.15 × fraction of distance covered. The 1.15 factor adjusts OSRM's car speeds for a truck.
- OSRM uses a car profile, not a truck (HGV) profile, so truck restrictions such as height and weight limits are not considered.
- Weather uses sustained wind speed (not gusts), read at the nearest forecast hour on a 0.1° grid.
- Departure must be within the 16-day forecast window.
- If OSRM returns fewer than three distinct routes, extra routes are generated through offset via-waypoints and de-duplicated (more than 1.5% distance difference).
- Public OSRM and Nominatim servers are rate-limited and intended for light use.

## Tests

<<<<<<< HEAD

```
cd backend
python manage.py test
```

Covers the wind / rain / snow bands, the load rules, checkpoint spacing, point interpolation along a route, and the ranking order.

## Deployment

**Backend (Render)**

- Root directory: `backend`
- Build: `pip install -r requirements.txt`
- Start: `gunicorn config.wsgi --timeout 120`
- Environment variables: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `ALLOWED_HOSTS=*`, `CORS_ORIGINS=<frontend URL>`

**Frontend (Vercel)**

- Root directory: `frontend`
- Build: `npm run build`, output: `dist`
- Environment variable: `VITE_API_URL=<backend URL>` (no trailing slash). Redeploy after changing it.
  =======================================================================
