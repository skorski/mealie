import { describe, expect, test } from "vitest";
import {
  controlsFromQuery,
  emptyControls,
  emptyLocks,
  fromSuggestion,
  lockCount,
  locksFromQuery,
  partIds,
  sameLocks,
  setPlacement,
  toggle,
  toggleNoAccent,
  toggleNoCheese,
  toQuery,
} from "./locks";

describe("toggle", () => {
  test("locks and opens every slot", () => {
    for (const slot of ["style", "sauce", "cheese", "accent", "topping", "finish"] as const) {
      const locked = toggle(emptyLocks(), slot, "x");
      expect(lockCount(locked)).toBe(1);
      expect(lockCount(toggle(locked, slot, "x"))).toBe(0);
    }
  });

  test("a new part replaces the old one, except for toppings", () => {
    let locks = toggle(toggle(emptyLocks(), "sauce", "a"), "sauce", "b");
    expect(locks.sauceId).toBe("b");
    locks = toggle(toggle(locks, "topping", "t1"), "topping", "t2");
    expect(locks.toppingIds).toEqual(["t1", "t2"]);
  });

  test("toppings stop at the style limit", () => {
    let locks = emptyLocks();
    for (const id of ["t1", "t2", "t3"]) {
      locks = toggle(locks, "topping", id, 2);
    }
    expect(locks.toppingIds).toEqual(["t1", "t2"]);
  });

  test("no cheese and a cheese do not mix", () => {
    const none = toggleNoCheese(toggle(emptyLocks(), "cheese", "c"));
    expect(none).toMatchObject({ cheeseId: null, noCheese: true });
    expect(toggle(none, "cheese", "c")).toMatchObject({ cheeseId: "c", noCheese: false });
  });

  test("the accent cheese is never the main cheese, and no cheese drops it", () => {
    let locks = setPlacement(toggle(toggle(emptyLocks(), "cheese", "mozz"), "accent", "blue"), "under");
    expect(locks).toMatchObject({ cheeseId: "mozz", accentId: "blue", accentPlacement: "under" });
    expect(partIds(locks)).toEqual(["mozz", "blue"]);
    expect(toggle(locks, "accent", "mozz")).toMatchObject({ cheeseId: null, accentId: "mozz", accentPlacement: null });
    expect(toggle(locks, "cheese", "blue")).toMatchObject({ cheeseId: "blue", accentId: null });
    locks = toggleNoCheese(locks);
    expect(locks).toMatchObject({ noCheese: true, accentId: null, accentPlacement: null });
    expect(toggleNoAccent(toggle(emptyLocks(), "accent", "blue"))).toMatchObject({ accentId: null, noAccent: true });
  });

  test("does not change the input", () => {
    const locks = emptyLocks();
    toggle(locks, "topping", "t1");
    expect(locks.toppingIds).toEqual([]);
  });
});

describe("query", () => {
  test("round-trips locks and controls", () => {
    const locks = { ...emptyLocks(), styleId: "s", sauceId: "a", noCheese: true, toppingIds: ["t1", "t2"], finishId: "f" };
    const controls = { ...emptyControls(), wildcards: false, vegetarian: true, excludeFoodIds: ["x"] };
    const q = toQuery(locks, controls);
    expect(q).toEqual({ style: "s", sauce: "a", cheese: "none", toppings: "t1,t2", finish: "f", wild: "0", veg: "1", exclude: "x" });
    expect(locksFromQuery(q)).toEqual(locks);
    expect(controlsFromQuery(q)).toEqual(controls);
  });

  test("round-trips the accent cheese and its placement", () => {
    const locks = { ...emptyLocks(), cheeseId: "mozz", accentId: "blue", accentPlacement: "under" as const };
    const q = toQuery(locks, emptyControls());
    expect(q).toEqual({ cheese: "mozz", accent: "blue", place: "under" });
    expect(locksFromQuery(q)).toEqual(locks);
    expect(locksFromQuery({ cheese: "mozz", accent: "blue", place: "sideways" }).accentPlacement).toBeNull();
    expect(locksFromQuery({ cheese: "none", accent: "blue" }).accentId).toBeNull();
    expect(locksFromQuery(toQuery(toggleNoAccent(emptyLocks()), emptyControls())).noAccent).toBe(true);
  });

  test("defaults are empty in the URL", () => {
    expect(toQuery(emptyLocks(), emptyControls())).toEqual({});
  });
});

test("a suggestion becomes locks in pizza order", () => {
  const ref = (id: string) => ({ id, key: id, name: id, slot: "topping" as const });
  const locks = fromSuggestion({
    style: { id: "s", key: "s", name: "S" },
    sauce: ref("a"),
    cheese: null,
    toppings: [ref("t1")],
    finish: ref("f"),
  });
  expect(partIds(locks)).toEqual(["a", "t1", "f"]);
  expect(locks.noCheese).toBe(true);
  expect(sameLocks(locks, { ...locks, toppingIds: ["t1"] })).toBe(true);
});

test("a suggestion with an accent cheese locks it after the main cheese", () => {
  const ref = (id: string, slot: "sauce" | "cheese" = "cheese") => ({ id, key: id, name: id, slot });
  const base = { style: { id: "s", key: "s", name: "S" }, sauce: ref("a", "sauce"), cheese: ref("mozz"), toppings: [], finish: null };
  const withAccent = fromSuggestion({ ...base, accentCheese: ref("blue"), accentPlacement: "under" });
  expect(partIds(withAccent)).toEqual(["a", "mozz", "blue"]);
  expect(withAccent.noAccent).toBe(false);
  expect(fromSuggestion(base).noAccent).toBe(true);
});
