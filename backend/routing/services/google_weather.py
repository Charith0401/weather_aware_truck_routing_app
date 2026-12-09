import requests

from django.conf import settings


WEATHER_FORECAST_URL = (
    "https://weather.googleapis.com/v1/forecast/hours:lookup"
)

MAX_PAGE_SIZE = 24
MAX_FORECAST_HOURS = 240



import time


def get_hourly_forecast(
    latitude: float,
    longitude: float,
    hours: int = 48,
) -> dict:

    if not 1 <= hours <= MAX_FORECAST_HOURS:
        raise ValueError("Hours must be between 1 and 240.")

    api_key = settings.GOOGLE_MAPS_SERVER_API_KEY

    if not api_key:
        raise RuntimeError("Google Maps server API key is not configured.")

    params = {
        "key": api_key,
        "location.latitude": latitude,
        "location.longitude": longitude,
        "hours": hours,
        "pageSize": min(hours, MAX_PAGE_SIZE),
        "unitsSystem": "IMPERIAL",
    }

    forecast_hours = []
    time_zone = None

    page_count = 0
    total_http_seconds = 0.0

    # Reuse the HTTP connection across pagination requests
    # for this checkpoint.
    with requests.Session() as session:

        while True:
            request_started = time.perf_counter()

            response = session.get(
                WEATHER_FORECAST_URL,
                params=params,
                timeout=30,
            )

            total_http_seconds += (
                time.perf_counter() - request_started
            )

            page_count += 1

            if not response.ok:
                raise RuntimeError(
                    f"Google Weather API error "
                    f"({response.status_code}): {response.text}"
                )

            data = response.json()

            forecast_hours.extend(
                data.get("forecastHours", [])
            )

            time_zone = data.get("timeZone", time_zone)

            next_page_token = data.get("nextPageToken")

            if not next_page_token:
                break

            params["pageToken"] = next_page_token

    return {
        "forecastHours": forecast_hours,
        "timeZone": time_zone,

        # Internal performance metadata.
        # The assessment service will consume this;
        # it will not be included in the frontend API response.
        "_request_metrics": {
            "page_count": page_count,
            "http_seconds": total_http_seconds,
        },
    }
