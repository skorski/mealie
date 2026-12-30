import type { FindQuery, FindSort } from "~/lib/api/types/insights";

export const FIND_FACETS = ["cuisine", "family", "kind", "mainIngredient", "source"] as const;
export type FindFacet = (typeof FIND_FACETS)[number];

export const FIND_FLAGS = ["liked", "untried", "quick", "vegetarian", "includePassed"] as const;
export type FindFlag = (typeof FIND_FLAGS)[number];

const SORTS: FindSort[] = ["best", "newest", "quick", "name", "random"];

export interface FindFilters {
  facets: Record<FindFacet, string[]>;
  flags: Record<FindFlag, boolean>;
  q: string;
  sort: FindSort;
  seed: number;
}

export type RouteQuery = Record<string, string | null | (string | null)[] | undefined>;

export function emptyFilters(): FindFilters {
  return {
    facets: { cuisine: [], family: [], kind: [], mainIngredient: [], source: [] },
    flags: { liked: false, untried: false, quick: false, vegetarian: false, includePassed: false },
    q: "",
    sort: "best",
    seed: 0,
  };
}

function values(value: RouteQuery[string]): string[] {
  const list = Array.isArray(value) ? value : value ? [value] : [];
  const seen = new Set<string>();
  for (const item of list) {
    for (const part of (item ?? "").split(",")) {
      if (part.trim()) {
        seen.add(part.trim());
      }
    }
  }
  return [...seen];
}

function first(value: RouteQuery[string]): string {
  return values(value)[0] ?? "";
}

/** Read the filters from the URL query. Unknown or bad values fall back to the defaults. */
export function queryToFilters(query: RouteQuery): FindFilters {
  const filters = emptyFilters();
  for (const facet of FIND_FACETS) {
    filters.facets[facet] = values(query[facet]);
  }
  for (const flag of FIND_FLAGS) {
    filters.flags[flag] = ["1", "true"].includes(first(query[flag]));
  }
  filters.q = (Array.isArray(query.q) ? query.q[0] : query.q)?.trim() ?? "";
  const sort = first(query.sort) as FindSort;
  filters.sort = SORTS.includes(sort) ? sort : "best";
  const seed = Number.parseInt(first(query.seed), 10);
  filters.seed = filters.sort === "random" && Number.isFinite(seed) && seed >= 0 ? seed : 0;
  return filters;
}

/** Write the filters to a URL query. Facet values join with commas, and defaults are left out. */
export function filtersToQuery(filters: FindFilters): Record<string, string> {
  const query: Record<string, string> = {};
  if (filters.q.trim()) {
    query.q = filters.q.trim();
  }
  for (const facet of FIND_FACETS) {
    if (filters.facets[facet].length) {
      query[facet] = filters.facets[facet].join(",");
    }
  }
  for (const flag of FIND_FLAGS) {
    if (filters.flags[flag]) {
      query[flag] = "1";
    }
  }
  if (filters.sort !== "best") {
    query.sort = filters.sort;
  }
  if (filters.sort === "random") {
    query.seed = String(filters.seed);
  }
  return query;
}

/** The request for the find endpoint. */
export function filtersToRequest(filters: FindFilters, page: number, perPage: number): FindQuery {
  return {
    ...filters.facets,
    ...filters.flags,
    q: filters.q.trim(),
    sort: filters.sort,
    seed: filters.seed,
    page,
    perPage,
  };
}

/** A date as yyyy-MM-dd in local time, the format of meal plan dates. */
export function isoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export interface PlanDay {
  date: string;
  taken: boolean;
}

/** The days from today, each with a flag that tells if it has a dinner. */
export function upcomingDays(today: Date, count: number, taken: Iterable<string>): PlanDay[] {
  const takenDates = new Set(taken);
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Array.from({ length: count }, (_, offset) => {
    const day = new Date(start.getFullYear(), start.getMonth(), start.getDate() + offset);
    const date = isoDate(day);
    return { date, taken: takenDates.has(date) };
  });
}

/** The first day from today that has no dinner. If all days have a dinner, the day after the last. */
export function nextOpenDinner(today: Date, taken: Iterable<string>, horizon = 14): string {
  const free = upcomingDays(today, horizon, taken).find(day => !day.taken);
  return free?.date ?? isoDate(new Date(today.getFullYear(), today.getMonth(), today.getDate() + horizon));
}
