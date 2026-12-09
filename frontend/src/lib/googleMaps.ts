
import {
    importLibrary,
    setOptions,
  } from "@googlemaps/js-api-loader";
  
  async function loadLibraries() {
    const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;
  
    if (!apiKey) {
      throw new Error(
        "Missing VITE_GOOGLE_MAPS_API_KEY in frontend/.env",
      );
    }
  
    setOptions({
      key: apiKey,
      v: "weekly",
    });
  
    const [core, maps, marker, geometry] = await Promise.all([
      importLibrary("core"),
      importLibrary("maps"),
      importLibrary("marker"),
      importLibrary("geometry"),
    ]);
  
    return {
      core,
      maps,
      marker,
      geometry,
    };
  }
  
  // Keep one shared loading promise.
  // Multiple React components can reuse the same loaded libraries.
  let librariesPromise: ReturnType<typeof loadLibraries> | null = null;
  
  export function loadGoogleMaps() {
    if (!librariesPromise) {
      librariesPromise = loadLibraries();
    }
  
    return librariesPromise;
  }
  