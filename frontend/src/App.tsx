import { useState } from "react";
import { CloudSun } from "lucide-react";

import {
  analyzeRoutes,
  type RouteAnalysisInput,
  type RouteAnalysisResponse,
} from "./services/routeAnalysis";

import TripDetailsForm from "./components/TripDetailsForm";

import AnalysisResults from "./components/AnalysisResults";

function App() {

  // API state
  const [analysis, setAnalysis] =
    useState<RouteAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState("");
  const [selectedHour, setSelectedHour] = useState(0);


  async function handleSubmit(input: RouteAnalysisInput) {
    setError(null);
    setAnalysis(null);
    setIsLoading(true);
  
    try {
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


  return (
    <main className="min-h-screen w-full bg-white pb-[60px] text-[#17212b]">
      <header className="sticky top-0 z-50! py-3 border-border/70 bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full items-center justify-between gap-4 py-1 px-2 lg:px-8">

          {/* Branding */}
          <div className="flex min-w-0 items-center">
            <div className="flex flex-row items-center justify-center">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
                <CloudSun className="size-6" />
              </div>

              <div className="px-3 min-w-0">
                <h1 className="truncate text-lg text-black! font-semibold tracking-tight sm:text-xl">
                  WeatherAware
                </h1>
              </div>
            </div>
          </div>

        </div>
      </header>

      <section className="mx-auto mt-10 mb-7 w-full px-2 sm:px-6 lg:px-8">
        <p className="mb-[9px] text-[10px] font-extrabold tracking-[1.5px] text-gray-400!">
          ROUTE PLANNING
        </p>

        <h2 className="m-0 text-[clamp(26px,3vw,36px)] font-bold tracking-[-1.2px] text-[#17212b]!">
          Find your safest route.
        </h2>

        <p className="mt-2.5 text-sm leading-relaxed text-[#778494]">
          Compare alternative routes using weather conditions,
          truck load weight and traffic-aware travel times.
        </p>
      </section>
      <section className="mx-auto grid w-full grid-cols-1 items-start gap-6 px-2 sm:px-6 lg:px-8 min-[901px]:grid-cols-[minmax(300px,370px)_minmax(0,1fr)]">
        
      {/* Trip details form */}
      <TripDetailsForm
        onSubmit={handleSubmit}
        isLoading={isLoading}
      />


        {/* Results section */}
        <AnalysisResults
          analysis={analysis}
          isLoading={isLoading}
          error={error}
          selectedRouteId={selectedRouteId}
          onSelectedRouteChange={setSelectedRouteId}
          selectedHour={selectedHour}
          onSelectedHourChange={setSelectedHour}
        />
      </section>
    </main>
  );
}


export default App;
