import json
from datetime import datetime, timezone

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import planning
from .errors import PlanError

INTERVALS = (10, 25, 50)


def parse(body):
    origin = str(body.get("origin", "")).strip()
    destination = str(body.get("destination", "")).strip()
    if not origin or not destination:
        raise PlanError("Origin and destination are required")
    try:
        departure = datetime.fromisoformat(str(body.get("departure", "")).replace("Z", "+00:00"))
    except ValueError:
        raise PlanError("Departure must be an ISO date/time")
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=timezone.utc)
    try:
        load = float(body.get("load_lbs"))
    except (TypeError, ValueError):
        raise PlanError("Load weight must be a number")
    if not 0 <= load <= 200000:
        raise PlanError("Load weight must be between 0 and 200,000 lb")
    interval = int(body.get("interval", 25))
    if interval not in INTERVALS:
        raise PlanError("Interval must be 10, 25 or 50 miles")
    return {
        "origin": origin,
        "destination": destination,
        "departure": departure,
        "load_lbs": load,
        "interval": interval,
    }


@csrf_exempt
@require_POST
def plan(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    try:
        return JsonResponse(planning.plan(**parse(body)))
    except PlanError as exc:
        return JsonResponse({"error": str(exc)}, status=exc.status)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})
