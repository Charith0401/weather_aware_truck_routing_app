
import { useState, type FormEvent } from "react";

import type { RouteAnalysisInput } from "../services/routeAnalysis";

import { MapPin, Clock3, Weight, Route, CalendarDays } from "lucide-react";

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
import { Calendar } from "@/components/ui/calendar";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

interface TripDetailsFormProps {
  onSubmit: (input: RouteAnalysisInput) => void | Promise<void>;
  isLoading: boolean;
}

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

export default function TripDetailsForm({
  onSubmit,
  isLoading,
}: TripDetailsFormProps) {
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

  const [departureDateError, setDepartureDateError] =
    useState<string | null>(null);

  // Derive date and time from the combined departure value.
  const departureDatePart = departureLocal.split("T")[0] ?? "";

  const departureTimeValue =
    departureLocal.split("T")[1]?.slice(0, 5) || "08:00";

  const selectedDepartureDate =
    parseDateInputValue(departureDatePart);

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    // The Calendar button does not have native required validation.
    if (!selectedDepartureDate) {
      setDepartureDateError("Please select a departure date.");
      setIsDepartureCalendarOpen(true);
      return;
    }

    setDepartureDateError(null);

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

    onSubmit(input);
  }

  return (
    <Card className="z-0 h-fit border-border/70 shadow-sm">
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
        <form onSubmit={handleFormSubmit} className="space-y-6">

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
                        aria-invalid={Boolean(departureDateError)}
                        aria-describedby={
                          departureDateError
                            ? "departure-date-error"
                            : undefined
                        }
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

                        setDepartureDateError(null);
                        setIsDepartureCalendarOpen(false);
                      }}
                    />
                  </PopoverContent>
                </Popover>

                {departureDateError && (
                  <p
                    id="departure-date-error"
                    role="alert"
                    className="text-xs text-destructive"
                  >
                    {departureDateError}
                  </p>
                )}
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
                      departureDatePart ||
                      formatDateInputValue(new Date());

                    setDepartureLocal(`${dateValue}T${nextTime}`);
                    setDepartureDateError(null);
                  }}
                  required
                />
              </Field>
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
                      Number(value) as 10 | 25 | 50
                    )
                  }
                >
                  <SelectTrigger id="checkpoint-interval">
                    <SelectValue placeholder="Select interval" />
                  </SelectTrigger>

                  <SelectContent className="h-fit p-1">
                    <SelectItem
                      value="10"
                      className="data-highlighted:bg-neutral-900 data-highlighted:text-white! data-highlighted:**:text-white!"
                    >
                      Every 10 miles
                    </SelectItem>

                    <SelectItem
                      value="25"
                      className="data-highlighted:bg-neutral-900 data-highlighted:text-white! data-highlighted:**:text-white!"
                    >
                      Every 25 miles
                    </SelectItem>

                    <SelectItem
                      value="50"
                      className="data-highlighted:bg-neutral-900 data-highlighted:text-white! data-highlighted:**:text-white!"
                    >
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
  );
}
