// Water and fat balance for the "Adjust the dough" dialog. Pure: no Vue, no requests.
// A dough is a spot on a chart of water (all ingredients) against fat, both as % of the flour.
// The baker moves the spot, or changes one ingredient and keeps the spot; the free rows make up the rest.
import type { WorkLine, WorkRow } from "./workbench";

export interface Spot {
  water: number;
  fat: number;
}

/** Keep the water or the fat where it is while the other one moves. */
export type BalanceHold = "water" | "fat" | null;

interface BalanceRow {
  key: string;
  name: string;
  role: string;
  /** The amount when the dialog opened, % of the flour. */
  pct: number;
  /** The preferment's share. It stays, so the row cannot go below it. */
  minPct: number;
  cap: number;
  /** Water and fat per gram of the part that can change (the final mix). */
  waterFrac: number;
  fatFrac: number;
  listedFrac: number;
  /** Water, fat and listed liquid from the preferment's share. */
  fixed: { water: number; fat: number; listed: number };
  /** Free rows change when the spot moves. Kept rows do not. */
  freeByDefault: boolean;
}

export interface BalanceModel {
  rows: BalanceRow[];
  /** Water, fat and listed liquid from the rows the dialog does not show. */
  base: { water: number; fat: number; listed: number };
}

export interface BalanceState {
  amounts: number[];
  free: boolean[];
}

export interface MoveResult {
  amounts: number[];
  spot: Spot;
  /** True when the free rows could not reach the goal, so the spot stopped on the way. */
  stopped: boolean;
}

/** Roles that change by default. Sugar, salt, yeast and the rest stay unless the baker frees them. */
const FREE_ROLES = ["liquid", "egg", "fat"];
/** Rows with less water and fat than this (per gram) are not worth showing. */
const MIN_FRAC = 0.05;
const MIN_WEIGHT = 6;
const EPS = 1e-6;

export const SPOT_RANGE = { water: [35, 90], fat: [0, 60] } as const;

/** Approximate areas where kinds of dough sit, from typical formulas. They guide the eye; they are not rules. */
export const DOUGH_AREAS = [
  { key: "bagel", water: [50, 58], fat: [0, 3] },
  { key: "lean", water: [62, 82], fat: [0, 3] },
  { key: "rolls", water: [55, 66], fat: [4, 10] },
  { key: "milk-bread", water: [67, 80], fat: [5, 11] },
  { key: "challah", water: [46, 56], fat: [11, 18] },
  { key: "cinnamon-rolls", water: [57, 74], fat: [13, 22] },
  { key: "brioche", water: [40, 60], fat: [32, 58] },
] as const;

const sum = (lines: WorkLine[], pick: (l: WorkLine) => number) => lines.reduce((t, l) => t + pick(l), 0);

function parts(lines: WorkLine[]) {
  return {
    water: sum(lines, l => l.pct * l.waterFrac),
    fat: sum(lines, l => l.pct * l.fatFrac),
    listed: sum(lines, l => (l.isListedLiquid ? l.pct : 0)),
  };
}

function canChange(row: WorkRow, lockedKeys: string[]): boolean {
  return row.role !== "flour" && row.role !== "starter" && !lockedKeys.includes(row.key) && !row.lines.some(l => l.synthetic);
}

function balanceRow(row: WorkRow): BalanceRow {
  const pre = row.lines.filter(l => l.stage === "preferment");
  const final = row.lines.filter(l => l.stage !== "preferment");
  const finalPct = sum(final, l => l.pct);
  const p = parts(final);
  const minPct = sum(pre, l => l.pct);
  return {
    key: row.key,
    name: row.name,
    role: row.role,
    pct: row.pct,
    minPct,
    cap: Math.min(150, Math.max(row.pct * 2.5, row.pct + 25)),
    waterFrac: finalPct > 0 ? p.water / finalPct : 0,
    fatFrac: finalPct > 0 ? p.fat / finalPct : 0,
    listedFrac: finalPct > 0 ? p.listed / finalPct : 0,
    fixed: parts(pre),
    freeByDefault: FREE_ROLES.includes(row.role),
  };
}

/** The rows that carry water or fat and can change. Everything else counts toward the spot but stays. */
export function balanceModel(rows: WorkRow[], lockedKeys: string[] = []): BalanceModel {
  const shown: BalanceRow[] = [];
  const base = { water: 0, fat: 0, listed: 0 };
  for (const row of rows) {
    const b = balanceRow(row);
    const hasFinal = row.lines.some(l => l.stage !== "preferment");
    if (hasFinal && canChange(row, lockedKeys) && (b.waterFrac >= MIN_FRAC || b.fatFrac >= MIN_FRAC)) {
      shown.push(b);
      continue;
    }
    const p = parts(row.lines);
    base.water += p.water;
    base.fat += p.fat;
    base.listed += p.listed;
  }
  return { rows: shown, base };
}

export function startState(model: BalanceModel): BalanceState {
  return { amounts: model.rows.map(r => r.pct), free: model.rows.map(r => r.freeByDefault) };
}

export function spotOf(model: BalanceModel, amounts: number[]): Spot {
  let water = model.base.water;
  let fat = model.base.fat;
  model.rows.forEach((r, i) => {
    const change = amounts[i]! - r.minPct;
    water += r.fixed.water + change * r.waterFrac;
    fat += r.fixed.fat + change * r.fatFrac;
  });
  return { water, fat };
}

/** Liquids as written: water and milk at full weight, egg and butter not counted. */
export function listedOf(model: BalanceModel, amounts: number[]): number {
  return model.rows.reduce((t, r, i) => t + r.fixed.listed + (amounts[i]! - r.minPct) * r.listedFrac, model.base.listed);
}

interface Pass {
  model: BalanceModel;
  amounts: number[];
  free: number[];
}

/** One weighted least-change step for the free rows. Returns null when they cannot move the spot both ways. */
function step(pass: Pass, d: [number, number]): number[] | null {
  const { model, free } = pass;
  const w = free.map(i => Math.max(model.rows[i]!.pct, MIN_WEIGHT) ** 2);
  const a = free.map(i => [model.rows[i]!.waterFrac, model.rows[i]!.fatFrac] as const);
  let m00 = 0;
  let m01 = 0;
  let m11 = 0;
  a.forEach(([aw, af], k) => {
    m00 += w[k]! * aw * aw;
    m01 += w[k]! * aw * af;
    m11 += w[k]! * af * af;
  });
  const det = m00 * m11 - m01 * m01;
  if (Math.abs(det) < 1e-9) {
    return null;
  }
  const l0 = (m11 * d[0] - m01 * d[1]) / det;
  const l1 = (m00 * d[1] - m01 * d[0]) / det;
  return free.map((i, k) => pass.amounts[i]! + w[k]! * (a[k]![0] * l0 + a[k]![1] * l1));
}

/**
 * Amounts that put the dough on `goal`. The free rows share the change in proportion to their size.
 * A row that would pass its floor or cap stops there and the others solve again.
 */
function solveBalance(model: BalanceModel, state: BalanceState, goal: Spot): number[] | null {
  const pass: Pass = { model, amounts: [...state.amounts], free: state.free.flatMap((f, i) => (f ? [i] : [])) };
  for (let guard = 0; guard <= model.rows.length; guard++) {
    const now = spotOf(model, pass.amounts);
    const d: [number, number] = [goal.water - now.water, goal.fat - now.fat];
    if (Math.abs(d[0]) < EPS && Math.abs(d[1]) < EPS) {
      return pass.amounts;
    }
    const trial = pass.free.length >= 2 ? step(pass, d) : null;
    if (!trial) {
      return null;
    }
    const out = pass.free.filter((i, k) => trial[k]! < model.rows[i]!.minPct - EPS || trial[k]! > model.rows[i]!.cap + EPS);
    if (!out.length) {
      pass.free.forEach((i, k) => {
        pass.amounts[i] = trial[k]!;
      });
      return pass.amounts;
    }
    for (const i of out) {
      const t = trial[pass.free.indexOf(i)]!;
      pass.amounts[i] = t < model.rows[i]!.minPct ? model.rows[i]!.minPct : model.rows[i]!.cap;
    }
    pass.free = pass.free.filter(i => !out.includes(i));
  }
  return null;
}

const along = (from: Spot, to: Spot, t: number): Spot => ({
  water: from.water + t * (to.water - from.water),
  fat: from.fat + t * (to.fat - from.fat),
});

/** Move toward `goal`. When the free rows cannot get all the way, stop at the last spot they reach. */
export function moveToward(model: BalanceModel, state: BalanceState, goal: Spot): MoveResult {
  const from = spotOf(model, state.amounts);
  const direct = solveBalance(model, state, goal);
  if (direct) {
    return { amounts: direct, spot: goal, stopped: false };
  }
  let lo = 0;
  let hi = 1;
  for (let k = 0; k < 24; k++) {
    const t = (lo + hi) / 2;
    if (solveBalance(model, state, along(from, goal, t))) {
      lo = t;
    }
    else {
      hi = t;
    }
  }
  const spot = along(from, goal, lo);
  return { amounts: solveBalance(model, state, spot) ?? state.amounts, spot, stopped: true };
}

/** The goal after a hold: the held part stays where it is now. */
export function heldGoal(now: Spot, goal: Spot, hold: BalanceHold): Spot {
  if (hold === "water") return { water: now.water, fat: goal.fat };
  if (hold === "fat") return { water: goal.water, fat: now.fat };
  return goal;
}

/**
 * Set one row and keep the dough on its spot: that row is then kept, and the free rows make up the water and fat.
 * When they cannot, only the one row changes and `stopped` is true.
 */
export function setRow(model: BalanceModel, state: BalanceState, index: number, value: number): BalanceState & { stopped: boolean } {
  const row = model.rows[index]!;
  const spot = spotOf(model, state.amounts);
  const amounts = [...state.amounts];
  amounts[index] = Math.min(row.cap, Math.max(row.minPct, value));
  const free = state.free.map((f, i) => (i === index ? false : f));
  const solved = solveBalance(model, { amounts, free }, spot);
  return { amounts: solved ?? amounts, free, stopped: !solved };
}

const cross = (o: Spot, a: Spot, b: Spot) => (a.water - o.water) * (b.fat - o.fat) - (a.fat - o.fat) * (b.water - o.water);

function halfHull(points: Spot[]): Spot[] {
  const hull: Spot[] = [];
  for (const p of points) {
    while (hull.length > 1 && cross(hull[hull.length - 2]!, hull[hull.length - 1]!, p) <= 0) {
      hull.pop();
    }
    hull.push(p);
  }
  hull.pop();
  return hull;
}

/** The outline of every spot the free rows can reach, each between its floor and its cap. */
export function reachOutline(model: BalanceModel, state: BalanceState): Spot[] {
  const floor = state.amounts.map((a, i) => (state.free[i] ? model.rows[i]!.minPct : a));
  let points = [spotOf(model, floor)];
  model.rows.forEach((r, i) => {
    if (!state.free[i]) return;
    const span = r.cap - r.minPct;
    points = points.flatMap(p => [p, { water: p.water + span * r.waterFrac, fat: p.fat + span * r.fatFrac }]);
  });
  if (points.length < 3) return points;
  points.sort((a, b) => a.water - b.water || a.fat - b.fat);
  return [...halfHull(points), ...halfHull([...points].reverse())];
}

/** Row edits for the workbench: the new total % for each row that changed. */
export function balanceEdits(model: BalanceModel, amounts: number[]): Record<string, number> {
  const edits: Record<string, number> = {};
  model.rows.forEach((r, i) => {
    if (Math.abs(amounts[i]! - r.pct) >= 0.005) {
      edits[r.key] = Math.round(amounts[i]! * 1000) / 1000;
    }
  });
  return edits;
}

export type BalanceNote = "stopped" | "less-egg" | "more-egg" | "richer" | "leaner" | "wetter" | "stiffer";

/** Short notes on what to expect, as i18n keys under `baking.balance.expect-`. */
export function balanceNotes(model: BalanceModel, amounts: number[], stopped: boolean): BalanceNote[] {
  const start = spotOf(model, model.rows.map(r => r.pct));
  const now = spotOf(model, amounts);
  const egg = model.rows.reduce((t, r, i) => t + (r.role === "egg" ? amounts[i]! - r.pct : 0), 0);
  const notes: BalanceNote[] = [];
  const add = (when: boolean, note: BalanceNote) => {
    if (when) notes.push(note);
  };
  add(stopped, "stopped");
  add(egg <= -2, "less-egg");
  add(egg >= 2, "more-egg");
  add(now.fat - start.fat >= 2, "richer");
  add(now.fat - start.fat <= -2, "leaner");
  add(now.water - start.water >= 3, "wetter");
  add(now.water - start.water <= -3, "stiffer");
  return notes;
}
