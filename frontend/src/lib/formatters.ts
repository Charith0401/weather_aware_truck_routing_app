export function formatRouteDisplayName(value: string): string {
    return value
      .trim()
      .replaceAll("_", " ")
      .toLowerCase()
      .replace(/\b[a-z]/g, (character) => character.toUpperCase());
  }