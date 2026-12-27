import type { PizzaComponentRef, PizzaSlot, PizzaSuggestionOut } from "~/lib/api/types/pizza";

export type BuilderSlot = "style" | PizzaSlot;
export const BUILDER_SLOTS: BuilderSlot[] = ["style", "sauce", "cheese", "topping", "finish"];
export const MAX_TOPPINGS = 6;

export interface Locks {
  styleId: string | null;
  sauceId: string | null;
  cheeseId: string | null;
  noCheese: boolean;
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
  return { styleId: null, sauceId: null, cheeseId: null, noCheese: false, toppingIds: [], finishId: null };
}

export function emptyControls(): Controls {
  return { wildcards: true, onHand: false, vegetarian: false, excludeFoodIds: [] };
}

export function lockCount(locks: Locks): number {
  return (
    (locks.styleId ? 1 : 0)
    + (locks.sauceId ? 1 : 0)
    + (locks.cheeseId || locks.noCheese ? 1 : 0)
    + locks.toppingIds.length
    + (locks.finishId ? 1 : 0)
  );
}

/** Locked component ids in pizza order: sauce, cheese, toppings, finish. */
export function partIds(locks: Locks): string[] {
  return [locks.sauceId, locks.cheeseId, ...locks.toppingIds, locks.finishId].filter((id): id is string => !!id);
}

export function isLocked(locks: Locks, slot: BuilderSlot, id: string): boolean {
  switch (slot) {
    case "style":
      return locks.styleId === id;
    case "sauce":
      return locks.sauceId === id;
    case "cheese":
      return locks.cheeseId === id;
    case "topping":
      return locks.toppingIds.includes(id);
    case "finish":
      return locks.finishId === id;
  }
}

/**
 * Tap to lock, tap again to open. A slot holds one part, except toppings, which hold up to `maxToppings`.
 * Locking a cheese clears "no cheese". Returns a new object.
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

export function toggleNoCheese(locks: Locks): Locks {
  return { ...locks, cheeseId: null, noCheese: !locks.noCheese };
}

export function fromSuggestion(s: Pick<PizzaSuggestionOut, "style" | "sauce" | "cheese" | "toppings" | "finish">): Locks {
  return {
    styleId: s.style.id,
    sauceId: s.sauce.id,
    cheeseId: s.cheese?.id ?? null,
    noCheese: !s.cheese,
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
  return {
    styleId: one(query.style),
    sauceId: one(query.sauce),
    cheeseId: cheese && cheese !== "none" ? cheese : null,
    noCheese: cheese === "none",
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
  if (locks.toppingIds.length) q.toppings = locks.toppingIds.join(",");
  if (locks.finishId) q.finish = locks.finishId;
  if (!controls.wildcards) q.wild = "0";
  if (controls.onHand) q.onhand = "1";
  if (controls.vegetarian) q.veg = "1";
  if (controls.excludeFoodIds.length) q.exclude = controls.excludeFoodIds.join(",");
  return q;
}
