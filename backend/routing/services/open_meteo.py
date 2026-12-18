
import logging
import math
import time

from datetime import datetime, timedelta, timezone
from typing import Sequence

import requests


logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

HOURLY_VARIABLES = (
    "wind_speed_10m",
    "rain",
    "showers",
    "snowfall",
)


def get_bulk_hourly_forecasts(
    locations: Sequence[tuple[float, float]],
    departure_time: datetime,
    hours: int = 48,
) -> list[dict]:
    """
    Retrieve hourly forecasts for multiple coordinates using one API request.

    Args:
        locations: Sequence of (latitude, longitude) pairs.
        departure_time: Timezone-aware trip departure datetime.
        hours: Number of hourly forecast records to retrieve.

    Returns:
        A list of forecast results, maintaining the same order
        as the supplied locations.
    """

    if not locations:
        raise ValueError("At least one location is required.")

    if not 1 <= hours <= 384:
        raise ValueError("Hours must be between 1 and 384.")

    if (
        departure_time.tzinfo is None
        or departure_time.utcoffset() is None
    ):
        raise ValueError("Departure time must be timezone-aware.")

    # Validate and format coordinates.
    latitudes = []
    longitudes = []

    for latitude, longitude in locations:
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
        ):
            raise ValueError("Coordinates must be finite numbers.")

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        latitudes.append(f"{latitude:.6f}")
        longitudes.append(f"{longitude:.6f}")

    # Convert departure time to UTC and round down to the hour.
    start_utc = (
        departure_time
        .astimezone(timezone.utc)
        .replace(minute=0, second=0, microsecond=0)
    )

    end_utc = start_utc + timedelta(hours=hours)

    params = {
        "latitude": ",".join(latitudes),
        "longitude": ",".join(longitudes),
        "hourly": ",".join(HOURLY_VARIABLES),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "UTC",
        "timeformat": "unixtime",
        "start_hour": start_utc.strftime("%Y-%m-%dT%H:00"),
        "end_hour": end_utc.strftime("%Y-%m-%dT%H:00"),
    }

    request_started = time.perf_counter()

    # -----------------------------------------------
    # 1. Send the HTTP request
    # -----------------------------------------------

    http_started = time.perf_counter()

    response = requests.post(
        OPEN_METEO_URL,
        data=params,
        timeout=30,
    )

    http_seconds = time.perf_counter() - http_started

    response.raise_for_status()

    # -----------------------------------------------
    # 2. Capture response size and headers
    # -----------------------------------------------

    # requests automatically decompresses gzip responses
    # when accessing response.content.
    decoded_response_bytes = len(response.content)

    content_length_header = response.headers.get("Content-Length")
    content_encoding = response.headers.get(
        "Content-Encoding",
        "identity",
    )

    try:
        content_length_bytes = (
            int(content_length_header)
            if content_length_header is not None
            else None
        )
    except (TypeError, ValueError):
        content_length_bytes = None

    # -----------------------------------------------
    # 3. Parse JSON
    # -----------------------------------------------

    json_started = time.perf_counter()

    payload = response.json()

    json_parse_seconds = time.perf_counter() - json_started

    # Start measuring response normalization.
    processing_started = time.perf_counter()

    # One location returns an object.
    # Multiple locations return a list of objects.
    if isinstance(payload, dict):
        api_locations = [payload]
    elif isinstance(payload, list):
        api_locations = payload
    else:
        raise RuntimeError("Unexpected Open-Meteo response format.")

    if len(api_locations) != len(locations):
        raise RuntimeError(
            "Open-Meteo returned an unexpected number of locations. "
            f"Expected {len(locations)}, got {len(api_locations)}."
        )

    results = []

    for index, (location, forecast) in enumerate(
        zip(locations, api_locations)
    ):
        hourly = forecast.get("hourly")

        if not isinstance(hourly, dict):
            raise RuntimeError(
                f"Missing hourly forecast for location {index}."
            )

        times = hourly.get("time", [])
        wind_speeds = hourly.get("wind_speed_10m", [])
        rain_values = hourly.get("rain", [])
        shower_values = hourly.get("showers", [])
        snowfall_values = hourly.get("snowfall", [])

        arrays = [
            times,
            wind_speeds,
            rain_values,
            shower_values,
            snowfall_values,
        ]

        if not all(len(values) == len(times) for values in arrays):
            raise RuntimeError(
                f"Inconsistent hourly forecast arrays "
                f"for location {index}."
            )

        hourly_records = []

        for i, timestamp in enumerate(times):
            rain = rain_values[i]
            showers = shower_values[i]

            # Both variables are needed for a complete
            # combined rainfall amount.
            rain_inches = (
                float(rain) + float(showers)
                if rain is not None and showers is not None
                else None
            )

            hourly_records.append({
                "time_unix": int(timestamp),
                "wind_speed_mph": wind_speeds[i],
                "rain_inches_per_hour": rain_inches,
                "snowfall_inches_per_hour": snowfall_values[i],
            })

        requested_latitude, requested_longitude = location

        results.append({
            "location_index": index,
            "requested_latitude": requested_latitude,
            "requested_longitude": requested_longitude,
            "forecast_latitude": forecast.get("latitude"),
            "forecast_longitude": forecast.get("longitude"),
            "elevation": forecast.get("elevation"),
            "hourly": hourly_records,
        })

    processing_seconds = time.perf_counter() - processing_started
    total_elapsed_seconds = time.perf_counter() - request_started

    logger.info(
        (
            "Open-Meteo bulk forecast completed | "
            "locations=%d | "
            "requested_hours=%d | "
            "http_requests=1 | "
            "response_bytes=%d | "
            "response_kb=%.1f | "
            "content_length_header_bytes=%s | "
            "content_encoding=%s | "
            "http_seconds=%.2f | "
            "json_parse_seconds=%.3f | "
            "processing_seconds=%.3f | "
            "total_elapsed_seconds=%.2f"
        ),
        len(locations),
        hours,
        decoded_response_bytes,
        decoded_response_bytes / 1024,
        content_length_bytes if content_length_bytes is not None else "unknown",
        content_encoding,
        http_seconds,
        json_parse_seconds,
        processing_seconds,
        total_elapsed_seconds,
    )

    return results
