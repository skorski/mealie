import { describe, expect, test } from "vitest";
import type { CrustFamilyOut } from "~/lib/api/types/pizza";
import { leversFor } from "./nudges";

const range = (min: number, lo: number, hi: number, max: number) => ({ min, sweet: [lo, hi] as [number, number], max, effect: null });

const cracker = {
  params: {
    hydration_pct: range(45, 48, 52, 56),
    fat_pct: range(6, 8, 10, 15),
    sugar_pct: range(0, 1, 2.5, 3.5),
    thickness_g_per_sqin: range(1.25, 1.6, 2.0, 2.3),
    cure_hours: range(0, 12, 24, 36),
    bake_temp_f: range(475, 525, 550, 550),
    bake_minutes: range(7, 8, 11, 12),
  },
} as unknown as CrustFamilyOut;

const tavern = {
  hydration_pct: 48,
  fat_pct: 9,
  sugar_pct: 1.5,
  thickness_g_per_sqin: 1.8,
  cold_ferment_days: 2,
  cure_hours: 16,
  bake_temp_f: 550,
  bake_minutes: 10,
};

const ctx = { values: tavern, family: cracker, crust: null };
const brief = (goal: Parameters<typeof leversFor>[0], values = tavern) =>
  leversFor(goal, { ...ctx, values }).map(l => [l.param, l.from, l.to, l.status, l.blocked]);

describe("leversFor", () => {
  test("crispier on a cured tavern crust: the levers it has first, the hot oven already at the top", () => {
    expect(brief("crispier")).toEqual([
      ["hydration_pct", 48, 46, "ok", null],
      ["cure_hours", 16, 20, "sweet", null],
      ["thickness_g_per_sqin", 1.8, 1.65, "sweet", null],
      ["air_dry_minutes", 0, 0, null, "missing"],
      ["bake_temp_f", 550, 550, "sweet", "at-limit"],
    ]);
  });

  test("a step stops at the edge of what the sources use", () => {
    expect(brief("thinner", { ...tavern, thickness_g_per_sqin: 1.3 })).toEqual([["thickness_g_per_sqin", 1.3, 1.25, "ok", null]]);
    expect(brief("darker", { ...tavern, bake_temp_f: 500 })[1]).toEqual(["bake_temp_f", 500, 525, "sweet", null]);
  });

  test("uses the setting the crust has, such as corn syrup for sugar", () => {
    const values = { corn_syrup_pct: 3 };
    const [sugar] = leversFor("darker", { values, family: null, crust: null });
    expect(sugar).toMatchObject({ param: "corn_syrup_pct", from: 3, to: 3.5, range: null, status: null, blocked: null });
    expect(sugar!.effectKey).toBe("pizza.nudge.effect.more-sugar");
  });

  test("airier proofs a pan crust longer", () => {
    const [water, proof] = leversFor("airier", { values: { hydration_pct: 75, pan_proof_minutes: 90 }, family: null, crust: null });
    expect(water).toMatchObject({ to: 77 });
    expect(proof).toMatchObject({ param: "pan_proof_minutes", from: 90, to: 120 });
  });
});
