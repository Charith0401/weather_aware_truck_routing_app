
import type { Recommendation } from "../services/routeAnalysis";
import { formatRouteDisplayName } from "@/lib/formatters";

interface RecommendationPanelProps {
  recommendation: Recommendation;
}

export default function RecommendationPanel({
  recommendation,
}: RecommendationPanelProps) {
  const recommendedRoute = recommendation.recommended_route;

  return (
    <div className="rounded-xl border border-[#d9e5f7] bg-[#f5f8fe] p-[21px]">
      <p className="mb-2.5 text-[10px] font-extrabold tracking-[1.5px] text-[#5574a9]">
        ROUTE RECOMMENDATION
      </p>

      {recommendedRoute ? (
        <>
          <h3 className="m-0 text-xl font-semibold text-[#244f94]">
          {formatRouteDisplayName(recommendedRoute.route_label)}
          </h3>

          <p className="mt-[7px] text-xs leading-relaxed text-[#708197]">
            Leading candidate based on assessed weather risk
            and traffic-aware travel time.
          </p>
        </>
      ) : (
        <>
          <h3 className="m-0 text-xl font-semibold text-[#244f94]">
            No route recommended
          </h3>

          <p className="mt-[7px] text-xs leading-relaxed text-[#708197]">
            The assessment identified known NO_TRAVEL
            mileage across the available alternatives.
          </p>
        </>
      )}

      {recommendation.warnings.length > 0 && (
        <ul className="mt-[15px] mb-0 list-disc pl-[19px] text-[11px] leading-[1.7] text-[#926009]">
          {recommendation.warnings.map((warning, index) => (
            <li key={index}>{warning}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
