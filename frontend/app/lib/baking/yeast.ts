// The commercial-yeast clock shared by the Dough Calculator and the Baker panel. No Vue, no requests.
//
// It is TXCraig1's baker's yeast prediction model (pizzamaking.com, topic 26831):
//  - Temperature: the Gänzle et al. (1998) growth curve with Craig's fitted values,
//    rate(T) = a · x^b · e^(c·x) with x = 45 − T in °C. Hours at any temperature become
//    "equivalent hours" at 70 °F (21.1 °C) by the ratio of rates.
//  - Dose: 0.048% instant dry yeast is ready in 12 hours at 70 °F, and the dose scales with
//    (equivalent hours ÷ 12)^−1.6. This reproduces Craig's fridge column (0.64% for 24 h and
//    0.20% for 48 h at 39 °F).
// On top of the chart:
//  - Mixing temperature. The chart's air temperatures already include a dough mixed at about
//    77 °F that drifts toward the air. Only the difference from that baseline is added.
//  - Short schedules. Under about 8 hours a dough needs more yeast than the power law gives,
//    because the yeast barely multiplies. Calibrated on straight-dough practice.
//  - Preferments. A poolish, biga, sponge or pâte fermentée ripens on its own clock, and a ripe
//    preferment carries leavening into the final dough, so the final mix needs less yeast.

export type CommercialYeast = "instant" | "active_dry" | "fresh";
export type CommercialPreferment = "poolish" | "biga" | "sponge" | "pate_fermentee" | "preferment";

export const CRAIG = {
  a: 0.02645608,
  b: 2.037020784,
  c: -0.198964236,
  maxTempC: 45,
  anchorPct: 0.048,
  anchorHours: 12,
  anchorTempC: 21.1,
  exponent: 1.6,
} as const;

/** Where the growth curve peaks, about 34.8 °C (94.6 °F). Warmer than this counts as this. */
export const OPTIMUM_C = CRAIG.maxTempC + CRAIG.b / CRAIG.c;

/** Craig's chart covers 35 °F to 95 °F. */
export const CHART_MIN_F = 35;
export const CHART_MAX_F = 95;

/** The dough temperature after mixing that the chart assumes. */
export const BASELINE_MIX_F = 77;

/** Instant yeast times these factors gives the same leavening in the other forms (Craig's chart). */
export const YEAST_CONVERSION: Record<CommercialYeast, number> = {
  instant: 1,
  active_dry: 1 / 0.762,
  fresh: 2.381 / 0.762,
};

/** Short-schedule factor: 1 + amplitude · e^(−hours / scale). ×2.0 at 3 h, ×1.2 at 6 h, ×1.01 at 12 h. */
export const SHORT_SCHEDULE = { amplitude: 4.5, scaleHours: 2 } as const;

/** The doses the model can stand behind, in instant yeast on flour. */
export const MIN_INSTANT_PCT = 0.003;
export const MAX_INSTANT_PCT = 3;

/** Cooling or warming time constant for a 250 g dough ball, in hours. Bigger doughs change more slowly. */
export const BALL_TIME_CONSTANT_H = 1.25;
const BALL_G = 250;

/**
 * Instant yeast, % of the preferment's own flour, that ripens it in 12 equivalent hours.
 * Poolish: about 0.08% for 14 hours at 70 °F (Hamelman), which is the 0.1%-for-12-hours rule.
 * Biga: 1% fresh yeast for 18 hours at 64 °F (Giorilli). Sponge and other preferments follow the
 * poolish. Pâte fermentée is old dough, so it ripens like a dough.
 */
export const PREFERMENT_LEVEL_PCT: Record<CommercialPreferment, number> = {
  poolish: 0.1,
  biga: 0.34,
  sponge: 0.1,
  pate_fermentee: 0.048,
  preferment: 0.1,
};

/**
 * A ripe preferment carries at least this much leavening into the final dough, as instant yeast on
 * its own flour (about 1% fresh yeast). A third of the flour as an overnight poolish then leaves a
 * same-day final dough needing little extra yeast.
 */
export const RIPE_PREFERMENT_PCT = 0.33;

/** Typical preferment builds: hours and air temperature. */
export const PREFERMENT_DEFAULTS: Record<CommercialPreferment, { hours: number; tempF: number }> = {
  poolish: { hours: 14, tempF: 70 },
  biga: { hours: 16, tempF: 64 },
  sponge: { hours: 3, tempF: 75 },
  pate_fermentee: { hours: 12, tempF: 70 },
  preferment: { hours: 12, tempF: 70 },
};

export const COMMERCIAL_PREFERMENTS: readonly CommercialPreferment[] = ["poolish", "biga", "sponge", "pate_fermentee", "preferment"];

export function isCommercialPreferment(kind: string | null | undefined): kind is CommercialPreferment {
  return (COMMERCIAL_PREFERMENTS as readonly string[]).includes(kind ?? "");
}

// ------------------------------------------------------------------ units

export const fToC = (f: number) => ((f - 32) * 5) / 9;
export const cToF = (c: number) => (c * 9) / 5 + 32;
/** An oven temperature as an oven dial shows it: in the baker's unit, to the nearest 5 degrees. */
export const ovenDegrees = (f: number, unit: "F" | "C") => Math.round((unit === "C" ? fToC(f) : f) / 5) * 5;

function finite(value: number | null | undefined, fallback = 0): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function positive(value: number | null | undefined): number {
  return Math.max(0, finite(value));
}

// ------------------------------------------------------------------ temperature

/** Relative yeast activity per hour at a temperature. Only ratios mean anything. */
export function yeastRate(tempC: number): number {
  const t = Math.min(finite(tempC, CRAIG.anchorTempC), OPTIMUM_C);
  const x = CRAIG.maxTempC - t;
  return CRAIG.a * x ** CRAIG.b * Math.exp(CRAIG.c * x);
}

const ANCHOR_RATE = yeastRate(CRAIG.anchorTempC);

/** How many hours at 70 °F one hour at this temperature is worth. */
export function rateRatio(tempC: number): number {
  return yeastRate(tempC) / ANCHOR_RATE;
}

/** The yeast form an ingredient name stands for. Plain "yeast" is instant. */
export function yeastTypeFromName(name: string): CommercialYeast {
  if (/active/i.test(name)) return "active_dry";
  if (/fresh|cake|compressed/i.test(name)) return "fresh";
  return "instant";
}

export function convertYeast(pct: number, from: CommercialYeast, to: CommercialYeast): number {
  return (pct / YEAST_CONVERSION[from]) * YEAST_CONVERSION[to];
}

// ------------------------------------------------------------------ schedule

/** A fermentation plan as the baker types it. Temperatures are air temperatures in °F. */
export interface FermentationPlan {
  /** Hours out of the fridge: the bulk rise and the final proof. */
  roomHours: number;
  /** Hours in the fridge, between the bulk rise and the final proof. */
  coldHours: number;
  roomTempF: number;
  coldTempF: number;
  /** Dough temperature at the end of mixing. Null to use the chart's own baseline. */
  mixTempF: number | null;
  /** Hours of the room time that are the final proof. Null or missing for half the room time, 3 hours at most. */
  proofHours?: number | null;
}

export interface Stage {
  hours: number;
  tempC: number;
}

/** Hours of the room time that are the final proof: the plan's own, or half the room time (3 hours at most). */
export function proofHoursOf(plan: Pick<FermentationPlan, "roomHours" | "proofHours">): number {
  const room = positive(plan.roomHours);
  if (plan.proofHours !== null && plan.proofHours !== undefined && Number.isFinite(plan.proofHours)) {
    return Math.min(room, positive(plan.proofHours));
  }
  return Math.min(3, room / 2);
}

/**
 * The stages a plan stands for. Without fridge time the whole rise is at room temperature. With
 * fridge time, the room hours split into a bulk rise before the fridge and a final proof after it.
 */
export function planStages(plan: FermentationPlan): Stage[] {
  const room = positive(plan.roomHours);
  const cold = positive(plan.coldHours);
  const roomC = fToC(finite(plan.roomTempF, 70));
  if (cold <= 0) {
    return room > 0 ? [{ hours: room, tempC: roomC }] : [];
  }
  const proof = proofHoursOf(plan);
  return [
    { hours: room - proof, tempC: roomC },
    { hours: cold, tempC: fToC(finite(plan.coldTempF, 38)) },
    { hours: proof, tempC: roomC },
  ].filter(s => s.hours > 0);
}

/** Hours at 70 °F, with the dough at each stage's air temperature from the start. */
export function chartHours(stages: Stage[]): number {
  return stages.reduce((total, s) => total + positive(s.hours) * rateRatio(s.tempC), 0);
}

/** Time constant for a dough to reach the air temperature. It grows with size, as mass^(2/3). */
export function doughTimeConstant(massG: number): number {
  const m = positive(massG) || BALL_G;
  return Math.min(6, Math.max(0.75, BALL_TIME_CONSTANT_H * (m / BALL_G) ** (2 / 3)));
}

/** Hours at 70 °F with the dough starting at `startC` and moving toward each stage's air temperature. */
export function driftHours(stages: Stage[], startC: number, timeConstantH: number): number {
  const step = 1 / 60;
  const keep = Math.exp(-step / Math.max(0.01, timeConstantH));
  let dough = startC;
  let total = 0;
  for (const s of stages) {
    let left = positive(s.hours);
    while (left > 1e-9) {
      const dt = Math.min(step, left);
      const decay = dt === step ? keep : Math.exp(-dt / Math.max(0.01, timeConstantH));
      const next = s.tempC + (dough - s.tempC) * decay;
      total += ((rateRatio(dough) + rateRatio(next)) / 2) * dt;
      dough = next;
      left -= dt;
    }
  }
  return total;
}

/**
 * Hours at 70 °F for a plan. With a mixing temperature, the difference between starting there and
 * starting at the chart's 77 °F baseline is added to the chart hours, so 77 °F gives the chart.
 */
export function equivalentHours(plan: FermentationPlan, doughMassG: number): number {
  const stages = planStages(plan);
  const chart = chartHours(stages);
  if (plan.mixTempF === null || !Number.isFinite(plan.mixTempF)) {
    return chart;
  }
  const tau = doughTimeConstant(doughMassG);
  const mixed = driftHours(stages, fToC(plan.mixTempF), tau);
  const baseline = driftHours(stages, fToC(BASELINE_MIX_F), tau);
  return Math.max(0, chart + mixed - baseline);
}

/** Instant yeast % from equivalent hours: 0.048 × (hours ÷ 12)^−1.6. */
export function chartInstantPct(equivHours: number): number {
  return CRAIG.anchorPct * (Math.max(0.05, equivHours) / CRAIG.anchorHours) ** -CRAIG.exponent;
}

export function shortScheduleFactor(totalHours: number): number {
  return 1 + SHORT_SCHEDULE.amplitude * Math.exp(-positive(totalHours) / SHORT_SCHEDULE.scaleHours);
}

/** Fridge time after the preferment's warm build. */
export interface PrefermentCold {
  hours: number;
  tempF: number;
}

/** Instant yeast, % of the preferment's flour, that ripens it in `hours` at `tempF`, plus any fridge time after. */
export function prefermentInstantPct(kind: CommercialPreferment, hours: number, tempF: number, cold?: PrefermentCold | null): number {
  const coldEquiv = cold ? positive(cold.hours) * rateRatio(fToC(finite(cold.tempF, 38))) : 0;
  const equiv = positive(hours) * rateRatio(fToC(finite(tempF, 70))) + coldEquiv;
  return PREFERMENT_LEVEL_PCT[kind] * (Math.max(0.05, equiv) / CRAIG.anchorHours) ** -CRAIG.exponent;
}

// ------------------------------------------------------------------ the calculator

export interface PrefermentClock {
  kind: CommercialPreferment;
  /** Share of the total flour in the preferment that goes in the bowl, 0 to 100. */
  flourPct: number;
  hours: number;
  tempF: number;
  /** Fridge hours after the warm build, at `coldTempF`. */
  coldHours?: number;
  coldTempF?: number;
}

export interface YeastInput {
  plan: FermentationPlan;
  yeastType: CommercialYeast;
  /** The dough that ferments as one piece, for how fast it reaches the air temperature. */
  doughMassG: number;
  preferment?: PrefermentClock | null;
  /** The baker's adjustment, in percent. +25 means a quarter more yeast. */
  adjustmentPct?: number;
}

export type YeastStatus = "ok" | "no-time" | "too-short" | "too-long";

export interface YeastResult {
  status: YeastStatus;
  /** Set when a temperature falls outside the chart's 35–95 °F. */
  outsideChart: boolean;
  totalHours: number;
  equivalentHours: number;
  /** Instant yeast the whole dough needs, % of total flour, before the preferment's share. */
  neededInstantPct: number;
  /** Yeast for the final mix, % of total flour, in the chosen form. */
  finalPct: number;
  /** Yeast for the preferment build, % of the preferment's own flour, in the chosen form. 0 without one. */
  prefermentPct: number;
  /** Leavening the ripe preferment brings, as instant yeast on total flour. */
  carriedInstantPct: number;
  /** True when the preferment alone carries all the leavening the schedule needs. */
  prefermentIsEnough: boolean;
}

/**
 * Yeast for the final mix and for the preferment. Out-of-range schedules return the nearest
 * supported dose with a status that says so, and the screen shows it; nothing is capped quietly.
 */
export function calculateYeast(input: YeastInput): YeastResult {
  const { plan } = input;
  const factor = Math.max(0, 1 + finite(input.adjustmentPct) / 100);
  const totalHours = positive(plan.roomHours) + positive(plan.coldHours);
  const temps = [plan.roomTempF, ...(positive(plan.coldHours) > 0 ? [plan.coldTempF] : [])];
  const outsideChart = temps.some(t => finite(t, 70) < CHART_MIN_F || finite(t, 70) > CHART_MAX_F);
  const equiv = equivalentHours(plan, input.doughMassG);

  let status: YeastStatus = "ok";
  let needed = chartInstantPct(equiv) * shortScheduleFactor(totalHours) * factor;
  if (totalHours <= 0) {
    status = "no-time";
    needed = 0;
  }
  else if (needed > MAX_INSTANT_PCT) {
    status = "too-short";
    needed = MAX_INSTANT_PCT;
  }
  else if (needed < MIN_INSTANT_PCT) {
    status = "too-long";
    needed = MIN_INSTANT_PCT;
  }

  const pre = input.preferment;
  const share = pre ? Math.min(100, positive(pre.flourPct)) / 100 : 0;
  let prefermentInstant = 0;
  let carried = 0;
  if (pre && share > 0) {
    const cold = positive(pre.coldHours) > 0 ? { hours: positive(pre.coldHours), tempF: finite(pre.coldTempF, 38) } : null;
    prefermentInstant = prefermentInstantPct(pre.kind, pre.hours, pre.tempF, cold) * factor;
    carried = share * Math.max(RIPE_PREFERMENT_PCT, prefermentInstant);
  }
  const finalInstant = status === "no-time" ? 0 : Math.max(0, needed - carried);
  const convert = (pct: number) => pct * YEAST_CONVERSION[input.yeastType];

  return {
    status,
    outsideChart,
    totalHours,
    equivalentHours: equiv,
    neededInstantPct: needed,
    finalPct: convert(finalInstant),
    prefermentPct: convert(prefermentInstant),
    carriedInstantPct: carried,
    prefermentIsEnough: status !== "no-time" && carried > 0 && finalInstant === 0,
  };
}

/** Yeast in grams to 0.01 g: doses under a gram matter. */
export function roundYeastGrams(grams: number): number {
  return Math.round(grams * 100) / 100;
}
