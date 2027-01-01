/** The Dough Report's families, levers and the "What am I making?" score, from the crust catalog. */
import type { CrustFamilyOut, CrustParamRange, CrustSourceOut } from "~/lib/api/types/pizza";
import type { ScatterDot, ScatterFamily } from "~/lib/pizza/scatter";
import { ovenDegrees } from "~/lib/baking/yeast";
import type { TempUnit } from "~/lib/pizza/crusts";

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

const LEVER_UNIT: Record<Lever, string> = { water: "%", fat: "%", tf: " g/in²", temp: "°F", time: " min" };

/** A lever's unit in the baker's temperature unit: "%", " g/in²", "°C". */
export function leverUnit(lever: Lever, temp: TempUnit): string {
  return lever === "temp" && temp === "C" ? "°C" : LEVER_UNIT[lever];
}

/** A lever value in the baker's temperature unit. Oven temperatures are stored in °F. */
export function leverValue(lever: Lever, value: number, temp: TempUnit): number {
  return lever === "temp" ? ovenDegrees(value, temp) : value;
}

function convertRange(range: CrustParamRange, convert: (v: number) => number): CrustParamRange {
  return { ...range, min: convert(range.min), max: convert(range.max), sweet: [convert(range.sweet[0]), convert(range.sweet[1])] };
}

/** The family's range for a lever, from the first of the lever's parameters it has. */
export function leverRange(family: CrustFamilyOut, lever: Lever): CrustParamRange | null {
  for (const name of LEVER_PARAMS[lever]) {
    const range = family.params[name];
    if (range) return range;
  }
  return null;
}

/** A sweet spot as text: one number, or the two ends. */
export function sweetText(range: CrustParamRange | null, convert: (v: number) => number = v => v): string {
  if (!range) return "—";
  const [lo, hi] = range.sweet.map(convert);
  return lo === hi ? `${lo}` : `${lo}–${hi}`;
}

/** A lever's sweet spot with its unit, in the baker's temperature unit: "48–52%", "260–288°C". */
export function leverSweetText(lever: Lever, range: CrustParamRange | null, temp: TempUnit): string {
  if (!range) return "—";
  return `${sweetText(range, v => leverValue(lever, v, temp))}${leverUnit(lever, temp)}`;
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
  { nameOf, temp = "F" }: { nameOf: (key: string) => string; temp?: TempUnit },
): { families: ScatterFamily[]; dots: ScatterDot[] } {
  const xLever = AXIS_LEVER[axes.x];
  const yLever = AXIS_LEVER[axes.y];
  const toX = (v: number) => leverValue(xLever, v, temp);
  const toY = (v: number) => leverValue(yLever, v, temp);
  const boxes = families.flatMap((f) => {
    const rx = leverRange(f, xLever);
    const ry = leverRange(f, yLever);
    if (!rx || !ry) return [];
    const box = { key: f.key, name: nameOf(f.key), color: FAMILY_COLOR[f.key] ?? "#888", reference: f.reference };
    return [{ ...box, rx: convertRange(rx, toX), ry: convertRange(ry, toY) }];
  });
  const dots = sources.flatMap((s) => {
    const x = s[axes.x];
    const y = s[axes.y];
    const color = FAMILY_COLOR[s.family];
    if (s.flag || x === null || y === null || !color) return [];
    return [{ key: s.family, x: toX(x), y: toY(y), color }];
  });
  return { families: boxes, dots };
}
