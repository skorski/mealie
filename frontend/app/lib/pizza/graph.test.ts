import { describe, expect, test } from "vitest";
import { labelLines } from "./graph";

describe("labelLines", () => {
  test("keeps a short name on one line", () => {
    expect(labelLines("hot honey")).toEqual(["hot honey"]);
  });

  test("splits a long name at the space nearest the middle", () => {
    expect(labelLines("crushed tomatoes")).toEqual(["crushed", "tomatoes"]);
    expect(labelLines("low-moisture mozzarella cheese")).toEqual(["low-moisture", "mozzarella cheese"]);
  });

  test("shortens a long name with no space", () => {
    expect(labelLines("stracciatelladibufala")).toEqual(["stracciatelladibu…"]);
  });
});
