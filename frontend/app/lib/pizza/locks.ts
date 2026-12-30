import type { PizzaComponentRef, PizzaPlacement, PizzaSlot, PizzaSuggestionOut } from "~/lib/api/types/pizza";

export type BuilderSlot = "style" | "accent" | PizzaSlot;
export const BUILDER_SLOTS: BuilderSlot[] = ["style", "sauce", "cheese", "accent", "topping", "finish"];
export const MAX_TOPPINGS = 6;
export const PLACEMENTS: PizzaPlacement[] = ["under", "mixed", "dollops", "after"];

export interface Locks {
  styleId: string | null;
  sauceId: string | null;
  cheeseId: string | null;
  noCheese: boolean;
  /** A second cheese, under, mixed with or on top of the main one. */
  accentId: string | null;
  /** Where the accent cheese goes; empty uses the cheese's own placement. */
  accentPlacement: PizzaPlacement | null;
  noAccent: boolean;
  toppingIds: string[];
  finishId: string | null;
}

export interface Controls {
  wildcards: boolean;
  onHand: boolean;
  vegetarian: boolean;
  excludeFoodIds: string[];
}

export const VEGETARIAN_EXCLUDES = ["meat", "fish"];

export function emptyLocks(): Locks {
  return {
    styleId: null,
    sauceId: null,
    cheeseId: null,
    noCheese: false,
    accentId: null,
    accentPlacement: null,
    noAccent: false,
    toppingIds: [],
    finishId: null,
  };
}

export function emptyControls(): Controls {
  return { wildcards: true, onHand: false, vegetarian: false, excludeFoodIds: [] };
}

export function lockCount(locks: Locks): number {
  return (
    (locks.styleId ? 1 : 0)
    + (locks.sauceId ? 1 : 0)
    + (locks.cheeseId || locks.noCheese ? 1 : 0)
    + (locks.accentId || locks.noAccent ? 1 : 0)
    + locks.toppingIds.length
    + (locks.finishId ? 1 : 0)
  );
}

/** Locked component ids in pizza order: sauce, cheese, accent cheese, toppings, finish. */
export function partIds(locks: Locks): string[] {
  return [locks.sauceId, locks.cheeseId, locks.accentId, ...locks.toppingIds, locks.finishId].filter(
    (id): id is string => !!id,
  );
}

export function isLocked(locks: Locks, slot: BuilderSlot, id: string): boolean {
  switch (slot) {
    case "style":
      return locks.styleId === id;
    case "sauce":
      return locks.sauceId === id;
    case "cheese":
      return locks.cheeseId === id;
    case "accent":
      return locks.accentId === id;
    case "topping":
      return locks.toppingIds.includes(id);
    case "finish":
      return locks.finishId === id;
  }
}

/**
 * Tap to lock, tap again to open. A slot holds one part, except toppings, which hold up to `maxToppings`.
 * Locking a cheese clears "no cheese"; the main and the accent cheese are never the same. Returns a new object.
 */
export function toggle(locks: Locks, slot: BuilderSlot, id: string, maxToppings = MAX_TOPPINGS): Locks {
  const next: Locks = { ...locks, toppingIds: [...locks.toppingIds] };
  const locked = isLocked(locks, slot, id);
  switch (slot) {
    case "style":
      next.styleId = locked ? null : id;
      break;
    case "sauce":
      next.sauceId = locked ? null : id;
      break;
    case "cheese":
      next.cheeseId = locked ? null : id;
      next.noCheese = false;
      if (next.cheeseId && next.accentId === next.cheeseId) {
        next.accentId = null;
        next.accentPlacement = null;
      }
      break;
    case "accent":
      next.accentId = locked ? null : id;
      next.accentPlacement = null;
      next.noAccent = false;
      if (next.accentId) {
        next.noCheese = false;
        if (next.cheeseId === next.accentId) {
          next.cheeseId = null;
        }
      }
      break;
    case "topping":
      if (locked) {
        next.toppingIds = next.toppingIds.filter(t => t !== id);
      }
      else if (next.toppingIds.length < Math.min(maxToppings, MAX_TOPPINGS)) {
        next.toppingIds.push(id);
      }
      break;
    case "finish":
      next.finishId = locked ? null : id;
      break;
  }
  return next;
}

/** "No cheese" leaves out the accent cheese too. */
export function toggleNoCheese(locks: Locks): Locks {
  const noCheese = !locks.noCheese;
  return noCheese
    ? { ...locks, cheeseId: null, noCheese, accentId: null, accentPlacement: null, noAccent: false }
    : { ...locks, noCheese };
}

export function toggleNoAccent(locks: Locks): Locks {
  return { ...locks, accentId: null, accentPlacement: null, noAccent: !locks.noAccent };
}

export function setPlacement(locks: Locks, placement: PizzaPlacement | null): Locks {
  return locks.accentId ? { ...locks, accentPlacement: placement } : locks;
}

type SuggestionParts = Pick<PizzaSuggestionOut, "style" | "sauce" | "cheese" | "toppings" | "finish">
  & Partial<Pick<PizzaSuggestionOut, "accentCheese" | "accentPlacement">>;

export function fromSuggestion(s: SuggestionParts): Locks {
  return {
    styleId: s.style.id,
    sauceId: s.sauce.id,
    cheeseId: s.cheese?.id ?? null,
    noCheese: !s.cheese,
    accentId: s.accentCheese?.id ?? null,
    accentPlacement: null,
    noAccent: !!s.cheese && !s.accentCheese,
    toppingIds: s.toppings.map((t: PizzaComponentRef) => t.id),
    finishId: s.finish?.id ?? null,
  };
}

/** Same parts, in any order. */
export function sameLocks(a: Locks, b: Locks): boolean {
  return (
    a.styleId === b.styleId
    && a.sauceId === b.sauceId
    && a.cheeseId === b.cheeseId
    && a.noCheese === b.noCheese
    && a.accentId === b.accentId
    && a.accentPlacement === b.accentPlacement
    && a.noAccent === b.noAccent
    && a.finishId === b.finishId
    && a.toppingIds.length === b.toppingIds.length
    && a.toppingIds.every(t => b.toppingIds.includes(t))
  );
}

type Query = Record<string, string | string[] | null | undefined>;

function one(value: string | string[] | null | undefined): string | null {
  const v = Array.isArray(value) ? value[0] : value;
  return v ? String(v) : null;
}

function many(value: string | string[] | null | undefined): string[] {
  const v = one(value);
  return v ? v.split(",").filter(Boolean) : [];
}

export function locksFromQuery(query: Query): Locks {
  const cheese = one(query.cheese);
  const accent = cheese === "none" ? null : one(query.accent);
  const placement = one(query.place) as PizzaPlacement | null;
  const accentId = accent && accent !== "none" && accent !== cheese ? accent : null;
  return {
    styleId: one(query.style),
    sauceId: one(query.sauce),
    cheeseId: cheese && cheese !== "none" ? cheese : null,
    noCheese: cheese === "none",
    accentId,
    accentPlacement: accentId && placement && PLACEMENTS.includes(placement) ? placement : null,
    noAccent: accent === "none",
    toppingIds: [...new Set(many(query.toppings))].slice(0, MAX_TOPPINGS),
    finishId: one(query.finish),
  };
}

export function controlsFromQuery(query: Query): Controls {
  return {
    wildcards: one(query.wild) !== "0",
    onHand: one(query.onhand) === "1",
    vegetarian: one(query.veg) === "1",
    excludeFoodIds: many(query.exclude),
  };
}

export function toQuery(locks: Locks, controls: Controls): Record<string, string> {
  const q: Record<string, string> = {};
  if (locks.styleId) q.style = locks.styleId;
  if (locks.sauceId) q.sauce = locks.sauceId;
  if (locks.noCheese) q.cheese = "none";
  else if (locks.cheeseId) q.cheese = locks.cheeseId;
  if (locks.noAccent) q.accent = "none";
  else if (locks.accentId) q.accent = locks.accentId;
  if (locks.accentId && locks.accentPlacement) q.place = locks.accentPlacement;
  if (locks.toppingIds.length) q.toppings = locks.toppingIds.join(",");
  if (locks.finishId) q.finish = locks.finishId;
  if (!controls.wildcards) q.wild = "0";
  if (controls.onHand) q.onhand = "1";
  if (controls.vegetarian) q.veg = "1";
  if (controls.excludeFoodIds.length) q.exclude = controls.excludeFoodIds.join(",");
  return q;
}
