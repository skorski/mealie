// Pure math for the pizza dough ball calculator. All percentages are baker's percentages
// (a share of the total flour weight, where total flour is 100%).

export type PizzaShape = "round" | "pan";
export type YeastType = "instant" | "active_dry" | "fresh" | "starter";
export type SizeMode = "size" | "weight";
export type FormulaSource = "style" | "recipe";

export const YEAST_TYPES: YeastType[] = ["instant", "active_dry", "fresh", "starter"];
export const GRAMS_PER_OUNCE = 28.349523125;

/** Starter in this calculator is always 100% hydration: equal weights of flour and water. */
export const STARTER_HYDRATION_PCT = 100;

export interface PizzaSize {
  shape: PizzaShape;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
}

export interface FormulaLine {
  key: string;
  name: string;
  pct: number;
}

export interface DoughFormula {
  flours: FormulaLine[];
  hydrationPct: number;
  saltPct: number;
  oilPct: number;
  sugarPct: number;
  extras: FormulaLine[];
  yeastType: YeastType;
  /** Commercial yeast as a share of flour, or for `starter`, the starter weight as a share of flour. */
  yeastPct: number;
  oilName?: string | null;
  sugarName?: string | null;
}

export interface FermentationPlan {
  roomHours: number;
  coldHours: number;
  roomTempF: number;
}

export type RowKind = "flour" | "water" | "salt" | "oil" | "sugar" | "extra" | "yeast" | "starter";

export interface IngredientRow {
  key: string;
  kind: RowKind;
  name: string;
  /** Share of the total flour, after the starter flour and water come out of the main flour and water. */
  pct: number;
  grams: number;
}

export interface DoughInput {
  ballCount: number;
  ballG: number;
  wastePct: number;
  formula: DoughFormula;
}

export interface DoughResult {
  ballCount: number;
  ballG: number;
  /** Dough to mix, with the waste allowance. */
  doughG: number;
  /** All flour in the dough, including the flour inside the starter. */
  flourG: number;
  totalPct: number;
  rows: IngredientRow[];
  starterFlourG: number;
  starterWaterG: number;
  /** True when the starter holds more water than the formula allows, so the added water is clamped to 0. */
  starterTooWet: boolean;
}

// ------------------------------------------------------------------ size

function positive(value: number | null | undefined): number {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : 0;
}

/** Area in square inches: π·(d/2)² for a round pizza, length × width for a pan. 0 when a dimension is missing. */
export function areaSqIn(size: PizzaSize): number {
  if (size.shape === "pan") {
    return positive(size.lengthIn) * positive(size.widthIn);
  }
  const d = positive(size.diameterIn);
  return Math.PI * (d / 2) ** 2;
}

/** Ball weight = area × thickness factor (grams per square inch). */
export function ballWeightFromThickness(area: number, gPerSqIn: number): number {
  return positive(area) * positive(gPerSqIn);
}

/** Thickness factor in grams per square inch for a ball weight on an area, or null without an area. */
export function thicknessFromBall(ballG: number, area: number): number | null {
  if (!(area > 0) || !(ballG > 0)) {
    return null;
  }
  return ballG / area;
}

/** The thickness factor most pizza charts use: ounces per square inch. */
export function ozPerSqIn(gPerSqIn: number): number {
  return gPerSqIn / GRAMS_PER_OUNCE;
}

// ------------------------------------------------------------------ yeast model

/**
 * A simple, conservative yeast model.
 *
 * - Reference: 0.45% instant dry yeast (IDY) ferments a dough in 7 h at 70 °F.
 * - Room hours count at a rate of q10^((T − 70) / 18): the rate doubles for each 18 °F (10 °C) of warmth.
 * - One hour in the refrigerator counts as `coldWeight` (0.2) of an hour at 70 °F.
 * - IDY % = reference % × reference hours / equivalent hours, clamped to [minIdyPct, maxIdyPct].
 * - Active dry yeast = IDY × 1.25. Fresh (cake) yeast = IDY × 3.
 * - Starter (100% hydration) % = 20% × 7 / equivalent hours, clamped to [5%, 30%].
 */
export const YEAST_MODEL = {
  referenceIdyPct: 0.45,
  referenceHours: 7,
  referenceTempF: 70,
  q10: 2,
  degreesFPerQ10Step: 18,
  coldWeight: 0.2,
  minEquivalentHours: 1,
  minIdyPct: 0.02,
  maxIdyPct: 2,
  referenceStarterPct: 20,
  minStarterPct: 5,
  maxStarterPct: 30,
} as const;

export const YEAST_FACTORS: Record<Exclude<YeastType, "starter">, number> = {
  instant: 1,
  active_dry: 1.25,
  fresh: 3,
};

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

/** How fast yeast works at a temperature, compared to the reference temperature. */
export function temperatureFactor(tempF: number): number {
  const m = YEAST_MODEL;
  return m.q10 ** ((tempF - m.referenceTempF) / m.degreesFPerQ10Step);
}

/** Fermentation time expressed as hours at the reference temperature. */
export function equivalentHours(plan: FermentationPlan): number {
  return positive(plan.roomHours) * temperatureFactor(plan.roomTempF) + positive(plan.coldHours) * YEAST_MODEL.coldWeight;
}

function effectiveHours(plan: FermentationPlan): number {
  return Math.max(YEAST_MODEL.minEquivalentHours, equivalentHours(plan));
}

export function suggestedInstantYeastPct(plan: FermentationPlan): number {
  const m = YEAST_MODEL;
  const pct = (m.referenceIdyPct * m.referenceHours) / effectiveHours(plan);
  return clamp(pct, m.minIdyPct, m.maxIdyPct);
}

export function suggestedStarterPct(plan: FermentationPlan): number {
  const m = YEAST_MODEL;
  const pct = (m.referenceStarterPct * m.referenceHours) / effectiveHours(plan);
  return clamp(pct, m.minStarterPct, m.maxStarterPct);
}

/** Suggested percentage for a yeast type, rounded to 0.01% (yeast) or 0.5% (starter). */
export function suggestedYeastPct(type: YeastType, plan: FermentationPlan): number {
  if (type === "starter") {
    return Math.round(suggestedStarterPct(plan) * 2) / 2;
  }
  return Math.round(convertYeastPct(suggestedInstantYeastPct(plan), "instant", type) * 100) / 100;
}

/** Converts a commercial yeast percentage between types. */
export function convertYeastPct(pct: number, from: Exclude<YeastType, "starter">, to: Exclude<YeastType, "starter">): number {
  return (pct / YEAST_FACTORS[from]) * YEAST_FACTORS[to];
}

// ------------------------------------------------------------------ schedule

export type ScheduleKey = "mix" | "bulk" | "ball" | "ball-cold" | "cold" | "warm" | "bake";

export interface ScheduleStep {
  key: ScheduleKey;
  startH: number;
  endH: number;
}

/**
 * Splits the room hours into a bulk rise and a final proof of half the room time (3 h at most).
 * With cold hours, the balls go into the refrigerator after the bulk rise and the final proof becomes the warm-up.
 * The bake window is 1 h for a same-day dough and 2 h for a cold dough.
 */
export function fermentationSchedule(plan: FermentationPlan): ScheduleStep[] {
  const room = positive(plan.roomHours);
  const cold = positive(plan.coldHours);
  const proof = Math.min(3, room / 2);
  const bulk = room - proof;
  const steps: ScheduleStep[] = [{ key: "mix", startH: 0, endH: 0 }];
  if (bulk > 0) {
    steps.push({ key: "bulk", startH: 0, endH: bulk });
  }
  if (cold > 0) {
    steps.push({ key: "ball-cold", startH: bulk, endH: bulk });
    steps.push({ key: "cold", startH: bulk, endH: bulk + cold });
    if (proof > 0) {
      steps.push({ key: "warm", startH: bulk + cold, endH: bulk + cold + proof });
    }
  }
  else {
    steps.push({ key: "ball", startH: bulk, endH: bulk + proof });
  }
  const total = room + cold;
  steps.push({ key: "bake", startH: total, endH: total + (cold > 0 ? 2 : 1) });
  return steps;
}

// ------------------------------------------------------------------ dough

/** Yeast to 0.1 g. Other rows to 1 g, or to 0.1 g when under 10 g. */
export function roundRowGrams(kind: RowKind, grams: number): number {
  if (kind === "yeast" || Math.abs(grams) < 10) {
    return Math.round(grams * 10) / 10;
  }
  return Math.round(grams);
}

/** Total dough to mix: balls × ball weight × (1 + waste %). */
export function doughToMix(ballCount: number, ballG: number, wastePct: number): number {
  return positive(ballCount) * positive(ballG) * (1 + Math.max(0, wastePct || 0) / 100);
}

/** Sum of the formula in baker's percent. Starter flour and water are already part of the flour and hydration. */
export function formulaTotalPct(formula: DoughFormula): number {
  const sum = (lines: FormulaLine[]) => lines.reduce((t, l) => t + Math.max(0, l.pct || 0), 0);
  const yeast = formula.yeastType === "starter" ? 0 : Math.max(0, formula.yeastPct || 0);
  return (
    100
    + Math.max(0, formula.hydrationPct || 0)
    + Math.max(0, formula.saltPct || 0)
    + Math.max(0, formula.oilPct || 0)
    + Math.max(0, formula.sugarPct || 0)
    + sum(formula.extras)
    + yeast
  );
}

export interface RowNames {
  flour: string;
  water: string;
  salt: string;
  oil: string;
  sugar: string;
  yeast: Record<YeastType, string>;
}

export const DEFAULT_ROW_NAMES: RowNames = {
  flour: "Flour",
  water: "Water",
  salt: "Salt",
  oil: "Oil",
  sugar: "Sugar",
  yeast: {
    instant: "Instant dry yeast",
    active_dry: "Active dry yeast",
    fresh: "Fresh yeast",
    starter: "Sourdough starter (100% hydration)",
  },
};

/**
 * flour = dough × 100 / total %. Each flour gets its share of the flour list (the list is normalized to 100%).
 * With a starter of S% (100% hydration): starter = flour × S / 100, half of it flour and half water.
 * The starter flour comes out of each flour by its share, and the starter water comes out of the water,
 * so the total flour and the total hydration stay the same.
 */
export function calculateDough(input: DoughInput, names: RowNames = DEFAULT_ROW_NAMES): DoughResult {
  const { formula } = input;
  const doughG = doughToMix(input.ballCount, input.ballG, input.wastePct);
  const totalPct = formulaTotalPct(formula);
  const flourG = (doughG * 100) / totalPct;
  const grams = (pct: number) => (flourG * pct) / 100;
  const pctOf = (g: number) => (flourG > 0 ? (g * 100) / flourG : 0);

  const isStarter = formula.yeastType === "starter";
  const starterG = isStarter ? grams(Math.max(0, formula.yeastPct || 0)) : 0;
  const starterFlourG = (starterG * 100) / (100 + STARTER_HYDRATION_PCT);
  const starterWaterG = starterG - starterFlourG;

  const flourLines = formula.flours.filter(f => f.pct > 0);
  const flourShareTotal = flourLines.reduce((t, f) => t + f.pct, 0);
  const shares = flourShareTotal > 0
    ? flourLines.map(f => ({ key: f.key, name: f.name, share: f.pct / flourShareTotal }))
    : [{ key: "flour", name: names.flour, share: 1 }];

  const waterNeeded = grams(Math.max(0, formula.hydrationPct || 0));
  const waterG = Math.max(0, waterNeeded - starterWaterG);
  const mainFlourG = Math.max(0, flourG - starterFlourG);

  const rows: IngredientRow[] = [];
  const push = (key: string, kind: RowKind, name: string, g: number) => {
    rows.push({ key, kind, name, pct: pctOf(g), grams: g });
  };

  for (const s of shares) {
    push(s.key, "flour", s.name, mainFlourG * s.share);
  }
  push("water", "water", names.water, waterG);
  if (isStarter) {
    push("starter", "starter", names.yeast.starter, starterG);
  }
  push("salt", "salt", names.salt, grams(Math.max(0, formula.saltPct || 0)));
  if (formula.oilPct > 0) {
    push("oil", "oil", formula.oilName || names.oil, grams(formula.oilPct));
  }
  if (formula.sugarPct > 0) {
    push("sugar", "sugar", formula.sugarName || names.sugar, grams(formula.sugarPct));
  }
  for (const extra of formula.extras) {
    if (extra.pct > 0) {
      push(extra.key, "extra", extra.name, grams(extra.pct));
    }
  }
  if (!isStarter && formula.yeastPct > 0) {
    push("yeast", "yeast", names.yeast[formula.yeastType], grams(formula.yeastPct));
  }

  return {
    ballCount: input.ballCount,
    ballG: input.ballG,
    doughG,
    flourG,
    totalPct,
    rows,
    starterFlourG,
    starterWaterG,
    starterTooWet: starterWaterG > waterNeeded + 1e-9,
  };
}

// ------------------------------------------------------------------ formulas

export interface StyleLike {
  key: string;
  form?: string | null;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  hydrationPct?: number | null;
  saltPct?: number | null;
  oilPct?: number | null;
  doughGPerSqin: number;
}

/** Same defaults as the generic dough of a pizza build (mealie/services/pizza/builds.py). */
export function formulaFromStyle(style: StyleLike, flourNames: { bread: string; tipo00: string }): Omit<DoughFormula, "yeastType" | "yeastPct"> {
  return {
    flours: [{ key: "flour", name: style.key === "neapolitan" ? flourNames.tipo00 : flourNames.bread, pct: 100 }],
    hydrationPct: style.hydrationPct ?? 65,
    saltPct: style.saltPct ?? 2.5,
    oilPct: style.oilPct ?? 0,
    sugarPct: 0,
    extras: [],
    oilName: null,
    sugarName: null,
  };
}

export function sizeFromStyle(style: StyleLike): PizzaSize {
  return style.form === "pan"
    ? { shape: "pan", diameterIn: null, lengthIn: style.lengthIn ?? null, widthIn: style.widthIn ?? null }
    : { shape: "round", diameterIn: style.diameterIn ?? null, lengthIn: null, widthIn: null };
}

export interface BakingLineLike {
  displayName: string;
  role: string;
  stage: string;
  percent: number | null;
}

const COUNTED_STAGES = new Set(["preferment", "dough", "inclusion"]);

export function yeastTypeFromName(name: string): Exclude<YeastType, "starter"> {
  if (/active/i.test(name)) return "active_dry";
  if (/fresh|cake|compressed/i.test(name)) return "fresh";
  return "instant";
}

/**
 * Reads a pizza dough recipe's baking lines into a formula. Liquids become water at the profile's
 * effective hydration. Fats become oil, sugars become sugar, and the rest (malt, eggs, and so on) become extras.
 * A recipe with a starter uses the starter as its leavening, and any commercial yeast becomes an extra.
 */
export function formulaFromBaking(lines: BakingLineLike[], hydrationEffective: number | null | undefined): DoughFormula {
  const counted = lines.filter(l => COUNTED_STAGES.has(l.stage) && l.percent !== null && l.percent > 0);
  const byRole = (role: string) => counted.filter(l => l.role === role);
  const sum = (ls: BakingLineLike[]) => ls.reduce((t, l) => t + (l.percent ?? 0), 0);
  const nameOf = (ls: BakingLineLike[]) => (ls.length === 1 ? ls[0]!.displayName : null);

  const flours = byRole("flour").map((l, i) => ({ key: `flour-${i}`, name: l.displayName, pct: l.percent ?? 0 }));
  const liquids = byRole("liquid");
  const fats = byRole("fat");
  const sugars = byRole("sugar");
  const yeasts = byRole("yeast");
  const starters = byRole("starter");
  const extras = counted
    .filter(l => !["flour", "liquid", "fat", "sugar", "salt", "yeast", "starter"].includes(l.role))
    .map((l, i) => ({ key: `extra-${i}`, name: l.displayName, pct: l.percent ?? 0 }));

  let yeastType: YeastType = yeasts.length ? yeastTypeFromName(yeasts[0]!.displayName) : "instant";
  let yeastPct = sum(yeasts);
  if (starters.length) {
    yeasts.forEach((l, i) => extras.push({ key: `yeast-${i}`, name: l.displayName, pct: l.percent ?? 0 }));
    yeastType = "starter";
    yeastPct = sum(starters);
  }

  return {
    flours,
    hydrationPct: hydrationEffective ?? sum(liquids),
    saltPct: sum(byRole("salt")),
    oilPct: sum(fats),
    sugarPct: sum(sugars),
    extras,
    yeastType,
    yeastPct,
    oilName: nameOf(fats),
    sugarName: nameOf(sugars),
  };
}
