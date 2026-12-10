<<<<<<< HEAD
# Weather-Aware Truck Routing

React + Django app that generates three driving routes, samples weather at truck ETA along each, scores risk using the provided wind/rain/snow and load rules, recommends the safest route, and shows a 0–48 h weather heatmap.

## Stack
- Routing: OSRM public API (`alternatives=3`). If fewer than 3 distinct routes come back, extra routes are built through offset via-waypoints and de-duplicated (>1.5% distance difference).
- Geocoding: Nominatim (also accepts `lat,lon`).
- Weather: Open-Meteo hourly `wind_speed_10m` (mph), `rain + showers` and `snowfall` (in/hr). No API keys required.
- Map: Leaflet + leaflet.heat (canvas rendering, heat layer updated in place on slider change).

## Run locally
```
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver

cd frontend && cp .env.example .env && npm install && npm run dev
```

## API
`POST /api/plan/` with `{origin, destination, departure (ISO), load_lbs, interval (10|25|50)}`.
Returns routes (geometry, checkpoints with ETA/weather/risk, mile totals per level), the recommended index with a reason, and heat points carrying a 49-value risk array (hours 0–48 from departure hour).

## Risk logic (`backend/planner/risk.py`)
Level per checkpoint = worst of wind, rain and snow, after load rules:

| Level | Wind mph | Rain in/hr | Snow in/hr |
|---|---|---|---|
| Low | <25 | <0.10 | <0.5 |
| Moderate | 25–34 | 0.10–0.25 | 0.5–1.0 |
| High | 35–44 | 0.25–0.50 | 1.0–2.0 |
| Severe | 45–54 | 0.50–1.00 | 2.0–3.0 |
| No Travel | ≥55 | >1.00 | >3.0 |

Load rules: wind ≥55 → No Travel; 45–54 mph with load >30,000 lb → No Travel; 35–44 mph with load >40,000 lb → Severe.

Boundary choice: shared edges (e.g. 0.25 in/hr) fall in the higher band; the top edge for rain/snow is strict (`>1.00`, `>3.0`).

## Assumptions
- ETA at a checkpoint = departure + route duration × 1.15 (truck factor over OSRM car speeds) × fraction of distance covered.
- Weather is read at the nearest forecast hour on a 0.1° grid.
- Each checkpoint owns the miles up to the next checkpoint; the destination owns none.
- Departure must be within the 16-day forecast window.

## Recommendation
Lexicographic comparison of: No Travel miles, Severe miles, High miles, mile-weighted average risk (0–4, rounded to 2 dp), travel time. The response includes which criterion decided the choice.

## Deploy
- Backend (Render/Railway): root `backend`, build `pip install -r requirements.txt`, start `gunicorn config.wsgi`. Env: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `ALLOWED_HOSTS`, `CORS_ORIGINS=https://your-frontend`.
- Frontend (Vercel/Netlify): root `frontend`, build `npm run build`, output `dist`, env `VITE_API_URL=https://your-backend`.
=======
# Weather-Aware-Truck-Routing
>>>>>>> c431f04352aa1a4e367fa9b8ac5d7add55981d04
