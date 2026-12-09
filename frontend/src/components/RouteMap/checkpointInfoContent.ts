import type { CheckpointAssessment } from "../../services/routeAnalysis";

import {
  formatEstimatedArrival,
  type RiskAppearance,
} from "./mapHelpers";

export function createCheckpointInfoContent(
    checkpoint: CheckpointAssessment,
    appearance: RiskAppearance,
  ): HTMLElement {
    const root = document.createElement("div");
    root.className = "checkpoint-popup";
  
    // Header
    const header = document.createElement("div");
    header.className = "checkpoint-popup__header";
  
    const heading = document.createElement("strong");
    heading.className = "checkpoint-popup__title";
    heading.textContent =
      `Checkpoint ${checkpoint.checkpoint.sequence}`;
  
    const badge = document.createElement("span");
    badge.className =
      `checkpoint-popup__badge checkpoint-popup__badge--${appearance.label.toLowerCase().replaceAll("_", "-")}`;
    badge.textContent = appearance.label;
  
    header.append(heading, badge);
  
    // Distance
    const distance = document.createElement("p");
    distance.className = "checkpoint-popup__distance";
    distance.textContent =
      `${checkpoint.checkpoint.distance_from_origin_miles} miles from origin`;
  
    // Weather assessment
    const assessment = document.createElement("div");
    assessment.className = "checkpoint-popup__assessment";
  
    const assessmentLabel = document.createElement("span");
    assessmentLabel.className =
      "checkpoint-popup__section-label";
    assessmentLabel.textContent = "WEATHER ASSESSMENT";
  
    const details = document.createElement("p");
    details.className = "checkpoint-popup__details";
    details.textContent = appearance.details;
  
    assessment.append(assessmentLabel, details);
  
    // Estimated arrival
    const footer = document.createElement("div");
    footer.className = "checkpoint-popup__footer";
  
    const arrivalLabel = document.createElement("span");
    arrivalLabel.className =
      "checkpoint-popup__section-label";
    arrivalLabel.textContent = "ESTIMATED ARRIVAL";
  
    const arrival = document.createElement("strong");
    arrival.className = "checkpoint-popup__arrival";
    arrival.textContent = formatEstimatedArrival(
    checkpoint.checkpoint.estimated_arrival,
    );
  
    footer.append(arrivalLabel, arrival);
  
    root.append(header, distance, assessment, footer);
  
    return root;
  }