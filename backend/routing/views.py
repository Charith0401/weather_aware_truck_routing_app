from django.shortcuts import render

# Create your views here.

import json
import logging
import math

from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt

from requests.exceptions import RequestException

from .services.route_analysis import analyze_routes
from routing.exceptions import RouteTooShortError


logger = logging.getLogger(__name__)

@csrf_exempt
@require_POST
def route_analysis_view(request):
    """
    HTTP endpoint for analysing alternative weather-aware routes.
    """

    # -----------------------------------------------
    # 1. Parse the JSON request body
    # -----------------------------------------------

    try:
        payload = json.loads(request.body)

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "Request body must contain valid JSON."},
            status=400,
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {"error": "JSON request body must be an object."},
            status=400,
        )

    # -----------------------------------------------
    # 2. Validate origin and destination
    # -----------------------------------------------

    origin = payload.get("origin")
    destination = payload.get("destination")

    if not isinstance(origin, str) or not origin.strip():
        return JsonResponse(
            {"error": "A valid origin is required."},
            status=400,
        )

    if not isinstance(destination, str) or not destination.strip():
        return JsonResponse(
            {"error": "A valid destination is required."},
            status=400,
        )

    origin = origin.strip()
    destination = destination.strip()

    # -----------------------------------------------
    # 3. Validate departure time
    # -----------------------------------------------

    departure_time = payload.get("departure_time")

    if not isinstance(departure_time, str):
        return JsonResponse(
            {"error": "A departure_time is required."},
            status=400,
        )

    try:
        departure = datetime.fromisoformat(
            departure_time.replace("Z", "+00:00")
        )

        if departure.tzinfo is None or departure.utcoffset() is None:
            raise ValueError("Timezone information is required.")

    except ValueError:
        return JsonResponse(
            {
                "error": (
                    "departure_time must be a valid ISO 8601 "
                    "timestamp with a timezone offset."
                )
            },
            status=400,
        )

    # -----------------------------------------------
    # 4. Validate truck load weight
    # -----------------------------------------------

    load_weight_lbs = payload.get("load_weight_lbs")

    if (
        isinstance(load_weight_lbs, bool)
        or not isinstance(load_weight_lbs, (int, float))
        or not math.isfinite(load_weight_lbs)
        or load_weight_lbs < 0
    ):
        return JsonResponse(
            {
                "error": (
                    "load_weight_lbs must be a non-negative "
                    "finite number."
                )
            },
            status=400,
        )

    # -----------------------------------------------
    # 5. Validate checkpoint interval
    # -----------------------------------------------

    checkpoint_interval_miles = payload.get(
        "checkpoint_interval_miles"
    )

    if (
        isinstance(checkpoint_interval_miles, bool)
        or not isinstance(checkpoint_interval_miles, int)
        or checkpoint_interval_miles not in (10, 25, 50)
    ):
        return JsonResponse(
            {
                "error": (
                    "checkpoint_interval_miles must be "
                    "10, 25 or 50."
                )
            },
            status=400,
        )

    # -----------------------------------------------
    # 6. Validate slider range
    # -----------------------------------------------

    slider_hours = payload.get("slider_hours", 48)

    if (
        isinstance(slider_hours, bool)
        or not isinstance(slider_hours, int)
        or not 1 <= slider_hours <= 48
    ):
        return JsonResponse(
            {
                "error": (
                    "slider_hours must be an integer "
                    "between 1 and 48."
                )
            },
            status=400,
        )

    # -----------------------------------------------
    # 7. Run the complete route analysis
    # -----------------------------------------------

    try:
        analysis = analyze_routes(
            origin=origin,
            destination=destination,
            departure_time=departure_time,
            load_weight_lbs=float(load_weight_lbs),
            checkpoint_interval_miles=checkpoint_interval_miles,
            slider_hours=slider_hours,
        )

        return JsonResponse(
            analysis,
            status=200,
            json_dumps_params={"allow_nan": False},
        )

    except RouteTooShortError as exc:
        return JsonResponse(
            {
                "error": {
                    "code": "ROUTE_TOO_SHORT",
                    "message": str(exc),
                    "minimum_distance_miles": exc.minimum_distance_miles,
                    "shortest_route_distance_miles": exc.shortest_distance_miles,
                }
            },
            status=422,
        )

    except ValueError as exc:
        return JsonResponse(
            {"error": str(exc)},
            status=400,
        )

    except (RuntimeError, RequestException):
        logger.exception("An upstream routing or weather API failed.")

        return JsonResponse(
            {
                "error": (
                    "The routing or weather service could not "
                    "complete the analysis. Please try again later."
                )
            },
            status=502,
        )

    except Exception:
        logger.exception("Unexpected error during route analysis.")

        return JsonResponse(
            {"error": "An unexpected server error occurred."},
            status=500,
        )
