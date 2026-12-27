/** Scaling between the Baker panel (grams of dough) and the recipe page (one scale factor). */

/** Two scales closer than this are the same. Piece weights are rounded to 0.1 g, so exact equality is rare. */
export const SCALE_TOLERANCE = 0.005;

export interface ItemSize {
  count: number;
  weightG: number;
}

/**
 * The pieces that the recipe as written makes. The count and weight always multiply to the dough weight,
 * so the panel starts at scale 1. A shape weight (a typical bagel) only sets the count when the yield has none.
 */
export function recipeItemSize(doughG: number, yieldQuantity: number | null | undefined, pieceG: number | null | undefined): ItemSize {
  if (!(doughG > 0)) {
    return { count: Math.max(1, Math.round(yieldQuantity || 1)), weightG: pieceG || 0 };
  }
  let count = yieldQuantity && yieldQuantity > 0 ? yieldQuantity : 1;
  if (!(yieldQuantity && yieldQuantity > 0) && pieceG && pieceG > 0) {
    count = Math.max(1, Math.round(doughG / pieceG));
  }
  return { count, weightG: Math.round((doughG / count) * 10) / 10 };
}

/** The page scale for a dough weight. 1 when there is no base weight to compare with. */
export function bakerScaleFactor(doughG: number, baseDoughG: number | null | undefined): number {
  if (!baseDoughG || baseDoughG <= 0 || !(doughG > 0)) {
    return 1;
  }
  return Math.round((doughG / baseDoughG) * 1000) / 1000;
}

export function sameScale(a: number, b: number): boolean {
  return Math.abs(a - b) <= SCALE_TOLERANCE * Math.max(1, Math.abs(b));
}

/** A whole piece count for a scale, or null when the scale does not give whole pieces. */
export function countForScale(count: number, scale: number): number | null {
  const next = count * scale;
  const whole = Math.round(next);
  return whole >= 1 && Math.abs(next - whole) < 1e-6 ? whole : null;
}
