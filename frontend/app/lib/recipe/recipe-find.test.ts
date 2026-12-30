import { describe, expect, test } from "vitest";
import { emptyFilters, filtersToQuery, nextOpenDinner, queryToFilters, upcomingDays } from "./recipe-find";

describe("find filters in the URL", () => {
  test("round trip keeps every filter", () => {
    const filters = emptyFilters();
    filters.facets.cuisine = ["italian", "mexican"];
    filters.facets.kind = ["main/pasta"];
    filters.flags.liked = true;
    filters.flags.includePassed = true;
    filters.q = "  lasagna ";
    filters.sort = "random";
    filters.seed = 42;

    const query = filtersToQuery(filters);
    expect(query).toEqual({
      q: "lasagna",
      cuisine: "italian,mexican",
      kind: "main/pasta",
      liked: "1",
      includePassed: "1",
      sort: "random",
      seed: "42",
    });
    expect(queryToFilters(query)).toEqual({ ...filters, q: "lasagna" });
  });

  test("defaults give an empty query", () => {
    expect(filtersToQuery(emptyFilters())).toEqual({});
    expect(queryToFilters({})).toEqual(emptyFilters());
  });

  test("bad values fall back to the defaults, and repeated values merge", () => {
    const filters = queryToFilters({ sort: "oldest", seed: "-3", source: ["a.com", "b.com,a.com", null], quick: "yes" });
    expect(filters.sort).toBe("best");
    expect(filters.seed).toBe(0);
    expect(filters.facets.source).toEqual(["a.com", "b.com"]);
    expect(filters.flags.quick).toBe(false);
  });

  test("a seed without random sort is ignored", () => {
    expect(queryToFilters({ seed: "9" }).seed).toBe(0);
  });
});

describe("next open dinner", () => {
  const today = new Date(2026, 11, 30, 18, 45);

  test("today is used when it has no dinner", () => {
    expect(nextOpenDinner(today, [])).toBe("2026-12-30");
  });

  test("days with a dinner are skipped, across the end of the year", () => {
    expect(nextOpenDinner(today, ["2026-12-30", "2026-12-31"])).toBe("2027-01-01");
  });

  test("when all days have a dinner, the day after the horizon is used", () => {
    const taken = upcomingDays(today, 3, []).map(d => d.date);
    expect(nextOpenDinner(today, taken, 3)).toBe("2027-01-02");
  });

  test("upcoming days mark the taken days", () => {
    expect(upcomingDays(today, 3, ["2026-12-31"])).toEqual([
      { date: "2026-12-30", taken: false },
      { date: "2026-12-31", taken: true },
      { date: "2027-01-01", taken: false },
    ]);
  });
});
