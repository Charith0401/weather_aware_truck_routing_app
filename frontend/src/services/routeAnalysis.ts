
const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"
  ).replace(/\/+$/, "");
  
  // -----------------------------------------------
  // Request types
  // -----------------------------------------------
  
  export interface RouteAnalysisInput {
    origin: string;
    destination: string;
    departure_time: string;
    load_weight_lbs: number;
    checkpoint_interval_miles: 10 | 25 | 50;
    slider_hours: number;
  }
  
  // -----------------------------------------------
  // Risk assessment types
  // -----------------------------------------------
  
  export type RiskCategory =
    | "LOW"
    | "MODERATE"
    | "HIGH"
    | "SEVERE"
    | "NO_TRAVEL";
  
  export type AssessmentStatus =
    | "COMPLETE"
    | "PARTIAL"
    | "UNAVAILABLE";
  
  export interface RiskAssessment {
    overall_risk: RiskCategory | "UNAVAILABLE";
    assessment_status: AssessmentStatus;
  
    wind: {
      speed_mph: number | null;
      base_risk: RiskCategory | "UNAVAILABLE";
      risk: RiskCategory | "UNAVAILABLE";
      load_weight_lbs: number;
      load_rule_applied: boolean;
    };
  
    precipitation: {
      type: string;
      quantity: number | null;
      unit: string;
      risk:
        | RiskCategory
        | "UNMODELLED"
        | "UNAVAILABLE"
        | "NOT_APPLICABLE";
    };
  
    reasons: string[];
    issues: string[];
  }
  
  // -----------------------------------------------
  // Forecast types
  // -----------------------------------------------
  
  export interface ForecastInterval {
    startTime: string;
    endTime: string;
  }
  
  export interface HourlyForecast {
    interval: ForecastInterval;
    slider_offsets: number[];
  
    weather_condition: {
      type: string | null;
      description: string | null;
    };
  
    temperature: {
      unit: string;
      degrees: number;
    } | null;
  
    wind: Record<string, unknown> | null;
    precipitation: Record<string, unknown> | null;
  
    risk_assessment: RiskAssessment;
  }
  
  export interface HeatmapCoverage {
    status: "COMPLETE" | "PARTIAL";
    slider_hours: number;
    covered_positions: number;
    total_positions: number;
    missing_offsets: number[];
  }
  
  // -----------------------------------------------
  // Checkpoint types
  // -----------------------------------------------
  
  export interface Checkpoint {
    sequence: number;
    distance_from_origin_miles: number;
    latitude: number;
    longitude: number;
    estimated_elapsed_minutes?: number;
    estimated_arrival: string;
  }
  
  export interface CheckpointAssessment {
    checkpoint: Checkpoint;
    forecast_interval: ForecastInterval | null;
    weather_condition: string | null;
  
    risk_assessment: RiskAssessment;
  
    hourly_forecasts: HourlyForecast[];
    heatmap_coverage: HeatmapCoverage;
  }
  
  // -----------------------------------------------
  // Route summary types
  // -----------------------------------------------
  
  export interface RouteRiskMiles {
    LOW: number;
    MODERATE: number;
    HIGH: number;
    SEVERE: number;
    NO_TRAVEL: number;
  }
  
  export interface AssessmentCoverage {
    complete_miles: number;
    partial_miles: number;
    unavailable_miles: number;
  
    complete_percent: number;
    partial_percent: number;
    unavailable_percent: number;
  }
  
  export interface RouteSummary {
    route_distance_miles: number;
    risk_miles: RouteRiskMiles;
    assessment_coverage: AssessmentCoverage;
    unclassified_miles: number;
  }
  
  // -----------------------------------------------
  // Route types
  // -----------------------------------------------
  
  export interface AnalysedRoute {
    route_id: string;
    route_label: string;
  
    distance_miles: number;
  
    duration: string;
    duration_seconds: number;
    duration_hours: number;
  
    static_duration: string | null;
  
    encoded_polyline: string;
  
    checkpoint_count: number;
    evaluated_checkpoint_count: number;
  
    checkpoints: CheckpointAssessment[];
  
    summary: RouteSummary;
  }
  
  // -----------------------------------------------
  // Recommendation types
  // -----------------------------------------------
  
  export interface RankedRoute {
    route_id: string;
    route_label: string;
    route_distance_miles: number;
  
    duration_seconds: number;
    duration_hours: number;
  
    risk_miles: RouteRiskMiles;
  
    severe_miles: number;
    high_miles: number;
    no_travel_miles: number;
  
    classified_miles: number;
    average_risk_score: number | null;
  
    assessment_coverage: AssessmentCoverage;
  
    coverage_incomplete: boolean;
    blocked_by_no_travel: boolean;
  
    rank: number;
  }
  
  export interface Recommendation {
    recommendation_status:
      | "READY"
      | "PROVISIONAL"
      | "NO_SAFE_ROUTE_BASED_ON_KNOWN_DATA";
  
    recommended_route: {
      route_id: string;
      route_label: string;
    } | null;
  
    ranked_routes: RankedRoute[];
    warnings: string[];
  }
  
  // -----------------------------------------------
  // Complete API response
  // -----------------------------------------------
  
  export interface RouteAnalysisResponse {
    request: {
      origin: string;
      destination: string;
      departure_time: string;
      load_weight_lbs: number;
      checkpoint_interval_miles: number;
      slider_hours: number;
      forecast_horizon_hours: number;
    };
  
    route_count: number;
    routes: AnalysedRoute[];
    recommendation: Recommendation;
  }
  
  // -----------------------------------------------
  // API function
  // -----------------------------------------------
  
  export async function analyzeRoutes(
    input: RouteAnalysisInput,
    signal?: AbortSignal,
  ): Promise<RouteAnalysisResponse> {
  
    let response: Response;
  
    try {
      response = await fetch(
        `${API_BASE_URL}/api/route-analysis/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(input),
          signal,
        },
      );
  
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") {
        throw error;
      }
  
      throw new Error(
        "Unable to connect to the Django backend. Please check that the server is running.",
        { cause: error },
      );
    }
  
    let data: unknown;
  
    try {
      data = await response.json();
    } catch {
      throw new Error(
        `The backend returned an invalid response (HTTP ${response.status}).`,
      );
    }
  
    if (!response.ok) {
        const apiError =
          typeof data === "object" && data !== null && "error" in data
            ? data.error
            : undefined;
      
        if (
          typeof apiError === "object" &&
          apiError !== null &&
          "code" in apiError &&
          apiError.code === "ROUTE_TOO_SHORT"
        ) {
          const minimumDistance =
            "minimum_distance_miles" in apiError &&
            typeof apiError.minimum_distance_miles === "number"
              ? apiError.minimum_distance_miles
              : 10;
          const shortestDistance =
            "shortest_route_distance_miles" in apiError
              ? apiError.shortest_route_distance_miles
              : undefined;
      
          const actualDistanceMessage =
            typeof shortestDistance === "number"
              ? `The shortest available driving route is ${shortestDistance.toFixed(1)} miles. `
              : "";
      
          throw new Error(
            `The selected locations are too close together for weather analysis. ` +
            `${actualDistanceMessage}` +
            `Weather analysis requires a route of at least ${minimumDistance} miles. ` +
            `Please choose a destination farther away and try again.`
          );
        }
      
        const message =
          typeof apiError === "string"
            ? apiError
            : typeof apiError === "object" &&
                apiError !== null &&
                "message" in apiError &&
                typeof apiError.message === "string"
              ? apiError.message
              : "We couldn't complete the route analysis. Please try again.";
      
        throw new Error(message);
      }
  
    return data as RouteAnalysisResponse;
  }
  