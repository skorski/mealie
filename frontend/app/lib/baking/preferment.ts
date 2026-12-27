// Shared math for "I have this much preferment" and for scaling by a mix of products.
// Used by the Dough Calculator page and the Baker panel on bread recipes. No Vue, no requests.

/** The flour and water inside a preferment (levain, starter, poolish, biga, sponge). */
export interface PrefermentParts {
  flourG: number;
  waterG: number;
}

function nonNegative(value: number | null | undefined): number {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : 0;
}

/** Splits a preferment weight by its hydration: flour = grams / (1 + hydration / 100), the rest is water. */
export function splitPreferment(grams: number, hydrationPct: number): PrefermentParts {
  const g = nonNegative(grams);
  const flourG = (g * 100) / (100 + nonNegative(hydrationPct));
  return { flourG, waterG: g - flourG };
}

/** Water as a share of flour, or null when there is no flour. */
export function prefermentHydration(parts: PrefermentParts): number | null {
  return parts.flourG > 0 ? (parts.waterG / parts.flourG) * 100 : null;
}

/** Preferment weight when a share of the total flour is prefermented at a hydration. */
export function prefermentFromFlourPct(totalFlourG: number, prefermentedFlourPct: number, hydrationPct: number): PrefermentParts {
  const flourG = (nonNegative(totalFlourG) * nonNegative(prefermentedFlourPct)) / 100;
  return { flourG, waterG: (flourG * nonNegative(hydrationPct)) / 100 };
}

export interface FinalMixInput {
  /** All flour in the formula, the recipe's own preferment included. */
  flourG: number;
  /** All water in the formula, the recipe's own preferment included. */
  waterG: number;
  /** The preferment the recipe calls for. Null when the recipe has none. */
  target: PrefermentParts | null;
  /** The preferment the baker has. Null to use the target. */
  onHand: PrefermentParts | null;
}

export interface FinalMix {
  /** What the recipe calls for. */
  targetG: number;
  /** What goes in the bowl: the preferment on hand, or the target. */
  prefermentG: number;
  prefermentFlourG: number;
  prefermentWaterG: number;
  /** Flour and water for the bowl when the preferment is exactly the target. */
  formulaFlourG: number;
  formulaWaterG: number;
  /** Flour and water for the bowl with the preferment on hand. Never below 0. */
  flourG: number;
  waterG: number;
  /** Bowl amount minus formula amount: positive adds flour or water, negative takes it away. */
  flourChangeG: number;
  waterChangeG: number;
  /** How much more flour or water the preferment holds than the whole formula allows. */
  excessFlourG: number;
  excessWaterG: number;
}

/**
 * Flour and water for the bowl.
 *
 * The bowl gets the formula's total flour and water minus what the preferment on hand holds, so the total
 * dough keeps its flour, hydration and baker's percentages. With a recipe preferment this is the same as
 * moving the difference (on hand − target) out of the bowl, or back in when there is less than the target.
 * Without one, all of the preferment's flour and water come out of the bowl. Bowl amounts stop at 0, and
 * the excess fields say how much the preferment holds over what the formula allows.
 */
export function finalMix(input: FinalMixInput): FinalMix {
  const totalFlour = nonNegative(input.flourG);
  const totalWater = nonNegative(input.waterG);
  const target = { flourG: nonNegative(input.target?.flourG), waterG: nonNegative(input.target?.waterG) };
  const have = input.onHand ? { flourG: nonNegative(input.onHand.flourG), waterG: nonNegative(input.onHand.waterG) } : target;

  const formulaFlourG = Math.max(0, totalFlour - target.flourG);
  const formulaWaterG = Math.max(0, totalWater - target.waterG);
  const rawFlour = totalFlour - have.flourG;
  const rawWater = totalWater - have.waterG;
  const flourG = Math.max(0, rawFlour);
  const waterG = Math.max(0, rawWater);

  return {
    targetG: target.flourG + target.waterG,
    prefermentG: have.flourG + have.waterG,
    prefermentFlourG: have.flourG,
    prefermentWaterG: have.waterG,
    formulaFlourG,
    formulaWaterG,
    flourG,
    waterG,
    flourChangeG: flourG - formulaFlourG,
    waterChangeG: waterG - formulaWaterG,
    excessFlourG: Math.max(0, -rawFlour),
    excessWaterG: Math.max(0, -rawWater),
  };
}

/** Typical hydration for each kind of preferment. */
export const PREFERMENT_HYDRATION: Record<string, number> = {
  levain: 100,
  starter: 100,
  poolish: 100,
  biga: 60,
  sponge: 65,
  pate_fermentee: 65,
};

// ------------------------------------------------------------------ product mix

/** Local storage key for the baker's own product weights, shared by the Baker panel and the Dough Calculator. */
export const PRODUCT_WEIGHTS_STORAGE_KEY = "dough-product-weights";

export interface DoughProduct {
  key: string;
  weightG: number;
}

export interface ProductCount extends DoughProduct {
  count: number;
}

/** The products from the old Baker app. Weights can be changed and are remembered in the browser. */
export const DOUGH_PRODUCTS: readonly DoughProduct[] = [
  { key: "loaf", weightG: 850 },
  { key: "roll", weightG: 50 },
  { key: "pizza_16in", weightG: 685 },
  { key: "dutch_oven", weightG: 1150 },
  { key: "bagel", weightG: 120 },
];

/** Dough for a mix of products: the sum of count × weight, plus the waste allowance. */
export function productMixTotal(products: readonly ProductCount[], wastePct = 0): number {
  const sum = products.reduce((total, p) => total + Math.floor(nonNegative(p.count)) * nonNegative(p.weightG), 0);
  return sum * (1 + nonNegative(wastePct) / 100);
}

/** Product weights with the baker's own weights in place of the defaults. */
export function withWeightOverrides<T extends DoughProduct>(products: readonly T[], overrides: Record<string, number>): T[] {
  return products.map((p) => {
    const w = overrides[p.key];
    return typeof w === "number" && Number.isFinite(w) && w > 0 ? { ...p, weightG: w } : { ...p };
  });
}
