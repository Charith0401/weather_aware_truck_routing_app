
from .google_routes import get_routes
from .geometry import generate_checkpoints
from .eta import estimate_checkpoint_arrival_times, parse_google_duration
import math
from datetime import datetime, timedelta, timezone
from routing.exceptions import RouteTooShortError

from .assessment import (
    evaluate_route_weather,
    evaluate_routes_weather_open_meteo,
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


def calculate_required_open_meteo_forecast_hours(
    departure_time: str,
    slider_hours: int,
    max_route_duration_seconds: float,
) -> int:
    """
    Calculate the number of hourly intervals Open-Meteo must return.

    Forecasts start at the beginning of the departure hour.

    We need coverage for:
      1. The complete departure-relative heatmap window.
      2. The latest checkpoint arrival across the available routes.
      3. The following timestamp needed for precipitation matching.
    """

    if not isinstance(departure_time, str):
        raise ValueError("departure_time must be a timestamp string.")

    try:
        departure = datetime.fromisoformat(
            departure_time.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError(
            f"Invalid departure timestamp: {departure_time}"
        ) from exc

    if departure.tzinfo is None or departure.utcoffset() is None:
        raise ValueError("Departure time must include a timezone.")

    if (
        isinstance(slider_hours, bool)
        or not isinstance(slider_hours, int)
        or not 1 <= slider_hours <= 48
    ):
        raise ValueError("slider_hours must be between 1 and 48.")

    if isinstance(max_route_duration_seconds, bool):
        raise ValueError("Route duration must be numeric.")

    try:
        max_route_duration_seconds = float(max_route_duration_seconds)
    except (TypeError, ValueError) as exc:
        raise ValueError("Route duration must be numeric.") from exc

    if (
        not math.isfinite(max_route_duration_seconds)
        or max_route_duration_seconds <= 0
    ):
        raise ValueError("Route duration must be positive and finite.")

    departure_utc = departure.astimezone(timezone.utc)

    # Open-Meteo starts at the beginning of the departure hour.
    forecast_start = departure_utc.replace(
        minute=0,
        second=0,
        microsecond=0,
    )

    # Cover whichever is longer: the heatmap or the longest route.
    required_duration_hours = max(
        float(slider_hours),
        max_route_duration_seconds / 3600,
    )

    latest_required_time = departure_utc + timedelta(
        hours=required_duration_hours
    )

    # Precipitation at this timestamp covers the preceding hour.
    latest_precipitation_timestamp = (
        latest_required_time.replace(
            minute=0,
            second=0,
            microsecond=0,
        )
        + timedelta(hours=1)
    )

    forecast_hours = int(
        (
            latest_precipitation_timestamp - forecast_start
        ).total_seconds() / 3600
    )

    if not 1 <= forecast_hours <= 384:
        raise ValueError(
            f"Required Open-Meteo forecast horizon is "
            f"{forecast_hours} hours. The configured maximum is 384 hours."
        )

    return forecast_hours


def prepare_single_route(
    route: dict,
    route_number: int,
    departure_time: str,
    checkpoint_interval_miles: int,
    checkpoint_limit: int | None = None,
) -> dict:
    """
    Prepare one route for weather assessment.

    1. Generate checkpoints.
    2. Calculate checkpoint ETAs.
    3. Return the prepared route data.

    No weather API requests are made here.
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

    if checkpoint_limit is not None:
        if (
            isinstance(checkpoint_limit, bool)
            or not isinstance(checkpoint_limit, int)
            or checkpoint_limit <= 0
        ):
            raise ValueError(
                "checkpoint_limit must be a positive integer."
            )

    # -------------------------------------------------
    # 2. Calculate checkpoint arrival times
    # -------------------------------------------------

    eta_result = estimate_checkpoint_arrival_times(
        checkpoint_result=checkpoint_result,
        departure_time=departure_time,
        route_duration=route["duration"],
    )

    checkpoints_to_evaluate = eta_result["checkpoints"]

    if checkpoint_limit is not None:
        checkpoints_to_evaluate = checkpoints_to_evaluate[
            :checkpoint_limit
        ]

    # -------------------------------------------------
    # 3. Return prepared route data
    # -------------------------------------------------

    return {
        "route": route,
        "route_number": route_number,
        "encoded_polyline": encoded_polyline,
        "checkpoint_count": len(all_checkpoints),
        "checkpoints": checkpoints_to_evaluate,
        "geometry_distance_meters": (
            eta_result["geometry_distance_meters"]
        ),
    }


def finalize_single_route(
    prepared_route: dict,
    route_weather: dict,
    checkpoint_interval_miles: int,
) -> dict:
    """
    Finalize one prepared route after its weather assessments
    have been retrieved.

    1. Aggregate route-level risk.
    2. Construct the route response.
    """

    route = prepared_route["route"]

    # -------------------------------------------------
    # 1. Aggregate route-level risk
    # -------------------------------------------------

    route_distance_miles = (
        prepared_route["geometry_distance_meters"]
        / METERS_PER_MILE
    )

    route_summary = aggregate_route_risk(
        checkpoint_assessments=route_weather["assessments"],
        route_distance_miles=route_distance_miles,
        checkpoint_interval_miles=checkpoint_interval_miles,
    )

    # -------------------------------------------------
    # 2. Prepare route information
    # -------------------------------------------------

    route_labels = route.get("routeLabels", [])

    route_label = (
        route_labels[0]
        if route_labels
        else "UNKNOWN"
    )

    duration_seconds = parse_google_duration(route["duration"])

    return {
        "route_id": f"route_{prepared_route['route_number']}",
        "route_label": route_label,

        "distance_miles": round(route_distance_miles, 2),

        "duration": route["duration"],
        "duration_seconds": duration_seconds,
        "duration_hours": round(duration_seconds / 3600, 2),

        "static_duration": route.get("staticDuration"),

        "encoded_polyline": prepared_route["encoded_polyline"],

        "checkpoint_count": prepared_route["checkpoint_count"],
        "evaluated_checkpoint_count": len(
            route_weather["assessments"]
        ),

        "checkpoints": route_weather["assessments"],

        "summary": route_summary,
    }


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
    Backwards-compatible function for analysing one route.

    The main analyze_routes() orchestrator uses the shared
    worker pool across all routes instead.
    """

    prepared_route = prepare_single_route(
        route=route,
        route_number=route_number,
        departure_time=departure_time,
        checkpoint_interval_miles=checkpoint_interval_miles,
        checkpoint_limit=checkpoint_limit,
    )

    route_weather = evaluate_route_weather(
        checkpoints=prepared_route["checkpoints"],
        load_weight_lbs=load_weight_lbs,
        departure_time=departure_time,
        hours=forecast_horizon_hours,
        heatmap_hours=slider_hours,
    )

    return finalize_single_route(
        prepared_route=prepared_route,
        route_weather=route_weather,
        checkpoint_interval_miles=checkpoint_interval_miles,
    )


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

    forecast_horizon_hours = calculate_required_open_meteo_forecast_hours(
        departure_time=departure_time,
        slider_hours=slider_hours,
        max_route_duration_seconds=max_route_duration_seconds,
    )

    # -------------------------------------------------
    # 2. Prepare all alternative routes
    # -------------------------------------------------

    prepared_routes = []

    for index, route in enumerate(routes, start=1):

        prepared_route = prepare_single_route(
            route=route,
            route_number=index,
            departure_time=departure_time,
            checkpoint_interval_miles=checkpoint_interval_miles,
            checkpoint_limit=checkpoint_limit,
        )

        prepared_routes.append(prepared_route)


    # -------------------------------------------------
    # 3. Evaluate every route's checkpoints concurrently
    # -------------------------------------------------

    route_weather_results = evaluate_routes_weather_open_meteo(
        route_checkpoints=[
            prepared_route["checkpoints"]
            for prepared_route in prepared_routes
        ],
        load_weight_lbs=load_weight_lbs,
        departure_time=departure_time,
        hours=forecast_horizon_hours,
        heatmap_hours=slider_hours,
    )


    # -------------------------------------------------
    # 4. Reassemble individual route results
    # -------------------------------------------------

    analysed_routes = []

    for prepared_route, route_weather in zip(
        prepared_routes,
        route_weather_results,
    ):

        route_result = finalize_single_route(
            prepared_route=prepared_route,
            route_weather=route_weather,
            checkpoint_interval_miles=checkpoint_interval_miles,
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
