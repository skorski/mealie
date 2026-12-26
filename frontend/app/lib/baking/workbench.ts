// Pure state for the bread workbench (PRD 3.5 and 3.6). No Vue, no requests.
import type { BakingLineOut } from "~/lib/api/types/baking";
import { doughTarget, flourFor, strandWeight, summarize, type FormulaSummary, type ScaleItem } from "./math";

export const COUNTED_STAGES = ["preferment", "dough", "inclusion"] as const;
export const FLOUR_CLASSES = ["bread", "all_purpose", "00", "whole_wheat", "rye", "spelt", "semolina", "other"] as const;
export type FlourClassKey = (typeof FLOUR_CLASSES)[number];
export const WHOLE_GRAIN_CLASSES: readonly string[] = ["whole_wheat", "rye", "spelt"];
const TOLERANCE = 0.1;

export interface WorkLine {
  ref: string;
  name: string;
  role: string;
  stage: string;
  pct: number;
  waterFrac: number;
  fatFrac: number;
  sugarFrac: number;
  flourClass: string | null;
  isWholeGrain: boolean;
  isDairy: boolean;
  isListedLiquid: boolean;
  isEstimated: boolean;
  foodId: string | null;
  /** Lines made for a flour mix have no recipe reference. */
  synthetic?: boolean;
}

export interface WorkItem {
  key: string;
  name: string;
  pluralName: string;
  count: number;
  weightG: number;
  strandOptions: number[];
  strands: number | null;
}

export type ScaleMode = "items" | "dough" | "flour";

export interface StarterInput {
  grams: number;
  hydration: number;
}

export interface WorkbenchInput {
  lines: WorkLine[];
  items: WorkItem[];
  mode: ScaleMode;
  doughG: number;
  flourG: number;
  wastePct: number;
  rowEdits: Record<string, number>;
  flourMix: Record<string, number> | null;
  starter: StarterInput | null;
}

export interface WorkRow {
  key: string;
  name: string;
  role: string;
  flourClass: string | null;
  pct: number;
  grams: number;
  buildG: number;
  finalG: number;
  isEstimated: boolean;
  edited: boolean;
  lines: WorkLine[];
}

export interface Piece {
  key: string;
  name: string;
  count: number;
  weightG: number;
  strands: number | null;
  strandG: number | null;
}

export interface WorkbenchResult {
  rows: WorkRow[];
  totalPct: number;
  doughG: number;
  flourG: number;
  summary: FormulaSummary;
  hasPreferment: boolean;
  starterApplied: boolean;
  pieces: Piece[];
  percentEdits: Record<string, number>;
  /** Classes and their share of the total flour, as written or as mixed. */
  flourMix: Record<string, number>;
  error: string | null;
}

export class WorkbenchError extends Error {}

export function rowKey(line: Pick<WorkLine, "foodId" | "name" | "role">): string {
  const name = line.name.toLowerCase().replace(/\s+/g, " ").trim();
  return line.foodId ? `food:${line.foodId}` : `${line.role}:${name}`;
}

export function flourClassName(cls: string): string {
  return {
    "bread": "Bread Flour",
    "all_purpose": "All-Purpose Flour",
    "00": "00 Flour",
    "whole_wheat": "Whole Wheat Flour",
    "rye": "Rye Flour",
    "spelt": "Spelt Flour",
    "semolina": "Semolina Flour",
    "other": "Flour",
  }[cls] ?? "Flour";
}

/** Turn API lines into counted work lines. Lines without a percentage do not scale with the formula. */
export function workLines(lines: BakingLineOut[]): WorkLine[] {
  return lines
    .filter(l => (COUNTED_STAGES as readonly string[]).includes(l.stage) && l.percent !== null && l.grams !== null)
    .map((l) => {
      const grams = l.grams || 0;
      const frac = (part: number | null) => (grams > 0 && part !== null ? part / grams : 0);
      return {
        ref: l.referenceId ?? `${l.position}`,
        name: l.displayName,
        role: l.role,
        stage: l.stage,
        pct: l.percent ?? 0,
        waterFrac: frac(l.waterG),
        fatFrac: frac(l.fatG),
        sugarFrac: frac(l.sugarG),
        flourClass: l.flourClass,
        isWholeGrain: l.isWholeGrain,
        isDairy: l.isDairy,
        isListedLiquid: l.isListedLiquid,
        isEstimated: l.isEstimated,
        foodId: l.foodId,
      };
    });
}

function starterFlourFrac(line: WorkLine): number {
  return Math.max(0, 1 - line.waterFrac);
}

/** Apply edits to whole rows. The preferment keeps its share; the final mix takes the change. */
export function applyRowEdits(lines: WorkLine[], edits: Record<string, number>): { lines: WorkLine[]; percentEdits: Record<string, number> } {
  const out = lines.map(l => ({ ...l }));
  const percentEdits: Record<string, number> = {};
  for (const [key, total] of Object.entries(edits)) {
    if (!Number.isFinite(total) || total < 0) {
      throw new WorkbenchError("A percentage cannot be negative.");
    }
    const members = out.filter(l => rowKey(l) === key);
    if (!members.length) {
      continue;
    }
    const pre = members.filter(l => l.stage === "preferment");
    const final = members.filter(l => l.stage !== "preferment");
    const target = final.length ? final : pre;
    const fixed = final.length ? pre.reduce((s, l) => s + l.pct, 0) : 0;
    const remaining = total - fixed;
    if (remaining < -1e-9) {
      throw new WorkbenchError(`${members[0]!.name} cannot go below the ${fixed.toFixed(1)}% in the preferment.`);
    }
    const current = target.reduce((s, l) => s + l.pct, 0);
    for (const line of target) {
      line.pct = current > 0 ? (remaining * line.pct) / current : remaining / target.length;
      percentEdits[line.ref] = line.pct;
    }
  }
  return { lines: out, percentEdits };
}

/** Current flour classes as shares of the total flour, preferment and starter flour included. */
export function currentFlourMix(lines: WorkLine[]): Record<string, number> {
  const flours = lines.filter(l => l.role === "flour");
  const counts: Record<string, number> = {};
  for (const l of flours) {
    if (l.flourClass) {
      counts[l.flourClass] = (counts[l.flourClass] ?? 0) + 1;
    }
  }
  const dominant = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] ?? "bread";
  const mix: Record<string, number> = {};
  for (const l of flours) {
    const cls = l.flourClass || dominant;
    mix[cls] = (mix[cls] ?? 0) + l.pct;
  }
  const starterFlour = lines.filter(l => l.role === "starter").reduce((s, l) => s + l.pct * starterFlourFrac(l), 0);
  if (starterFlour > 0) {
    mix[dominant] = (mix[dominant] ?? 0) + starterFlour;
  }
  return mix;
}

/** Replace the final-dough flour with the classes in a mix. Mirrors `_flour_plan` in scaling.py. */
export function applyFlourMix(lines: WorkLine[], mix: Record<string, number>): WorkLine[] {
  const total = Object.values(mix).reduce((a, b) => a + b, 0);
  if (Math.abs(total - 100) > TOLERANCE) {
    throw new WorkbenchError("The flour mix must add up to 100%.");
  }
  const preByClass: Record<string, number> = {};
  for (const l of lines) {
    if (l.role === "flour" && l.stage === "preferment") {
      const cls = l.flourClass || "bread";
      preByClass[cls] = (preByClass[cls] ?? 0) + l.pct;
    }
  }
  for (const cls of Object.keys(preByClass)) {
    if (!(cls in mix)) {
      throw new WorkbenchError(`The preferment uses ${flourClassName(cls).toLowerCase()}. Keep it in the mix.`);
    }
  }
  const replaced: [string, number][] = [];
  for (const [cls, needed] of Object.entries(mix)) {
    const remaining = needed - (preByClass[cls] ?? 0);
    if (remaining < -TOLERANCE) {
      throw new WorkbenchError(`The preferment holds more ${flourClassName(cls).toLowerCase()} than the mix allows.`);
    }
    if (remaining > TOLERANCE) {
      replaced.push([cls, remaining]);
    }
  }
  const starterFlour = lines.filter(l => l.role === "starter").reduce((s, l) => s + l.pct * starterFlourFrac(l), 0);
  if (starterFlour && replaced.length) {
    const [cls, value] = replaced[0]!;
    if (value - starterFlour < -TOLERANCE) {
      throw new WorkbenchError("The starter holds more flour than the mix allows.");
    }
    replaced[0] = [cls, value - starterFlour];
  }
  const kept = lines.filter(l => !(l.role === "flour" && l.stage !== "preferment"));
  const firstFlour = lines.findIndex(l => l.role === "flour" && l.stage !== "preferment");
  const added: WorkLine[] = replaced.map(([cls, pct]) => ({
    ref: `mix:${cls}`,
    name: flourClassName(cls),
    role: "flour",
    stage: "dough",
    pct,
    waterFrac: 0,
    fatFrac: 0,
    sugarFrac: 0,
    flourClass: cls,
    isWholeGrain: WHOLE_GRAIN_CLASSES.includes(cls),
    isDairy: false,
    isListedLiquid: false,
    isEstimated: false,
    foodId: null,
    synthetic: true,
  }));
  const at = firstFlour < 0 ? kept.length : kept.filter((_, i) => i < firstFlour).length;
  return [...kept.slice(0, at), ...added, ...kept.slice(at)];
}

/** Move one slider and spread the difference over the other classes so the mix stays at 100%. */
export function rebalanceMix(mix: Record<string, number>, cls: string, value: number): Record<string, number> {
  const clamped = Math.min(100, Math.max(0, value));
  const others = Object.keys(mix).filter(k => k !== cls);
  const next: Record<string, number> = { ...mix, [cls]: clamped };
  const left = 100 - clamped;
  const othersTotal = others.reduce((s, k) => s + (mix[k] ?? 0), 0);
  for (const k of others) {
    next[k] = othersTotal > 0 ? (left * (mix[k] ?? 0)) / othersTotal : left / others.length;
  }
  if (!others.length) {
    next[cls] = 100;
  }
  return next;
}

function mergeRows(lines: WorkLine[], flourG: number, editedKeys: Set<string>): WorkRow[] {
  const rows = new Map<string, WorkRow>();
  for (const line of lines) {
    const key = rowKey(line);
    const grams = (flourG * line.pct) / 100;
    const row = rows.get(key) ?? {
      key,
      name: line.name,
      role: line.role,
      flourClass: line.flourClass,
      pct: 0,
      grams: 0,
      buildG: 0,
      finalG: 0,
      isEstimated: false,
      edited: editedKeys.has(key),
      lines: [],
    };
    row.pct += line.pct;
    row.grams += grams;
    if (line.stage === "preferment") {
      row.buildG += grams;
    }
    else {
      row.finalG += grams;
    }
    row.isEstimated ||= line.isEstimated;
    row.lines.push(line);
    rows.set(key, row);
  }
  return [...rows.values()];
}

/** Use the baker's own starter in place of the preferment. Blocks when it holds more than the batch needs. */
export function applyStarter(rows: WorkRow[], flourG: number, starter: StarterInput): WorkRow[] {
  if (!(starter.grams > 0) || starter.hydration < 0) {
    throw new WorkbenchError("Enter the starter weight and its hydration.");
  }
  const starterFlour = (starter.grams * 100) / (100 + starter.hydration);
  const starterWater = starter.grams - starterFlour;
  const flourRows = rows.filter(r => r.role === "flour");
  const flourRowsTotal = flourRows.reduce((s, r) => s + r.grams, 0);
  const remainingFlour = flourG - starterFlour;
  if (remainingFlour < 0 || flourRowsTotal <= 0) {
    throw new WorkbenchError("Your starter holds more flour than this batch needs. Use less starter or make more dough.");
  }
  const starterRows = rows.filter(r => r.role === "starter");
  const formulaStarterWater = starterRows
    .flatMap(r => r.lines)
    .reduce((s, l) => s + ((flourG * l.pct) / 100) * l.waterFrac, 0);
  const water = rows
    .filter(r => r.role === "liquid" && r.lines.some(l => l.isListedLiquid))
    .sort((a, b) => b.grams - a.grams)[0];
  const remainingWater = (water?.grams ?? 0) + formulaStarterWater - starterWater;
  if (!water || remainingWater < 0) {
    throw new WorkbenchError("Your starter holds more water than this batch needs. Use less starter or a stiffer starter.");
  }
  const out: WorkRow[] = [];
  for (const row of rows) {
    if (row.role === "starter") {
      continue;
    }
    const next = { ...row };
    if (row.role === "flour") {
      next.finalG = (remainingFlour * row.grams) / flourRowsTotal;
      next.buildG = row.grams - next.finalG;
    }
    else if (row === water) {
      next.finalG = remainingWater;
      next.buildG = row.grams + formulaStarterWater - remainingWater;
    }
    else {
      next.buildG = 0;
      next.finalG = row.grams;
    }
    out.push(next);
  }
  return out;
}

export function scaleItems(items: WorkItem[]): ScaleItem[] {
  return items.filter(i => i.count > 0 && i.weightG > 0).map(i => ({ count: i.count, weightG: i.weightG }));
}

export function computeWorkbench(input: WorkbenchInput): WorkbenchResult {
  const base = input.lines;
  const fallbackMix = currentFlourMix(base);
  const result: WorkbenchResult = {
    rows: [],
    totalPct: 0,
    doughG: 0,
    flourG: 0,
    summary: summarize([]),
    hasPreferment: base.some(l => l.stage === "preferment" || l.role === "starter"),
    starterApplied: false,
    pieces: [],
    percentEdits: {},
    flourMix: fallbackMix,
    error: null,
  };
  let lines = base;
  try {
    const edited = applyRowEdits(lines, input.rowEdits);
    lines = edited.lines;
    result.percentEdits = edited.percentEdits;
    if (input.flourMix) {
      lines = applyFlourMix(lines, input.flourMix);
      result.flourMix = { ...input.flourMix };
    }
    else {
      result.flourMix = currentFlourMix(lines);
    }
  }
  catch (e) {
    if (!(e instanceof WorkbenchError)) {
      throw e;
    }
    result.error = e.message;
    lines = base;
  }

  result.totalPct = lines.reduce((s, l) => s + l.pct, 0);
  if (result.totalPct <= 0) {
    result.error ??= "This recipe has no dough lines with weights.";
    return result;
  }
  if (input.mode === "items") {
    result.doughG = doughTarget(scaleItems(input.items), input.wastePct);
  }
  else if (input.mode === "dough") {
    result.doughG = Math.max(0, input.doughG);
  }
  else {
    result.doughG = (Math.max(0, input.flourG) * result.totalPct) / 100;
  }
  result.flourG = result.doughG > 0 ? flourFor(result.doughG, result.totalPct) : 0;
  result.rows = mergeRows(lines, result.flourG, new Set(Object.keys(input.rowEdits)));
  result.summary = summarize(
    lines.map(l => ({
      pct: l.pct,
      role: l.role,
      waterFrac: l.waterFrac,
      fatFrac: l.fatFrac,
      sugarFrac: l.sugarFrac,
      isListedLiquid: l.isListedLiquid,
      isWholeGrain: l.isWholeGrain,
    })),
  );
  result.summary.wholeGrainPct = lines.filter(l => l.role === "flour" && l.isWholeGrain).reduce((s, l) => s + l.pct, 0);
  result.summary.eggPct = lines.filter(l => l.role === "egg").reduce((s, l) => s + l.pct, 0);

  if (input.starter && result.flourG > 0 && !result.error) {
    try {
      result.rows = applyStarter(result.rows, result.flourG, input.starter);
      result.starterApplied = true;
    }
    catch (e) {
      if (!(e instanceof WorkbenchError)) {
        throw e;
      }
      result.error = e.message;
    }
  }

  if (input.mode === "items") {
    result.pieces = input.items
      .filter(i => i.count > 0 && i.weightG > 0)
      .map(i => ({
        key: i.key,
        name: i.count === 1 ? i.name : i.pluralName || i.name,
        count: i.count,
        weightG: i.weightG * (1 + input.wastePct / 100),
        strands: i.strands,
        strandG: i.strands ? strandWeight(i.weightG, i.strands) : null,
      }));
  }
  return result;
}

/** Steps with start times that work back from a ready-by time. Steps without a duration take no time. */
export function scheduleSteps(durations: (number | null | undefined)[], readyBy: Date): Date[] {
  const starts: Date[] = [];
  let cursor = readyBy.getTime();
  for (let i = durations.length - 1; i >= 0; i--) {
    cursor -= (durations[i] ?? 0) * 1000;
    starts[i] = new Date(cursor);
  }
  return starts;
}

/** The thing a recipe yield counts, such as "Bagels" from "7 bagels". Null when the yield names nothing. */
export function yieldNoun(recipeYield: string | null | undefined): string | null {
  if (!recipeYield) return null;
  const words = recipeYield
    .replace(/\([^)]*\)/g, " ")
    .replace(/^[\s\d.,/½¼¾⅓⅔-]+/, "")
    .replace(/^(?:to|or)\s+[\d.,/]+\s*/i, "")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 3);
  const first = words[0];
  if (!first || !/[a-z]/i.test(first)) return null;
  const noun = words.join(" ").replace(/[.,;:]+$/, "");
  return noun.charAt(0).toUpperCase() + noun.slice(1);
}
