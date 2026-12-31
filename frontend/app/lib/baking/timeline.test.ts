import { describe, expect, test } from "vitest";
import {
  bakeSections,
  breadTimeline,
  fitBake,
  fitPlan,
  ovenTemp,
  stepIngredients,
  classifyStep,
  pizzaTimeline,
  setPhaseHours,
  stepTempF,
  timelineFrom,
  timelineStarts,
  timingFromSteps,
} from "./timeline";
import type { FermentationPlan } from "./yeast";

const H = 3600;
const fallback: FermentationPlan = { roomHours: 3, coldHours: 0, roomTempF: 75, coldTempF: 38, mixTempF: 77 };

// The Hamburger Buns steps: a sponge built warm then chilled, a bulk rise, a warm proof.
const buns = [
  { summary: "Prepare Sponge", text: "Mix flour, water and yeast.", durationSeconds: 120 },
  { summary: "Ferment Sponge", text: "Cover and ferment at 27°C for 3 hours, then refrigerate overnight (12–24 hours).", durationSeconds: 24 * H },
  { summary: "Final Dough Mix", text: "Add the rest to the sponge.", durationSeconds: 900 },
  { summary: "Bulk Fermentation", text: "Cover and ferment at room temperature.", durationSeconds: 3720 },
  { summary: "Divide and Shape", text: "Divide into 125g portions.", durationSeconds: 300 },
  { summary: "Final Proof", text: "Proof at 27°C until springy.", durationSeconds: 1.5 * H },
  { summary: "Bake", text: "Bake at 190°C.", durationSeconds: 2100 },
];

describe("classifyStep", () => {
  test("sorts steps by their titles", () => {
    expect(buns.map(classifyStep)).toEqual(["other", "preferment", "mix", "bulk", "other", "proof", "bake"]);
  });

  test("a proof in the fridge is fridge time, and adding the levain is not its build", () => {
    expect(classifyStep({ summary: "Final Proof", text: "Cold proof dough in refrigerator.", durationSeconds: 12 * H })).toBe("cold");
    expect(classifyStep({ summary: "Incorporate Levain", text: "", durationSeconds: 180 })).toBe("other");
  });

  test("a cure is fridge time and an air-dry is room time", () => {
    const cure = { summary: "Cure", text: "Set the rounds on parchment, uncovered, in the fridge for 12 to 24 hours.", durationSeconds: 16 * H };
    expect(classifyStep(cure)).toBe("cold");
    expect(classifyStep({ summary: "Air-dry", text: "Leave the rolled crust uncovered.", durationSeconds: 1500 })).toBe("proof");
    expect(classifyStep({ summary: "Air dry", text: "", durationSeconds: 1500 })).toBe("proof");
  });

  test("the cure counts toward the fridge time the yeast reads", () => {
    const tavern = [
      { summary: "Mix", text: "Mix everything.", durationSeconds: 240 },
      { summary: "Rise", text: "Cover and let it rise.", durationSeconds: H },
      { summary: "Cold ferment", text: "Wrap and refrigerate.", durationSeconds: 48 * H },
      { summary: "Roll and dock", text: "Roll thin.", durationSeconds: 600 },
      { summary: "Cure", text: "Uncovered, in the fridge.", durationSeconds: 16 * H },
      { summary: "Bake", text: "Bake.", durationSeconds: 600 },
    ];
    expect(timingFromSteps(tavern, fallback, null).plan.coldHours).toBe(64);
  });
});

test("stepTempF reads Celsius and Fahrenheit", () => {
  expect(stepTempF("Proof at 27°C")).toBeCloseTo(80.6, 5);
  expect(stepTempF("Proof at 80 °F")).toBe(80);
  expect(stepTempF("Proof until doubled")).toBeNull();
});

describe("timingFromSteps", () => {
  test("reads the plan and a warm-then-cold sponge from the steps", () => {
    const { plan, preferment, found } = timingFromSteps(buns, fallback, { hours: 3, tempF: 75 });
    expect(found).toBe(true);
    expect(plan.roomHours).toBeCloseTo(3720 / H + 1.5, 2);
    expect(plan.proofHours).toBe(1.5);
    expect(plan.coldHours).toBe(0);
    expect(plan.roomTempF).toBe(81);
    expect(preferment).toEqual({ hours: 3, tempF: 81, coldHours: 21, coldTempF: 38 });
  });

  test("falls back to the defaults without rise times", () => {
    const { plan, preferment, found } = timingFromSteps([{ summary: "Bake", durationSeconds: 1800 }], fallback, null);
    expect(found).toBe(false);
    expect(plan).toEqual(fallback);
    expect(preferment).toBeNull();
  });
});

describe("breadTimeline", () => {
  const { plan, preferment } = timingFromSteps(buns, fallback, { hours: 3, tempF: 75 });

  test("times the fermentation steps by the plan, so the schedule and the yeast agree", () => {
    const longer = setPhaseHours(plan, "bulk", 2);
    const steps = breadTimeline({ steps: buns, plan: longer, preferment: { ...preferment!, coldHours: 10 }, timed: true, prefermentReady: false, hasPreferment: true });
    const hours = Object.fromEntries(steps.filter(s => s.lead).map(s => [s.phase, s.hours]));
    expect(hours).toMatchObject({ preferment: 13, mix: 0.25, bulk: 2, proof: 1.5, bake: 2100 / H });
    expect(steps.filter(s => s.lead).map(s => s.phase)).toEqual(["preferment", "mix", "bulk", "proof", "bake"]);
  });

  test("adds a fridge step the recipe does not have", () => {
    const steps = breadTimeline({ steps: buns, plan: { ...plan, coldHours: 12 }, preferment, timed: true, prefermentReady: false, hasPreferment: true });
    const i = steps.findIndex(s => s.phase === "cold");
    expect(steps[i]).toMatchObject({ titleKey: "baking.timeline.cold", hours: 12 });
    expect(steps[i - 1]!.phase).toBe("bulk");
  });

  test("keeps the recipe's times when not timed, and skips a preferment on hand", () => {
    const steps = breadTimeline({ steps: buns, plan, preferment, timed: false, prefermentReady: true, hasPreferment: true });
    expect(steps.map(s => Math.round(s.hours * H))).toEqual(buns.map((s, i) => (i <= 1 ? 0 : s.durationSeconds)));
    expect(steps.slice(0, 3).map(s => !!s.skipped)).toEqual([true, true, false]);
  });
});

test("pizzaTimeline bakes at the ready-by time, with the fridge between bulk and warm-up", () => {
  const steps = pizzaTimeline({ plan: { ...fallback, roomHours: 4, coldHours: 24 }, preferment: null, prefermentReady: false, showPreferment: false });
  expect(steps.map(s => [s.key, s.hours])).toEqual([["mix", 0], ["bulk", 2], ["ball-cold", 0], ["cold", 24], ["warm", 2], ["bake", 0]]);
  const ready = new Date("2026-12-31T18:00:00");
  expect(timelineStarts(steps, ready)[0]!.toISOString()).toBe(new Date("2026-12-30T14:00:00").toISOString());
});

test("pizzaTimeline splits a cure off the end of the fridge time", () => {
  const plan = { ...fallback, roomHours: 0.5, proofHours: 0, coldHours: 64 };
  const steps = pizzaTimeline({ plan, preferment: null, prefermentReady: false, showPreferment: false, cureHours: 16 });
  expect(steps.map(s => [s.key, s.phase, s.hours])).toEqual([
    ["mix", "mix", 0],
    ["bulk", "bulk", 0.5],
    ["ball-cold", "other", 0],
    ["cold", "cold", 48],
    ["cure", "cold", 16],
    ["warm", "proof", 0],
    ["bake", "bake", 0],
  ]);
  const capped = pizzaTimeline({ plan: { ...plan, coldHours: 10 }, preferment: null, prefermentReady: false, showPreferment: false, cureHours: 16 });
  expect(capped.filter(s => s.phase === "cold").map(s => s.hours)).toEqual([0, 10]);
});

test("setPhaseHours keeps the room hours as bulk plus proof", () => {
  expect(setPhaseHours({ ...fallback, roomHours: 4 }, "proof", 1)).toMatchObject({ roomHours: 3, proofHours: 1 });
  expect(setPhaseHours({ ...fallback, roomHours: 4, proofHours: 1 }, "bulk", 5)).toMatchObject({ roomHours: 6, proofHours: 1 });
});

describe("ovenTemp", () => {
  test("reads an oven temperature or range and its time", () => {
    expect(ovenTemp("Bake in a convection oven at 190°C (375°F) for 25–30 minutes")).toMatchObject({ lowF: 374, highF: 374 });
    expect(ovenTemp("260–290°C, 8–12 min")).toEqual({ lowF: 500, highF: 554, note: "8–12 min" });
  });

  test("ignores a dough temperature", () => {
    expect(ovenTemp("Proof at 27°C")).toBeNull();
  });
});

describe("fitPlan", () => {
  const plan: FermentationPlan = { ...fallback, roomHours: 3, proofHours: 1, coldHours: 0 };

  test("shrinks the room rise to fit, keeping the proof share", () => {
    const fit = fitPlan(plan, 1, 2.5);
    expect(fit.possible).toBe(true);
    expect(fit.plan.roomHours).toBeCloseTo(1.5, 5);
    expect(fit.plan.proofHours).toBeCloseTo(0.5, 5);
  });

  test("puts a long wait in the fridge", () => {
    const fit = fitPlan(plan, 1, 25);
    expect(fit.plan).toMatchObject({ roomHours: 8, coldHours: 16 });
  });

  test("says when even the shortest rise does not fit", () => {
    const fit = fitPlan(plan, 1, 2);
    expect(fit.possible).toBe(false);
    expect(fit.minHours).toBe(2.5);
  });
});

test("fitBake cuts the preferment's fridge time before the rise", () => {
  const plan: FermentationPlan = { ...fallback, roomHours: 3, proofHours: 1, coldHours: 0 };
  const sponge = { hours: 3, tempF: 81, coldHours: 21, coldTempF: 38 };
  // 24 h of sponge and 1 h of mixing and baking, with 20 h to go.
  const fit = fitBake(plan, sponge, 25, 20);
  expect(fit.possible).toBe(true);
  expect(fit.preferment?.coldHours).toBe(13);
  expect(fit.plan.roomHours).toBe(3);
  expect(fit.minHours).toBe(5.5);
  expect(fitBake(plan, sponge, 25, 30).preferment?.coldHours).toBe(21);
});

test("timelineFrom runs forward from the start", () => {
  const starts = timelineFrom([{ hours: 1 }, { hours: 0.5 }, { hours: 2 }], new Date(2026, 0, 1, 8));
  expect(starts.map(d => d.getHours() + d.getMinutes() / 60)).toEqual([8, 9, 9.5]);
});

test("stepIngredients puts the sponge build, the final dough and the extras at their steps", () => {
  const steps = breadTimeline({ steps: buns, plan: fallback, preferment: null, timed: false, prefermentReady: false, hasPreferment: true });
  steps[0]!.text = "Mix 270g of the bread flour, all water, and all yeast.";
  steps[2]!.text = "Add remaining bread flour, milk, softened butter, sugar, salt to sponge.";
  steps[4]!.text = "Brush buns with egg wash and apply seeds.";
  steps[4]!.title = "Egg Wash and Seed";
  const placed = stepIngredients([
    { key: "flour-build", name: "Bread flour", grams: 271, role: "flour", part: "build" },
    { key: "flour", name: "Bread flour", grams: 502, role: "flour", part: "final" },
    { key: "milk", name: "Whole milk", grams: 271, role: "liquid", part: "final" },
    { key: "sponge", name: "Sponge", grams: 507, role: "preferment", part: "preferment" },
    { key: "seeds", name: "Sesame seeds", grams: null, role: "other", part: "extra" },
  ], steps);
  expect(placed["step-0"]!.map(i => i.key)).toEqual(["flour-build"]);
  expect(placed["step-2"]!.map(i => i.key)).toEqual(["flour", "milk", "sponge"]);
  expect(placed["step-4"]!.map(i => i.key)).toEqual(["seeds"]);
});

describe("bakeSections", () => {
  const kinds = (steps: Parameters<typeof bakeSections>[0]) => bakeSections(steps).map(s => [s.kind, s.steps.map(x => x.index)]);

  test("splits the buns into the sponge, the dough and the bake, in order", () => {
    const steps = breadTimeline({ steps: buns, plan: fallback, preferment: null, timed: false, prefermentReady: false, hasPreferment: true });
    expect(kinds(steps)).toEqual([["preferment", [0, 1]], ["dough", [2, 3, 4, 5]], ["bake", [6]]]);
  });

  test("keeps a straight dough with two mixes and steps after the bake in order", () => {
    const steps = breadTimeline({
      steps: [
        { summary: "Autolyse", text: "Mix flour and water.", durationSeconds: 1800 },
        { summary: "Mix", text: "Add salt and yeast.", durationSeconds: 600 },
        { summary: "Bulk Rise", text: "Ferment.", durationSeconds: 2 * H },
        { summary: "Bake", text: "Bake at 230°C.", durationSeconds: 1800 },
        { summary: "Cool", text: "Cool on a rack.", durationSeconds: H },
      ],
      plan: fallback,
      preferment: null,
      timed: false,
      prefermentReady: false,
      hasPreferment: false,
    });
    expect(kinds(steps)).toEqual([["dough", [0, 1, 2]], ["bake", [3, 4]]]);
  });

  test("puts the pizza preferment first and the bake last", () => {
    const steps = pizzaTimeline({ plan: { ...fallback, coldHours: 24, proofHours: 1, roomHours: 2 }, preferment: null, prefermentReady: false, showPreferment: true });
    expect(kinds(steps)).toEqual([["preferment", [0]], ["dough", [1, 2, 3, 4, 5]], ["bake", [6]]]);
  });
});
