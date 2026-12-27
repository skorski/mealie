import { describe, expect, test } from "vitest";
import {
  areaSqIn,
  ballWeightFromThickness,
  calculateDough,
  convertYeastPct,
  doughToMix,
  equivalentHours,
  fermentationSchedule,
  formulaFromBaking,
  formulaFromStyle,
  formulaTotalPct,
  ozPerSqIn,
  roundRowGrams,
  suggestedInstantYeastPct,
  suggestedStarterPct,
  suggestedYeastPct,
  thicknessFromBall,
  yeastTypeFromName,
  type DoughFormula,
  type FermentationPlan,
} from "./dough-calculator";

const sameDay: FermentationPlan = { roomHours: 7, coldHours: 0, roomTempF: 70 };

const pizzaDough: DoughFormula = {
  flours: [
    { key: "bread", name: "Bread flour", pct: 86 },
    { key: "ww", name: "Whole-wheat flour", pct: 14 },
  ],
  hydrationPct: 62,
  saltPct: 1.75,
  oilPct: 0.5,
  sugarPct: 0.5,
  extras: [{ key: "malt", name: "Diastatic malt powder", pct: 1 }],
  yeastType: "active_dry",
  yeastPct: 0.6,
};

const row = <T extends { key: string }>(rows: T[], key: string) => rows.find(r => r.key === key)!;

describe("size", () => {
  test("round area is π r²", () => {
    expect(areaSqIn({ shape: "round", diameterIn: 16, lengthIn: null, widthIn: null })).toBeCloseTo(201.06, 2);
    expect(areaSqIn({ shape: "round", diameterIn: 12, lengthIn: 99, widthIn: 99 })).toBeCloseTo(113.1, 1);
  });

  test("pan area is length × width", () => {
    expect(areaSqIn({ shape: "pan", diameterIn: 16, lengthIn: 14, widthIn: 10 })).toBe(140);
  });

  test("missing dimensions give no area", () => {
    expect(areaSqIn({ shape: "pan", diameterIn: null, lengthIn: 14, widthIn: null })).toBe(0);
    expect(areaSqIn({ shape: "round", diameterIn: -3, lengthIn: null, widthIn: null })).toBe(0);
  });

  test("ball weight comes from the thickness factor and back", () => {
    const area = areaSqIn({ shape: "round", diameterIn: 16, lengthIn: null, widthIn: null });
    const ball = ballWeightFromThickness(area, 3.15);
    expect(ball).toBeCloseTo(633.3, 1);
    expect(thicknessFromBall(ball, area)).toBeCloseTo(3.15, 6);
    expect(thicknessFromBall(500, 0)).toBeNull();
    expect(ozPerSqIn(28.349523125)).toBeCloseTo(1, 9);
  });
});

describe("dough", () => {
  test("waste allowance grows the dough to mix", () => {
    expect(doughToMix(4, 250, 0)).toBe(1000);
    expect(doughToMix(4, 250, 2)).toBeCloseTo(1020, 9);
  });

  test("total percent counts yeast but not the starter", () => {
    expect(formulaTotalPct(pizzaDough)).toBeCloseTo(166.35, 9);
    expect(formulaTotalPct({ ...pizzaDough, yeastType: "starter", yeastPct: 20 })).toBeCloseTo(165.75, 9);
  });

  test("splits a multi-flour formula into grams", () => {
    const result = calculateDough({ ballCount: 2, ballG: 415.875, wastePct: 0, formula: pizzaDough });
    expect(result.doughG).toBeCloseTo(831.75, 6);
    expect(result.flourG).toBeCloseTo(500, 6);
    expect(row(result.rows, "bread").grams).toBeCloseTo(430, 6);
    expect(row(result.rows, "ww").grams).toBeCloseTo(70, 6);
    expect(row(result.rows, "water").grams).toBeCloseTo(310, 6);
    expect(row(result.rows, "salt").grams).toBeCloseTo(8.75, 6);
    expect(row(result.rows, "malt").grams).toBeCloseTo(5, 6);
    expect(row(result.rows, "yeast").grams).toBeCloseTo(3, 6);
    const sum = result.rows.reduce((t, r) => t + r.grams, 0);
    expect(sum).toBeCloseTo(result.doughG, 6);
  });

  test("normalizes flour shares that do not add up to 100", () => {
    const formula = { ...pizzaDough, flours: [{ key: "a", name: "A", pct: 3 }, { key: "b", name: "B", pct: 1 }] };
    const result = calculateDough({ ballCount: 2, ballG: 415.875, wastePct: 0, formula });
    expect(row(result.rows, "a").grams).toBeCloseTo(375, 6);
    expect(row(result.rows, "b").grams).toBeCloseTo(125, 6);
  });

  test("starter flour and water come out of the main flour and water", () => {
    const formula: DoughFormula = { ...pizzaDough, extras: [], oilPct: 0, sugarPct: 0, saltPct: 2, yeastType: "starter", yeastPct: 20 };
    const result = calculateDough({ ballCount: 1, ballG: 1640, wastePct: 0, formula });
    expect(result.flourG).toBeCloseTo(1000, 6);
    expect(row(result.rows, "starter").grams).toBeCloseTo(200, 6);
    expect(result.starterFlourG).toBeCloseTo(100, 6);
    const flours = row(result.rows, "bread").grams + row(result.rows, "ww").grams;
    expect(flours).toBeCloseTo(900, 6);
    expect(row(result.rows, "water").grams).toBeCloseTo(520, 6);
    const hydration = ((row(result.rows, "water").grams + result.starterWaterG) / (flours + result.starterFlourG)) * 100;
    expect(hydration).toBeCloseTo(62, 6);
    expect(result.rows.reduce((t, r) => t + r.grams, 0)).toBeCloseTo(1640, 6);
    expect(result.rows.find(r => r.kind === "yeast")).toBeUndefined();
    expect(result.starterTooWet).toBe(false);
  });

  test("flags a starter with more water than the formula", () => {
    const formula: DoughFormula = { ...pizzaDough, hydrationPct: 10, yeastType: "starter", yeastPct: 30 };
    const result = calculateDough({ ballCount: 1, ballG: 500, wastePct: 0, formula });
    expect(result.starterTooWet).toBe(true);
    expect(row(result.rows, "water").grams).toBe(0);
  });

  test("a poolish comes out of the flour and water, and the bowl follows the poolish on hand", () => {
    const formula: DoughFormula = { ...pizzaDough, flours: [{ key: "f", name: "Flour", pct: 100 }], extras: [], oilPct: 0, sugarPct: 0, saltPct: 2, yeastPct: 0, prefermentKind: "poolish", prefermentFlourPct: 30, prefermentHydrationPct: 100 };
    const input = { ballCount: 1, ballG: 1640, wastePct: 0, formula };
    const planned = calculateDough(input);
    expect(planned.flourG).toBeCloseTo(1000, 6);
    expect(row(planned.rows, "preferment").grams).toBeCloseTo(600, 6);
    expect(row(planned.rows, "f").grams).toBeCloseTo(700, 6);
    expect(row(planned.rows, "water").grams).toBeCloseTo(320, 6);

    const onHand = calculateDough({ ...input, onHandG: 500 });
    expect(onHand.onHand).toBe(true);
    expect(row(onHand.rows, "preferment")).toMatchObject({ formulaG: 600, grams: 500 });
    expect(row(onHand.rows, "f").formulaG).toBeCloseTo(700, 6);
    expect(row(onHand.rows, "f").grams).toBeCloseTo(750, 6);
    expect(row(onHand.rows, "water").grams).toBeCloseTo(370, 6);
    expect(onHand.bowlG).toBeCloseTo(1640, 6);
  });

  test("a starter on hand with too much water clamps the water and grows the bowl", () => {
    const formula: DoughFormula = { ...pizzaDough, yeastType: "starter", yeastPct: 20 };
    const result = calculateDough({ ballCount: 1, ballG: 500, wastePct: 0, formula, onHandG: 700 });
    expect(row(result.rows, "water").grams).toBe(0);
    expect(result.starterTooWet).toBe(true);
    expect(result.bowlG).toBeCloseTo(500 + result.excessWaterG + result.excessFlourG, 6);
  });

  test("applies the waste allowance to every row", () => {
    const plain = calculateDough({ ballCount: 4, ballG: 250, wastePct: 0, formula: pizzaDough });
    const extra = calculateDough({ ballCount: 4, ballG: 250, wastePct: 2, formula: pizzaDough });
    expect(extra.doughG).toBeCloseTo(1020, 6);
    expect(row(extra.rows, "water").grams / row(plain.rows, "water").grams).toBeCloseTo(1.02, 9);
  });

  test("rounds yeast and small rows to 0.1 g and the rest to 1 g", () => {
    expect(roundRowGrams("yeast", 12.34)).toBe(12.3);
    expect(roundRowGrams("salt", 8.76)).toBe(8.8);
    expect(roundRowGrams("water", 310.6)).toBe(311);
  });
});

describe("yeast model", () => {
  test("reference schedule gives the reference amount", () => {
    expect(equivalentHours(sameDay)).toBeCloseTo(7, 9);
    expect(suggestedInstantYeastPct(sameDay)).toBeCloseTo(0.45, 9);
  });

  test("less yeast for more time", () => {
    const hours = [2, 4, 7, 12, 18];
    const pcts = hours.map(h => suggestedInstantYeastPct({ ...sameDay, roomHours: h }));
    for (let i = 1; i < pcts.length; i++) {
      expect(pcts[i]).toBeLessThan(pcts[i - 1]!);
    }
  });

  test("less yeast when warmer", () => {
    const temps = [62, 66, 70, 75, 80];
    const pcts = temps.map(t => suggestedInstantYeastPct({ ...sameDay, roomTempF: t }));
    for (let i = 1; i < pcts.length; i++) {
      expect(pcts[i]).toBeLessThan(pcts[i - 1]!);
    }
    expect(suggestedInstantYeastPct({ ...sameDay, roomTempF: 88 })).toBeCloseTo(0.225, 9);
  });

  test("cold hours count much less than room hours", () => {
    const cold = suggestedInstantYeastPct({ roomHours: 2, coldHours: 24, roomTempF: 70 });
    const room = suggestedInstantYeastPct({ roomHours: 26, coldHours: 0, roomTempF: 70 });
    expect(cold).toBeGreaterThan(room);
    expect(equivalentHours({ roomHours: 0, coldHours: 10, roomTempF: 70 })).toBeCloseTo(2, 9);
    const longer = suggestedInstantYeastPct({ roomHours: 2, coldHours: 72, roomTempF: 70 });
    expect(longer).toBeLessThan(cold);
  });

  test("clamps very short and very long schedules", () => {
    expect(suggestedInstantYeastPct({ roomHours: 0, coldHours: 0, roomTempF: 70 })).toBe(2);
    expect(suggestedInstantYeastPct({ roomHours: 400, coldHours: 0, roomTempF: 90 })).toBe(0.02);
    expect(suggestedStarterPct({ roomHours: 1, coldHours: 0, roomTempF: 70 })).toBe(30);
    expect(suggestedStarterPct({ roomHours: 48, coldHours: 0, roomTempF: 70 })).toBe(5);
  });

  test("converts between yeast types", () => {
    expect(convertYeastPct(0.4, "instant", "active_dry")).toBeCloseTo(0.5, 9);
    expect(convertYeastPct(0.4, "instant", "fresh")).toBeCloseTo(1.2, 9);
    expect(convertYeastPct(1.2, "fresh", "active_dry")).toBeCloseTo(0.5, 9);
    expect(suggestedYeastPct("active_dry", sameDay)).toBeCloseTo(0.56, 9);
    expect(suggestedYeastPct("fresh", sameDay)).toBeCloseTo(1.35, 9);
  });

  test("starter amount follows the schedule", () => {
    expect(suggestedYeastPct("starter", sameDay)).toBe(20);
    expect(suggestedYeastPct("starter", { roomHours: 14, coldHours: 0, roomTempF: 70 })).toBe(10);
  });
});

describe("schedule", () => {
  test("same-day dough has a bulk rise and a ball proof", () => {
    expect(fermentationSchedule(sameDay)).toEqual([
      { key: "mix", startH: 0, endH: 0 },
      { key: "bulk", startH: 0, endH: 4 },
      { key: "ball", startH: 4, endH: 7 },
      { key: "bake", startH: 7, endH: 8 },
    ]);
  });

  test("cold dough goes into the refrigerator after the bulk rise", () => {
    expect(fermentationSchedule({ roomHours: 3, coldHours: 48, roomTempF: 70 })).toEqual([
      { key: "mix", startH: 0, endH: 0 },
      { key: "bulk", startH: 0, endH: 1.5 },
      { key: "ball-cold", startH: 1.5, endH: 1.5 },
      { key: "cold", startH: 1.5, endH: 49.5 },
      { key: "warm", startH: 49.5, endH: 51 },
      { key: "bake", startH: 51, endH: 53 },
    ]);
  });
});

describe("formulas", () => {
  test("style formula uses the style percentages", () => {
    const names = { bread: "Bread flour", tipo00: "00 flour" };
    const ny = formulaFromStyle({ key: "new_york", hydrationPct: 58.5, saltPct: 2.25, oilPct: 1.5, doughGPerSqin: 3.15 }, names);
    expect(ny.flours).toEqual([{ key: "flour", name: "Bread flour", pct: 100 }]);
    expect([ny.hydrationPct, ny.saltPct, ny.oilPct, ny.sugarPct]).toEqual([58.5, 2.25, 1.5, 0]);
    expect(formulaFromStyle({ key: "neapolitan", doughGPerSqin: 2.65 }, names).flours[0]!.name).toBe("00 flour");
  });

  test("reads a recipe's baking lines", () => {
    const formula = formulaFromBaking(
      [
        { displayName: "Bread flour", role: "flour", stage: "dough", percent: 86 },
        { displayName: "Whole-wheat flour", role: "flour", stage: "dough", percent: 14 },
        { displayName: "Water", role: "liquid", stage: "dough", percent: 62 },
        { displayName: "Instant yeast", role: "yeast", stage: "dough", percent: 0.6 },
        { displayName: "Salt", role: "salt", stage: "dough", percent: 1.76 },
        { displayName: "Olive oil", role: "fat", stage: "dough", percent: 0.5 },
        { displayName: "Sugar", role: "sugar", stage: "dough", percent: 0.5 },
        { displayName: "Diastatic malt powder", role: "improver", stage: "dough", percent: 1 },
        { displayName: "Olive oil", role: "fat", stage: "not_dough", percent: 7 },
        { displayName: "Semolina, for the peel", role: "flour", stage: "dough", percent: null },
      ],
      62,
    );
    expect(formula.flours.map(f => [f.name, f.pct])).toEqual([["Bread flour", 86], ["Whole-wheat flour", 14]]);
    expect(formula.hydrationPct).toBe(62);
    expect(formula.saltPct).toBe(1.76);
    expect(formula.oilPct).toBe(0.5);
    expect(formula.oilName).toBe("Olive oil");
    expect(formula.sugarPct).toBe(0.5);
    expect(formula.extras.map(e => [e.name, e.pct])).toEqual([["Diastatic malt powder", 1]]);
    expect(formula.yeastType).toBe("instant");
    expect(formula.yeastPct).toBe(0.6);
  });

  test("a recipe with a poolish keeps its prefermented flour and hydration", () => {
    const formula = formulaFromBaking(
      [
        { displayName: "Bread flour", role: "flour", stage: "preferment", percent: 30 },
        { displayName: "Water", role: "liquid", stage: "preferment", percent: 30 },
        { displayName: "Bread flour", role: "flour", stage: "dough", percent: 70 },
        { displayName: "Water", role: "liquid", stage: "dough", percent: 35 },
      ],
      65,
    );
    expect(formula.flours.map(f => [f.name, f.pct])).toEqual([["Bread flour", 100]]);
    expect(formula.prefermentFlourPct).toBe(30);
    expect(formula.prefermentHydrationPct).toBe(100);
  });

  test("a recipe with a starter uses the starter and keeps its yeast as an extra", () => {
    const formula = formulaFromBaking(
      [
        { displayName: "Levain", role: "starter", stage: "preferment", percent: 20 },
        { displayName: "00 flour", role: "flour", stage: "dough", percent: 90 },
        { displayName: "Water", role: "liquid", stage: "dough", percent: 60 },
        { displayName: "Instant yeast", role: "yeast", stage: "dough", percent: 0.1 },
      ],
      70,
    );
    expect(formula.yeastType).toBe("starter");
    expect(formula.yeastPct).toBe(20);
    expect(formula.extras.map(e => e.name)).toEqual(["Instant yeast"]);
  });

  test("detects the yeast type from its name", () => {
    expect(yeastTypeFromName("Active dry yeast")).toBe("active_dry");
    expect(yeastTypeFromName("Fresh cake yeast")).toBe("fresh");
    expect(yeastTypeFromName("Yeast")).toBe("instant");
  });
});
