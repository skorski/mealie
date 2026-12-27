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
  toggle,
  toggleNoCheese,
  toQuery,
} from "./locks";

describe("toggle", () => {
  test("locks and opens every slot", () => {
    for (const slot of ["style", "sauce", "cheese", "topping", "finish"] as const) {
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
