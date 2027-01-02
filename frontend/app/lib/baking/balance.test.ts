import { describe, expect, test } from "vitest";
import {
  balanceEdits,
  balanceModel,
  balanceNotes,
  heldGoal,
  listedOf,
  moveToward,
  reachOutline,
  setRow,
  spotOf,
  startState,
  type Spot,
} from "./balance";
import { summarize } from "./math";
import type { WorkLine, WorkRow } from "./workbench";

type LineSpec = Partial<WorkLine> & Pick<WorkLine, "name" | "role" | "pct">;

function line(spec: LineSpec): WorkLine {
  return {
    ref: spec.name,
    stage: "dough",
    waterFrac: 0,
    fatFrac: 0,
    sugarFrac: 0,
    flourClass: null,
    isWholeGrain: false,
    isDairy: false,
    isListedLiquid: false,
    isEstimated: false,
    foodId: null,
    ...spec,
  };
}

function row(key: string, lines: WorkLine[]): WorkRow {
  const pct = lines.reduce((t, l) => t + l.pct, 0);
  return { key, name: lines[0]!.name, role: lines[0]!.role, flourClass: null, pct, grams: 0, buildG: 0, finalG: 0, isEstimated: false, edited: false, lines };
}

// Soft cinnamon rolls, % of the flour, with the water and fat Mealie stores for each line.
const ROLLS: WorkRow[] = [
  row("flour", [line({ name: "Bread flour", role: "flour", pct: 100 })]),
  row("water", [line({ name: "Water", role: "liquid", pct: 13.7, waterFrac: 1, isListedLiquid: true })]),
  row("milk", [line({ name: "Milk", role: "liquid", pct: 46.4, waterFrac: 0.87, fatFrac: 0.035, isListedLiquid: true })]),
  row("egg", [line({ name: "Egg", role: "egg", pct: 19.2, waterFrac: 0.75, fatFrac: 0.1 })]),
  row("butter", [line({ name: "Butter", role: "fat", pct: 16.3, waterFrac: 0.16, fatFrac: 0.82 })]),
  row("sugar", [line({ name: "Brown sugar", role: "sugar", pct: 27.3, waterFrac: 0.015 })]),
  row("yeast", [line({ name: "Yeast", role: "yeast", pct: 1.8 })]),
];

const close = (a: Spot, b: Spot) => {
  expect(a.water).toBeCloseTo(b.water, 3);
  expect(a.fat).toBeCloseTo(b.fat, 3);
};
const at = (model: ReturnType<typeof balanceModel>, key: string) => model.rows.findIndex(r => r.key === key);

describe("balanceModel", () => {
  test("shows the rows with water or fat, and its spot matches the formula summary", () => {
    const model = balanceModel(ROLLS);
    expect(model.rows.map(r => r.key)).toEqual(["water", "milk", "egg", "butter"]);
    const summary = summarize(ROLLS.flatMap(r => r.lines));
    close(spotOf(model, startState(model).amounts), { water: summary.hydrationEffective, fat: summary.fatPct });
    expect(listedOf(model, startState(model).amounts)).toBeCloseTo(summary.hydrationListed, 6);
  });

  test("leaves out rows the yeast clock sets", () => {
    const model = balanceModel(ROLLS, ["butter"]);
    expect(model.rows.map(r => r.key)).not.toContain("butter");
  });

  test("a row that is all preferment cannot change", () => {
    const rows = [...ROLLS.slice(0, 1), row("tz", [line({ name: "Water", role: "liquid", pct: 10, waterFrac: 1, stage: "preferment" })]), ...ROLLS.slice(2)];
    expect(balanceModel(rows).rows.map(r => r.key)).not.toContain("tz");
  });
});

describe("setRow", () => {
  test("half the egg keeps the dough on its spot with more milk and a little butter", () => {
    const model = balanceModel(ROLLS);
    const state = startState(model);
    const next = setRow(model, state, at(model, "egg"), 9.6);
    expect(next.stopped).toBe(false);
    close(spotOf(model, next.amounts), spotOf(model, state.amounts));
    expect(next.free[at(model, "egg")]).toBe(false);
    expect(next.amounts[at(model, "milk")]! - 46.4).toBeGreaterThan(4);
    expect(next.amounts[at(model, "butter")]! - 16.3).toBeGreaterThan(0);
    expect(next.amounts[at(model, "butter")]! - 16.3).toBeLessThan(2);
  });

  test("with nothing else free, only the one row changes", () => {
    const model = balanceModel(ROLLS);
    const state = { ...startState(model), free: model.rows.map(() => false) };
    const next = setRow(model, state, at(model, "egg"), 5);
    expect(next.stopped).toBe(true);
    expect(next.amounts[at(model, "egg")]).toBe(5);
    expect(next.amounts[at(model, "milk")]).toBe(46.4);
  });

  test("a row cannot go below its preferment share", () => {
    const rows = ROLLS.map(r => (r.key === "milk"
      ? row("milk", [line({ name: "Milk", role: "liquid", pct: 13.7, waterFrac: 0.87, fatFrac: 0.035, stage: "preferment" }), line({ name: "Milk", role: "liquid", pct: 32.7, waterFrac: 0.87, fatFrac: 0.035 })])
      : r));
    const model = balanceModel(rows);
    const next = setRow(model, startState(model), at(model, "milk"), 0);
    expect(next.amounts[at(model, "milk")]).toBeCloseTo(13.7, 6);
  });
});

describe("moveToward", () => {
  test("reaches a goal inside the outline", () => {
    const model = balanceModel(ROLLS);
    const state = startState(model);
    const start = spotOf(model, state.amounts);
    const goal = { water: start.water - 4, fat: start.fat + 6 };
    const moved = moveToward(model, state, goal);
    expect(moved.stopped).toBe(false);
    close(spotOf(model, moved.amounts), goal);
    moved.amounts.forEach((a, i) => expect(a).toBeGreaterThanOrEqual(model.rows[i]!.minPct - 1e-9));
  });

  test("stops at the edge when the free rows cannot get there", () => {
    const model = balanceModel(ROLLS);
    const state = startState(model);
    const moved = moveToward(model, state, { water: 10, fat: 90 });
    expect(moved.stopped).toBe(true);
    close(spotOf(model, moved.amounts), moved.spot);
    moved.amounts.forEach((a, i) => expect(a).toBeLessThanOrEqual(model.rows[i]!.cap + 1e-9));
  });
});

describe("heldGoal", () => {
  test("keeps the held part where it is", () => {
    const now = { water: 70, fat: 15 };
    const goal = { water: 60, fat: 30 };
    expect(heldGoal(now, goal, "water")).toEqual({ water: 70, fat: 30 });
    expect(heldGoal(now, goal, "fat")).toEqual({ water: 60, fat: 15 });
    expect(heldGoal(now, goal, null)).toEqual(goal);
  });
});

describe("reachOutline", () => {
  test("surrounds the starting spot", () => {
    const model = balanceModel(ROLLS);
    const state = startState(model);
    const hull = reachOutline(model, state);
    const p = spotOf(model, state.amounts);
    const inside = hull.every((a, i) => {
      const b = hull[(i + 1) % hull.length]!;
      return (b.water - a.water) * (p.fat - a.fat) - (b.fat - a.fat) * (p.water - a.water) >= -1e-9;
    });
    expect(hull.length).toBeGreaterThan(2);
    expect(inside).toBe(true);
  });
});

describe("balanceEdits and notes", () => {
  test("lists only the rows that changed, and explains less egg", () => {
    const model = balanceModel(ROLLS);
    const next = setRow(model, startState(model), at(model, "egg"), 9.6);
    const edits = balanceEdits(model, next.amounts);
    expect(Object.keys(edits).sort()).toEqual(["butter", "egg", "milk", "water"]);
    expect(edits.egg).toBe(9.6);
    expect(balanceNotes(model, next.amounts, false)).toEqual(["less-egg"]);
  });

  test("notes a richer, stiffer dough and a stop", () => {
    const model = balanceModel(ROLLS);
    const moved = moveToward(model, startState(model), { water: 50, fat: 40 });
    expect(balanceNotes(model, moved.amounts, moved.stopped)).toEqual(expect.arrayContaining(["richer", "stiffer"]));
    expect(balanceNotes(model, startState(model).amounts, true)).toEqual(["stopped"]);
  });
});
