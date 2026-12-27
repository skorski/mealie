import { describe, expect, test } from "vitest";
import { formatAmount, hasScalableAmount, parseAmount, scaleIngredientText } from "./scale-text";

describe("parseAmount", () => {
  test.each([
    ["2", 2], ["1.5", 1.5], ["1/2", 0.5], ["1 1/2", 1.5], ["½", 0.5], ["1½", 1.5], ["1,000", 1000], ["3 ⁄ 4", 0.75],
  ])("%s", (text, value) => {
    expect(parseAmount(text)).toBeCloseTo(value);
  });
});

describe("formatAmount", () => {
  test.each([
    [0.5, "1/2"], [1.5, "1 1/2"], [0.75, "3/4"], [2 / 3, "2/3"], [0.375, "3/8"], [3, "3"], [0.999, "1"], [28.5, "29"],
  ])("%s", (value, text) => {
    expect(formatAmount(value)).toBe(text);
  });

  test("decimal for metric", () => {
    expect(formatAmount(3.5, true)).toBe("3.5");
    expect(formatAmount(28.5, true)).toBe("29");
  });
});

describe("scaleIngredientText", () => {
  test.each([
    ["4 tablespoons (57g) butter, softened", 2, "8 tablespoons (114g) butter, softened"],
    ["1 cup (213g) light brown sugar, packed", 0.5, "1/2 cup (107g) light brown sugar, packed"],
    ["1 1/2 cups (360 ml) milk", 2, "3 cups (720 ml) milk"],
    ["½ tsp salt", 3, "1 1/2 tsp salt"],
    ["2-3 garlic cloves", 2, "4-6 garlic cloves"],
    ["2 to 3 cups stock", 0.5, "1 to 1 1/2 cups stock"],
    ["3 large eggs", 1.5, "4 1/2 large eggs"],
    ["7 g instant yeast", 0.5, "3.5 g instant yeast"],
    ["500 g flour", 1.5, "750 g flour"],
    ["1 (14 oz) can crushed tomatoes", 2, "2 (14 oz) can crushed tomatoes"],
    ["1 cup plus 2 tablespoons flour", 2, "2 cup plus 4 tablespoons flour"],
    ["1.5 lb ground beef", 2, "3 lb ground beef"],
  ])("%s x %s", (text, scale, expected) => {
    expect(scaleIngredientText(text, scale)).toBe(expected);
  });

  test.each([
    "salt and pepper to taste",
    "For the filling:",
    "Juice of 1 lemon",
    "12-ounce bag chocolate chips",
  ])("leaves %s unchanged", (text) => {
    expect(scaleIngredientText(text, 2)).toBe(text);
  });

  test("scale 1 and bad scales change nothing", () => {
    expect(scaleIngredientText("2 cups flour", 1)).toBe("2 cups flour");
    expect(scaleIngredientText("2 cups flour", 0)).toBe("2 cups flour");
  });
});

test("hasScalableAmount", () => {
  expect(hasScalableAmount("2 cups flour")).toBe(true);
  expect(hasScalableAmount("½ tsp salt")).toBe(true);
  expect(hasScalableAmount("salt to taste")).toBe(false);
  expect(hasScalableAmount(null)).toBe(false);
});
