
import math


# Risk severity ordering.
# A higher number represents a more serious risk.
RISK_ORDER = {
    "LOW": 0,
    "MODERATE": 1,
    "HIGH": 2,
    "SEVERE": 3,
    "NO_TRAVEL": 4,
}

def _validate_load_weight(load_weight_lbs: float) -> float:
    if isinstance(load_weight_lbs, bool):
        raise ValueError("Load weight must be numeric.")

    try:
        weight = float(load_weight_lbs)
    except (TypeError, ValueError) as exc:
        raise ValueError("Load weight must be numeric.") from exc

    if not math.isfinite(weight) or weight < 0:
        raise ValueError(
            "Load weight must be a finite, non-negative number."
        )

    return weight

def _read_measurement(
    measurement: dict,
    value_key: str,
    expected_unit: str,
    field_name: str,
) -> float | None:
    """
    Extract and validate a numeric measurement from Google's response.

    Returns None if the measurement or its value is unavailable.
    Raises ValueError if the unit or numeric value is invalid.
    """
    if not isinstance(measurement, dict):
        return None

    unit = measurement.get("unit")

    if unit is None:
        return None

    if unit != expected_unit:
        raise ValueError(
            f"{field_name} must use {expected_unit}, received {unit}."
        )

    value = measurement.get(value_key)

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be numeric.")

    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be numeric.")

    if not math.isfinite(value) or value < 0:
        raise ValueError(
            f"{field_name} must be a finite, non-negative number."
        )

    return value


def _read_optional_number(
    value: object,
    field_name: str,
) -> float | None:
    """Validate an optional numeric weather measurement."""

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be numeric.")

    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{field_name} must be numeric."
        ) from exc

    if not math.isfinite(number) or number < 0:
        raise ValueError(
            f"{field_name} must be finite and non-negative."
        )

    return number


def _normalize_google_forecast_hour(
    forecast_hour: dict,
) -> dict:
    """Convert a Google Weather record to our common format."""

    if not isinstance(forecast_hour, dict):
        raise TypeError("forecast_hour must be a dictionary.")

    wind_data = forecast_hour.get("wind")
    if not isinstance(wind_data, dict):
        wind_data = {}

    wind_speed = _read_measurement(
        measurement=wind_data.get("speed"),
        value_key="value",
        expected_unit="MILES_PER_HOUR",
        field_name="Wind speed",
    )

    precipitation_data = forecast_hour.get("precipitation")
    if not isinstance(precipitation_data, dict):
        precipitation_data = {}

    probability = precipitation_data.get("probability")
    if not isinstance(probability, dict):
        probability = {}

    precipitation_type = probability.get("type") or "UNKNOWN"

    if precipitation_type == "RAIN":
        kind = "RAIN"
        quantity = _read_measurement(
            measurement=precipitation_data.get("qpf"),
            value_key="quantity",
            expected_unit="INCHES",
            field_name="Rain quantity",
        )
        issue = None

    elif precipitation_type == "SNOW":
        kind = "SNOW"
        quantity = _read_measurement(
            measurement=precipitation_data.get("snowQpf"),
            value_key="quantity",
            expected_unit="INCHES",
            field_name="Snow quantity",
        )
        issue = None

    elif precipitation_type == "NONE":
        kind = "NONE"
        quantity = 0.0
        issue = None

    else:
        kind = "UNMODELLED"
        quantity = None
        issue = (
            f"Precipitation type '{precipitation_type}' "
            "is not covered by the assessment rules."
        )

    return {
        "wind_speed_mph": wind_speed,
        "precipitation_kind": kind,
        "precipitation_type": precipitation_type,
        "precipitation_quantity_inches": quantity,
        "precipitation_issue": issue,
    }


def _normalize_open_meteo_hour(
    forecast_hour: dict,
) -> dict:
    """Convert an Open-Meteo hourly record to our common format."""

    if not isinstance(forecast_hour, dict):
        raise TypeError("forecast_hour must be a dictionary.")

    wind_speed = _read_optional_number(
        forecast_hour.get("wind_speed_mph"),
        "Wind speed",
    )

    rain = _read_optional_number(
        forecast_hour.get("rain_inches_per_hour"),
        "Rain quantity",
    )

    snowfall = _read_optional_number(
        forecast_hour.get("snowfall_inches_per_hour"),
        "Snow quantity",
    )

    # We cannot classify precipitation if either measurement
    # is missing, because we cannot rule out mixed precipitation.
    if rain is None or snowfall is None:
        kind = "UNAVAILABLE"
        precipitation_type = "UNKNOWN"
        quantity = None
        issue = "Rain or snowfall data is unavailable."

    elif rain > 0 and snowfall > 0:
        kind = "UNMODELLED"
        precipitation_type = "RAIN_AND_SNOW"
        quantity = None
        issue = (
            "Open-Meteo reports rain and snowfall during "
            "the same hour. Mixed precipitation is not "
            "covered by the current assessment rules."
        )

    elif rain > 0:
        kind = "RAIN"
        precipitation_type = "RAIN"
        quantity = rain
        issue = None

    elif snowfall > 0:
        kind = "SNOW"
        precipitation_type = "SNOW"
        quantity = snowfall
        issue = None

    else:
        kind = "NONE"
        precipitation_type = "NONE"
        quantity = 0.0
        issue = None

    return {
        "wind_speed_mph": wind_speed,
        "precipitation_kind": kind,
        "precipitation_type": precipitation_type,
        "precipitation_quantity_inches": quantity,
        "precipitation_issue": issue,
    }


def _evaluate_normalized_weather_risk(
    weather: dict,
    load_weight_lbs: float,
) -> dict:
    """Evaluate normalized weather measurements."""

    load_weight_lbs = _validate_load_weight(load_weight_lbs)

    issues = []
    reasons = []

    # -------------------------------------------------
    # 1. Evaluate sustained wind and load rules
    # -------------------------------------------------

    wind_speed = weather.get("wind_speed_mph")

    base_wind_risk = "UNAVAILABLE"
    wind_risk = "UNAVAILABLE"
    wind_adjustment_reason = None
    load_rule_applied = False

    if wind_speed is None:
        issues.append("Sustained wind speed is unavailable.")

    else:
        base_wind_risk = _classify_wind(wind_speed)

        wind_risk, wind_adjustment_reason, load_rule_applied = (
            _apply_wind_load_rules(
                speed_mph=wind_speed,
                load_weight_lbs=load_weight_lbs,
                base_risk=base_wind_risk,
            )
        )

        reasons.append(
            f"Sustained wind speed is {wind_speed:g} mph "
            f"(base risk: {base_wind_risk})."
        )

        if wind_adjustment_reason:
            reasons.append(wind_adjustment_reason)

    # -------------------------------------------------
    # 2. Evaluate precipitation
    # -------------------------------------------------

    precipitation_kind = weather.get("precipitation_kind")
    precipitation_type = weather.get("precipitation_type", "UNKNOWN")
    amount = weather.get("precipitation_quantity_inches")

    precipitation_result = {
        "type": precipitation_type,
        "quantity": amount,
        "unit": "INCHES",
        "risk": "UNMODELLED",
    }

    if precipitation_kind in ("RAIN", "SNOW"):

        if amount is None:
            precipitation_result["risk"] = "UNAVAILABLE"

            issues.append(
                f"{precipitation_type.title()} quantity is unavailable."
            )

        elif precipitation_kind == "RAIN":
            precipitation_risk = _classify_rain(amount)

            precipitation_result["risk"] = precipitation_risk

            reasons.append(
                f"Hourly rain quantity is {amount:g} inches "
                f"({precipitation_risk})."
            )

        else:
            precipitation_risk = _classify_snow(amount)

            precipitation_result["risk"] = precipitation_risk

            reasons.append(
                f"Hourly snow quantity is {amount:g} inches "
                f"({precipitation_risk})."
            )

    elif precipitation_kind == "NONE":

        precipitation_result["risk"] = "NOT_APPLICABLE"

        reasons.append("No precipitation was reported.")

    elif precipitation_kind == "UNAVAILABLE":

        precipitation_result["risk"] = "UNAVAILABLE"

        issues.append(
            weather.get("precipitation_issue")
            or "Precipitation data is unavailable."
        )

    else:

        precipitation_result["risk"] = "UNMODELLED"

        issues.append(
            weather.get("precipitation_issue")
            or "Precipitation type is not covered by the assessment rules."
        )

    # -------------------------------------------------
    # 3. Calculate overall risk
    # -------------------------------------------------

    component_risks = [
        wind_risk,
        precipitation_result["risk"],
    ]

    known_risks = [
        risk
        for risk in component_risks
        if risk in RISK_ORDER
    ]

    if known_risks:
        overall_risk = max(
            known_risks,
            key=lambda risk: RISK_ORDER[risk],
        )
    else:
        overall_risk = "UNAVAILABLE"

    if not known_risks:
        assessment_status = "UNAVAILABLE"
    elif issues:
        assessment_status = "PARTIAL"
    else:
        assessment_status = "COMPLETE"

    return {
        "overall_risk": overall_risk,
        "assessment_status": assessment_status,
        "wind": {
            "speed_mph": wind_speed,
            "base_risk": base_wind_risk,
            "risk": wind_risk,
            "load_weight_lbs": load_weight_lbs,
            "load_rule_applied": load_rule_applied,
        },
        "precipitation": precipitation_result,
        "reasons": reasons,
        "issues": issues,
    }


def _classify_wind(speed_mph: float) -> str:
    """Classify sustained wind speed using the assessment thresholds."""
    if speed_mph >= 55:
        return "NO_TRAVEL"
    if speed_mph >= 45:
        return "SEVERE"
    if speed_mph >= 35:
        return "HIGH"
    if speed_mph >= 25:
        return "MODERATE"

    return "LOW"


def _apply_wind_load_rules(
    speed_mph: float,
    load_weight_lbs: float,
    base_risk: str,
) -> tuple[str, str | None, bool]:

    if speed_mph >= 55:
        return (
            "NO_TRAVEL",
            "Wind speed is at least 55 mph. No travel applies regardless of load weight.",
            False,
        )

    if 45 <= speed_mph < 55 and load_weight_lbs > 30000:
        return (
            "NO_TRAVEL",
            f"Wind speed is {speed_mph:g} mph and load weight is {load_weight_lbs:g} lb, exceeding the 30,000 lb threshold.",
            True,
        )

    if 35 <= speed_mph < 45 and load_weight_lbs > 40000:
        return (
            "SEVERE",
            f"Wind speed is {speed_mph:g} mph and load weight is {load_weight_lbs:g} lb, exceeding the 40,000 lb threshold.",
            True,
        )

    return base_risk, None, False


def _classify_rain(amount_inches: float) -> str:
    """Classify hourly rain quantity using the assessment thresholds."""
    if amount_inches > 1.00:
        return "NO_TRAVEL"
    if amount_inches >= 0.50:
        return "SEVERE"
    if amount_inches >= 0.25:
        return "HIGH"
    if amount_inches >= 0.10:
        return "MODERATE"

    return "LOW"


def _classify_snow(amount_inches: float) -> str:
    """Classify hourly snow quantity using the assessment thresholds."""
    if amount_inches > 3.00:
        return "NO_TRAVEL"
    if amount_inches >= 2.00:
        return "SEVERE"
    if amount_inches >= 1.00:
        return "HIGH"
    if amount_inches >= 0.50:
        return "MODERATE"

    return "LOW"


def evaluate_weather_risk(
    forecast_hour: dict,
    load_weight_lbs: float,
) -> dict:
    """
    Evaluate a Google Weather API forecast record.
    """

    normalized = _normalize_google_forecast_hour(forecast_hour)

    return _evaluate_normalized_weather_risk(
        weather=normalized,
        load_weight_lbs=load_weight_lbs,
    )


def evaluate_open_meteo_weather_risk(
    forecast_hour: dict,
    load_weight_lbs: float,
) -> dict:
    """
    Evaluate an Open-Meteo hourly forecast record.
    """

    normalized = _normalize_open_meteo_hour(forecast_hour)

    return _evaluate_normalized_weather_risk(
        weather=normalized,
        load_weight_lbs=load_weight_lbs,
    )
