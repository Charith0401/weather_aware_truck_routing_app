
import { useEffect, useRef, useState } from "react";

import { loadGoogleMaps } from "../../lib/googleMaps";

import type {
  AnalysedRoute,
  CheckpointAssessment,
} from "../../services/routeAnalysis";

import {
  findNearestPathIndex,
  getCheckpointAppearance,
  type RiskAppearance,
} from "./mapHelpers";

import {
  createCheckpointInfoContent,
} from "./checkpointInfoContent";

interface RouteMapProps {
  routes: AnalysedRoute[];
  selectedRouteId: string;
  selectedHour: number;
}

interface RiskPolylineRecord {
    polyline: google.maps.Polyline;
    checkpoint: CheckpointAssessment;
  }
  
interface CheckpointMarkerRecord {
checkpoint: CheckpointAssessment;
updateAppearance: (appearance: RiskAppearance) => void;
}

export default function RouteMap({
  routes,
  selectedRouteId,
  selectedHour,
}: RouteMapProps) {
  const mapElementRef = useRef<HTMLDivElement>(null);

  const overlayCleanupRef = useRef<Array<() => void>>([]);

  const riskPolylinesRef = useRef<RiskPolylineRecord[]>([]);

  const checkpointMarkersRef = useRef<CheckpointMarkerRecord[]>([]);

  const infoWindowRef = useRef<google.maps.InfoWindow | null>(
    null,
  );

  const lastFittedRoutesRef = useRef<AnalysedRoute[] | null>(
    null,
  );

  const [map, setMap] = useState<google.maps.Map | null>(null);

  const [libraries, setLibraries] = useState<
    Awaited<ReturnType<typeof loadGoogleMaps>> | null
  >(null);

  const [mapError, setMapError] = useState<string | null>(null);

  // -------------------------------------------------
  // 1. Load Google Maps and initialise the map once
  // -------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function initialiseMap() {
      try {
        const loadedLibraries = await loadGoogleMaps();

        if (cancelled || !mapElementRef.current) {
          return;
        }

        const googleMap = new loadedLibraries.maps.Map(
          mapElementRef.current,
          {
            center: {
              lat: 39.5,
              lng: -96.0,
            },

            zoom: 5,

            mapId:
              import.meta.env.VITE_GOOGLE_MAP_ID ||
              "DEMO_MAP_ID",

            mapTypeControl: true,
            streetViewControl: false,
            fullscreenControl: true,
            clickableIcons: false,
          },
        );

        infoWindowRef.current =
            new loadedLibraries.maps.InfoWindow({
                maxWidth: 340,
                ariaLabel: "Checkpoint weather assessment",
            });

        setLibraries(loadedLibraries);
        setMap(googleMap);
      } catch (error) {
        if (!cancelled) {
          setMapError(
            error instanceof Error
              ? error.message
              : "Google Maps could not be loaded.",
          );
        }
      }
    }

    void initialiseMap();

    return () => {
        cancelled = true;
      
        overlayCleanupRef.current.forEach((cleanup) => cleanup());
        overlayCleanupRef.current = [];
      
        riskPolylinesRef.current = [];
        checkpointMarkersRef.current = [];
      
        infoWindowRef.current?.close();
        infoWindowRef.current = null;
      };
  }, []);

  // -------------------------------------------------
  // 2. Draw routes and selected checkpoint risks
  // -------------------------------------------------

  useEffect(() => {
    if (!map || !libraries || routes.length === 0) {
      return;
    }

    const {
        core,
        maps,
        marker: markerLibrary,
        geometry,
      } = libraries;

    // Remove old polylines and markers before redrawing.
    overlayCleanupRef.current.forEach((cleanup) => cleanup());
    overlayCleanupRef.current = [];

    infoWindowRef.current?.close();

    const bounds = new core.LatLngBounds();

    function drawPolyline(
        path: google.maps.LatLng[],
        color: string,
        weight: number,
        opacity: number,
        zIndex: number,
      ): google.maps.Polyline | null {
        if (path.length < 2) {
          return null;
        }
      
        const polyline = new maps.Polyline({
          map,
          path,
          strokeColor: color,
          strokeWeight: weight,
          strokeOpacity: opacity,
          geodesic: true,
          clickable: false,
          zIndex,
        });
      
        overlayCleanupRef.current.push(() => {
          polyline.setMap(null);
        });
      
        return polyline;
      }

    // Decode and draw all three alternative routes.
    const decodedRoutes = routes.map((route) => {
      const path = geometry.encoding.decodePath(
            route.encoded_polyline,
          );

      path.forEach((point) => bounds.extend(point));

      const isSelected = route.route_id === selectedRouteId;

      if (!isSelected) {
        drawPolyline(
          path,
          "#94a3b8",
          4,
          0.65,
          1,
        );
      }

      return {
        route,
        path,
      };
    });

    const selectedRoute = decodedRoutes.find(
      (item) => item.route.route_id === selectedRouteId,
    );

    if (selectedRoute && selectedRoute.path.length > 1) {
      const path = selectedRoute.path;

      // Draw a subtle background beneath the risk-coloured route.
      drawPolyline(
        path,
        "#ffffff",
        10,
        0.85,
        2,
      );

      // Determine the route-polyline position closest to each checkpoint.
      const indexedCheckpoints = selectedRoute.route.checkpoints
        .map((checkpoint) => ({
          checkpoint,

          pathIndex: findNearestPathIndex(
            {
              lat: checkpoint.checkpoint.latitude,
              lng: checkpoint.checkpoint.longitude,
            },
            path,
            geometry.spherical,
            core.LatLng,
          ),
        }))
        .sort((a, b) => a.pathIndex - b.pathIndex);

      // Each checkpoint represents the road segment immediately
      // preceding it, matching our mileage aggregation approach.
      let previousIndex = 0;

      for (const item of indexedCheckpoints) {
        const currentIndex = Math.max(
          previousIndex,
          item.pathIndex,
        );

        const segment = path.slice(
          previousIndex,
          currentIndex + 1,
        );

        const riskPolyline = drawPolyline(
            segment,
            "#64748b",
            7,
            0.95,
            3,
          );
          
        if (riskPolyline) {
        riskPolylinesRef.current.push({
            polyline: riskPolyline,
            checkpoint: item.checkpoint,
        });
        }

        previousIndex = currentIndex;
      }

      // The remaining stretch after the final checkpoint has
      // no sampled weather assessment, so display it as unavailable.
      if (previousIndex < path.length - 1) {
        drawPolyline(
          path.slice(previousIndex),
          "#64748b",
          7,
          0.8,
          3,
        );
      }

      // Create checkpoint markers.
      // Their appearance will be updated by a separate effect.
      for (const item of indexedCheckpoints) {
        const checkpoint = item.checkpoint;
    
        let currentAppearance: RiskAppearance = {
        color: "#64748b",
        label: "UNAVAILABLE",
        details: "Weather assessment has not been loaded.",
        };
    
        const pin = new markerLibrary.PinElement({
        background: currentAppearance.color,
        borderColor: "#ffffff",
        glyphColor: "#ffffff",
        glyphText: String(checkpoint.checkpoint.sequence),
        scale: 0.9,
        });
    
        const marker = new markerLibrary.AdvancedMarkerElement({
        map,
        position: {
            lat: checkpoint.checkpoint.latitude,
            lng: checkpoint.checkpoint.longitude,
        },
        title: `Checkpoint ${checkpoint.checkpoint.sequence}: ${currentAppearance.label}`,
        gmpClickable: true,
        zIndex: 10,
        });
    
        marker.append(pin);
    
        // Update the appearance without recreating the marker.
        const updateAppearance = (appearance: RiskAppearance) => {
        currentAppearance = appearance;
    
        pin.background = appearance.color;
    
        marker.title =
            `Checkpoint ${checkpoint.checkpoint.sequence}: ${appearance.label}`;
        };
    
        // Register the click listener only once per marker.
        const handleMarkerClick = () => {
            const content = createCheckpointInfoContent(
              checkpoint,
              currentAppearance,
            );
          
            infoWindowRef.current?.setContent(content);
          
            infoWindowRef.current?.open({
              map,
              anchor: marker,
            });
          };
    
        marker.addEventListener("gmp-click", handleMarkerClick);
    
        checkpointMarkersRef.current.push({
        checkpoint,
        updateAppearance,
        });
    
        // Remove the listener and detach the marker during cleanup.
        overlayCleanupRef.current.push(() => {
        marker.removeEventListener("gmp-click", handleMarkerClick);
        marker.map = null;
        });
     }
    }

    // Fit map to the three routes only when a new analysis arrives.
    if (
      !bounds.isEmpty() &&
      lastFittedRoutesRef.current !== routes
    ) {
      map.fitBounds(bounds, 48);
      lastFittedRoutesRef.current = routes;
    }
  }, [map, libraries, routes, selectedRouteId]);
  
  // -------------------------------------------------
    // 3. Update existing overlays when the selected
    //    forecast hour changes
    // -------------------------------------------------

    useEffect(() => {
        // Update existing risk-coloured route segments.
        for (const record of riskPolylinesRef.current) {
            const appearance = getCheckpointAppearance(
                record.checkpoint,
                selectedHour,
            );

            record.polyline.setOptions({
                strokeColor: appearance.color,
            });
        }

        // Update existing checkpoint markers.
        for (const record of checkpointMarkersRef.current) {
            const appearance = getCheckpointAppearance(
                record.checkpoint,
                selectedHour,
            );

        record.updateAppearance(appearance);
        }
    }, [selectedHour, map, libraries, routes, selectedRouteId]);

    if (mapError) {
      return (
        <div
          className="rounded-[10px] border border-[#f0c6c6] bg-[#fff5f5] p-[22px] text-[#982c2c]"
          role="alert"
        >
          <strong className="text-sm font-semibold">
            Unable to load Google Maps
          </strong>
    
          <p className="mt-[7px] text-xs leading-[1.6]">
            {mapError}
          </p>
        </div>
      );
    }

    return (
      <div className="h-[380px] w-full overflow-hidden rounded-[11px] border border-[#e1e7ef] bg-[#e9edf2] sm:h-[480px]">
        <div
          ref={mapElementRef}
          className="h-full min-h-[360px] w-full"
          aria-label="Map showing alternative routes and checkpoint weather risks"
        />
      </div>
    );
}
