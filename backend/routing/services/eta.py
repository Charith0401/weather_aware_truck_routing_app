
from datetime import datetime, timedelta

METERS_PER_MILE = 1609.344


def parse_google_duration(duration: str) -> float:
    """
    Convert Google's duration format (e.g. '44214s')
    into seconds.
    """
    if not duration.endswith("s"):
        raise ValueError(f"Invalid Google duration: {duration}")

    return float(duration[:-1])


def estimate_checkpoint_arrival_times(
    checkpoint_result: dict,
    departure_time: str,
    route_duration: str,
) -> dict:
    """
    Estimate arrival times at each checkpoint by distributing
    the total route duration proportionally across route distance.

    departure_time must include a timezone offset.
    """

    # Parse the departure timestamp.
    departure = datetime.fromisoformat(
        departure_time.replace("Z", "+00:00")
    )

    if departure.utcoffset() is None:
        raise ValueError(
            "Departure time must include a timezone offset."
        )

    # Convert Google's route duration into seconds.
    total_duration_seconds = parse_google_duration(
        route_duration
    )

    # Get the total decoded route geometry distance.
    total_distance_meters = checkpoint_result[
        "geometry_distance_meters"
    ]

    if total_distance_meters <= 0:
        raise ValueError("Route distance must be greater than zero.")

    updated_checkpoints = []

    for checkpoint in checkpoint_result["checkpoints"]:

        # Convert checkpoint distance from miles to meters.
        checkpoint_distance_meters = (
            checkpoint["distance_from_origin_miles"]
            * METERS_PER_MILE
        )

        # Calculate how far along the route this checkpoint is.
        progress = (
            checkpoint_distance_meters
            / total_distance_meters
        )

        if not 0 <= progress <= 1:
            raise ValueError(
                "Checkpoint distance exceeds route geometry."
            )

        # Estimate elapsed travel time.
        elapsed_seconds = (
            total_duration_seconds * progress
        )

        # Calculate estimated arrival time.
        estimated_arrival = departure + timedelta(
            seconds=elapsed_seconds
        )

        # Add the ETA to the existing checkpoint data.
        updated_checkpoint = {
            **checkpoint,
            "estimated_elapsed_minutes": round(
                elapsed_seconds / 60
            ),
            "estimated_arrival": estimated_arrival.isoformat(
                timespec="seconds"
            ),
        }

        updated_checkpoints.append(updated_checkpoint)

    return {
        **checkpoint_result,
        "checkpoints": updated_checkpoints,
    }
