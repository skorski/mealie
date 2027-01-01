import { describe, expect, test } from "vitest";
import type { CrustFamilyOut, CrustOut } from "~/lib/api/types/pizza";
import {
  bakeNote,
  crustFormula,
  crustSetup,
  crustSize,
  crustThickness,
  fieldOfParam,
  fieldParam,
  formatParam,
  formatRange,
  hoursFromPlan,
  moveProcess,
  paramRange,
  paramValues,
  planFields,
  planFromProcess,
  processFromHours,
  rangeHint,
  rangeStatus,
} from "./crusts";

const range = (min: number, lo: number, hi: number, max: number) => ({ min, sweet: [lo, hi] as [number, number], max, effect: null });

const cracker: CrustFamilyOut = {
  key: "cracker_cured",
  label: "Cracker, yeasted and cured",
  reference: false,
  sources: 9,
  lowConfidence: false,
  houseRecipeKeys: ["house:tavern_cracker"],
  params: {
    hydration_pct: range(45, 48, 52, 56),
    fat_pct: range(6, 8, 10, 15),
    salt_pct: range(1.3, 1.8, 2.3, 3.2),
    instant_yeast_pct: range(0.25, 0.3, 0.5, 0.8),
    sugar_pct: range(0, 1, 2.5, 3.5),
    thickness_g_per_sqin: range(1.25, 1.6, 2.0, 2.3),
    cold_ferment_days: range(0.5, 2, 4, 5),
    cure_hours: range(0, 12, 24, 36),
    bake_temp_f: range(475, 525, 550, 550),
    bake_minutes: range(7, 8, 11, 12),
  },
  choices: {},
};

const tavern: CrustOut = {
  recipeId: "r1",
  slug: "tavern-cracker-crust-cured",
  name: "Tavern Cracker Crust (Cured)",
  description: null,
  family: "cracker_cured",
  styleKeys: ["tavern", "cracker"],
  thicknessGPerSqin: 1.8,
  form: "round",
  diameterIn: 12,
  lengthIn: null,
  widthIn: null,
  sizeLabel: "12 in round",
  bakersPercent: { bread_flour: 96, cornmeal: 4, water: 48, salt: 2, instant_yeast: 0.4, oil: 9, sugar: 1.5 },
  bakeTempF: 550,
  bakeMinutes: 10,
  bakeContainer: "pizza-steel",
  process: { cold_ferment_days: 2, cure_hours: 16 },
  flex: {},
  isMine: false,
  basedOnRecipeId: null,
};

describe("rangeStatus", () => {
  test("sorts a value into the sweet spot, the sources' range, or outside it", () => {
    const r = range(45, 48, 52, 56);
    expect([48, 52, 50].map(v => rangeStatus(v, r))).toEqual(["sweet", "sweet", "sweet"]);
    expect([45, 47, 53, 56].map(v => rangeStatus(v, r))).toEqual(["ok", "ok", "ok", "ok"]);
    expect([44.9, 56.1].map(v => rangeStatus(v, r))).toEqual(["out", "out"]);
  });

  test("gives the sweet spot as the hint, and the whole range once outside it", () => {
    const r = range(45, 48, 52, 56);
    expect(rangeHint("hydration_pct", 50, r)).toEqual({ status: "sweet", messageKey: "pizza.crust.sweet-spot", range: "48–52%" });
    expect(rangeHint("hydration_pct", 46, r)).toMatchObject({ status: "ok", range: "48–52%" });
    expect(rangeHint("hydration_pct", 60, r)).toEqual({ status: "out", messageKey: "pizza.crust.outside-range", range: "45–56%" });
    const oven = { min: 450, sweet: [500, 550] as [number, number], max: 600 };
    expect(rangeHint("bake_temp_f", 525, oven, "C")).toMatchObject({ status: "sweet", range: "260–290°C" });
    expect(rangeHint("bake_temp_f", 700, oven, "C")).toMatchObject({ status: "out", range: "230–315°C" });
    expect(formatRange("bake_temp_f", 500, 550)).toBe("500–550°F");
  });
});

describe("formatting", () => {
  test("puts each setting's unit on its value", () => {
    expect(formatParam("hydration_pct", 48)).toBe("48%");
    expect(formatParam("thickness_g_per_sqin", 1.8)).toBe("1.8 g/in²");
    expect(formatParam("cure_hours", 16)).toBe("16 h");
    expect(formatParam("air_dry_minutes", 25)).toBe("25 min");
    expect(formatParam("bake_temp_f", 550)).toBe("550°F");
    expect(formatParam("bake_temp_f", 550, "C")).toBe("290°C");
    expect(formatParam("hydration_pct", 48, "C")).toBe("48%");
    expect(formatParam("instant_yeast_pct", 0.4)).toBe("0.4%");
  });

  test("shows a range of one value once", () => {
    expect(formatRange("salt_pct", 2.5, 2.5)).toBe("2.5%");
    expect(formatRange("thickness_g_per_sqin", 1.6, 2)).toBe("1.6–2 g/in²");
  });

  test("writes the oven note the timeline reads", () => {
    expect(bakeNote(550, 10)).toBe("550°F, 10 min");
    expect(bakeNote(500, null)).toBe("500°F");
    expect(bakeNote(null, 10)).toBeNull();
  });
});

describe("ranges", () => {
  test("maps calculator fields to the family's settings", () => {
    expect(fieldParam(cracker, "fat")?.key).toBe("fat_pct");
    expect(fieldParam({ ...cracker, params: { dough_oil_pct: range(0, 2, 5, 6) } }, "fat")?.key).toBe("dough_oil_pct");
    expect(fieldParam({ ...cracker, params: { corn_syrup_pct: range(0, 0, 4, 6) } }, "sugar")?.key).toBe("corn_syrup_pct");
    expect(fieldParam(cracker, "thickness")?.range.sweet).toEqual([1.6, 2.0]);
    expect(fieldParam(null, "salt")).toBeNull();
    expect(["dough_oil_pct", "corn_syrup_pct", "cure_hours"].map(fieldOfParam)).toEqual(["fat", "sugar", null]);
  });

  test("falls back to the crust's own flexible step", () => {
    const flex = { ferment_hours: { min: 8, max: 72, sweet: [16, 24] as [number, number], effect: null, step: "Ferment" } };
    expect(paramRange(cracker, { ...tavern, flex }, "ferment_hours")?.max).toBe(72);
    expect(paramRange(cracker, tavern, "ferment_hours")).toBeNull();
  });
});

describe("crustFormula", () => {
  const name = (key: string) => key;

  test("counts cornmeal as flour and adds oil and butter up as fat", () => {
    const f = crustFormula({ bakersPercent: { all_purpose_flour: 90, cornmeal: 10, water: 64, salt: 2, instant_yeast: 1.2, butter: 14, oil: 8, sugar: 2 } }, name);
    expect(f.flours.map(l => [l.key, l.pct])).toEqual([["all_purpose_flour", 90], ["cornmeal", 10]]);
    expect(f).toMatchObject({ hydrationPct: 64, saltPct: 2, oilPct: 22, oilName: "oil + butter", sugarPct: 2, sugarName: "sugar", yeastType: "instant", yeastPct: 1.2 });
    expect(f.extras).toEqual([]);
  });

  test("keeps baking powder as an extra, with no yeast", () => {
    const f = crustFormula({ bakersPercent: { all_purpose_flour: 100, water: 45, salt: 1.5, baking_powder: 2, oil: 9, corn_syrup: 3 } }, name);
    expect(f.extras).toEqual([{ key: "baking_powder", name: "baking_powder", pct: 2 }]);
    expect(f).toMatchObject({ yeastPct: 0, oilPct: 9, oilName: "oil", sugarPct: 3, sugarName: "corn_syrup" });
  });

  test("takes the crust's size and thickness", () => {
    expect(crustSize(tavern)).toEqual({ shape: "round", diameterIn: 12, lengthIn: null, widthIn: null });
    expect(crustSize({ form: "pan", diameterIn: null, lengthIn: 14, widthIn: 10 })).toMatchObject({ shape: "pan", lengthIn: 14, widthIn: 10 });
    expect(crustThickness(tavern, cracker)).toBe(1.8);
    expect(crustThickness({ thicknessGPerSqin: null }, cracker)).toBeCloseTo(1.8);
    expect(crustThickness({ thicknessGPerSqin: null }, null)).toBeNull();
  });
});

describe("process", () => {
  test("turns a crust's process into step hours", () => {
    expect(planFromProcess(tavern.process)).toEqual({ bulk: 0.5, cold: 48, cure: 16, proof: 0 });
    expect(planFromProcess({ rise_minutes: 60, air_dry_minutes: 25 })).toEqual({ bulk: 1, cold: 0, cure: 0, proof: 0.42 });
    expect(planFromProcess({ pan_proof_hours: 2, ferment_hours: 16 })).toEqual({ bulk: 0.5, cold: 16, cure: 0, proof: 2 });
    expect(planFromProcess({})).toEqual({ bulk: 1, cold: 0, cure: 0, proof: 0 });
  });

  test("moves one step by a setting's unit", () => {
    const hours = planFromProcess(tavern.process);
    expect(moveProcess(hours, "cure_hours", 4)).toMatchObject({ cold: 48, cure: 20 });
    expect(moveProcess(hours, "pan_proof_minutes", 30)).toMatchObject({ proof: 0.5 });
    expect(moveProcess(hours, "cold_ferment_days", -3)).toMatchObject({ cold: 0 });
    expect(moveProcess(hours, "bake_minutes", 1)).toBe(hours);
  });

  test("goes between step hours and the calculator's plan, the cure inside the fridge time", () => {
    const hours = { bulk: 0.5, cold: 48, cure: 16, proof: 0 };
    expect(planFields(hours)).toEqual({ roomHours: 0.5, proofHours: 0, coldHours: 64, cureHours: 16 });
    expect(hoursFromPlan({ roomHours: 0.5, proofHours: 0, coldHours: 64 }, 16)).toEqual(hours);
    expect(hoursFromPlan({ roomHours: 3, proofHours: 1, coldHours: 10 }, 16)).toEqual({ bulk: 2, cold: 0, cure: 10, proof: 1 });
  });

  test("reads process settings back from step hours when a step has only one", () => {
    const hours = { bulk: 0.5, cold: 72, cure: 20, proof: 0 };
    expect(processFromHours(tavern.process, hours)).toEqual({ cold_ferment_days: 3, cure_hours: 20 });
    expect(processFromHours({ pan_proof_minutes: 90, air_dry_minutes: 10 }, { ...hours, proof: 2 })).toEqual({ pan_proof_minutes: 90, air_dry_minutes: 10 });
  });

  test("sets up the calculator for a crust", () => {
    expect(crustSetup(tavern, cracker)).toEqual({
      shape: "round",
      diameterIn: 12,
      sizeMode: "size",
      gPerSqIn: 1.8,
      roomHours: 0.5,
      proofHours: 0,
      coldHours: 64,
      cureHours: 16,
      crustSlug: "tavern-cracker-crust-cured",
      bakeTempF: 550,
      bakeMinutes: 10,
    });
  });

  test("reads the calculator's values under the family's keys", () => {
    const values = paramValues(cracker, {
      hydrationPct: 48,
      saltPct: 2,
      oilPct: 9,
      sugarPct: 1.5,
      yeastPct: 0.4,
      gPerSqIn: 1.8,
      bakeTempF: 550,
      bakeMinutes: 10,
      process: tavern.process,
    });
    expect(values).toEqual({
      hydration_pct: 48,
      salt_pct: 2,
      fat_pct: 9,
      sugar_pct: 1.5,
      instant_yeast_pct: 0.4,
      thickness_g_per_sqin: 1.8,
      bake_temp_f: 550,
      bake_minutes: 10,
      cold_ferment_days: 2,
      cure_hours: 16,
    });
  });
});
