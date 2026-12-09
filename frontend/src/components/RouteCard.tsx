
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import { formatRouteDisplayName } from "@/lib/formatters";
import type {
  AnalysedRoute,
  RouteRiskMiles,
} from "../services/routeAnalysis";

interface RouteCardProps {
  route: AnalysedRoute;
  isRecommended: boolean;
}

export default function RouteCard({
  route,
  isRecommended,
}: RouteCardProps) {
  const coverage = route.summary.assessment_coverage;
  const risks = route.summary.risk_miles;

  const riskStyles: Record<keyof RouteRiskMiles, string> = {
    LOW: "bg-[#f2faf5]",
    MODERATE: "bg-[#fffaf0]",
    HIGH: "bg-[#fff5f3]",
    SEVERE: "bg-[#fff5f3]",
    NO_TRAVEL: "bg-[#fff5f3]",
  };

  return (
    <Card className="rounded-xl border border-[#e7ebf0] bg-white shadow-[0_4px_20px_rgba(32,48,70,0.035)]">
      <CardContent className="p-5">
        {/* Route heading */}
        <div className="mb-[19px] flex items-center justify-between gap-3">
          <div className="min-w-0">
            <span className="text-[9px] font-extrabold uppercase tracking-[1px] text-[#8a98aa]">
            {formatRouteDisplayName(route.route_id)}
            </span>

            <h3 className="mt-1 text-[15px] font-semibold text-[#27384b]">
            {formatRouteDisplayName(route.route_label)}
            </h3>
          </div>

          {isRecommended && (
            <Badge className="shrink-0 rounded-full bg-[#e5f6ed] px-2.5 py-1.5 text-[10px] font-extrabold text-[#167849] hover:bg-[#e5f6ed]">
              Leading candidate
            </Badge>
          )}
        </div>

        {/* Route metrics */}
        <div className="grid grid-cols-3 gap-3 border-b border-[#edf0f4] pb-[17px] max-[600px]:gap-2">
          <div className="flex min-w-0 flex-col gap-1.5">
            <span className="text-[10px] text-[#8995a3]">
              Distance
            </span>
            <strong className="text-[15px] text-[#27384b] max-[600px]:text-xs">
              {route.distance_miles.toFixed(2)} mi
            </strong>
          </div>

          <div className="flex min-w-0 flex-col gap-1.5">
            <span className="text-[10px] text-[#8995a3]">
              Travel time
            </span>
            <strong className="text-[15px] text-[#27384b] max-[600px]:text-xs">
              {route.duration_hours.toFixed(2)} hrs
            </strong>
          </div>

          <div className="flex min-w-0 flex-col gap-1.5">
            <span className="text-[10px] text-[#8995a3]">
              Checkpoints
            </span>
            <strong className="text-[15px] text-[#27384b] max-[600px]:text-xs">
              {route.evaluated_checkpoint_count}/
              {route.checkpoint_count}
            </strong>
          </div>
        </div>

        {/* Assessment coverage */}
        <div className="mt-[17px]">
          <div className="mb-[9px] flex items-center justify-between gap-3">
            <span className="text-[10px] text-[#8995a3]">
              Assessment coverage
            </span>

            <strong className="text-xs text-[#334a64]">
              {coverage.complete_percent}%
            </strong>
          </div>

          <div
            className="flex h-[9px] w-full overflow-hidden rounded-full bg-[#edf0f3]"
            role="img"
            aria-label={`Assessment coverage: ${coverage.complete_percent}% complete, ${coverage.partial_percent}% partial, ${coverage.unavailable_percent}% unavailable`}
          >
            <div
              className="h-full bg-[#26a269]"
              style={{ width: `${coverage.complete_percent}%` }}
            />

            <div
              className="h-full bg-[#e6a23c]"
              style={{ width: `${coverage.partial_percent}%` }}
            />

            <div
              className="h-full bg-[#c5ccd5]"
              style={{ width: `${coverage.unavailable_percent}%` }}
            />
          </div>

          <div className="mt-[9px] flex flex-wrap gap-x-[15px] gap-y-[7px]">
            <span className="text-[9px] text-[#8793a1]">
              Complete: {coverage.complete_miles} mi
            </span>

            <span className="text-[9px] text-[#8793a1]">
              Partial: {coverage.partial_miles} mi
            </span>

            <span className="text-[9px] text-[#8793a1]">
              Unavailable: {coverage.unavailable_miles} mi
            </span>
          </div>
        </div>

        {/* Classified risk mileage */}
        <div className="mt-[17px]">
          <span className="mb-[9px] block text-[11px] font-bold text-[#718093]">
            Classified risk mileage
          </span>

          <div className="grid grid-cols-5 gap-[7px] max-[600px]:grid-cols-3">
            {Object.entries(risks).map(([category, miles]) => (
              <div
                key={category}
                className={`flex min-w-0 flex-col gap-1.5 rounded-lg border border-[#edf0f4] p-2 ${
                  riskStyles[category as keyof RouteRiskMiles] ??
                  "bg-white"
                }`}
              >
                <span className="break-words text-[9px] text-[#8290a0]">
                  {category.replace("_", " ")}
                </span>

                <strong className="text-xs text-[#34465b]">
                  {miles} mi
                </strong>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="mt-4 flex justify-between gap-3 border-t border-[#edf0f4] pt-[13px] max-[600px]:flex-col">
          <span className="text-[10px] text-[#8692a0]">
            Average risk score:{" "}
            {Object.values(risks).every((miles) => miles === 0)
              ? "Unavailable"
              : "Calculated from complete assessments"}
          </span>

          <span className="text-[10px] text-[#8692a0]">
            {route.checkpoints.length} checkpoint assessments
          </span>
        </div>
      </CardContent>
    </Card>
  );
}
