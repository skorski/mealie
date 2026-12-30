import { describe, expect, test } from "vitest";
import { bakerScaleFactor, countForScale, recipeItemSize, sameScale } from "./scale";

describe("recipeItemSize", () => {
  test("splits the dough over the written yield", () => {
    expect(recipeItemSize(1000, 8, 140)).toEqual({ count: 8, weightG: 125 });
  });

  test("uses the shape weight for the count when the yield has no number", () => {
    // a bagel shape weighs 140 g; 1000 g of dough makes 7 of them, not 1 piece of 140 g
    expect(recipeItemSize(1000, 0, 140)).toEqual({ count: 7, weightG: 142.9 });
  });

  test("makes one piece when nothing else is known", () => {
    expect(recipeItemSize(850, null, null)).toEqual({ count: 1, weightG: 850 });
  });

  test("starts the panel at scale 1", () => {
    for (const [dough, yieldQty, piece] of [[1000, 0, 140], [933, 12, null], [1475, 0, 50]] as const) {
      const size = recipeItemSize(dough, yieldQty, piece);
      expect(sameScale(bakerScaleFactor(size.count * size.weightG, dough), 1)).toBe(true);
    }
  });
});

describe("bakerScaleFactor", () => {
  test("is the ratio of the new dough weight to the written one", () => {
    expect(bakerScaleFactor(1500, 1000)).toBe(1.5);
    expect(bakerScaleFactor(333, 1000)).toBe(0.333);
  });

  test("is 1 when there is no base weight", () => {
    expect(bakerScaleFactor(500, 0)).toBe(1);
    expect(bakerScaleFactor(500, null)).toBe(1);
    expect(bakerScaleFactor(0, 1000)).toBe(1);
  });
});

describe("sameScale", () => {
  test("ignores rounding of piece weights", () => {
    expect(sameScale(1.0004, 1)).toBe(true);
    expect(sameScale(1.02, 1)).toBe(false);
  });
});

describe("countForScale", () => {
  test("gives a whole count or null", () => {
    expect(countForScale(8, 1.5)).toBe(12);
    expect(countForScale(8, 1.3)).toBeNull();
    expect(countForScale(2, 0.25)).toBeNull();
  });
});
