import { describe, expect, test } from "vitest";
import {
  DOUGH_PRODUCTS,
  finalMix,
  prefermentFromFlourPct,
  productMixTotal,
  splitPreferment,
  withWeightOverrides,
} from "./preferment";

// A formula with 1000 g flour and 700 g water in total, 200 g of it a 100% hydration levain.
const levainRecipe = { flourG: 1000, waterG: 700, target: splitPreferment(200, 100) };

describe("splitPreferment", () => {
  test("splits by hydration", () => {
    expect(splitPreferment(200, 100)).toEqual({ flourG: 100, waterG: 100 });
    const stiff = splitPreferment(160, 60);
    expect(stiff.flourG).toBeCloseTo(100, 9);
    expect(stiff.waterG).toBeCloseTo(60, 9);
  });

  test("a share of the flour prefermented gives the target", () => {
    const poolish = prefermentFromFlourPct(500, 30, 100);
    expect(poolish).toEqual({ flourG: 150, waterG: 150 });
  });
});

describe("finalMix", () => {
  test("no preferment on hand uses the target and changes nothing", () => {
    const mix = finalMix({ ...levainRecipe, onHand: null });
    expect(mix).toMatchObject({ targetG: 200, prefermentG: 200, flourG: 900, waterG: 600, flourChangeG: 0, waterChangeG: 0 });
  });

  test("less than the target adds the difference to the bowl", () => {
    const mix = finalMix({ ...levainRecipe, onHand: splitPreferment(150, 100) });
    expect(mix.prefermentG).toBe(150);
    expect(mix.flourG).toBeCloseTo(925, 9);
    expect(mix.waterG).toBeCloseTo(625, 9);
    expect(mix.flourChangeG).toBeCloseTo(25, 9);
    expect(mix.waterChangeG).toBeCloseTo(25, 9);
  });

  test("more than the target takes the difference out of the bowl", () => {
    const mix = finalMix({ ...levainRecipe, onHand: splitPreferment(250, 100) });
    expect(mix.flourChangeG).toBeCloseTo(-25, 9);
    expect(mix.waterChangeG).toBeCloseTo(-25, 9);
    // the whole dough keeps its flour and water
    expect(mix.flourG + mix.prefermentFlourG).toBeCloseTo(1000, 9);
    expect(mix.waterG + mix.prefermentWaterG).toBeCloseTo(700, 9);
  });

  test("a stiffer preferment than the target keeps the total hydration", () => {
    const mix = finalMix({ ...levainRecipe, onHand: splitPreferment(160, 60) });
    expect(mix.flourChangeG).toBeCloseTo(0, 9);
    expect(mix.waterChangeG).toBeCloseTo(40, 9);
  });

  test("without a recipe preferment, its flour and water come out of the bowl", () => {
    const mix = finalMix({ flourG: 500, waterG: 325, target: null, onHand: splitPreferment(160, 60) });
    expect(mix.targetG).toBe(0);
    expect(mix.formulaFlourG).toBe(500);
    expect(mix.flourG).toBeCloseTo(400, 9);
    expect(mix.waterG).toBeCloseTo(265, 9);
  });

  test("a preferment larger than the formula stops at 0 and reports the excess", () => {
    const mix = finalMix({ flourG: 100, waterG: 20, target: null, onHand: splitPreferment(200, 100) });
    expect(mix.flourG).toBe(0);
    expect(mix.waterG).toBe(0);
    expect(mix.excessFlourG).toBe(0);
    expect(mix.excessWaterG).toBeCloseTo(80, 9);
  });
});

describe("product mix", () => {
  test("adds up count × weight with the allowance", () => {
    const [loaf, roll, pizza] = DOUGH_PRODUCTS;
    const mix = [{ ...loaf!, count: 2 }, { ...roll!, count: 6 }, { ...pizza!, count: 1 }, { key: "x", weightG: 100, count: -3 }];
    expect(productMixTotal(mix)).toBe(2685);
    expect(productMixTotal(mix, 2)).toBeCloseTo(2738.7, 9);
  });

  test("uses the baker's own weights", () => {
    const products = withWeightOverrides(DOUGH_PRODUCTS, { bagel: 110, roll: 0 });
    expect(products.find(p => p.key === "bagel")!.weightG).toBe(110);
    expect(products.find(p => p.key === "roll")!.weightG).toBe(50);
  });
});
