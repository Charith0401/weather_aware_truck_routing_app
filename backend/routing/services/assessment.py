from datetime import datetime, timedelta, timezone

from .weather_risk import (
    evaluate_weather_risk,
    evaluate_open_meteo_weather_risk,
)

from .google_weather import get_hourly_forecast
from .open_meteo import get_bulk_hourly_forecasts

import math
from concurrent.futures import ThreadPoolExecutor
import logging
import time

logger = logging.getLogger(__name__)

RISK_SCORES = {
    "LOW": 1,
    "MODERATE": 2,
    "HIGH": 3,
    "SEVERE": 4,
    "NO_TRAVEL": 5,
}

def _parse_timestamp(value: str, field_name: str) -> datetime:
    """Parse an ISO 8601 timestamp and require timezone information."""

    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a timestamp string.")

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError(
            f"Invalid timestamp for {field_name}: {value}"
        ) from exc

    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError(
            f"{field_name} must include timezone information."
        )

    return timestamp


def find_matching_forecast_hour(
    estimated_arrival: str,
    forecast_hours: list[dict],
) -> dict | None:
    """
    Find the hourly forecast interval containing the checkpoint ETA.

    The interval is treated as:
        startTime <= estimated_arrival < endTime

    Returns None if no forecast interval covers the arrival time.
    """

    arrival_time = _parse_timestamp(
        estimated_arrival,
        "estimated_arrival",
    )

    if not isinstance(forecast_hours, list):
        raise TypeError("forecast_hours must be a list.")

    for forecast_hour in forecast_hours:
        if not isinstance(forecast_hour, dict):
            continue

        interval = forecast_hour.get("interval")

        if not isinstance(interval, dict):
            continue

        start_time = _parse_timestamp(
            interval.get("startTime"),
            "forecast startTime",
        )

        end_time = _parse_timestamp(
            interval.get("endTime"),
            "forecast endTime",
        )

        if end_time <= start_time:
            raise ValueError("Forecast interval end must follow its start.")

        if start_time <= arrival_time < end_time:
            return forecast_hour

    return None


def find_matching_open_meteo_forecast_hour(
    estimated_arrival: str,
    forecast_hours: list[dict],
) -> dict | None:
    """
    Match Open-Meteo hourly data to a checkpoint ETA.

    Wind:
        Uses the instantaneous reading at the start of
        the hour containing the ETA.

    Precipitation:
        Uses the preceding-hour accumulation whose interval
        contains the ETA.

    Returns a combined weather record compatible with
    _normalize_open_meteo_hour().
    """

    arrival_time = _parse_timestamp(
        estimated_arrival,
        "estimated_arrival",
    )

    if not isinstance(forecast_hours, list):
        raise TypeError("forecast_hours must be a list.")

    # Build a lookup using Unix timestamps.
    forecasts_by_time = {}

    for forecast in forecast_hours:
        if not isinstance(forecast, dict):
            continue

        
        timestamp = forecast.get("time_unix")

        if isinstance(timestamp, bool):
            continue

        if isinstance(timestamp, float):
            if not math.isfinite(timestamp) or not timestamp.is_integer():
                continue
        elif not isinstance(timestamp, int):
            continue

        forecasts_by_time[int(timestamp)] = forecast


    if not forecasts_by_time:
        return None

    # Open-Meteo timestamps are UTC Unix timestamps.
    arrival_timestamp = arrival_time.timestamp()

    # Beginning of the hour containing the ETA.
    hour_start = (
        math.floor(arrival_timestamp / 3600) * 3600
    )

    # Precipitation is accumulated over the preceding hour.
    # Therefore, the record at the next hour represents
    # precipitation during [hour_start, hour_start + 3600).
    precipitation_timestamp = hour_start + 3600

    wind_forecast = forecasts_by_time.get(hour_start)
    precipitation_forecast = forecasts_by_time.get(
        precipitation_timestamp
    )

    if wind_forecast is None and precipitation_forecast is None:
        return None

    return {
        # Instantaneous measurement at the start of ETA hour.
        "wind_speed_mph": (
            wind_forecast.get("wind_speed_mph")
            if wind_forecast is not None
            else None
        ),

        # Accumulated measurements for the hour containing ETA.
        "rain_inches_per_hour": (
            precipitation_forecast.get("rain_inches_per_hour")
            if precipitation_forecast is not None
            else None
        ),

        "snowfall_inches_per_hour": (
            precipitation_forecast.get("snowfall_inches_per_hour")
            if precipitation_forecast is not None
            else None
        ),

        # Useful metadata for debugging.
        "wind_time_unix": hour_start,
        "precipitation_interval_start_unix": hour_start,
        "precipitation_interval_end_unix": precipitation_timestamp,
    }


def evaluate_checkpoint_weather(
    checkpoint: dict,
    forecast_hours: list[dict],
    load_weight_lbs: float,
) -> dict:
    """
    Match a checkpoint to its forecast hour and evaluate its weather risk.
    """

    if not isinstance(checkpoint, dict):
        raise TypeError("checkpoint must be a dictionary.")

    estimated_arrival = checkpoint.get("estimated_arrival")

    if not estimated_arrival:
        raise ValueError("Checkpoint is missing estimated_arrival.")

    matching_forecast = find_matching_forecast_hour(
        estimated_arrival=estimated_arrival,
        forecast_hours=forecast_hours,
    )

    if matching_forecast is None:
        risk_assessment = {
            "overall_risk": "UNAVAILABLE",
            "assessment_status": "UNAVAILABLE",
            "wind": {
                "speed_mph": None,
                "risk": "UNAVAILABLE",
            },
            "precipitation": {
                "type": "UNKNOWN",
                "quantity": None,
                "unit": "INCHES",
                "risk": "UNAVAILABLE",
            },
            "reasons": [],
            "issues": [
                (
                    "No hourly forecast interval covers "
                    f"the checkpoint arrival time: {estimated_arrival}."
                )
            ],
        }

        forecast_interval = None
        weather_condition = None

    else:
        risk_assessment = evaluate_weather_risk(
            forecast_hour=matching_forecast,
            load_weight_lbs=load_weight_lbs,
        )

        forecast_interval = matching_forecast.get("interval")

        condition_data = matching_forecast.get("weatherCondition")
        if not isinstance(condition_data, dict):
            condition_data = {}

        description = condition_data.get("description")
        if not isinstance(description, dict):
            description = {}

        weather_condition = description.get("text")

    return {
        "checkpoint": {
            "sequence": checkpoint.get("sequence"),
            "distance_from_origin_miles": checkpoint.get(
                "distance_from_origin_miles"
            ),
            "latitude": checkpoint.get("latitude"),
            "longitude": checkpoint.get("longitude"),
            "estimated_arrival": estimated_arrival,
        },
        "forecast_interval": forecast_interval,
        "weather_condition": weather_condition,
        "risk_assessment": risk_assessment,
    }


def evaluate_open_meteo_checkpoint_weather(
    checkpoint: dict,
    forecast_hours: list[dict],
    load_weight_lbs: float,
) -> dict:
    """Evaluate one checkpoint using an Open-Meteo forecast."""

    if not isinstance(checkpoint, dict):
        raise TypeError("checkpoint must be a dictionary.")

    estimated_arrival = checkpoint.get("estimated_arrival")

    if not estimated_arrival:
        raise ValueError("Checkpoint is missing estimated_arrival.")

    matching_forecast = find_matching_open_meteo_forecast_hour(
        estimated_arrival=estimated_arrival,
        forecast_hours=forecast_hours,
    )

    if matching_forecast is None:
        risk_assessment = {
            "overall_risk": "UNAVAILABLE",
            "assessment_status": "UNAVAILABLE",
            "wind": {
                "speed_mph": None,
                "risk": "UNAVAILABLE",
            },
            "precipitation": {
                "type": "UNKNOWN",
                "quantity": None,
                "unit": "INCHES",
                "risk": "UNAVAILABLE",
            },
            "reasons": [],
            "issues": [
                (
                    "No Open-Meteo forecast data covers "
                    f"the checkpoint arrival time: {estimated_arrival}."
                )
            ],
        }

        forecast_interval = None

    else:
        risk_assessment = evaluate_open_meteo_weather_risk(
            matching_forecast,
            load_weight_lbs,
        )

        interval_start = datetime.fromtimestamp(
            matching_forecast["precipitation_interval_start_unix"],
            tz=timezone.utc,
        )

        interval_end = datetime.fromtimestamp(
            matching_forecast["precipitation_interval_end_unix"],
            tz=timezone.utc,
        )

        forecast_interval = {
            "startTime": interval_start.isoformat().replace("+00:00", "Z"),
            "endTime": interval_end.isoformat().replace("+00:00", "Z"),
        }

    return {
        "checkpoint": {
            "sequence": checkpoint.get("sequence"),
            "distance_from_origin_miles": checkpoint.get(
                "distance_from_origin_miles"
            ),
            "latitude": checkpoint.get("latitude"),
            "longitude": checkpoint.get("longitude"),
            "estimated_arrival": estimated_arrival,
        },
        "forecast_interval": forecast_interval,
        "weather_condition": None,
        "risk_assessment": risk_assessment,
    }


def build_open_meteo_heatmap_forecasts(
    forecast_hours: list[dict],
    departure_time: str,
    load_weight_lbs: float,
    heatmap_hours: int = 48,
) -> dict:
    """
    Build departure-relative heatmap forecasts from Open-Meteo data.
    """

    departure = _parse_timestamp(
        departure_time,
        "departure_time",
    )

    if (
        isinstance(heatmap_hours, bool)
        or not isinstance(heatmap_hours, int)
        or not 1 <= heatmap_hours <= 48
    ):
        raise ValueError("heatmap_hours must be between 1 and 48.")

    hourly_forecasts = []
    covered_offsets = set()

    for offset in range(heatmap_hours + 1):
        target_time = departure + timedelta(hours=offset)

        matching_forecast = find_matching_open_meteo_forecast_hour(
            estimated_arrival=target_time.isoformat(),
            forecast_hours=forecast_hours,
        )

        if matching_forecast is None:
            continue

        hourly_risk = evaluate_open_meteo_weather_risk(
            matching_forecast,
            load_weight_lbs,
        )

        rain = matching_forecast.get("rain_inches_per_hour")
        snow = matching_forecast.get("snowfall_inches_per_hour")
        wind_speed = matching_forecast.get("wind_speed_mph")

        if rain is None or snow is None:
            precipitation_type = "UNKNOWN"
        elif rain > 0 and snow > 0:
            precipitation_type = "RAIN_AND_SNOW"
        elif rain > 0:
            precipitation_type = "RAIN"
        elif snow > 0:
            precipitation_type = "SNOW"
        else:
            precipitation_type = "NONE"

        interval_start = datetime.fromtimestamp(
            matching_forecast["precipitation_interval_start_unix"],
            tz=timezone.utc,
        )

        interval_end = datetime.fromtimestamp(
            matching_forecast["precipitation_interval_end_unix"],
            tz=timezone.utc,
        )

        # Keep the existing response structure used by the frontend.
        hourly_forecasts.append({
            "interval": {
                "startTime": interval_start.isoformat().replace(
                    "+00:00", "Z"
                ),
                "endTime": interval_end.isoformat().replace(
                    "+00:00", "Z"
                ),
            },
            "slider_offsets": [offset],

            "weather_condition": {
                "type": precipitation_type,
                "description": None,
            },

            # These variables are not currently requested from Open-Meteo.
            "temperature": None,

            "wind": {
                "speed": (
                    {
                        "value": wind_speed,
                        "unit": "MILES_PER_HOUR",
                    }
                    if wind_speed is not None
                    else None
                )
            },

            "precipitation": {
                "probability": {
                    "type": precipitation_type,
                },
                "qpf": (
                    {
                        "quantity": rain,
                        "unit": "INCHES",
                    }
                    if rain is not None
                    else None
                ),
                "snowQpf": (
                    {
                        "quantity": snow,
                        "unit": "INCHES",
                    }
                    if snow is not None
                    else None
                ),
            },

            "risk_assessment": hourly_risk,
        })

        covered_offsets.add(offset)

    missing_offsets = [
        offset
        for offset in range(heatmap_hours + 1)
        if offset not in covered_offsets
    ]

    return {
        "hourly_forecasts": hourly_forecasts,
        "heatmap_coverage": {
            "status": "COMPLETE" if not missing_offsets else "PARTIAL",
            "slider_hours": heatmap_hours,
            "covered_positions": len(covered_offsets),
            "total_positions": heatmap_hours + 1,
            "missing_offsets": missing_offsets,
        },
    }


def build_heatmap_forecasts(
    forecast_hours: list[dict],
    departure_time: str,
    load_weight_lbs: float,
    heatmap_hours: int = 48,
) -> dict:
    """
    Extract forecasts needed by the departure-relative heatmap.

    Slider positions are 0, 1, 2 ... 48 hours after departure.

    Each hourly record also gets a risk assessment so React
    does not need to implement weather-risk rules itself.
    """

    departure = _parse_timestamp(
        departure_time,
        "departure_time",
    )

    if (
        isinstance(heatmap_hours, bool)
        or not isinstance(heatmap_hours, int)
        or not 1 <= heatmap_hours <= 48
    ):
        raise ValueError("heatmap_hours must be between 1 and 48.")

    # The slider uses one-hour increments, including both endpoints.
    slider_times = [
        departure + timedelta(hours=offset)
        for offset in range(heatmap_hours + 1)
    ]

    hourly_forecasts = []
    covered_offsets = set()

    for forecast in forecast_hours:

        interval = forecast.get("interval", {})

        if not isinstance(interval, dict):
            continue

        try:
            start = _parse_timestamp(
                interval.get("startTime"),
                "forecast startTime",
            )

            end = _parse_timestamp(
                interval.get("endTime"),
                "forecast endTime",
            )
        except ValueError:
            continue

        if end <= start:
            continue

        # Find slider positions covered by this forecast interval.
        matched_offsets = [
            offset
            for offset, target_time in enumerate(slider_times)
            if start <= target_time < end
        ]

        if not matched_offsets:
            continue

        covered_offsets.update(matched_offsets)

        condition = forecast.get("weatherCondition", {})
        if not isinstance(condition, dict):
            condition = {}

        description = condition.get("description", {})
        if not isinstance(description, dict):
            description = {}

        # Evaluate weather using exactly the same rules
        # used for the checkpoint arrival assessment.
        hourly_risk = evaluate_weather_risk(
            forecast_hour=forecast,
            load_weight_lbs=load_weight_lbs,
        )

        hourly_forecasts.append({
            "interval": interval,
            "slider_offsets": matched_offsets,

            "weather_condition": {
                "type": condition.get("type"),
                "description": description.get("text"),
            },

            "temperature": forecast.get("temperature"),
            "wind": forecast.get("wind"),
            "precipitation": forecast.get("precipitation"),

            "risk_assessment": hourly_risk,
        })

    # Keep records in chronological order.
    hourly_forecasts.sort(
        key=lambda item: item["interval"]["startTime"]
    )

    missing_offsets = [
        offset
        for offset in range(heatmap_hours + 1)
        if offset not in covered_offsets
    ]

    return {
        "hourly_forecasts": hourly_forecasts,

        "heatmap_coverage": {
            "status": "COMPLETE" if not missing_offsets else "PARTIAL",
            "slider_hours": heatmap_hours,
            "covered_positions": len(covered_offsets),
            "total_positions": heatmap_hours + 1,
            "missing_offsets": missing_offsets,
        },
    }




def _evaluate_one_checkpoint(
    checkpoint: dict,
    load_weight_lbs: float,
    departure_time: str,
    hours: int,
    heatmap_hours: int,
) -> dict:
    """
    Retrieve and evaluate weather for one checkpoint.

    Also captures internal performance metrics.
    """

    worker_started = time.perf_counter()

    # Retrieve weather for this checkpoint.
    weather = get_hourly_forecast(
        latitude=checkpoint["latitude"],
        longitude=checkpoint["longitude"],
        hours=hours,
    )

    # Capture HTTP metrics from Google Weather retrieval.
    request_metrics = weather.get("_request_metrics", {})

    page_count = request_metrics.get("page_count", 0)
    http_seconds = request_metrics.get("http_seconds", 0.0)

    forecast_hours = weather.get("forecastHours", [])

    # Evaluate weather at the truck's estimated arrival time.
    assessment = evaluate_checkpoint_weather(
        checkpoint=checkpoint,
        forecast_hours=forecast_hours,
        load_weight_lbs=load_weight_lbs,
    )

    # Preserve hourly forecasts for the frontend heatmap.
    heatmap_data = build_heatmap_forecasts(
        forecast_hours=forecast_hours,
        departure_time=departure_time,
        load_weight_lbs=load_weight_lbs,
        heatmap_hours=heatmap_hours,
    )

    assessment.update(heatmap_data)

    worker_seconds = time.perf_counter() - worker_started

    return {
        "assessment": assessment,
        "metrics": {
            "page_count": page_count,
            "http_seconds": http_seconds,
            "worker_seconds": worker_seconds,
        },
    }



def evaluate_routes_weather(
    route_checkpoints: list[list[dict]],
    load_weight_lbs: float,
    departure_time: str,
    hours: int,
    heatmap_hours: int = 48,
    max_workers: int = 16,
) -> list[dict]:
    """
    Evaluate checkpoints belonging to multiple routes using
    one shared ThreadPoolExecutor.

    Captures aggregate performance metrics for the entire
    weather evaluation.
    """

    if not isinstance(route_checkpoints, list):
        raise TypeError("route_checkpoints must be a list.")

    if any(not isinstance(group, list) for group in route_checkpoints):
        raise TypeError("Each route's checkpoints must be a list.")

    if (
        isinstance(max_workers, bool)
        or not isinstance(max_workers, int)
        or not 1 <= max_workers <= 16
    ):
        raise ValueError("max_workers must be between 1 and 16.")

    # Flatten all route checkpoint groups.
    all_checkpoints = [
        checkpoint
        for checkpoints in route_checkpoints
        for checkpoint in checkpoints
    ]

    def worker(checkpoint: dict) -> dict:
        return _evaluate_one_checkpoint(
            checkpoint=checkpoint,
            load_weight_lbs=load_weight_lbs,
            departure_time=departure_time,
            hours=hours,
            heatmap_hours=heatmap_hours,
        )

    # -------------------------------------------------
    # Execute all checkpoint evaluations concurrently
    # -------------------------------------------------

    evaluation_started = time.perf_counter()

    with ThreadPoolExecutor(
        max_workers=max_workers,
        thread_name_prefix="weather",
    ) as executor:

        worker_results = list(
            executor.map(worker, all_checkpoints)
        )

    evaluation_seconds = time.perf_counter() - evaluation_started

    # -------------------------------------------------
    # Extract assessments and aggregate performance metrics
    # -------------------------------------------------

    all_assessments = [
        result["assessment"]
        for result in worker_results
    ]

    total_pages = sum(
        result["metrics"]["page_count"]
        for result in worker_results
    )

    total_http_seconds = sum(
        result["metrics"]["http_seconds"]
        for result in worker_results
    )

    total_worker_seconds = sum(
        result["metrics"]["worker_seconds"]
        for result in worker_results
    )

    slowest_worker_seconds = max(
        (
            result["metrics"]["worker_seconds"]
            for result in worker_results
        ),
        default=0.0,
    )

    # -------------------------------------------------
    # Log aggregate performance information
    # -------------------------------------------------

    checkpoint_count = len(all_checkpoints)

    logger.info(
        (
            "Weather evaluation completed | "
            "routes=%d | "
            "checkpoints=%d | "
            "workers=%d | "
            "http_requests=%d | "
            "evaluation_wall_seconds=%.2f | "
            "cumulative_http_seconds=%.2f | "
            "total_worker_seconds=%.2f | "
            "slowest_worker_seconds=%.2f"
        ),
        len(route_checkpoints),
        checkpoint_count,
        max_workers,
        total_pages,
        evaluation_seconds,
        total_http_seconds,
        total_worker_seconds,
        slowest_worker_seconds,
    )

    # -------------------------------------------------
    # Reconstruct the original route grouping
    # -------------------------------------------------

    route_results = []
    cursor = 0

    for checkpoints in route_checkpoints:
        end = cursor + len(checkpoints)

        route_assessments = all_assessments[cursor:end]

        route_results.append({
            "checkpoint_count": len(route_assessments),
            "assessments": route_assessments,
        })

        cursor = end

    return route_results

def evaluate_routes_weather_open_meteo(
    route_checkpoints: list[list[dict]],
    load_weight_lbs: float,
    departure_time: str,
    hours: int,
    heatmap_hours: int = 48,
) -> list[dict]:
    """
    Evaluate multiple routes using one Open-Meteo bulk request.

    Unlike the Google implementation, this does not require
    a ThreadPoolExecutor because weather data is fetched in bulk.
    """

    if not isinstance(route_checkpoints, list):
        raise TypeError("route_checkpoints must be a list.")

    if any(not isinstance(group, list) for group in route_checkpoints):
        raise TypeError("Each route's checkpoints must be a list.")

    departure = _parse_timestamp(
        departure_time,
        "departure_time",
    )

    # Flatten all route checkpoint groups while preserving order.
    all_checkpoints = [
        checkpoint
        for checkpoints in route_checkpoints
        for checkpoint in checkpoints
    ]

    # Nothing to fetch if there are no checkpoints.
    if not all_checkpoints:
        return [
            {
                "checkpoint_count": 0,
                "assessments": [],
            }
            for _ in route_checkpoints
        ]

    # Open-Meteo supports up to 1,000 locations in one request.
    if len(all_checkpoints) > 1000:
        raise ValueError(
            "Too many checkpoints for one Open-Meteo request. "
            "The maximum is 1,000 locations."
        )

    locations = [
        (
            checkpoint["latitude"],
            checkpoint["longitude"],
        )
        for checkpoint in all_checkpoints
    ]

    evaluation_started = time.perf_counter()

    # Fetch all checkpoint forecasts in one HTTP request.
    bulk_forecasts = get_bulk_hourly_forecasts(
        locations=locations,
        departure_time=departure,
        hours=hours,
    )

    if (
        not isinstance(bulk_forecasts, list)
        or len(bulk_forecasts) != len(all_checkpoints)
    ):
        raise RuntimeError(
            "Open-Meteo returned an unexpected number of location forecasts."
        )

    all_assessments = []

    # Each bulk forecast corresponds to the checkpoint at the same index.
    for checkpoint, location_forecast in zip(
        all_checkpoints,
        bulk_forecasts,
    ):
        if not isinstance(location_forecast, dict):
            raise RuntimeError(
                "Open-Meteo returned an invalid location forecast."
            )

        forecast_hours = location_forecast.get("hourly", [])

        assessment = evaluate_open_meteo_checkpoint_weather(
            checkpoint=checkpoint,
            forecast_hours=forecast_hours,
            load_weight_lbs=load_weight_lbs,
        )

        heatmap_data = build_open_meteo_heatmap_forecasts(
            forecast_hours=forecast_hours,
            departure_time=departure_time,
            load_weight_lbs=load_weight_lbs,
            heatmap_hours=heatmap_hours,
        )

        assessment.update(heatmap_data)

        all_assessments.append(assessment)

    evaluation_seconds = time.perf_counter() - evaluation_started

    logger.info(
        (
            "Open-Meteo weather evaluation completed | "
            "routes=%d | "
            "checkpoints=%d | "
            "http_requests=1 | "
            "evaluation_wall_seconds=%.2f"
        ),
        len(route_checkpoints),
        len(all_checkpoints),
        evaluation_seconds,
    )

    # Reconstruct the original route grouping.
    route_results = []
    cursor = 0

    for checkpoints in route_checkpoints:
        end = cursor + len(checkpoints)

        route_assessments = all_assessments[cursor:end]

        route_results.append({
            "checkpoint_count": len(route_assessments),
            "assessments": route_assessments,
        })

        cursor = end

    return route_results
    

def evaluate_route_weather(
    checkpoints: list[dict],
    load_weight_lbs: float,
    departure_time: str,
    hours: int,
    heatmap_hours: int = 48,
    max_workers: int = 8,
) -> dict:
    """
    Backwards-compatible wrapper for evaluating one route.

    Existing callers can continue using this function.
    """

    results = evaluate_routes_weather(
        route_checkpoints=[checkpoints],
        load_weight_lbs=load_weight_lbs,
        departure_time=departure_time,
        hours=hours,
        heatmap_hours=heatmap_hours,
        max_workers=max_workers,
    )

    return results[0]




def aggregate_route_risk(
    checkpoint_assessments: list[dict],
    route_distance_miles: float,
    checkpoint_interval_miles: float,
) -> dict:
    """
    Aggregate checkpoint weather assessments into route-level mileage.

    Each checkpoint represents the stretch immediately before it,
    up to checkpoint_interval_miles.

    Only COMPLETE assessments contribute to risk_miles.
    PARTIAL and UNAVAILABLE segments are tracked separately.

    Uncovered stretches, including the route after the last checkpoint,
    are classified as UNAVAILABLE.
    """

    # -------------------------------------------------
    # 1. Validate inputs
    # -------------------------------------------------

    if isinstance(route_distance_miles, bool):
        raise ValueError("Route distance must be numeric.")

    if isinstance(checkpoint_interval_miles, bool):
        raise ValueError("Checkpoint interval must be numeric.")

    try:
        route_distance_miles = float(route_distance_miles)
        checkpoint_interval_miles = float(checkpoint_interval_miles)
    except (TypeError, ValueError) as exc:
        raise ValueError("Route distance and checkpoint interval must be numeric.") from exc

    if not math.isfinite(route_distance_miles) or route_distance_miles <= 0:
        raise ValueError("Route distance must be positive and finite.")

    if not math.isfinite(checkpoint_interval_miles) or checkpoint_interval_miles <= 0:
        raise ValueError("Checkpoint interval must be positive and finite.")

    if not isinstance(checkpoint_assessments, list):
        raise TypeError("checkpoint_assessments must be a list.")

    risk_categories = [
        "LOW",
        "MODERATE",
        "HIGH",
        "SEVERE",
        "NO_TRAVEL",
    ]

    risk_miles = {
        category: 0.0
        for category in risk_categories
    }

    complete_miles = 0.0
    partial_miles = 0.0
    unavailable_miles = 0.0

    # -------------------------------------------------
    # 2. Sort checkpoints by their distance from origin
    # -------------------------------------------------

    ordered_assessments = []

    for assessment in checkpoint_assessments:

        checkpoint = assessment.get("checkpoint", {})

        distance = checkpoint.get("distance_from_origin_miles")

        if isinstance(distance, bool):
            raise ValueError("Checkpoint distance must be numeric.")

        try:
            distance = float(distance)
        except (TypeError, ValueError) as exc:
            raise ValueError("Checkpoint distance must be numeric.") from exc

        if not math.isfinite(distance):
            raise ValueError("Checkpoint distance must be finite.")

        if distance <= 0 or distance > route_distance_miles:
            raise ValueError(
                f"Invalid checkpoint distance: {distance} miles."
            )

        ordered_assessments.append((distance, assessment))

    ordered_assessments.sort(key=lambda item: item[0])

    # -------------------------------------------------
    # 3. Allocate mileage to each checkpoint
    # -------------------------------------------------

    covered_until = 0.0
    tolerance = 0.000001

    for distance, assessment in ordered_assessments:

        # This checkpoint represents the interval immediately
        # before its location.
        segment_start = max(
            0.0,
            distance - checkpoint_interval_miles,
        )

        # Detect a gap or overlapping checkpoint intervals.
        if segment_start > covered_until + tolerance:

            gap_miles = segment_start - covered_until
            unavailable_miles += gap_miles

        elif segment_start < covered_until - tolerance:

            raise ValueError(
                "Checkpoint intervals overlap. "
                "Check checkpoint spacing and interval settings."
            )

        else:
            segment_start = covered_until

        segment_miles = distance - segment_start

        if segment_miles <= tolerance:
            raise ValueError(
                "Checkpoint produced an empty mileage segment."
            )

        risk_assessment = assessment.get("risk_assessment", {})

        status = risk_assessment.get("assessment_status")
        overall_risk = risk_assessment.get("overall_risk")

        if status == "COMPLETE":

            if overall_risk not in risk_categories:
                raise ValueError(
                    f"Invalid overall risk for COMPLETE assessment: "
                    f"{overall_risk}"
                )

            risk_miles[overall_risk] += segment_miles
            complete_miles += segment_miles

        elif status == "PARTIAL":

            partial_miles += segment_miles

        elif status == "UNAVAILABLE":

            unavailable_miles += segment_miles

        else:
            raise ValueError(
                f"Unknown assessment status: {status}"
            )

        covered_until = distance

    # -------------------------------------------------
    # 4. Account for the remaining route distance
    # -------------------------------------------------

    remaining_miles = route_distance_miles - covered_until

    if remaining_miles > tolerance:
        unavailable_miles += remaining_miles

    # -------------------------------------------------
    # 5. Calculate assessment coverage percentages
    # -------------------------------------------------

    def percentage(miles: float) -> float:
        return round((miles / route_distance_miles) * 100, 1)

    return {
        "route_distance_miles": round(route_distance_miles, 2),

        "risk_miles": {
            category: round(miles, 2)
            for category, miles in risk_miles.items()
        },

        "assessment_coverage": {
            "complete_miles": round(complete_miles, 2),
            "partial_miles": round(partial_miles, 2),
            "unavailable_miles": round(unavailable_miles, 2),

            "complete_percent": percentage(complete_miles),
            "partial_percent": percentage(partial_miles),
            "unavailable_percent": percentage(unavailable_miles),
        },

        "unclassified_miles": round(
            partial_miles + unavailable_miles,
            2,
        ),
    }


def _parse_google_duration_seconds(duration: str) -> float:
    """Convert Google's duration format, e.g. '44708s', into seconds."""

    if not isinstance(duration, str) or not duration.endswith("s"):
        raise ValueError(f"Invalid Google duration: {duration}")

    try:
        seconds = float(duration[:-1])
    except ValueError as exc:
        raise ValueError(f"Invalid Google duration: {duration}") from exc

    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Route duration must be positive and finite.")

    return seconds


def recommend_routes(route_options: list[dict]) -> dict:
    """
    Rank alternative routes using the assessment's recommendation rules.

    Priority:
        1. Fewest SEVERE miles.
        2. Fewest HIGH miles.
        3. Lowest average risk score.
        4. Shortest traffic-aware travel time.

    Routes with known NO_TRAVEL mileage are excluded from recommendation.

    Incomplete weather coverage produces a PROVISIONAL recommendation.
    """

    if not isinstance(route_options, list) or not route_options:
        raise ValueError("At least one route option is required.")

    candidates = []

    # -------------------------------------------------
    # 1. Calculate comparison metrics for every route
    # -------------------------------------------------

    for option in route_options:

        route_id = option.get("route_id")
        route_label = option.get("route_label")
        summary = option.get("summary")

        if not route_id:
            raise ValueError("Every route must have a route_id.")

        if not isinstance(summary, dict):
            raise ValueError(f"Route {route_id} has an invalid summary.")

        risk_data = summary.get("risk_miles", {})
        coverage = summary.get("assessment_coverage", {})

        # Extract risk mileage.
        risk_miles = {}

        for category in RISK_SCORES:
            try:
                miles = float(risk_data.get(category, 0))
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Invalid {category} mileage for {route_id}."
                ) from exc

            if not math.isfinite(miles) or miles < 0:
                raise ValueError(
                    f"{category} mileage must be non-negative and finite."
                )

            risk_miles[category] = miles

        classified_miles = sum(risk_miles.values())

        # Calculate weighted average risk.
        if classified_miles > 0:
            weighted_risk = sum(
                RISK_SCORES[category] * miles
                for category, miles in risk_miles.items()
            )

            average_risk_score = weighted_risk / classified_miles
        else:
            average_risk_score = None

        # Extract assessment coverage.
        complete_miles = float(coverage.get("complete_miles", 0))
        partial_miles = float(coverage.get("partial_miles", 0))
        unavailable_miles = float(coverage.get("unavailable_miles", 0))
        complete_percent = float(coverage.get("complete_percent", 0))

        coverage_incomplete = (
            partial_miles > 0
            or unavailable_miles > 0
        )

        # Parse traffic-aware travel duration.
        duration_seconds = _parse_google_duration_seconds(
            option.get("duration")
        )

        candidates.append({
            "route_id": route_id,
            "route_label": route_label,
            "route_distance_miles": summary["route_distance_miles"],

            "duration_seconds": duration_seconds,
            "duration_hours": round(duration_seconds / 3600, 2),

            "risk_miles": risk_miles,
            "severe_miles": risk_miles["SEVERE"],
            "high_miles": risk_miles["HIGH"],
            "no_travel_miles": risk_miles["NO_TRAVEL"],

            "classified_miles": round(classified_miles, 2),
            "average_risk_score": (
                round(average_risk_score, 3)
                if average_risk_score is not None
                else None
            ),

            "assessment_coverage": {
                "complete_miles": complete_miles,
                "partial_miles": partial_miles,
                "unavailable_miles": unavailable_miles,
                "complete_percent": complete_percent,
            },

            "coverage_incomplete": coverage_incomplete,
            "blocked_by_no_travel": risk_miles["NO_TRAVEL"] > 0,
        })

    # -------------------------------------------------
    # 2. Sort using the recommendation hierarchy
    # -------------------------------------------------

    candidates.sort(
        key=lambda candidate: (
            candidate["blocked_by_no_travel"],
            candidate["severe_miles"],
            candidate["high_miles"],
            (
                candidate["average_risk_score"]
                if candidate["average_risk_score"] is not None
                else math.inf
            ),
            candidate["duration_seconds"],
        )
    )

    # Assign ranking positions.
    for position, candidate in enumerate(candidates, start=1):
        candidate["rank"] = position

    # -------------------------------------------------
    # 3. Determine the recommendation
    # -------------------------------------------------

    eligible_routes = [
        candidate
        for candidate in candidates
        if not candidate["blocked_by_no_travel"]
    ]

    if not eligible_routes:
        return {
            "recommendation_status": "NO_SAFE_ROUTE_BASED_ON_KNOWN_DATA",
            "recommended_route": None,
            "ranked_routes": candidates,
            "warnings": [
                "Every route contains known NO_TRAVEL mileage. "
                "No route has been recommended."
            ],
        }

    best_route = eligible_routes[0]

    any_incomplete_coverage = any(
        candidate["coverage_incomplete"]
        for candidate in candidates
    )

    recommendation_status = (
        "PROVISIONAL"
        if any_incomplete_coverage
        else "READY"
    )

    warnings = []

    if any_incomplete_coverage:
        warnings.append(
            "Weather coverage is incomplete on one or more routes. "
            "The ranking uses only completely classified mileage."
        )

    if best_route["coverage_incomplete"]:
        warnings.append(
            "The leading route itself has partially assessed or "
            "unavailable mileage. Do not treat it as fully cleared."
        )

    return {
        "recommendation_status": recommendation_status,
        "recommended_route": {
            "route_id": best_route["route_id"],
            "route_label": best_route["route_label"],
        },
        "ranked_routes": candidates,
        "warnings": warnings,
    }
