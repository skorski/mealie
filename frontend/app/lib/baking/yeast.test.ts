import { describe, expect, test } from "vitest";
import {
  BASELINE_MIX_F,
  calculateYeast,
  chartInstantPct,
  convertYeast,
  doughTimeConstant,
  equivalentHours,
  fToC,
  planStages,
  prefermentInstantPct,
  RIPE_PREFERMENT_PCT,
  roundYeastGrams,
  type FermentationPlan,
} from "./yeast";

const plan = (patch: Partial<FermentationPlan> = {}): FermentationPlan => ({
  roomHours: 12,
  coldHours: 0,
  roomTempF: 70,
  coldTempF: 38,
  mixTempF: BASELINE_MIX_F,
  ...patch,
});

const instant = (p: FermentationPlan, mass = 250) =>
  calculateYeast({ plan: p, yeastType: "instant", doughMassG: mass }).finalPct;

describe("Craig's chart", () => {
  test("0.048% instant yeast is ready in 12 hours at 70 °F", () => {
    expect(instant(plan())).toBeCloseTo(0.048, 3);
    // 500 g of flour
    expect(roundYeastGrams((500 * instant(plan())) / 100)).toBe(0.24);
  });

  test("fridge column: 24 h and 48 h at 39 °F", () => {
    const fridge = (hours: number) => instant(plan({ roomHours: 0, coldHours: hours, mixTempF: null, coldTempF: 39.2 }));
    expect(fridge(24)).toBeCloseTo(0.63, 2);
    expect(fridge(48)).toBeCloseTo(0.21, 2);
  });

  test("a room rise with a fridge stage", () => {
    expect(instant(plan({ roomHours: 2, coldHours: 24 }))).toBeCloseTo(0.26, 2);
  });

  test("warmer and longer always need less yeast", () => {
    const temps = [55, 65, 75, 85].map(t => instant(plan({ roomTempF: t })));
    const hours = [3, 6, 12, 24].map(h => instant(plan({ roomHours: h })));
    for (const series of [temps, hours]) {
      series.slice(1).forEach((pct, i) => expect(pct).toBeLessThan(series[i]!));
    }
  });

  test("short schedules get more yeast than the power law alone", () => {
    const p = plan({ roomHours: 3, roomTempF: 77 });
    expect(instant(p)).toBeCloseTo(2 * chartInstantPct(equivalentHours(p, 250)), 1);
  });
});

describe("dough temperature after mixing", () => {
  test("77 °F gives the chart; warmer needs less yeast and cooler needs more", () => {
    const cold = plan({ roomHours: 2, coldHours: 24 });
    const at = (mixTempF: number | null) => instant({ ...cold, mixTempF });
    expect(at(77)).toBeCloseTo(at(null), 9);
    expect(at(78)).toBeCloseTo(0.25, 2);
    // the 2 room hours split into 1 h of bulk before the fridge and 1 h of proof after
    expect(at(70)).toBeCloseTo(0.31, 2);
    expect(at(80)).toBeLessThan(at(77));
  });

  test("a big dough keeps its mixing temperature longer", () => {
    expect(doughTimeConstant(250)).toBeCloseTo(1.25, 9);
    expect(doughTimeConstant(2000)).toBeGreaterThan(doughTimeConstant(250));
    const cool = plan({ roomHours: 4, mixTempF: 70 });
    expect(instant(cool, 2000)).toBeGreaterThan(instant(cool, 250));
  });
});

describe("preferments", () => {
  test("a poolish ripens with the classic 0.1% in 12 hours at 70 °F", () => {
    expect(prefermentInstantPct("poolish", 12, 70)).toBeCloseTo(0.1, 3);
    expect(prefermentInstantPct("poolish", 14, 70)).toBeCloseTo(0.08, 2);
    // Giorilli: 1% fresh yeast for 18 hours at 18 °C
    expect(prefermentInstantPct("biga", 18, 64.4)).toBeCloseTo(convertYeast(1, "fresh", "instant"), 2);
  });

  test("a ripe preferment takes its leavening off the final mix", () => {
    const p = plan({ roomHours: 4, roomTempF: 75 });
    const straight = calculateYeast({ plan: p, yeastType: "instant", doughMassG: 1000 });
    const poolish = calculateYeast({
      plan: p,
      yeastType: "instant",
      doughMassG: 1000,
      preferment: { kind: "poolish", flourPct: 30, hours: 14, tempF: 70 },
    });
    expect(poolish.carriedInstantPct).toBeCloseTo(0.3 * RIPE_PREFERMENT_PCT, 9);
    expect(poolish.finalPct).toBeCloseTo(straight.finalPct - poolish.carriedInstantPct, 9);
    expect(poolish.prefermentPct).toBeCloseTo(0.08, 2);
  });

  test("a big preferment on a long schedule needs no extra yeast", () => {
    const r = calculateYeast({
      plan: plan({ roomHours: 2, coldHours: 24 }),
      yeastType: "instant",
      doughMassG: 250,
      preferment: { kind: "biga", flourPct: 100, hours: 18, tempF: 64 },
    });
    expect(r.finalPct).toBe(0);
    expect(r.prefermentIsEnough).toBe(true);
  });
});

describe("forms, units and limits", () => {
  test("active dry and fresh use the chart's ratios", () => {
    const p = plan();
    const of = (t: "active_dry" | "fresh") => calculateYeast({ plan: p, yeastType: t, doughMassG: 250 }).finalPct;
    expect(of("active_dry") / instant(p)).toBeCloseTo(1 / 0.762, 9);
    expect(of("fresh") / instant(p)).toBeCloseTo(2.381 / 0.762, 9);
    expect(convertYeast(1, "fresh", "instant")).toBeCloseTo(0.762 / 2.381, 9);
  });

  test("°F and °C stages agree", () => {
    expect(planStages(plan({ roomTempF: 68 }))[0]!.tempC).toBeCloseTo(fToC(68), 9);
    expect(fToC(77)).toBeCloseTo(25, 9);
  });

  test("the baker's adjustment scales every dose", () => {
    const base = calculateYeast({ plan: plan(), yeastType: "instant", doughMassG: 250 });
    const more = calculateYeast({ plan: plan(), yeastType: "instant", doughMassG: 250, adjustmentPct: 50 });
    expect(more.finalPct).toBeCloseTo(base.finalPct * 1.5, 9);
  });

  test("schedules outside the model say so", () => {
    const at = (p: FermentationPlan) => calculateYeast({ plan: p, yeastType: "instant", doughMassG: 250 });
    expect(at(plan({ roomHours: 0 })).status).toBe("no-time");
    expect(at(plan({ roomHours: 0.25, roomTempF: 60 })).status).toBe("too-short");
    expect(at(plan({ roomHours: 400, roomTempF: 90 })).status).toBe("too-long");
    expect(at(plan({ roomTempF: 100 })).outsideChart).toBe(true);
    expect(at(plan()).status).toBe("ok");
  });
});

describe("preferment fridge time and proof length", () => {
  test("fridge time after a warm build ripens the preferment further, so it needs less yeast", () => {
    const warm = prefermentInstantPct("sponge", 3, 80);
    const chilled = prefermentInstantPct("sponge", 3, 80, { hours: 21, tempF: 38 });
    expect(chilled).toBeLessThan(warm);
  });

  test("an explicit proof length moves room time from before the fridge to after it", () => {
    const base = { roomHours: 4, coldHours: 12, roomTempF: 75, coldTempF: 38, mixTempF: null };
    expect(planStages(base).map(s => s.hours)).toEqual([2, 12, 2]);
    expect(planStages({ ...base, proofHours: 1 }).map(s => s.hours)).toEqual([3, 12, 1]);
  });
});
