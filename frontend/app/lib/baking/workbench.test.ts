import { describe, expect, test } from "vitest";
import { displayGrams } from "./math";
import {
  computeWorkbench,
  ON_HAND_ROW_KEY,
  rebalanceMix,
  rowKey,
  scheduleSteps,
  type WorkbenchInput,
  type WorkItem,
  type WorkLine,
  yieldNoun,
} from "./workbench";

function line(name: string, role: string, pct: number, extra: Partial<WorkLine> = {}): WorkLine {
  return {
    ref: `${extra.stage ?? "dough"}-${name}`,
    name,
    role,
    stage: "dough",
    pct,
    waterFrac: 0,
    fatFrac: 0,
    sugarFrac: 0,
    flourClass: role === "flour" ? "bread" : null,
    isWholeGrain: false,
    isDairy: false,
    isListedLiquid: false,
    isEstimated: false,
    foodId: null,
    ...extra,
  };
}

const challah = [
  line("Bread flour", "flour", 100),
  line("Water", "liquid", 32.5, { waterFrac: 1, isListedLiquid: true }),
  line("Egg", "egg", 16.1, { waterFrac: 0.75, fatFrac: 0.1 }),
  line("Egg yolk", "egg", 5.8, { waterFrac: 0.5, fatFrac: 0.27 }),
  line("Oil", "fat", 7.1, { fatFrac: 1 }),
  line("Sugar", "sugar", 10.6, { sugarFrac: 1 }),
  line("Salt", "salt", 1.9),
  line("Instant yeast", "yeast", 1.8),
];

const sourdough = [
  line("Bread flour", "flour", 16.88, { stage: "preferment" }),
  line("Water", "liquid", 16.88, { stage: "preferment", waterFrac: 1, isListedLiquid: true }),
  line("Bread flour", "flour", 100 - 16.88),
  line("Water", "liquid", 71.43 - 16.88, { waterFrac: 1, isListedLiquid: true }),
  line("Wheat bran", "other", 1.73),
  line("Diastatic malt", "improver", 0.17),
  line("Salt", "salt", 2.08),
];

function item(key: string, count: number, weightG: number, strandOptions: number[] = []): WorkItem {
  return { key, name: key, pluralName: `${key}s`, count, weightG, strandOptions, strands: strandOptions[0] ?? null };
}

function input(lines: WorkLine[], extra: Partial<WorkbenchInput> = {}): WorkbenchInput {
  return {
    lines,
    items: [item("loaf", 2, 600, [3, 4, 6]), item("roll", 12, 60)],
    mode: "items",
    doughG: 0,
    flourG: 0,
    wastePct: 0,
    rowEdits: {},
    flourMix: null,
    onHand: null,
    ...extra,
  };
}

function grams(result: ReturnType<typeof computeWorkbench>) {
  return Object.fromEntries(result.rows.map(r => [r.name, displayGrams(r.grams)]));
}

describe("bread workbench", () => {
  test("challah for 2 loaves and 12 rolls matches section 3.7", () => {
    const result = computeWorkbench(input(challah));
    expect(result.error).toBeNull();
    expect(result.doughG).toBe(1920);
    expect(grams(result)).toEqual({
      "Bread flour": "1092",
      "Water": "355",
      "Egg": "176",
      "Egg yolk": "63",
      "Oil": "78",
      "Sugar": "116",
      "Salt": "21",
      "Instant yeast": "20",
    });
    expect(result.pieces[0]).toMatchObject({ count: 2, weightG: 600, strands: 3, strandG: 200 });
  });

  test("editing water keeps the dough weight", () => {
    const result = computeWorkbench(input(challah, { rowEdits: { [rowKey(challah[1]!)]: 35 } }));
    expect(result.doughG).toBe(1920);
    expect(result.rows.reduce((s, r) => s + r.grams, 0)).toBeCloseTo(1920, 6);
    expect(result.rows.find(r => r.name === "Water")!.pct).toBe(35);
    expect(result.percentEdits).toEqual({ "dough-Water": 35 });
  });

  test("dough weight and flour weight drive the same formula", () => {
    const byDough = computeWorkbench(input(challah, { mode: "dough", doughG: 1920 }));
    const byFlour = computeWorkbench(input(challah, { mode: "flour", flourG: byDough.flourG }));
    expect(byFlour.doughG).toBeCloseTo(1920, 6);
  });

  test("sourdough shows build and final mix", () => {
    const result = computeWorkbench(input(sourdough, { items: [item("boule", 2, 900)] }));
    const flour = result.rows.find(r => r.name === "Bread flour")!;
    const water = result.rows.find(r => r.name === "Water")!;
    expect(result.hasPreferment).toBe(true);
    expect([displayGrams(flour.grams), displayGrams(flour.buildG), displayGrams(flour.finalG)]).toEqual(["1026", "173", "853"]);
    expect([displayGrams(water.buildG), displayGrams(water.finalG)]).toEqual(["173", "560"]);
  });

  test("an edit below the preferment amount is blocked", () => {
    const result = computeWorkbench(input(sourdough, { rowEdits: { [rowKey(sourdough[1]!)]: 10 } }));
    expect(result.error).toMatch(/cannot go below/);
    expect(result.rows.find(r => r.name === "Water")!.pct).toBeCloseTo(71.43, 6);
  });

  test("a preferment on hand replaces the build and the bowl makes up the difference", () => {
    const base = computeWorkbench(input(sourdough, { items: [item("boule", 2, 900)] }));
    expect(base.prefermentTarget.grams).toBeCloseTo(346.4, 1);
    const result = computeWorkbench(input(sourdough, { items: [item("boule", 2, 900)], onHand: { grams: 200, hydration: 100, name: "Levain" } }));
    expect(result.error).toBeNull();
    const [pre, ...rest] = result.rows;
    expect(pre).toMatchObject({ key: ON_HAND_ROW_KEY, name: "Levain", finalG: 200 });
    expect(pre!.grams).toBeCloseTo(base.prefermentTarget.grams, 6);
    const flour = rest.find(r => r.name === "Bread flour")!;
    const water = rest.find(r => r.name === "Water")!;
    expect(flour.finalG).toBeCloseTo(result.flourG - 100, 6);
    expect(water.finalG - water.grams).toBeCloseTo(base.prefermentTarget.waterG - 100, 6);
    expect(result.rows.reduce((s, r) => s + r.grams, 0)).toBeCloseTo(result.doughG, 6);
    expect(result.rows.reduce((s, r) => s + r.finalG, 0)).toBeCloseTo(result.doughG, 6);
  });

  test("a preferment on hand larger than the batch stops at 0 and reports the excess", () => {
    const result = computeWorkbench(input(sourdough, { items: [item("roll", 1, 100)], onHand: { grams: 500, hydration: 100, name: "Levain" } }));
    expect(result.error).toBeNull();
    expect(result.onHand!.excessFlourG).toBeGreaterThan(0);
    expect(result.rows.every(r => r.finalG >= 0)).toBe(true);
    expect(result.rows.find(r => r.name === "Bread flour")!.finalG).toBe(0);
  });

  test("a recipe without a preferment takes the preferment's flour and water out of the bowl", () => {
    const result = computeWorkbench(input(challah, { onHand: { grams: 200, hydration: 100, name: "Poolish" } }));
    const flour = result.rows.find(r => r.name === "Bread flour")!;
    expect(result.rows[0]!.grams).toBe(0);
    expect(flour.grams - flour.finalG).toBeCloseTo(100, 6);
  });

  test("a flour mix replaces the final dough flour", () => {
    const result = computeWorkbench(input(sourdough, { items: [item("boule", 2, 900)], flourMix: { bread: 70, whole_wheat: 30 } }));
    expect(result.error).toBeNull();
    const whole = result.rows.find(r => r.flourClass === "whole_wheat")!;
    expect(whole.pct).toBeCloseTo(30, 6);
    expect(result.summary.wholeGrainPct).toBeCloseTo(30, 6);
    expect(result.rows.filter(r => r.role === "flour").reduce((s, r) => s + r.pct, 0)).toBeCloseTo(100, 6);
  });

  test("a flour mix without the preferment flour is blocked", () => {
    const result = computeWorkbench(input(sourdough, { flourMix: { whole_wheat: 100 } }));
    expect(result.error).toMatch(/Keep it in the mix/);
  });

  test("sliders always add up to 100", () => {
    const mix = rebalanceMix({ bread: 80, whole_wheat: 10, rye: 10 }, "whole_wheat", 30);
    expect(Object.values(mix).reduce((a, b) => a + b, 0)).toBeCloseTo(100, 9);
    expect(mix).toEqual({ bread: 62.22222222222222, whole_wheat: 30, rye: 7.777777777777778 });
  });

  test("ready by works backward from the last step", () => {
    const starts = scheduleSteps([600, null, 3600], new Date("2026-01-01T18:00:00Z"));
    expect(starts.map(d => d.toISOString())).toEqual([
      "2026-01-01T16:50:00.000Z",
      "2026-01-01T17:00:00.000Z",
      "2026-01-01T17:00:00.000Z",
    ]);
  });
});

describe("yieldNoun", () => {
  test.each([
    ["7 bagels", "Bagels"],
    ["2 loaves (9x5)", "Loaves"],
    ["12-16 rolls", "Rolls"],
    ["1 1/2 pounds dough", "Pounds dough"],
    ["8", null],
    ["", null],
    [null, null],
  ])("reads %s", (text, noun) => {
    expect(yieldNoun(text)).toBe(noun);
  });
});
