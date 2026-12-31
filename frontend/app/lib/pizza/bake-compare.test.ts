import { describe, expect, test } from "vitest";
import type { BakeLogOut, BakePhotoOut } from "~/lib/api/types/baking";
import { changedFrom, compareRows, groupByDay, photoTagsIn, startFrom, thumbnails, toggleTag, updateBody } from "./bake-compare";

function bake(id: string, patch: Partial<BakeLogOut> = {}): BakeLogOut {
  return {
    id,
    recipeId: "r1",
    batchId: null,
    pizzaBuildId: null,
    basedOnId: null,
    title: null,
    bakedAt: "2026-12-31T18:00:00",
    ovenTempF: 550,
    bakeMinutes: 9,
    surface: "steel",
    rack: null,
    preheatMinutes: 45,
    formula: { water: 48, oil: 9 },
    process: { cure_hours: 16 },
    experiment: null,
    rating: 4,
    tags: ["crisp"],
    notes: "Good",
    groupId: "g",
    householdId: "h",
    userId: "u",
    userName: "Me",
    isBest: false,
    photos: [],
    createdAt: null,
    updateAt: null,
    ...patch,
  };
}

const photo = (id: string, tag: BakePhotoOut["tag"], position = 0): BakePhotoOut => ({ id, tag, position, url: `/${id}` });

describe("compareRows", () => {
  test("keeps only the settings that differ", () => {
    const rows = compareRows([
      bake("a"),
      bake("b", { process: { cure_hours: 24 } }),
      bake("c", { surface: "stone", process: { cure_hours: 0 } }),
    ]);
    expect(rows).toEqual([
      { key: "surface", values: ["steel", "steel", "stone"] },
      { key: "process:cure_hours", values: [16, 24, 0] },
    ]);
  });

  test("a setting only one bake has counts as a difference", () => {
    const rows = compareRows([bake("a"), bake("b", { rack: "upper-mid" })]);
    expect(rows).toEqual([{ key: "rack", values: [null, "upper-mid"] }]);
  });
});

describe("changedFrom", () => {
  test("lists the settings that moved from the base bake", () => {
    const best = bake("best");
    expect(changedFrom(bake("x", { ovenTempF: 525, formula: { water: 50, oil: 9 } }), best)).toEqual([
      { key: "ovenTempF", value: 525 },
      { key: "formula:water", value: 50 },
    ]);
  });

  test("nothing changed from itself or without a base", () => {
    const best = bake("best");
    expect(changedFrom(best, best)).toEqual([]);
    expect(changedFrom(best, null)).toEqual([]);
  });
});

describe("starting and updating bakes", () => {
  test("a new bake copies the settings but not how it came out", () => {
    const next = startFrom(bake("a", { experiment: "cure 24 h", isBest: true }));
    expect(next).toMatchObject({ recipeId: "r1", ovenTempF: 550, process: { cure_hours: 16 }, tags: [] });
    expect(next).not.toHaveProperty("rating");
    expect(next).not.toHaveProperty("notes");
    expect(startFrom(null)).toEqual({ tags: [] });
  });

  test("an update sends every field, with the patch on top", () => {
    const body = updateBody(bake("a"), { rating: 5 });
    expect(body).toMatchObject({ recipeId: "r1", notes: "Good", tags: ["crisp"], rating: 5, bakedAt: "2026-12-31T18:00:00" });
    expect(body).not.toHaveProperty("id");
    expect(body).not.toHaveProperty("photos");
  });
});

describe("photos", () => {
  test("lines up only the tags that some bake has", () => {
    const bakes = [bake("a", { photos: [photo("1", "slice")] }), bake("b", { photos: [photo("2", "underside"), photo("3", "top")] })];
    expect(photoTagsIn(bakes)).toEqual(["top", "underside", "slice"]);
  });

  test("thumbnails show the underside first", () => {
    const b = bake("a", { photos: [photo("1", "top"), photo("2", "slice"), photo("3", "underside"), photo("4", "crumb")] });
    expect(thumbnails(b).map(p => p.id)).toEqual(["3", "1", "4"]);
  });
});

describe("groupByDay and toggleTag", () => {
  test("groups bakes by day, keeping the newest first", () => {
    const days = groupByDay([
      bake("a", { bakedAt: "2026-12-31T19:00:00" }),
      bake("b", { bakedAt: "2026-12-31T18:00:00" }),
      bake("c", { bakedAt: "2026-12-24T18:00:00" }),
    ]);
    expect(days.map(d => [d.day, d.bakes.map(b => b.id)])).toEqual([["2026-12-31", ["a", "b"]], ["2026-12-24", ["c"]]]);
  });

  test("toggles a tag on and off", () => {
    expect(toggleTag(["crisp"], "chewy")).toEqual(["crisp", "chewy"]);
    expect(toggleTag(["crisp", "chewy"], "crisp")).toEqual(["chewy"]);
  });
});
