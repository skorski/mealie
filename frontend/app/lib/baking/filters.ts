// Bread page filters (PRD 3.1). All filters combine, and all live in the URL.
import type { BakingRecipeOut } from "~/lib/api/types/baking";

export const ENRICHMENTS = ["lean", "light", "moderate", "rich"] as const;
export const FLOURS = ["bread", "all_purpose", "00", "whole_wheat", "rye", "spelt", "semolina"] as const;
export const LEAVENINGS = ["commercial_yeast", "sourdough", "hybrid", "none"] as const;
export const PREFERMENTS = ["none", "levain", "poolish", "biga", "sponge", "pate_fermentee", "tangzhong"] as const;
export const SHAPES = ["loaf", "braid", "roll", "bun", "bagel", "flatbread", "pan"] as const;
export const TIMES = ["under_4h", "same_day", "overnight"] as const;
export const STATUSES = ["ready", "needs_review"] as const;
export const SOURCES = ["king_arthur", "fresh_loaf", "baker_app", "own", "other"] as const;
export const SHELF_ORDER = ["crusty_lean", "wet_open", "stiff_chewy", "soft_everyday", "sweet_rich", "whole_grain"] as const;
export const SORTS = ["name", "hydration", "enrichment", "time", "last_baked"] as const;

export const HYDRATION_RANGE: [number, number] = [45, 90];

export type SortKey = (typeof SORTS)[number];

export interface BreadFilters {
  enrichment: string[];
  flour: string[];
  minWholeGrain: number;
  hydration: [number, number];
  leavening: string[];
  preferment: string[];
  shape: string[];
  egg: boolean;
  dairy: boolean;
  time: string[];
  source: string[];
  status: string[];
  tags: string[];
  categories: string[];
  minRating: number;
  search: string;
}

export function emptyFilters(): BreadFilters {
  return {
    enrichment: [],
    flour: [],
    minWholeGrain: 0,
    hydration: [...HYDRATION_RANGE],
    leavening: [],
    preferment: [],
    shape: [],
    egg: false,
    dairy: false,
    time: [],
    source: [],
    status: [],
    tags: [],
    categories: [],
    minRating: 0,
    search: "",
  };
}

export function activeFilterCount(f: BreadFilters): number {
  const lists = [f.enrichment, f.flour, f.leavening, f.preferment, f.shape, f.time, f.source, f.status, f.tags, f.categories];
  return (
    lists.filter(l => l.length).length
    + Number(f.minWholeGrain > 0)
    + Number(f.hydration[0] !== HYDRATION_RANGE[0] || f.hydration[1] !== HYDRATION_RANGE[1])
    + Number(f.egg)
    + Number(f.dairy)
    + Number(f.minRating > 0)
  );
}

export function timeBucket(minutes: number | null): string | null {
  if (!minutes) {
    return null;
  }
  if (minutes < 240) {
    return "under_4h";
  }
  return minutes <= 16 * 60 ? "same_day" : "overnight";
}

function hasAny(selected: string[], value: string | null | undefined): boolean {
  return !selected.length || (!!value && selected.includes(value));
}

export function matches(item: BakingRecipeOut, f: BreadFilters): boolean {
  const p = item.profile;
  const r = item.recipe;
  if (f.search) {
    const needle = f.search.toLowerCase();
    if (!`${r.name} ${r.description ?? ""}`.toLowerCase().includes(needle)) {
      return false;
    }
  }
  if (!hasAny(f.enrichment, p.enrichmentLevel)) return false;
  if (f.flour.length && !f.flour.some(cls => (p.flourMix[cls] ?? 0) > 0)) return false;
  if (f.minWholeGrain > 0 && (p.wholeGrainPct ?? 0) < f.minWholeGrain) return false;
  const hydration = p.hydrationEffective ?? 0;
  const [low, high] = f.hydration;
  if (low > HYDRATION_RANGE[0] && hydration < low) return false;
  if (high < HYDRATION_RANGE[1] && hydration > high) return false;
  if (!hasAny(f.leavening, p.leavening)) return false;
  if (!hasAny(f.preferment, p.prefermentKind ?? "none")) return false;
  if (!hasAny(f.shape, p.shapeFamily)) return false;
  if (f.egg && !((p.eggPct ?? 0) > 0)) return false;
  if (f.dairy && !((p.dairyPct ?? 0) > 0)) return false;
  if (!hasAny(f.time, timeBucket(p.totalMinutes))) return false;
  if (!hasAny(f.source, p.sourceKey ?? "own")) return false;
  if (!hasAny(f.status, p.status)) return false;
  if (f.tags.length && !f.tags.some(t => r.tags.includes(t))) return false;
  if (f.categories.length && !f.categories.some(c => r.categories.includes(c))) return false;
  if (f.minRating > 0 && (r.rating ?? 0) < f.minRating) return false;
  return true;
}

const ENRICHMENT_RANK: Record<string, number> = { lean: 0, light: 1, moderate: 2, rich: 3 };

export function sortItems(items: BakingRecipeOut[], sort: SortKey): BakingRecipeOut[] {
  const byName = (a: BakingRecipeOut, b: BakingRecipeOut) => a.recipe.name.localeCompare(b.recipe.name);
  const keyed: Record<SortKey, (a: BakingRecipeOut, b: BakingRecipeOut) => number> = {
    name: byName,
    hydration: (a, b) => (b.profile.hydrationEffective ?? 0) - (a.profile.hydrationEffective ?? 0) || byName(a, b),
    enrichment: (a, b) =>
      (ENRICHMENT_RANK[b.profile.enrichmentLevel ?? ""] ?? -1) - (ENRICHMENT_RANK[a.profile.enrichmentLevel ?? ""] ?? -1)
      || (b.profile.fatPct ?? 0) + (b.profile.sugarPct ?? 0) - (a.profile.fatPct ?? 0) - (a.profile.sugarPct ?? 0),
    time: (a, b) => (a.profile.totalMinutes ?? Infinity) - (b.profile.totalMinutes ?? Infinity) || byName(a, b),
    last_baked: (a, b) => (b.recipe.lastMade ?? "").localeCompare(a.recipe.lastMade ?? "") || byName(a, b),
  };
  return [...items].sort(keyed[sort]);
}

export function groupByShelf(items: BakingRecipeOut[]): { shelf: string; items: BakingRecipeOut[] }[] {
  return SHELF_ORDER.map(shelf => ({ shelf, items: items.filter(i => i.profile.shelf === shelf) })).filter(s => s.items.length);
}

type Query = Record<string, string | null | (string | null)[] | undefined>;

function list(q: Query, key: string): string[] {
  const raw = q[key];
  const text = Array.isArray(raw) ? raw.join(",") : raw ?? "";
  return text.split(",").map(s => s.trim()).filter(Boolean);
}

function num(q: Query, key: string, fallback: number): number {
  const raw = q[key];
  const value = Number(Array.isArray(raw) ? raw[0] : raw);
  return Number.isFinite(value) && raw !== undefined && raw !== null && raw !== "" ? value : fallback;
}

export function filtersFromQuery(q: Query): BreadFilters {
  const f = emptyFilters();
  f.enrichment = list(q, "enrichment");
  f.flour = list(q, "flour");
  f.minWholeGrain = num(q, "wholeGrain", 0);
  f.hydration = [num(q, "hydrationMin", HYDRATION_RANGE[0]), num(q, "hydrationMax", HYDRATION_RANGE[1])];
  f.leavening = list(q, "leavening");
  f.preferment = list(q, "preferment");
  f.shape = list(q, "shape");
  f.egg = q.egg === "1";
  f.dairy = q.dairy === "1";
  f.time = list(q, "time");
  f.source = list(q, "source");
  f.status = list(q, "status");
  f.tags = list(q, "tags");
  f.categories = list(q, "categories");
  f.minRating = num(q, "rating", 0);
  f.search = typeof q.q === "string" ? q.q : "";
  return f;
}

export function filtersToQuery(f: BreadFilters): Record<string, string> {
  const q: Record<string, string> = {};
  const put = (key: string, values: string[]) => {
    if (values.length) q[key] = values.join(",");
  };
  put("enrichment", f.enrichment);
  put("flour", f.flour);
  if (f.minWholeGrain > 0) q.wholeGrain = String(f.minWholeGrain);
  if (f.hydration[0] !== HYDRATION_RANGE[0]) q.hydrationMin = String(f.hydration[0]);
  if (f.hydration[1] !== HYDRATION_RANGE[1]) q.hydrationMax = String(f.hydration[1]);
  put("leavening", f.leavening);
  put("preferment", f.preferment);
  put("shape", f.shape);
  if (f.egg) q.egg = "1";
  if (f.dairy) q.dairy = "1";
  put("time", f.time);
  put("source", f.source);
  put("status", f.status);
  put("tags", f.tags);
  put("categories", f.categories);
  if (f.minRating > 0) q.rating = String(f.minRating);
  if (f.search) q.q = f.search;
  return q;
}
