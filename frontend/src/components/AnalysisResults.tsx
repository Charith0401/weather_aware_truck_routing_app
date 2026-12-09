
import type { RouteAnalysisResponse } from "../services/routeAnalysis";

import RouteCard from "./RouteCard";
import WeatherExplorer from "./WeatherExplorer";
import RecommendationPanel from "./RecommendationPanel";

import {
  Card,
  CardContent,
} from "@/components/ui/card";

interface AnalysisResultsProps {
  analysis: RouteAnalysisResponse | null;
  isLoading: boolean;
  error: string | null;

  selectedRouteId: string;
  onSelectedRouteChange: (routeId: string) => void;

  selectedHour: number;
  onSelectedHourChange: (hour: number) => void;
}

export default function AnalysisResults({
  analysis,
  isLoading,
  error,
  selectedRouteId,
  onSelectedRouteChange,
  selectedHour,
  onSelectedHourChange,
}: AnalysisResultsProps) {
  const recommendedRouteId =
    analysis?.recommendation.recommended_route?.route_id;

  return (
    <section className="min-w-0">

      {/* Empty state */}
      {!analysis && !isLoading && !error && (
        <Card className="shadow-sm">
          <CardContent className="flex min-h-[260px] flex-col items-center justify-center px-7 py-10 text-center">
            <div className="grid size-[46px] place-items-center rounded-[14px] bg-[#edf3ff] text-2xl text-[#3267c5]">
              ↗
            </div>

            <h3 className="mt-[18px] mb-[7px] text-base font-semibold">
              Your route analysis will appear here
            </h3>

            <p className="max-w-[360px] text-xs leading-[1.7] text-[#8692a0]">
              Enter your trip details and select Analyse routes
              to compare the available alternatives.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Loading state */}
      {isLoading && (
        <Card className="shadow-sm">
          <CardContent className="flex min-h-[260px] flex-col items-center justify-center px-7 py-10 text-center">
            <div className="size-7 animate-spin rounded-full border-[3px] border-[#dce6f7] border-t-[#3166c2]" />

            <h3 className="mt-[18px] mb-[7px] text-base font-semibold">
              Analysing your journey
            </h3>

            <p className="max-w-[360px] text-xs leading-[1.7] text-[#8692a0]">
              Retrieving alternative routes and evaluating
              weather conditions along each route.
            </p>

            <p className="mt-4 max-w-[360px] text-xs leading-relaxed text-muted-foreground">
              This can take a while because each checkpoint
              requires weather forecast data.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Error state */}
      {error && (
        <div
          className="rounded-xl border border-[#f0c6c6] bg-[#fff5f5] p-[18px] text-[#982c2c]"
          role="alert"
        >
          <strong className="text-sm font-semibold">
            Route analysis failed
          </strong>

          <p className="mt-[7px] text-xs leading-relaxed">
            {error}
          </p>
        </div>
      )}

      {/* Successful analysis */}
      {analysis && (
        <div className="flex flex-col gap-[18px]">

          {/* Results heading */}
          <div className="flex min-w-0 items-center justify-between gap-[15px] max-[600px]:flex-col max-[600px]:items-start">
            <div className="min-w-0">
              <p className="mb-[9px] text-[10px] font-extrabold tracking-[1.5px] text-[#5574a9]">
                ANALYSIS RESULTS
              </p>

              <h3 className="break-words text-xl font-semibold">
                {analysis.request.origin} → {analysis.request.destination}
              </h3>

              <p className="mt-1.5 text-xs text-[#8491a0]">
                {analysis.route_count} alternative routes evaluated
              </p>
            </div>

            <span
              className={`inline-flex shrink-0 rounded-full px-2.5 py-1.5 text-[10px] font-extrabold ${
                analysis.recommendation.recommendation_status === "READY"
                  ? "bg-[#e5f6ed] text-[#167849]"
                  : analysis.recommendation.recommendation_status ===
                      "NO_SAFE_ROUTE_BASED_ON_KNOWN_DATA"
                    ? "bg-[#fde8e8] text-[#a42c2c]"
                    : "bg-[#fff3d9] text-[#926009]"
              }`}
            >
              {analysis.recommendation.recommendation_status.replaceAll(
                "_",
                " ",
              )}
            </span>
          </div>

          {/* Recommendation */}
          <RecommendationPanel
            recommendation={analysis.recommendation}
          />

          {/* Weather explorer */}
          <WeatherExplorer
            routes={analysis.routes}
            selectedRouteId={selectedRouteId}
            onSelectedRouteChange={onSelectedRouteChange}
            selectedHour={selectedHour}
            onSelectedHourChange={onSelectedHourChange}
          />

          {/* Alternative route cards */}
          <div className="flex flex-col gap-y-5">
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
  );
}
