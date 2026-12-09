import type {
    CheckpointAssessment,
    RiskCategory,
  } from "../../services/routeAnalysis";
  
export interface RiskAppearance {
    color: string;
    label: string;
    details: string;
  }

const RISK_COLORS: Record<RiskCategory, string> = {
    LOW: "#16a36a",
    MODERATE: "#e5a000",
    HIGH: "#e87528",
    SEVERE: "#dc3838",
    NO_TRAVEL: "#991b1b",
  };

export function getCheckpointAppearance(
    checkpoint: CheckpointAssessment,
    selectedHour: number,
  ): RiskAppearance {
    const forecast = checkpoint.hourly_forecasts.find(
      (item) => item.slider_offsets.includes(selectedHour),
    );
  
    if (!forecast) {
      return {
        color: "#64748b",
        label: "UNAVAILABLE",
        details: "No forecast is available for this slider position.",
      };
    }
  
    const assessment = forecast.risk_assessment;
  
    if (assessment.assessment_status === "UNAVAILABLE") {
      return {
        color: "#64748b",
        label: "UNAVAILABLE",
        details: assessment.issues.join(" "),
      };
    }
  
    if (assessment.assessment_status === "PARTIAL") {
      return {
        color: "#d97706",
        label: "PARTIAL",
        details: [
          `Known risk: ${assessment.overall_risk}.`,
          ...assessment.issues,
        ].join(" "),
      };
    }
  
    const risk = assessment.overall_risk;
  
    if (risk === "UNAVAILABLE") {
      return {
        color: "#64748b",
        label: "UNAVAILABLE",
        details: "Risk classification is unavailable.",
      };
    }
  
    return {
      color: RISK_COLORS[risk],
      label: risk,
      details: assessment.reasons.join(" "),
    };
  }

export function findNearestPathIndex(
    position: google.maps.LatLngLiteral,
    path: google.maps.LatLng[],
    spherical: google.maps.GeometryLibrary["spherical"],
    LatLng: typeof google.maps.LatLng,
  ): number {
    let nearestIndex = 0;
    let nearestDistance = Number.POSITIVE_INFINITY;
  
    const target = new LatLng(position);
  
    path.forEach((point, index) => {
      const distance = spherical.computeDistanceBetween(
        target,
        point,
      );
  
      if (distance < nearestDistance) {
        nearestDistance = distance;
        nearestIndex = index;
      }
    });
  
    return nearestIndex;
}

export function formatEstimatedArrival(isoTimestamp: string): string {
    const date = new Date(isoTimestamp);
  
    if (Number.isNaN(date.getTime())) {
      return isoTimestamp;
    }
  
    // Extract the UTC offset from the original timestamp.
    const offsetMatch = isoTimestamp.match(
      /([+-])(\d{2}):(\d{2})$/,
    );
  
    if (!offsetMatch) {
      return new Intl.DateTimeFormat("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "UTC",
      }).format(date);
    }
  
    const [, sign, hours, minutes] = offsetMatch;
  
    const offsetMinutes =
      (Number(hours) * 60 + Number(minutes)) *
      (sign === "+" ? 1 : -1);
  
    // Convert the instant back to its original wall-clock time.
    const localDate = new Date(
      date.getTime() + offsetMinutes * 60_000,
    );
  
    const formattedDate = new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    }).format(localDate);
  
    const formattedTime = new Intl.DateTimeFormat("en-US", {
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
      timeZone: "UTC",
    }).format(localDate);
  
    const offsetLabel =
      `UTC${sign === "+" ? "+" : "−"}${hours}:${minutes}`;
  
    return `${formattedDate} · ${formattedTime} (${offsetLabel})`;
  }

