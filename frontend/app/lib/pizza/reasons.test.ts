import { describe, expect, test } from "vitest";
import messages from "../../lang/messages/en-US.json";
import type { PizzaReasonOut } from "~/lib/api/types/pizza";
import { describeReason, nameList, type ReasonContext } from "./reasons";

function t(key: string, values: Record<string, unknown> = {}): string {
  let node: unknown = messages;
  for (const part of key.split(".")) {
    node = (node as Record<string, unknown>)?.[part];
  }
  if (typeof node !== "string") {
    throw new Error(`Missing en-US string: ${key}`);
  }
  return node.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? `{${name}}`));
}

const names: Record<string, string> = { a: "Hot Honey", b: "Pepperoni", c: "Giardiniera", d: "Lemon Zest" };
const ctx: ReasonContext = {
  t,
  componentName: id => names[id],
  styleName: id => (id === "detroit" ? "Detroit" : undefined),
};

function reason(code: string, extra: Partial<PizzaReasonOut> = {}): PizzaReasonOut {
  return { code, componentIds: [], styleId: null, slot: null, taste: null, ...extra };
}

const CODES = [
  "classic-partner",
  "good-partner",
  "works-with",
  "seen-together",
  "sweet-heat-balance",
  "cuts-richness",
  "texture-contrast",
  "style-classic",
  "needs-cut",
  "too-salty",
  "too-sweet",
  "missing-taste",
  "add-accent",
  "clash",
  "accent-only",
  "too-wet",
  "too-many-toppings",
  "filtered-out",
];

describe("describeReason", () => {
  test.each(CODES)("%s has text with and without names and styles", (code) => {
    const shapes: Partial<PizzaReasonOut>[] = [
      {},
      { componentIds: ["a"] },
      { componentIds: ["a", "b"], styleId: "detroit", taste: "acid", slot: "finish" },
      { componentIds: ["c", "d"], taste: "fat", slot: "topping" },
    ];
    for (const shape of shapes) {
      const text = describeReason(reason(code, shape), ctx);
      expect(text.length).toBeGreaterThan(0);
      expect(text).not.toMatch(/[{}]/);
    }
  });

  test("reads like the PRD examples", () => {
    expect(describeReason(reason("classic-partner", { componentIds: ["a", "b"] }), ctx)).toBe(
      "Hot Honey: a classic partner for Pepperoni.",
    );
    expect(describeReason(reason("needs-cut", { componentIds: ["c", "d"] }), ctx)).toBe(
      "Rich with nothing to cut it. Try Giardiniera and Lemon Zest.",
    );
    expect(describeReason(reason("missing-taste", { componentIds: ["d"], taste: "acid" }), ctx)).toBe(
      "No acid yet. Try Lemon Zest.",
    );
    expect(describeReason(reason("clash", { componentIds: ["a", "b"] }), ctx)).toBe("Hot Honey and Pepperoni clash.");
    expect(describeReason(reason("filtered-out", { slot: "cheese" }), ctx)).toBe("Your filters leave no cheese.");
  });

  test("an unknown code and an empty reason do not break", () => {
    expect(describeReason(reason("something-new"), ctx)).toBe("This pizza breaks a rule.");
    expect(describeReason(null, ctx)).toBe("");
  });
});

describe("nameList", () => {
  test("joins with commas and a final and", () => {
    expect(nameList([], t)).toBe("");
    expect(nameList(["A"], t)).toBe("A");
    expect(nameList(["A", "B", "C"], t)).toBe("A, B and C");
  });
});
