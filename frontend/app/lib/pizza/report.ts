/** The Dough Report's families, levers and the "What am I making?" score, from the crust catalog. */
import type { CrustFamilyOut, CrustParamRange, CrustSourceOut } from "~/lib/api/types/pizza";
import type { ScatterDot, ScatterFamily } from "~/lib/pizza/scatter";

/** Thin and crisp first, then the references, then the pans from lightest to richest. */
const FAMILY_ORDER = [
  "cracker_chemical",
  "cracker_cured",
  "cracker_same_day",
  "ref_neapolitan",
  "ref_new_york",
  "pan_cast_iron",
  "pan_sicilian_grandma",
  "pan_detroit",
  "pan_roman",
  "pan_deep_dish",
];

export const FAMILY_COLOR: Record<string, string> = {
  cracker_cured: "#c0693b",
  cracker_chemical: "#b0506f",
  cracker_same_day: "#c49a2c",
  pan_cast_iron: "#3d8577",
  pan_detroit: "#76609f",
  pan_sicilian_grandma: "#3e6aa6",
  pan_roman: "#6a9a52",
  pan_deep_dish: "#8a6d55",
  ref_new_york: "#5a5a57",
  ref_neapolitan: "#9a978f",
};

export type Lever = "water" | "fat" | "tf" | "temp" | "time";

const LEVER_PARAMS: Record<Lever, string[]> = {
  water: ["hydration_pct"],
  fat: ["fat_pct", "dough_oil_pct"],
  tf: ["thickness_g_per_sqin"],
  temp: ["bake_temp_f"],
  time: ["bake_minutes"],
};

export const LEVER_UNIT: Record<Lever, string> = { water: "%", fat: "%", tf: " g/in²", temp: "°F", time: " min" };

/** The family's range for a lever, from the first of the lever's parameters it has. */
export function leverRange(family: CrustFamilyOut, lever: Lever): CrustParamRange | null {
  for (const name of LEVER_PARAMS[lever]) {
    const range = family.params[name];
    if (range) return range;
  }
  return null;
}

/** A sweet spot as text: one number, or the two ends. */
export function sweetText(range: CrustParamRange | null): string {
  if (!range) return "—";
  const [lo, hi] = range.sweet;
  return lo === hi ? `${lo}` : `${lo}–${hi}`;
}

export function orderedFamilies(families: CrustFamilyOut[]): CrustFamilyOut[] {
  const byKey = new Map(families.map(f => [f.key, f]));
  return FAMILY_ORDER.map(k => byKey.get(k)).filter((f): f is CrustFamilyOut => !!f);
}

/** The source fields each scatter axis reads. */
export type SourceAxis = "water" | "fat" | "tf" | "bakeF" | "bakeMin";
const AXIS_LEVER: Record<SourceAxis, Lever> = { water: "water", fat: "fat", tf: "tf", bakeF: "temp", bakeMin: "time" };

/** The boxes and dots of one scatter plot: every family with both ranges, and every unflagged source with both values. */
export function scatterData(
  families: CrustFamilyOut[],
  sources: CrustSourceOut[],
  axes: { x: SourceAxis; y: SourceAxis },
  nameOf: (key: string) => string,
): { families: ScatterFamily[]; dots: ScatterDot[] } {
  const boxes = families.flatMap((f) => {
    const rx = leverRange(f, AXIS_LEVER[axes.x]);
    const ry = leverRange(f, AXIS_LEVER[axes.y]);
    if (!rx || !ry) return [];
    return [{ key: f.key, name: nameOf(f.key), color: FAMILY_COLOR[f.key] ?? "#888", reference: f.reference, rx, ry }];
  });
  const dots = sources.flatMap((s) => {
    const x = s[axes.x];
    const y = s[axes.y];
    const color = FAMILY_COLOR[s.family];
    if (s.flag || x === null || y === null || !color) return [];
    return [{ key: s.family, x, y, color }];
  });
  return { families: boxes, dots };
}
