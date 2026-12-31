import { describe, expect, test } from "vitest";
import {
  breadTimeline,
  classifyStep,
  pizzaTimeline,
  setPhaseHours,
  stepTempF,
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

test("setPhaseHours keeps the room hours as bulk plus proof", () => {
  expect(setPhaseHours({ ...fallback, roomHours: 4 }, "proof", 1)).toMatchObject({ roomHours: 3, proofHours: 1 });
  expect(setPhaseHours({ ...fallback, roomHours: 4, proofHours: 1 }, "bulk", 5)).toMatchObject({ roomHours: 6, proofHours: 1 });
});
