import { describe, expect, test } from "vitest";
import { formatGrams, formatScaling, keywordsOf, modernistBlocks } from "./modernist";

describe("modernistBlocks", () => {
  const ingredients = [
    { referenceId: "flour", keywords: keywordsOf("all-purpose flour") },
    { referenceId: "powder", keywords: keywordsOf("baking powder") },
    { referenceId: "eggs", keywords: keywordsOf("large eggs") },
    { referenceId: "sugar", keywords: keywordsOf("sugar") },
    { referenceId: "anise", keywords: keywordsOf("anise extract") },
  ];

  test("puts each ingredient on the first step that uses it", () => {
    const steps = [
      { text: "Beat the egg and sugar until pale.", references: [] },
      { text: "Whisk the flour with the baking powder, then fold in.", references: [] },
      { text: "Bake in the iron for 45 seconds.", references: ["anise"] },
    ];
    expect(modernistBlocks(ingredients, steps)).toEqual([
      { step: 0, ingredients: ["eggs", "sugar"] },
      { step: 1, ingredients: ["flour", "powder"] },
      { step: 2, ingredients: ["anise"] },
    ]);
  });

  test("prefers the step that names more of the ingredient", () => {
    const sugars = [
      { referenceId: "granulated", keywords: keywordsOf("granulated sugar") },
      { referenceId: "powdered", keywords: keywordsOf("powdered sugar") },
    ];
    const steps = [
      { text: "Beat the eggs and sugar.", references: [] },
      { text: "Dust with powdered sugar.", references: [] },
    ];
    expect(modernistBlocks(sugars, steps).map(b => b.ingredients)).toEqual([["granulated"], ["powdered"]]);
  });

  test("keeps an unnamed ingredient with the one before it", () => {
    const steps = [
      { text: "Mix everything.", references: [] },
      { text: "Add the eggs.", references: [] },
    ];
    const blocks = modernistBlocks(ingredients, steps);
    expect(blocks[0]!.ingredients).toEqual(["flour", "powder"]);
    expect(blocks[1]!.ingredients).toEqual(["eggs", "sugar", "anise"]);
  });

  test("a recipe without steps is one block", () => {
    expect(modernistBlocks(ingredients.slice(0, 2), [])).toEqual([{ step: -1, ingredients: ["flour", "powder"] }]);
  });
});

test("keywords skip measures and generic words", () => {
  expect(keywordsOf("2 large eggs, room temperature", null)).toEqual(["eggs"]);
});

test("formats grams and scaling like the book", () => {
  expect([formatGrams(0.05), formatGrams(4.26), formatGrams(1250)]).toEqual(["< 0.1 g", "4.3 g", "1,250 g"]);
  expect([formatScaling(0.04), formatScaling(2.46), formatScaling(100)]).toEqual(["< 0.1%", "2.5%", "100%"]);
});
