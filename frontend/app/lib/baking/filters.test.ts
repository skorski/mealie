import { describe, expect, test } from "vitest";
import library from "../../../../tests/data/baking/test-library.json";
import type { BakingRecipeOut } from "~/lib/api/types/baking";
import { emptyFilters, filtersFromQuery, filtersToQuery, groupByShelf, matches, sortItems, timeBucket } from "./filters";

function bread(key: string, profile: Record<string, unknown>, recipe: Record<string, unknown> = {}): BakingRecipeOut {
  return {
    recipe: { id: key, slug: key, name: key, tags: [], categories: [], recipeYieldQuantity: 1, ...recipe },
    profile: { flourMix: { bread: 100 }, reviewReasons: [], ...profile },
  } as unknown as BakingRecipeOut;
}

const breads = Object.entries(library.breads).map(([key, value]) =>
  bread(key, {
    enrichmentLevel: value.expected.enrichment,
    hydrationEffective: value.expected.hydrationEffective,
    fatPct: value.expected.fatPct,
    sugarPct: value.expected.sugarPct,
  }),
);

describe("bread filters", () => {
  test("moderate enrichment shows the five moderate breads and nothing else", () => {
    const filters = { ...emptyFilters(), enrichment: ["moderate"] };
    const keys = breads.filter(b => matches(b, filters)).map(b => b.recipe.slug).sort();
    expect(keys).toEqual(["challah", "cinnamon_roll", "hamburger_bun", "milk_bread", "parker_house"]);
  });

  test("filters combine", () => {
    const items = [
      bread("a", { enrichmentLevel: "lean", hydrationEffective: 78, leavening: "sourdough", prefermentKind: "levain", sourceKey: "fresh_loaf", totalMinutes: 1500 }),
      bread("b", { enrichmentLevel: "lean", hydrationEffective: 66, leavening: "commercial_yeast", eggPct: 0, sourceKey: "own", totalMinutes: 180, status: "needs_review" }),
      bread("c", { enrichmentLevel: "rich", hydrationEffective: 54, eggPct: 30, dairyPct: 20, flourMix: { bread: 70, whole_wheat: 30 }, wholeGrainPct: 30 }, { rating: 5, tags: ["Holiday"] }),
    ];
    const pick = (f: Partial<ReturnType<typeof emptyFilters>>) =>
      items.filter(i => matches(i, { ...emptyFilters(), ...f })).map(i => i.recipe.slug);
    expect(pick({ hydration: [70, 90] })).toEqual(["a"]);
    expect(pick({ preferment: ["none"] })).toEqual(["b", "c"]);
    expect(pick({ time: ["overnight"] })).toEqual(["a"]);
    expect(pick({ egg: true, dairy: true, flour: ["whole_wheat"], minWholeGrain: 25 })).toEqual(["c"]);
    expect(pick({ source: ["own"] })).toEqual(["b", "c"]);
    expect(pick({ status: ["needs_review"] })).toEqual(["b"]);
    expect(pick({ minRating: 4, tags: ["Holiday"] })).toEqual(["c"]);
    expect(pick({ enrichment: ["lean"], leavening: ["sourdough"] })).toEqual(["a"]);
  });

  test("filters survive the URL", () => {
    const filters = {
      ...emptyFilters(),
      enrichment: ["moderate", "rich"],
      hydration: [60, 80] as [number, number],
      egg: true,
      time: ["same_day"],
      status: ["needs_review"],
      search: "roll",
    };
    expect(filtersFromQuery(filtersToQuery(filters))).toEqual(filters);
    expect(filtersToQuery(emptyFilters())).toEqual({});
  });

  test("shelves keep display order and hide empty ones", () => {
    const items = [
      bread("rich", { shelf: "sweet_rich" }),
      bread("lean", { shelf: "crusty_lean" }),
      bread("wet", { shelf: "wet_open" }),
    ];
    expect(groupByShelf(items).map(s => s.shelf)).toEqual(["crusty_lean", "wet_open", "sweet_rich"]);
  });

  test("sort by hydration and time", () => {
    const items = [bread("a", { hydrationEffective: 60, totalMinutes: 300 }), bread("b", { hydrationEffective: 75 }), bread("c", { hydrationEffective: 70, totalMinutes: 90 })];
    expect(sortItems(items, "hydration").map(i => i.recipe.slug)).toEqual(["b", "c", "a"]);
    expect(sortItems(items, "time").map(i => i.recipe.slug)).toEqual(["c", "a", "b"]);
  });

  test("time buckets", () => {
    expect(timeBucket(null)).toBeNull();
    expect(timeBucket(200)).toBe("under_4h");
    expect(timeBucket(600)).toBe("same_day");
    expect(timeBucket(1200)).toBe("overnight");
  });
});
