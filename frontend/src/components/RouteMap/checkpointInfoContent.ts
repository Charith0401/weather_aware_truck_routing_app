
import type { CheckpointAssessment } from "../../services/routeAnalysis";

import {
  formatEstimatedArrival,
  type RiskAppearance,
} from "./mapHelpers";

const BADGE_COLOR_CLASSES: Record<string, string> = {
  LOW: "bg-[#dcfce7] text-[#166534]",
  MODERATE: "bg-[#fef3c7] text-[#92400e]",
  HIGH: "bg-[#ffedd5] text-[#9a3412]",
  SEVERE: "bg-[#fee2e2] text-[#991b1b]",
  NO_TRAVEL: "bg-[#fee2e2] text-[#991b1b]",
  PARTIAL: "bg-[#fef3c7] text-[#92400e]",
  UNAVAILABLE: "bg-[#e2e8f0] text-[#334155]",
};

export function createCheckpointInfoContent(
  checkpoint: CheckpointAssessment,
  appearance: RiskAppearance,
): HTMLElement {
  const root = document.createElement("div");
  root.className =
    "box-border w-[300px] max-w-[calc(100vw-80px)] p-1 font-sans text-[#0f172a]";

  // Header
  const header = document.createElement("div");
  header.className =
    "flex items-center justify-between gap-3";

  const heading = document.createElement("strong");
  heading.className = "text-[15px] font-bold";
  heading.textContent =
    `Checkpoint ${checkpoint.checkpoint.sequence}`;

  const badge = document.createElement("span");
  badge.className = [
    "whitespace-nowrap rounded-full px-[9px] py-1",
    "text-[10px] font-bold tracking-[0.04em]",
    BADGE_COLOR_CLASSES[appearance.label] ??
      "bg-[#e2e8f0] text-[#334155]",
  ].join(" ");

  badge.textContent = appearance.label;

  header.append(heading, badge);

  // Distance
  const distance = document.createElement("p");
  distance.className =
    "mt-[5px] mb-[14px] text-xs text-[#64748b]";

  distance.textContent =
    `${checkpoint.checkpoint.distance_from_origin_miles} miles from origin`;

  // Weather assessment
  const assessment = document.createElement("div");
  assessment.className =
    "rounded-[9px] border border-[#e2e8f0] bg-[#f8fafc] p-3";

  const assessmentLabel = document.createElement("span");
  assessmentLabel.className =
    "mb-[7px] block text-[10px] font-bold tracking-[0.06em] text-[#64748b]";

  assessmentLabel.textContent = "WEATHER ASSESSMENT";

  const details = document.createElement("p");
  details.className =
    "m-0 break-words text-xs leading-[1.55] text-[#334155]";

  details.textContent = appearance.details;

  assessment.append(assessmentLabel, details);

  // Estimated arrival
  const footer = document.createElement("div");
  footer.className =
    "mt-3 flex flex-col border-t border-[#e2e8f0] pt-3";

  const arrivalLabel = document.createElement("span");
  arrivalLabel.className =
    "mb-[7px] block text-[10px] font-bold tracking-[0.06em] text-[#64748b]";

  arrivalLabel.textContent = "ESTIMATED ARRIVAL";

  const arrival = document.createElement("strong");
  arrival.className =
    "text-xs font-semibold text-[#0f172a]";

  arrival.textContent = formatEstimatedArrival(
    checkpoint.checkpoint.estimated_arrival,
  );

  footer.append(arrivalLabel, arrival);

  root.append(header, distance, assessment, footer);

  return root;
}
