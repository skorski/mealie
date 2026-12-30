import { useLocalStorage } from "@vueuse/core";

export type TempUnit = "F" | "C";

/**
 * Yeast clock settings shared by the Dough Calculator and the Baker panel, so both show the same
 * units and apply the same adjustment. Kept in this browser.
 */
export function useYeastSettings() {
  const tempUnit = useLocalStorage<TempUnit>("dough-temp-unit", "F");
  /** Percent more (or less) yeast than the chart, for flour and yeast that run slower or faster. */
  const adjustmentPct = useLocalStorage<number>("dough-yeast-adjustment", 0);
  return { tempUnit, adjustmentPct };
}
