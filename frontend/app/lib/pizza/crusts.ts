// Crusts in the Dough Calculator and the Pizza Builder: the family ranges, a crust's formula in the
// calculator's terms, and its process as fermentation hours. No Vue, no requests.
import type { CrustFamilyOut, CrustOut } from "~/lib/api/types/pizza";
import { fToC, ovenDegrees, type FermentationPlan } from "~/lib/baking/yeast";
import type { FormulaLine, PizzaSize, YeastType } from "./dough-calculator";

export type RangeStatus = "sweet" | "ok" | "out";

export interface RangeLike {
  min: number;
  sweet: [number, number];
  max: number;
}

const EPSILON = 1e-6;

/** In the sweet spot, inside what the sources use, or outside it. */
export function rangeStatus(value: number, range: RangeLike): RangeStatus {
  if (value >= range.sweet[0] - EPSILON && value <= range.sweet[1] + EPSILON) return "sweet";
  if (value >= range.min - EPSILON && value <= range.max + EPSILON) return "ok";
  return "out";
}

// ------------------------------------------------------------------ units and text

type Unit = "%" | "g/in²" | "h" | "min" | "d" | "°F" | "°C";

/** The temperature unit the baker reads. Crust settings are stored in °F. */
export type TempUnit = "F" | "C";

const UNIT_BY_SUFFIX: [string, Unit][] = [
  ["_pct", "%"],
  ["_g_per_sqin", "g/in²"],
  ["_hours", "h"],
  ["_minutes", "min"],
  ["_days", "d"],
  ["_f", "°F"],
];

function unitOf(key: string): Unit | null {
  return UNIT_BY_SUFFIX.find(([suffix]) => key.endsWith(suffix))?.[1] ?? null;
}

function digitsOf(key: string): number {
  if (key === "thickness_g_per_sqin" || key === "instant_yeast_pct") return 2;
  return unitOf(key) === "%" ? 1 : 0;
}

function number(key: string, value: number): string {
  const digits = digitsOf(key);
  return Number(value.toFixed(digits)).toLocaleString(undefined, { maximumFractionDigits: digits });
}

function withUnit(text: string, unit: Unit | null): string {
  if (!unit) return text;
  return unit === "%" || unit.startsWith("°") ? `${text}${unit}` : `${text} ${unit}`;
}

/** The value and unit to show in the baker's unit. The oven reads like a dial, to the nearest 5 degrees, as on the timeline. */
function inTempUnit(key: string, value: number, temp: TempUnit): [number, Unit | null] {
  const unit = unitOf(key);
  if (unit !== "°F") return [value, unit];
  if (key === "bake_temp_f") return [ovenDegrees(value, temp), `°${temp}`];
  return temp === "C" ? [Math.round(fToC(value)), "°C"] : [value, unit];
}

/** A setting's value with its unit: "48%", "1.8 g/in²", "16 h", "550°F" (or "288°C"). */
export function formatParam(key: string, value: number, temp: TempUnit = "F"): string {
  const [shown, unit] = inTempUnit(key, value, temp);
  return withUnit(number(key, shown), unit);
}

/** A range with its unit: "48–52%". A single value when both ends are the same. */
export function formatRange(key: string, low: number, high: number, temp: TempUnit = "F"): string {
  const [lo, unit] = inTempUnit(key, low, temp);
  const [hi] = inTempUnit(key, high, temp);
  const text = Math.abs(lo - hi) < EPSILON ? number(key, lo) : `${number(key, lo)}–${number(key, hi)}`;
  return withUnit(text, unit);
}

export interface RangeHint {
  status: RangeStatus;
  /** The message's i18n key, with `range` as its only value. */
  messageKey: string;
  range: string;
}

/** One quiet line under a field: the sweet spot, or the sources' range when the value is outside it. */
export function rangeHint(key: string, value: number, range: RangeLike, temp: TempUnit = "F"): RangeHint {
  const status = rangeStatus(value, range);
  return status === "out"
    ? { status, messageKey: "pizza.crust.outside-range", range: formatRange(key, range.min, range.max, temp) }
    : { status, messageKey: "pizza.crust.sweet-spot", range: formatRange(key, range.sweet[0], range.sweet[1], temp) };
}

// ------------------------------------------------------------------ ranges

/** The range for a setting: the family's, else the crust's own flexible step. */
export function paramRange(family: CrustFamilyOut | null, crust: CrustOut | null, key: string): RangeLike | null {
  return family?.params[key] ?? crust?.flex[key] ?? null;
}

export type CalculatorField = "hydration" | "salt" | "fat" | "sugar" | "yeast" | "thickness";

/** The family settings each calculator field reads, first match wins. */
const FIELD_PARAMS: Record<CalculatorField, string[]> = {
  hydration: ["hydration_pct"],
  salt: ["salt_pct"],
  fat: ["fat_pct", "dough_oil_pct"],
  sugar: ["sugar_pct", "corn_syrup_pct"],
  yeast: ["instant_yeast_pct"],
  thickness: ["thickness_g_per_sqin"],
};

/** The family setting behind a calculator field and its range, or null when the family has none. */
/** The calculator field a family setting is shown in, or null for one it does not have. */
export function fieldOfParam(key: string): CalculatorField | null {
  const entry = Object.entries(FIELD_PARAMS).find(([, keys]) => keys.includes(key));
  return entry ? (entry[0] as CalculatorField) : null;
}

export function fieldParam(family: CrustFamilyOut | null, field: CalculatorField): { key: string; range: RangeLike } | null {
  const key = FIELD_PARAMS[field].find(k => family?.params[k]);
  return key && family ? { key, range: family.params[key]! } : null;
}

// ------------------------------------------------------------------ formula

const FAT_KEYS = ["oil", "butter"];
const SUGAR_KEYS = ["sugar", "corn_syrup"];
const KNOWN_KEYS = new Set(["water", "salt", "instant_yeast", ...FAT_KEYS, ...SUGAR_KEYS]);

/** Cornmeal stands in for flour in a crust formula, so it counts toward the 100%. */
function isFlour(key: string): boolean {
  return key.endsWith("_flour") || key === "flour" || key === "cornmeal";
}

export interface CrustFormula {
  flours: FormulaLine[];
  hydrationPct: number;
  saltPct: number;
  oilPct: number;
  sugarPct: number;
  oilName: string | null;
  sugarName: string | null;
  extras: FormulaLine[];
  yeastType: YeastType;
  yeastPct: number;
}

function sumOf(pct: Record<string, number>, keys: string[]): number {
  return keys.reduce((t, k) => t + (pct[k] ?? 0), 0);
}

/** The name of a group of ingredients, from the ones used: "Butter + Oil". */
function nameOfUsed(pct: Record<string, number>, keys: string[], name: (key: string) => string): string | null {
  const used = keys.filter(k => (pct[k] ?? 0) > 0);
  return used.length ? used.map(name).join(" + ") : null;
}

/**
 * A crust's baker's percentages as a calculator formula. Oil and butter add up to the fat, sugar and corn
 * syrup to the sugar, and anything else (baking powder) is an extra.
 */
export function crustFormula(crust: Pick<CrustOut, "bakersPercent">, name: (key: string) => string): CrustFormula {
  const pct = crust.bakersPercent;
  const keys = Object.keys(pct);
  const line = (key: string) => ({ key, name: name(key), pct: pct[key] ?? 0 });
  const yeastPct = pct.instant_yeast ?? 0;
  return {
    flours: keys.filter(isFlour).map(line),
    hydrationPct: pct.water ?? 0,
    saltPct: pct.salt ?? 0,
    oilPct: sumOf(pct, FAT_KEYS),
    sugarPct: sumOf(pct, SUGAR_KEYS),
    oilName: nameOfUsed(pct, FAT_KEYS, name),
    sugarName: nameOfUsed(pct, SUGAR_KEYS, name),
    extras: keys.filter(k => !isFlour(k) && !KNOWN_KEYS.has(k)).map(line),
    yeastType: "instant",
    yeastPct,
  };
}

/** The crust's own size: a round diameter or a pan's length and width. */
export function crustSize(crust: Pick<CrustOut, "form" | "diameterIn" | "lengthIn" | "widthIn">): PizzaSize {
  return crust.form === "pan"
    ? { shape: "pan", diameterIn: null, lengthIn: crust.lengthIn, widthIn: crust.widthIn }
    : { shape: "round", diameterIn: crust.diameterIn, lengthIn: null, widthIn: null };
}

/** Dough per square inch: the crust's, else the middle of its family's sweet spot. */
export function crustThickness(crust: Pick<CrustOut, "thicknessGPerSqin">, family: CrustFamilyOut | null): number | null {
  if (crust.thicknessGPerSqin) return crust.thicknessGPerSqin;
  const sweet = family?.params.thickness_g_per_sqin?.sweet;
  return sweet ? (sweet[0] + sweet[1]) / 2 : null;
}

/** The oven note the timeline reads: "550°F, 10 min". */
export function bakeNote(tempF: number | null, minutes: number | null): string | null {
  if (!tempF) return null;
  return minutes ? `${Math.round(tempF)}°F, ${Math.round(minutes)} min` : `${Math.round(tempF)}°F`;
}

// ------------------------------------------------------------------ process

/** The calculator's fermentation, by step: room rise, fridge, cure in the fridge, and the final proof. */
export interface PhaseHours {
  bulk: number;
  cold: number;
  cure: number;
  proof: number;
}

type Phase = keyof PhaseHours;

/** Where each process setting goes in the plan, and how many hours one unit is. */
const PROCESS_PHASES: Record<string, { phase: Phase; hours: number }> = {
  rise_minutes: { phase: "bulk", hours: 1 / 60 },
  rest_minutes: { phase: "bulk", hours: 1 / 60 },
  cold_ferment_days: { phase: "cold", hours: 24 },
  cold_ferment_hours: { phase: "cold", hours: 1 },
  ferment_hours: { phase: "cold", hours: 1 },
  cure_hours: { phase: "cure", hours: 1 },
  air_dry_minutes: { phase: "proof", hours: 1 / 60 },
  pan_proof_minutes: { phase: "proof", hours: 1 / 60 },
  pan_proof_hours: { phase: "proof", hours: 1 },
};

/** Room rise when the crust names none: a short rest before the fridge, else an hour. */
const DEFAULT_BULK_HOURS = { withFridge: 0.5, roomOnly: 1 };

function roundHours(hours: number): number {
  return Math.round(hours * 100) / 100;
}

/** A crust's process as hours per step. */
export function planFromProcess(process: Record<string, number>): PhaseHours {
  const hours: PhaseHours = { bulk: 0, cold: 0, cure: 0, proof: 0 };
  let namesBulk = false;
  for (const [key, value] of Object.entries(process)) {
    const where = PROCESS_PHASES[key];
    if (!where || !(value > 0)) continue;
    hours[where.phase] += value * where.hours;
    namesBulk ||= where.phase === "bulk";
  }
  if (!namesBulk) {
    hours.bulk = hours.cold + hours.cure > 0 ? DEFAULT_BULK_HOURS.withFridge : DEFAULT_BULK_HOURS.roomOnly;
  }
  return { bulk: roundHours(hours.bulk), cold: roundHours(hours.cold), cure: roundHours(hours.cure), proof: roundHours(hours.proof) };
}

/** Step hours after a process setting moves by `delta` of its own unit. Settings without a step change nothing. */
export function moveProcess(hours: PhaseHours, key: string, delta: number): PhaseHours {
  const where = PROCESS_PHASES[key];
  if (!where) return hours;
  return { ...hours, [where.phase]: roundHours(Math.max(0, hours[where.phase] + delta * where.hours)) };
}

/** A process setting's value read back from the step hours, when it is the only setting in its step. */
export function processFromHours(process: Record<string, number>, hours: PhaseHours): Record<string, number> {
  const keys = Object.keys(process);
  const out: Record<string, number> = {};
  for (const key of keys) {
    const where = PROCESS_PHASES[key];
    const alone = where && keys.filter(k => PROCESS_PHASES[k]?.phase === where.phase).length === 1;
    out[key] = alone ? roundHours(hours[where.phase] / where.hours) : process[key]!;
  }
  return out;
}

/** The step hours a calculator plan stands for, with the cure split off the fridge time. */
export function hoursFromPlan(plan: Pick<FermentationPlan, "roomHours" | "coldHours" | "proofHours">, cureHours: number): PhaseHours {
  const proof = Math.max(0, plan.proofHours ?? 0);
  const cure = Math.min(Math.max(0, cureHours), Math.max(0, plan.coldHours));
  return { bulk: Math.max(0, plan.roomHours - proof), cold: Math.max(0, plan.coldHours - cure), cure, proof };
}

/** The calculator's plan fields for step hours. */
export function planFields(hours: PhaseHours) {
  return { roomHours: hours.bulk + hours.proof, proofHours: hours.proof, coldHours: hours.cold + hours.cure, cureHours: hours.cure };
}

/** Everything a crust sets in the calculator besides its formula: size, dough load, rise and bake. */
export function crustSetup(crust: CrustOut, family: CrustFamilyOut | null) {
  const size = Object.fromEntries(Object.entries(crustSize(crust)).filter(([, v]) => v !== null));
  const gPerSqIn = crustThickness(crust, family);
  return {
    ...size,
    ...(gPerSqIn ? { sizeMode: "size" as const, gPerSqIn } : {}),
    ...planFields(planFromProcess(crust.process)),
    crustSlug: crust.slug,
    bakeTempF: crust.bakeTempF,
    bakeMinutes: crust.bakeMinutes,
  };
}

// ------------------------------------------------------------------ current values

export interface CalculatorValues {
  hydrationPct: number;
  saltPct: number;
  oilPct: number;
  sugarPct: number;
  yeastPct: number | null;
  gPerSqIn: number | null;
  bakeTempF: number | null;
  bakeMinutes: number | null;
  process: Record<string, number>;
}

/** The calculator's values under the family's setting keys, for the ranges and the nudges. */
export function paramValues(family: CrustFamilyOut | null, v: CalculatorValues): Record<string, number> {
  const out: Record<string, number> = { ...v.process };
  const fields: [CalculatorField, number | null][] = [
    ["hydration", v.hydrationPct],
    ["salt", v.saltPct],
    ["fat", v.oilPct],
    ["sugar", v.sugarPct],
    ["yeast", v.yeastPct],
    ["thickness", v.gPerSqIn],
  ];
  for (const [field, value] of fields) {
    const param = fieldParam(family, field);
    if (param && value !== null) out[param.key] = value;
  }
  if (v.bakeTempF) out.bake_temp_f = v.bakeTempF;
  if (v.bakeMinutes) out.bake_minutes = v.bakeMinutes;
  return out;
}
