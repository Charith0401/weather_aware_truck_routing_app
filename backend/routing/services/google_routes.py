
import requests

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


ROUTES_API_URL = (
    "https://routes.googleapis.com/directions/v2:computeRoutes"
)

ROUTES_FIELD_MASK = ",".join([
    "routes.distanceMeters",
    "routes.duration",
    "routes.staticDuration",
    "routes.routeLabels",
    "routes.polyline.encodedPolyline",
])


def get_routes(origin, destination, departure_time):
    """
    Retrieve alternative driving routes from Google Routes API.

    departure_time must be an RFC 3339 timestamp,
    including its timezone offset.
    """

    api_key = settings.GOOGLE_MAPS_SERVER_API_KEY

    if not api_key:
        raise ImproperlyConfigured(
            "Google Maps server API key is not configured."
        )

    payload = {
        "origin": {
            "address": origin,
        },
        "destination": {
            "address": destination,
        },
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE_OPTIMAL",
        "computeAlternativeRoutes": True,
        "departureTime": departure_time,
        "polylineQuality": "HIGH_QUALITY",
    }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": ROUTES_FIELD_MASK,
    }

    response = requests.post(
        ROUTES_API_URL,
        json=payload,
        headers=headers,
        timeout=30,
    )

    if not response.ok:
        raise RuntimeError(
            f"Google Routes API returned "
            f"{response.status_code}: {response.text}"
        )

    data = response.json()

    return data.get("routes", [])
