
import math


EARTH_RADIUS_METERS = 6_371_008.8
METERS_PER_MILE = 1_609.344


def decode_polyline(encoded: str) -> list[tuple[float, float]]:
    """
    Decode Google's encoded polyline into (latitude, longitude) pairs.
    Uses Google's standard encoded polyline algorithm.
    """

    coordinates = []

    index = 0
    latitude = 0
    longitude = 0

    while index < len(encoded):

        # Decode latitude
        result = 0
        shift = 0

        while True:
            byte = ord(encoded[index]) - 63
            index += 1

            result |= (byte & 0x1F) << shift
            shift += 5

            if byte < 0x20:
                break

        delta_lat = (
            ~(result >> 1)
            if result & 1
            else result >> 1
        )

        latitude += delta_lat

        # Decode longitude
        result = 0
        shift = 0

        while True:
            byte = ord(encoded[index]) - 63
            index += 1

            result |= (byte & 0x1F) << shift
            shift += 5

            if byte < 0x20:
                break

        delta_lng = (
            ~(result >> 1)
            if result & 1
            else result >> 1
        )

        longitude += delta_lng

        coordinates.append((
            latitude / 100_000,
            longitude / 100_000,
        ))

    return coordinates


def haversine_distance(point_a, point_b):
    """
    Calculate the geographical distance between
    two latitude/longitude coordinates in meters.
    """

    lat1, lon1 = point_a
    lat2, lon2 = point_b

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = lat2 - lat1
    delta_lng = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    return (
        2
        * EARTH_RADIUS_METERS
        * math.asin(math.sqrt(a))
    )


def generate_checkpoints(encoded_polyline, interval_miles):
    """
    Generate checkpoints at regular mileage intervals
    along a decoded route geometry.

    The origin is not included as a checkpoint.
    The destination is included only if it falls
    exactly on an interval.
    """

    if interval_miles not in (10, 25, 50):
        raise ValueError("Interval must be 10, 25 or 50 miles.")

    coordinates = decode_polyline(encoded_polyline)

    if len(coordinates) < 2:
        raise ValueError("Route must contain at least two coordinates.")

    interval_meters = interval_miles * METERS_PER_MILE

    checkpoints = []
    cumulative_distance = 0.0
    next_checkpoint = interval_meters

    for index in range(len(coordinates) - 1):

        point_a = coordinates[index]
        point_b = coordinates[index + 1]

        segment_distance = haversine_distance(
            point_a,
            point_b,
        )

        if segment_distance == 0:
            continue

        segment_end = cumulative_distance + segment_distance

        while next_checkpoint <= segment_end + 1e-6:

            distance_into_segment = (
                next_checkpoint - cumulative_distance
            )

            fraction = distance_into_segment / segment_distance

            # Interpolate the checkpoint coordinates.
            latitude = (
                point_a[0]
                + (point_b[0] - point_a[0]) * fraction
            )

            longitude = (
                point_a[1]
                + (point_b[1] - point_a[1]) * fraction
            )

            checkpoints.append({
                "sequence": len(checkpoints) + 1,
                "distance_from_origin_miles": round(
                    next_checkpoint / METERS_PER_MILE, 2
                ),
                "latitude": round(latitude, 6),
                "longitude": round(longitude, 6),
            })

            next_checkpoint += interval_meters

        cumulative_distance = segment_end

    return {
        "geometry_distance_meters": round(cumulative_distance, 2),
        "checkpoints": checkpoints,
    }
