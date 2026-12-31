import { useLocalStorage } from "@vueuse/core";

export type TempUnit = "F" | "C";

/** Places that measure temperature in °F. Everywhere else starts in °C. */
const FAHRENHEIT_REGIONS = ["US", "LR", "MM", "BS", "BZ", "KY", "PW"];

/** °F for a locale like "en-US", °C otherwise. */
export function defaultTempUnit(locale: string | null | undefined): TempUnit {
  const region = (locale ?? "").split(/[-_]/)[1]?.toUpperCase() ?? "";
  return FAHRENHEIT_REGIONS.includes(region) ? "F" : "C";
}

/**
 * Temperature unit and yeast adjustment for the whole site: the Baker timeline and the Dough
 * Calculator show the same unit and apply the same adjustment. The unit starts from the language's
 * region. Kept in this browser.
 */
export function useYeastSettings() {
  const locale = useNuxtApp().$i18n?.locale?.value ?? "en-US";
  const tempUnit = useLocalStorage<TempUnit>("dough-temp-unit", defaultTempUnit(locale));
  /** Percent more (or less) yeast than the chart, for flour and yeast that run slower or faster. */
  const adjustmentPct = useLocalStorage<number>("dough-yeast-adjustment", 0);
  return { tempUnit, adjustmentPct };
}
