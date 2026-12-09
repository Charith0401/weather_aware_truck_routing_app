
import type { AnalysedRoute } from "../services/routeAnalysis";
import RouteMap from "./RouteMap/RouteMap";
import { formatRouteDisplayName } from "@/lib/formatters";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface WeatherExplorerProps {
  routes: AnalysedRoute[];
  selectedRouteId: string;
  onSelectedRouteChange: (routeId: string) => void;
  selectedHour: number;
  onSelectedHourChange: (hour: number) => void;
}

export default function WeatherExplorer({
  routes,
  selectedRouteId,
  onSelectedRouteChange,
  selectedHour,
  onSelectedHourChange,
}: WeatherExplorerProps) {
  // Find the currently selected route.
  const selectedRoute =
    routes.find((route) => route.route_id === selectedRouteId) ??
    routes[0];

  if (!selectedRoute) {
    return null;
  }

  return (
    <section className="min-w-0 overflow-hidden rounded-xl border border-[#e7ebf0] bg-white p-4 shadow-[0_4px_20px_rgba(32,48,70,0.035)] sm:p-[22px]">
      {/* Header and route selector */}
      <div className="mb-6 flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <p className="mb-[9px] text-[10px] font-extrabold tracking-[1.5px] text-[#5574a9]">
            WEATHER VISUALIZATION
          </p>

          <h3 className="text-lg font-semibold text-[#27384b]">
            Route weather explorer
          </h3>

          <p className="mt-[7px] text-xs leading-relaxed text-[#8290a0]">
            Explore forecast conditions along the route during the
            48 hours following departure.
          </p>
        </div>

        {/* Route selector */}
        <div className="flex w-full shrink-0 flex-col gap-[7px] w-[280px] md:w-[280px]">
          <label
            htmlFor="map-route"
            className="text-[11px] font-bold text-[#526276]"
          >
            Selected route
          </label>

          <Select
            value={selectedRoute.route_id}
            onValueChange={(value) => {
                if (value !== null) {
                onSelectedRouteChange(value);
                }
            }}
            >
            <SelectTrigger id="map-route" className="w-full">
              <SelectValue placeholder="Select route" />
            </SelectTrigger>

            <SelectContent className="p-1 h-fit">
              {routes.map((route) => (
                <SelectItem
                  key={route.route_id}
                  value={route.route_id}
                  className="data-highlighted:bg-neutral-900 data-highlighted:text-white! data-highlighted:**:text-white!"
                >
                  {formatRouteDisplayName(route.route_id)} — {formatRouteDisplayName(route.route_label)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Forecast slider */}
      <div className="mb-[15px] rounded-[10px] border border-[#e5ebf4] bg-[#f7f9fd] p-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <label
              htmlFor="forecast-slider"
              className="text-[11px] font-bold text-[#526276]"
            >
              Forecast relative to departure
            </label>

            <p className="mt-[5px] text-[11px] text-[#8995a3]">
              Hour zero is the planned departure time.
            </p>
          </div>

          <strong className="whitespace-nowrap text-lg text-[#285bc1]">
            +{selectedHour} hours
          </strong>
        </div>

        <input
          id="forecast-slider"
          type="range"
          min={0}
          max={48}
          step={1}
          value={selectedHour}
          onChange={(event) =>
            onSelectedHourChange(Number(event.target.value))
          }
          className="mt-[19px] mb-[9px] block w-full cursor-pointer accent-[#285bc1]"
        />

        <div className="flex justify-between text-[10px] text-[#8a97a5]">
          <span>Departure · 0h</span>
          <span>+12h</span>
          <span>+24h</span>
          <span>+36h</span>
          <span>+48h</span>
        </div>
      </div>

      {/* Map information */}
      <div className="my-[15px] flex flex-col gap-2 sm:flex-row sm:justify-between sm:gap-3">
        <span className="text-[11px] font-semibold text-[#758497]">
          {selectedRoute.evaluated_checkpoint_count} checkpoints
        </span>

        <span className="text-[11px] font-semibold text-[#758497]">
          {selectedRoute.summary.assessment_coverage.complete_percent}%
          complete assessment coverage
        </span>
      </div>

      {/* Google Maps */}
      <RouteMap
        routes={routes}
        selectedRouteId={selectedRoute.route_id}
        selectedHour={selectedHour}
      />

      {/* Map legend */}
      <div className="flex flex-wrap gap-x-[17px] gap-y-3 pt-[17px]">
        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#16a36a]" />
          Low
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#e5a000]" />
          Moderate
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#e87528]" />
          High
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#dc3838]" />
          Severe
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#991b1b]" />
          No travel
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#d97706]" />
          Partial
        </span>

        <span className="flex items-center gap-[6px] text-[10px] text-[#718093]">
          <span className="size-[9px] shrink-0 rounded-full bg-[#64748b]" />
          Unavailable
        </span>
      </div>

      {/* Disclaimer */}
      <p className="mt-[14px] text-[10px] leading-relaxed text-[#8a96a4]">
        Route colours represent sampled checkpoint risk.
        Amber indicates incomplete weather assessment;
        grey indicates unavailable weather data.
      </p>
    </section>
  );
}
