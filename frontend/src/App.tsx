
import { useState, type FormEvent } from "react";
import {
  analyzeRoutes,
  type RouteAnalysisInput,
  type RouteAnalysisResponse,
  type AnalysedRoute,
} from "./services/routeAnalysis";
import "./App.css";
import RouteMap from "./components/RouteMap/RouteMap";

import { MapPin, Clock3, Weight, Route } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Field,
  FieldDescription,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { CalendarDays, CloudSun } from "lucide-react";

import { Calendar } from "@/components/ui/calendar";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";


function formatDateInputValue(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");

  return `${year}-${month}-${day}`;
}

function parseDateInputValue(value: string): Date | undefined {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);

  if (!match) {
    return undefined;
  }

  const [, yearText, monthText, dayText] = match;

  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);

  const date = new Date(year, month - 1, day);

  // Reject invalid dates such as February 31.
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return undefined;
  }

  return date;
}

function App() {
  // Form state
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [departureLocal, setDepartureLocal] = useState("");
  const [departureOffset, setDepartureOffset] = useState("");
  const [loadWeight, setLoadWeight] = useState("45000");
  const [checkpointInterval, setCheckpointInterval] =
    useState<10 | 25 | 50>(25);

  const [isDepartureCalendarOpen, setIsDepartureCalendarOpen] =
    useState(false);

  // API state
  const [analysis, setAnalysis] =
    useState<RouteAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState("");
  const [selectedHour, setSelectedHour] = useState(0);
  
  // Derive departure date and time from departureLocal
  const departureDatePart = departureLocal.split("T")[0] ?? "";

  const departureTimeValue =
    departureLocal.split("T")[1]?.slice(0, 5) || "08:00";

  const selectedDepartureDate = parseDateInputValue(departureDatePart);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError(null);
    setAnalysis(null);
    setIsLoading(true);

    try {
      const departureLocalWithSeconds =
      departureLocal.length === 16
        ? `${departureLocal}:00`
        : departureLocal;

      const input: RouteAnalysisInput = {
        origin: origin.trim(),
        destination: destination.trim(),
        departure_time: `${departureLocalWithSeconds}${departureOffset}`,
        load_weight_lbs: Number(loadWeight),
        checkpoint_interval_miles: checkpointInterval,
        slider_hours: 48,
      };

      const result = await analyzeRoutes(input);

      setAnalysis(result);

      setSelectedRouteId(
        result.recommendation.recommended_route?.route_id ??
          result.routes[0]?.route_id ??
          "",
      );

      setSelectedHour(0);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "An unexpected error occurred.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  const recommendedRouteId =
    analysis?.recommendation.recommended_route?.route_id;

  const selectedRoute =
    analysis?.routes.find(
      (route) => route.route_id === selectedRouteId,
    ) ??
    analysis?.routes[0] ??
    null;

  return (
    <main className="app-shell">
      <header className="sticky top-0 z-40 w-full border-border/70 bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-[1600px] items-center justify-between gap-4 px-4 py-1 sm:px-6 lg:px-8">

          {/* Branding */}
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex flex-row items-center justify-center">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
                <CloudSun className="size-6" />
              </div>

              <div className="px-3 min-w-0">
                <h1 className="truncate text-lg font-semibold tracking-tight sm:text-xl">
                  WeatherAware
                </h1>
              </div>
            </div>
          </div>

        </div>
      </header>

      <section className="page-heading">
        <p className="eyebrow">ROUTE PLANNING</p>
        <h2>Find your safest route.</h2>
        <p>
          Compare alternative routes using weather conditions,
          truck load weight and traffic-aware travel times.
        </p>
      </section>

      <section className="content-grid">
        
      {/* Trip details form */}
      <Card className="h-fit border-border/70 shadow-sm">
        <CardHeader className="space-y-2 pb-5">
          <div className="flex items-center justify-between gap-3">
            <div className="space-y-1">
              <CardTitle className="text-xl tracking-tight">
                Trip details
              </CardTitle>
              <CardDescription>
                Configure your journey and truck information.
              </CardDescription>
            </div>

            <Badge variant="outline" className="shrink-0 gap-1.5">
              <Route className="size-3.5" />
              Route planning
            </Badge>
          </div>
        </CardHeader>

        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-6">

            {/* Locations */}
            <div className="space-y-4">
              <div className="space-y-1">
                <h4 className="text-sm font-semibold">
                  Journey
                </h4>
                <p className="text-xs text-muted-foreground">
                  Where is your truck travelling?
                </p>
              </div>

              <Field>
                <FieldLabel
                  htmlFor="origin"
                  className="flex items-center gap-2"
                >
                  <MapPin className="size-4 text-muted-foreground" />
                  Origin
                </FieldLabel>

                <Input
                  id="origin"
                  type="text"
                  placeholder="e.g. New York, NY, USA"
                  value={origin}
                  onChange={(event) => setOrigin(event.target.value)}
                  required
                />
              </Field>

              <Field>
                <FieldLabel
                  htmlFor="destination"
                  className="flex items-center gap-2"
                >
                  <MapPin className="size-4 text-muted-foreground" />
                  Destination
                </FieldLabel>

                <Input
                  id="destination"
                  type="text"
                  placeholder="e.g. Chicago, IL, USA"
                  value={destination}
                  onChange={(event) =>
                    setDestination(event.target.value)
                  }
                  required
                />
              </Field>
            </div>

            <Separator />

            {/* Departure */}
            <div className="space-y-4">
              <div className="space-y-1">
                <h4 className="text-sm font-semibold">
                  Departure
                </h4>
                <p className="text-xs text-muted-foreground">
                  Set your planned departure date and time.
                </p>
              </div>

              {/* Date and time */}
              <div className="space-y-3">

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {/* Departure date */}
                  <Field>
                    <FieldLabel htmlFor="departure-date">
                      Departure date
                    </FieldLabel>

                    <Popover
                      open={isDepartureCalendarOpen}
                      onOpenChange={setIsDepartureCalendarOpen}
                    >
                      <PopoverTrigger
                        render={
                          <Button
                            id="departure-date"
                            type="button"
                            variant="outline"
                            className="w-full min-w-0 justify-start text-left font-normal"
                          />
                        }
                      >
                        <CalendarDays className="mr-2 size-4 shrink-0" />

                        {selectedDepartureDate
                          ? selectedDepartureDate.toLocaleDateString(undefined, {
                              day: "numeric",
                              month: "short",
                              year: "numeric",
                            })
                          : "Select date"}
                      </PopoverTrigger>

                      <PopoverContent align="start" className="w-auto p-0">
                        <Calendar
                          mode="single"
                          selected={selectedDepartureDate}
                          onSelect={(date) => {
                            if (!date) return;

                            const dateValue = formatDateInputValue(date);

                            setDepartureLocal(
                              `${dateValue}T${departureTimeValue}`
                            );

                            setIsDepartureCalendarOpen(false);
                          }}
                        />
                      </PopoverContent>
                    </Popover>
                  </Field>

                  {/* Departure time */}
                  <Field>
                    <FieldLabel htmlFor="departure-time">
                      Departure time
                    </FieldLabel>

                    <Input
                      id="departure-time"
                      type="time"
                      step={60}
                      value={departureTimeValue}
                      onChange={(event) => {
                        const nextTime = event.target.value;

                        const dateValue =
                          departureDatePart || formatDateInputValue(new Date());

                        setDepartureLocal(`${dateValue}T${nextTime}`);
                      }}
                    />
                  </Field>
                </div>
              </div>

              {/* Origin UTC offset */}
              <div className="max-w-sm">
                <Field>
                  <FieldLabel htmlFor="offset">
                    Origin UTC offset
                  </FieldLabel>

                  <Input
                    id="offset"
                    type="text"
                    placeholder="-05:00"
                    value={departureOffset}
                    onChange={(event) =>
                      setDepartureOffset(event.target.value)
                    }
                    pattern="(Z|[+][0-9]{2}:[0-9]{2}|-[0-9]{2}:[0-9]{2})"
                    title="Enter an offset such as -05:00 or +05:30"
                    required
                  />
                </Field>
              </div>

              <FieldDescription>
                Enter the UTC offset applicable to the origin on the
                departure date. For example, New York uses -05:00
                during standard time.
              </FieldDescription>
            </div>

            <Separator />

            {/* Truck and sampling configuration */}
            <div className="space-y-4">
              <div className="space-y-1">
                <h4 className="text-sm font-semibold">
                  Truck and weather settings
                </h4>
                <p className="text-xs text-muted-foreground">
                  Configure the vehicle load and weather sampling.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field>
                  <FieldLabel
                    htmlFor="load-weight"
                    className="flex items-center gap-2"
                  >
                    <Weight className="size-4 text-muted-foreground" />
                    Load weight (lb)
                  </FieldLabel>

                  <Input
                    id="load-weight"
                    type="number"
                    min="0"
                    step="any"
                    value={loadWeight}
                    onChange={(event) =>
                      setLoadWeight(event.target.value)
                    }
                    required
                  />

                  <FieldDescription>
                    Total truck cargo weight.
                  </FieldDescription>
                </Field>

                <Field>
                  <FieldLabel htmlFor="checkpoint-interval">
                    Sampling interval
                  </FieldLabel>

                  <Select
                    value={String(checkpointInterval)}
                    onValueChange={(value) =>
                      setCheckpointInterval(
                        Number(value) as 10 | 25 | 50,
                      )
                    }
                  >
                    <SelectTrigger id="checkpoint-interval">
                      <SelectValue placeholder="Select interval" />
                    </SelectTrigger>

                    <SelectContent>
                      <SelectItem value="10">
                        Every 10 miles
                      </SelectItem>
                      <SelectItem value="25">
                        Every 25 miles
                      </SelectItem>
                      <SelectItem value="50">
                        Every 50 miles
                      </SelectItem>
                    </SelectContent>
                  </Select>

                  <FieldDescription>
                    Distance between weather checkpoints.
                  </FieldDescription>
                </Field>
              </div>
            </div>

            {/* Forecast information */}
            <div className="rounded-lg border bg-muted/40 p-4">
              <div className="flex items-center gap-2">
                <Clock3 className="size-4 text-muted-foreground" />
                <span className="text-sm font-medium">
                  Forecast window
                </span>

                <Badge variant="secondary" className="ml-auto">
                  48 hours
                </Badge>
              </div>

              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                Explore weather conditions from your planned departure
                through the following 48 hours.
              </p>
            </div>

            {/* Submit */}
            <Button
              type="submit"
              size="lg"
              className="w-full gap-2"
              disabled={isLoading}
            >
              {isLoading ? (
                <>
                  <Spinner />
                  Analysing routes...
                </>
              ) : (
                <>
                  <Route className="size-4" />
                  Analyse routes
                </>
              )}
            </Button>

            <p className="text-center text-xs text-muted-foreground">
              Weather analysis is based on available forecast data
              along each alternative route.
            </p>
          </form>
        </CardContent>
      </Card>


        {/* Results section */}
        <section className="results-section">
          {!analysis && !isLoading && !error && (
            <div className="empty-state panel">
              <div className="empty-icon">↗</div>
              <h3>Your route analysis will appear here</h3>
              <p>
                Enter your trip details and select Analyse routes
                to compare the available alternatives.
              </p>
            </div>
          )}

          {isLoading && (
            <div className="loading-state panel">
              <span className="loading-spinner" />
              <h3>Analysing your journey</h3>
              <p>
                Retrieving alternative routes and evaluating
                weather conditions along each route.
              </p>
              <p className="field-hint">
                This can take a while because each checkpoint
                requires weather forecast data.
              </p>
            </div>
          )}

          {error && (
            <div className="error-panel" role="alert">
              <strong>Route analysis failed</strong>
              <p>{error}</p>
            </div>
          )}

          {analysis && (
            <div className="analysis-results">
              <div className="results-heading">
                <div>
                  <p className="eyebrow">ANALYSIS RESULTS</p>
                  <h3>
                    {analysis.request.origin} →{" "}
                    {analysis.request.destination}
                  </h3>
                  <p>
                    {analysis.route_count} alternative routes
                    evaluated
                  </p>
                </div>

                <span
                  className={`recommendation-status ${
                    analysis.recommendation.recommendation_status
                      .toLowerCase()
                      .replaceAll("_", "-")
                  }`}
                >
                  {analysis.recommendation.recommendation_status.replaceAll(
                    "_",
                    " ",
                  )}
                </span>
              </div>

              {/* Recommendation */}
              <div className="recommendation-panel">
                <p className="eyebrow">ROUTE RECOMMENDATION</p>

                {analysis.recommendation.recommended_route ? (
                  <>
                    <h3>
                      {
                        analysis.recommendation.recommended_route
                          .route_label
                      }
                    </h3>
                    <p>
                      Leading candidate based on assessed weather
                      risk and traffic-aware travel time.
                    </p>
                  </>
                ) : (
                  <>
                    <h3>No route recommended</h3>
                    <p>
                      The assessment identified known NO_TRAVEL
                      mileage across the available alternatives.
                    </p>
                  </>
                )}

                {analysis.recommendation.warnings.length > 0 && (
                  <ul className="warning-list">
                    {analysis.recommendation.warnings.map(
                      (warning, index) => (
                        <li key={index}>{warning}</li>
                      ),
                    )}
                  </ul>
                )}
              </div>
              

              {selectedRoute && (
                <section className="panel weather-explorer">
                  <div className="weather-explorer-header">
                    <div>
                      <p className="eyebrow">WEATHER VISUALIZATION</p>
                      <h3>Route weather explorer</h3>
                      <p>
                        Explore forecast conditions along the route
                        during the 48 hours following departure.
                      </p>
                    </div>

                    <div className="route-selector">
                      <label htmlFor="map-route">Selected route</label>

                      <select
                        id="map-route"
                        value={selectedRoute.route_id}
                        onChange={(event) =>
                          setSelectedRouteId(event.target.value)
                        }
                      >
                        {analysis.routes.map((route) => (
                          <option
                            key={route.route_id}
                            value={route.route_id}
                          >
                            {route.route_id} — {route.route_label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="forecast-control">
                    <div className="forecast-control-heading">
                      <div>
                        <label htmlFor="forecast-slider">
                          Forecast relative to departure
                        </label>

                        <p>
                          Hour zero is the planned departure time.
                        </p>
                      </div>

                      <strong>+{selectedHour} hours</strong>
                    </div>

                    <input
                      id="forecast-slider"
                      className="forecast-slider"
                      type="range"
                      min={0}
                      max={48}
                      step={1}
                      value={selectedHour}
                      onChange={(event) =>
                        setSelectedHour(Number(event.target.value))
                      }
                    />

                    <div className="slider-endpoints">
                      <span>Departure · 0h</span>
                      <span>+12h</span>
                      <span>+24h</span>
                      <span>+36h</span>
                      <span>+48h</span>
                    </div>
                  </div>

                  <div className="map-information">
                    <span>
                      {selectedRoute.evaluated_checkpoint_count} checkpoints
                    </span>

                    <span>
                      {selectedRoute.summary.assessment_coverage.complete_percent}%
                      complete assessment coverage
                    </span>
                  </div>

                  <RouteMap
                    routes={analysis.routes}
                    selectedRouteId={selectedRoute.route_id}
                    selectedHour={selectedHour}
                  />

                  <div className="map-legend">
                    <span className="legend-item">
                      <span className="legend-dot legend-low" />
                      Low
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-moderate" />
                      Moderate
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-high" />
                      High
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-severe" />
                      Severe
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-no-travel" />
                      No travel
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-partial" />
                      Partial
                    </span>

                    <span className="legend-item">
                      <span className="legend-dot legend-unavailable" />
                      Unavailable
                    </span>
                  </div>

                  <p className="map-disclaimer">
                    Route colours represent sampled checkpoint risk.
                    Amber indicates incomplete weather assessment;
                    grey indicates unavailable weather data.
                  </p>
                </section>
              )}


              {/* Route cards */}
              <div className="route-list">
                {analysis.routes.map((route) => (
                  <RouteCard
                    key={route.route_id}
                    route={route}
                    isRecommended={
                      route.route_id === recommendedRouteId
                    }
                  />
                ))}
              </div>
            </div>
          )}
        </section>
      </section>
    </main>
  );
}

interface RouteCardProps {
  route: AnalysedRoute;
  isRecommended: boolean;
}

function RouteCard({
  route,
  isRecommended,
}: RouteCardProps) {
  const coverage = route.summary.assessment_coverage;
  const risks = route.summary.risk_miles;

  return (
    <article className="panel route-card">
      <div className="route-card-heading">
        <div>
          <span className="route-id">{route.route_id}</span>
          <h3>{route.route_label}</h3>
        </div>

        {isRecommended && (
          <span className="recommended-tag">Leading candidate</span>
        )}
      </div>

      <div className="route-metrics">
        <div>
          <span>Distance</span>
          <strong>{route.distance_miles.toFixed(2)} mi</strong>
        </div>

        <div>
          <span>Travel time</span>
          <strong>{route.duration_hours.toFixed(2)} hrs</strong>
        </div>

        <div>
          <span>Checkpoints</span>
          <strong>
            {route.evaluated_checkpoint_count}/
            {route.checkpoint_count}
          </strong>
        </div>
      </div>

      <div className="coverage-section">
        <div className="coverage-heading">
          <span>Assessment coverage</span>
          <strong>{coverage.complete_percent}%</strong>
        </div>

        <div className="coverage-bar">
          <div
            className="coverage-complete"
            style={{ width: `${coverage.complete_percent}%` }}
          />
          <div
            className="coverage-partial"
            style={{ width: `${coverage.partial_percent}%` }}
          />
          <div
            className="coverage-unavailable"
            style={{ width: `${coverage.unavailable_percent}%` }}
          />
        </div>

        <div className="coverage-legend">
          <span>Complete: {coverage.complete_miles} mi</span>
          <span>Partial: {coverage.partial_miles} mi</span>
          <span>
            Unavailable: {coverage.unavailable_miles} mi
          </span>
        </div>
      </div>

      <div className="risk-section">
        <span className="section-label">
          Classified risk mileage
        </span>

        <div className="risk-grid">
          {Object.entries(risks).map(([category, miles]) => (
            <div
              className={`risk-item risk-${category.toLowerCase()}`}
              key={category}
            >
              <span>{category.replace("_", " ")}</span>
              <strong>{miles} mi</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="route-footer">
        <span>
          Average risk score:{" "}
          {route.summary.risk_miles.LOW === 0 &&
          route.summary.risk_miles.MODERATE === 0 &&
          route.summary.risk_miles.HIGH === 0 &&
          route.summary.risk_miles.SEVERE === 0 &&
          route.summary.risk_miles.NO_TRAVEL === 0
            ? "Unavailable"
            : "Calculated from complete assessments"}
        </span>

        <span>
          {route.checkpoints.length} checkpoint assessments
        </span>
      </div>
    </article>
  );
}

export default App;
