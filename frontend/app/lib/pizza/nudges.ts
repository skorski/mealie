// "Make it…" nudges: for a goal such as Crispier, the settings that move a crust toward it, one step
// each, kept inside what the sources use. No Vue, no requests.
import type { CrustFamilyOut, CrustOut } from "~/lib/api/types/pizza";
import { paramRange, rangeStatus, type RangeLike, type RangeStatus } from "./crusts";

export type Goal = "crispier" | "tender" | "thinner" | "airier" | "darker";
export const GOALS: Goal[] = ["crispier", "tender", "thinner", "airier", "darker"];

interface LeverDef {
  /** The settings this lever can move with their signed step, in the setting's own unit. The first one the crust has wins. */
  steps: Record<string, number>;
  /** Key under `pizza.nudge.effect`. */
  effect: string;
}

const THINNER = { thickness_g_per_sqin: -0.15 };
const HOTTER = { bake_temp_f: 25 };

const LEVERS: Record<Goal, LeverDef[]> = {
  crispier: [
    { steps: { hydration_pct: -2 }, effect: "less-water" },
    { steps: { cure_hours: 4 }, effect: "longer-cure" },
    { steps: { air_dry_minutes: 10 }, effect: "longer-air-dry" },
    { steps: THINNER, effect: "thinner-crisp" },
    { steps: HOTTER, effect: "hotter" },
  ],
  tender: [
    { steps: { fat_pct: 2, dough_oil_pct: 2 }, effect: "more-fat" },
    { steps: { hydration_pct: 1 }, effect: "more-water-tender" },
    { steps: { bake_minutes: -1 }, effect: "shorter-bake" },
  ],
  thinner: [{ steps: THINNER, effect: "thinner" }],
  airier: [
    { steps: { hydration_pct: 2 }, effect: "more-water-airy" },
    { steps: { pan_proof_minutes: 30, pan_proof_hours: 0.5 }, effect: "longer-proof" },
    { steps: { rise_minutes: 15 }, effect: "longer-rise" },
  ],
  darker: [
    { steps: { sugar_pct: 0.5, corn_syrup_pct: 0.5 }, effect: "more-sugar" },
    { steps: HOTTER, effect: "hotter-darker" },
    { steps: { bake_minutes: 1 }, effect: "longer-bake" },
  ],
};

type LeverBlock = "missing" | "at-limit";

export interface Lever {
  param: string;
  step: number;
  effectKey: string;
  from: number;
  to: number;
  range: RangeLike | null;
  /** Where the new value lands. */
  status: RangeStatus | null;
  /** Why the lever does not apply to this crust, or null when it does. */
  blocked: LeverBlock | null;
}

export interface NudgeContext {
  values: Record<string, number>;
  family: CrustFamilyOut | null;
  crust: CrustOut | null;
}

function round(value: number): number {
  return Math.round(value * 100) / 100;
}

/** One step, kept inside the sources' range. A value already past the edge does not move further out. */
function stepped(from: number, step: number, range: RangeLike | null): number {
  const to = from + step;
  if (!range) return round(to);
  if (step > 0) return round(Math.max(from, Math.min(to, range.max)));
  return round(Math.min(from, Math.max(to, range.min)));
}

function leverFor(def: LeverDef, ctx: NudgeContext): Lever {
  const params = Object.keys(def.steps);
  const param = params.find(p => p in ctx.values) ?? params[0]!;
  const step = def.steps[param]!;
  const range = paramRange(ctx.family, ctx.crust, param);
  const base = { param, step, effectKey: `pizza.nudge.effect.${def.effect}`, range };
  const from = ctx.values[param];
  if (from === undefined) {
    return { ...base, from: 0, to: 0, status: null, blocked: "missing" };
  }
  const to = stepped(from, step, range);
  const status = range ? rangeStatus(to, range) : null;
  return { ...base, from, to, status, blocked: Math.abs(to - from) < 1e-6 ? "at-limit" : null };
}

/** Every lever for a goal, the ones that apply to this crust first. */
export function leversFor(goal: Goal, ctx: NudgeContext): Lever[] {
  const levers = LEVERS[goal].map(def => leverFor(def, ctx));
  return [...levers.filter(l => !l.blocked), ...levers.filter(l => l.blocked)];
}
