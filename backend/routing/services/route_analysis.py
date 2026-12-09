
from .google_routes import get_routes
from .geometry import generate_checkpoints
from .eta import estimate_checkpoint_arrival_times, parse_google_duration
import math
from datetime import datetime, timedelta, timezone
from routing.exceptions import RouteTooShortError

from .assessment import (
    evaluate_route_weather,
    aggregate_route_risk,
    recommend_routes,
)


METERS_PER_MILE = 1609.344
MINIMUM_ROUTE_DISTANCE_MILES = 10

def calculate_required_forecast_hours(
    departure_time: str,
    slider_hours: int,
    max_route_duration_seconds: float,
) -> int:
    """
    Calculate how many forecast hours Google must return.

    Forecasts start at the current hour.

    We need coverage for:
      1. The entire departure-to-slider-end window.
      2. The arrival time at the final checkpoint.

    An extra hour is requested to cover the hourly interval
    containing the final required timestamp.
    """

    departure = datetime.fromisoformat(
        departure_time.replace("Z", "+00:00")
    )

    if departure.utcoffset() is None:
        raise ValueError("Departure time must include a timezone.")

    if isinstance(slider_hours, bool) or not isinstance(slider_hours, int):
        raise ValueError("slider_hours must be an integer.")

    if not 1 <= slider_hours <= 48:
        raise ValueError("slider_hours must be between 1 and 48.")

    if not math.isfinite(max_route_duration_seconds):
        raise ValueError("Route duration must be finite.")

    now = datetime.now(timezone.utc)

    # Google's forecast begins at the current hour.
    current_hour = now.replace(
        minute=0,
        second=0,
        microsecond=0,
    )

    if departure < current_hour:
        raise ValueError(
            "Departure time is before the current forecast window. "
            "A complete future forecast slider cannot be generated."
        )

    # Ensure we cover the final slider position AND its hourly interval.
    required_hours_after_departure = max(
        float(slider_hours),
        max_route_duration_seconds / 3600,
    )

    forecast_end = departure + timedelta(
        hours=required_hours_after_departure + 1
    )

    hours_needed = math.ceil(
        (forecast_end - current_hour).total_seconds() / 3600
    )

    if hours_needed > 240:
        raise ValueError(
            f"Required forecast horizon is {hours_needed} hours. "
            "Google Weather API supports a maximum of 240 hours."
        )

    return max(1, hours_needed)


def analyze_single_route(
    route: dict,
    route_number: int,
    departure_time: str,
    load_weight_lbs: float,
    checkpoint_interval_miles: int,
    forecast_horizon_hours: int,
    slider_hours: int,
    checkpoint_limit: int | None = None,
) -> dict:
    """
    Process one Google alternative route.

    1. Generate checkpoints.
    2. Calculate checkpoint ETAs.
    3. Retrieve and evaluate weather.
    4. Aggregate route-level risk.

    checkpoint_limit is an optional development/testing limit.
    Production analysis should leave it as None.
    """

    encoded_polyline = (
        route.get("polyline", {}).get("encodedPolyline")
    )

    if not encoded_polyline:
        raise ValueError(
            f"Route {route_number} does not contain an encoded polyline."
        )

    # -------------------------------------------------
    # 1. Generate checkpoints
    # -------------------------------------------------

    checkpoint_result = generate_checkpoints(
        encoded_polyline=encoded_polyline,
        interval_miles=checkpoint_interval_miles,
    )

    all_checkpoints = checkpoint_result["checkpoints"]

    # Optional limit for inexpensive integration tests.
    if checkpoint_limit is not None:

        if (
            isinstance(checkpoint_limit, bool)
            or not isinstance(checkpoint_limit, int)
            or checkpoint_limit <= 0
        ):
            raise ValueError(
                "checkpoint_limit must be a positive integer."
            )

        checkpoints_to_evaluate = all_checkpoints[:checkpoint_limit]

    else:
        checkpoints_to_evaluate = all_checkpoints

    # -------------------------------------------------
    # 2. Calculate checkpoint arrival times
    # -------------------------------------------------

    result = estimate_checkpoint_arrival_times(
        checkpoint_result=checkpoint_result,
        departure_time=departure_time,
        route_duration=route["duration"],
    )

    # Keep the ETA information aligned with the checkpoints
    # selected for weather evaluation.
    if checkpoint_limit is not None:
        checkpoints_to_evaluate = result["checkpoints"][:checkpoint_limit]
    else:
        checkpoints_to_evaluate = result["checkpoints"]

    # -------------------------------------------------
    # 3. Retrieve weather and evaluate checkpoint risks
    # -------------------------------------------------

    route_weather = evaluate_route_weather(
        checkpoints=checkpoints_to_evaluate,
        load_weight_lbs=load_weight_lbs,
        departure_time=departure_time,
        hours=forecast_horizon_hours,
        heatmap_hours=slider_hours,
    )

    # -------------------------------------------------
    # 4. Aggregate route-level risk
    # -------------------------------------------------

    route_distance_miles = (
        result["geometry_distance_meters"] / METERS_PER_MILE
    )

    route_summary = aggregate_route_risk(
        checkpoint_assessments=route_weather["assessments"],
        route_distance_miles=route_distance_miles,
        checkpoint_interval_miles=checkpoint_interval_miles,
    )

    # -------------------------------------------------
    # 5. Prepare route information
    # -------------------------------------------------

    route_labels = route.get("routeLabels", [])

    route_label = (
        route_labels[0]
        if route_labels
        else "UNKNOWN"
    )

    duration_seconds = parse_google_duration(route["duration"])

    return {
        "route_id": f"route_{route_number}",
        "route_label": route_label,

        "distance_miles": round(route_distance_miles, 2),

        "duration": route["duration"],
        "duration_seconds": duration_seconds,
        "duration_hours": round(duration_seconds / 3600, 2),

        "static_duration": route.get("staticDuration"),

        "encoded_polyline": encoded_polyline,

        "checkpoint_count": len(all_checkpoints),
        "evaluated_checkpoint_count": len(route_weather["assessments"]),

        "checkpoints": route_weather["assessments"],

        "summary": route_summary,
    }


def analyze_routes(
    origin: str,
    destination: str,
    departure_time: str,
    load_weight_lbs: float,
    checkpoint_interval_miles: int,
    slider_hours: int = 48,
    checkpoint_limit: int | None = None,
) -> dict:
    """
    Orchestrate the complete analysis of all Google alternative routes.

    1. Retrieve alternative routes.
    2. Analyse each route independently.
    3. Aggregate each route's weather risks.
    4. Rank the alternatives and produce a recommendation.
    """

    # -------------------------------------------------
    # 1. Retrieve alternative routes
    # -------------------------------------------------

    routes = get_routes(
        origin=origin,
        destination=destination,
        departure_time=departure_time,
    )

    if not routes:
        raise RuntimeError("Google Routes API returned no available routes.")

    eligible_routes = []
    excluded_routes = []

    for route in routes:
        distance_miles = route["distanceMeters"] / METERS_PER_MILE

        if distance_miles >= MINIMUM_ROUTE_DISTANCE_MILES:
            eligible_routes.append(route)
        else:
            excluded_routes.append({
                "distance_miles": round(distance_miles, 2),
                "reason": "ROUTE_TOO_SHORT",
            })

    if not eligible_routes:
        shortest_distance = min(
            route["distanceMeters"] / METERS_PER_MILE
            for route in routes
        )

        raise RouteTooShortError(
            shortest_distance_miles=round(shortest_distance, 2)
        )

    routes = eligible_routes
    
    if not routes:
        raise RuntimeError(
            "Google Routes API did not return any routes."
        )
    
    max_route_duration_seconds = max(
        parse_google_duration(route["duration"])
        for route in routes
    )

    forecast_horizon_hours = calculate_required_forecast_hours(
        departure_time=departure_time,
        slider_hours=slider_hours,
        max_route_duration_seconds=max_route_duration_seconds,
    )

    # -------------------------------------------------
    # 2. Analyse each alternative route
    # -------------------------------------------------

    analysed_routes = []

    for index, route in enumerate(routes, start=1):

        route_result = analyze_single_route(
            route=route,
            route_number=index,
            departure_time=departure_time,
            load_weight_lbs=load_weight_lbs,
            checkpoint_interval_miles=checkpoint_interval_miles,
            forecast_horizon_hours=forecast_horizon_hours,
            slider_hours=slider_hours,
            checkpoint_limit=checkpoint_limit,
        )

        analysed_routes.append(route_result)

    # -------------------------------------------------
    # 3. Prepare input for the recommendation function
    # -------------------------------------------------

    route_options = [
        {
            "route_id": route["route_id"],
            "route_label": route["route_label"],
            "duration": route["duration"],
            "summary": route["summary"],
        }
        for route in analysed_routes
    ]

    # -------------------------------------------------
    # 4. Generate route recommendation
    # -------------------------------------------------

    recommendation = recommend_routes(route_options)

    # -------------------------------------------------
    # 5. Return complete analysis
    # -------------------------------------------------

    return {
        "request": {
            "origin": origin,
            "destination": destination,
            "departure_time": departure_time,
            "load_weight_lbs": load_weight_lbs,
            "checkpoint_interval_miles": checkpoint_interval_miles,
            "slider_hours": slider_hours,
            "forecast_horizon_hours": forecast_horizon_hours,
        },

        "route_count": len(analysed_routes),

        "routes": analysed_routes,

        "recommendation": recommendation,
    }
