import { describe, expect, it } from "vitest";

import {
  choiceOf,
  forceLayout,
  formatClock,
  formatGrams,
  logBounds,
  logPosition,
  logTicks,
  nextChoice,
  relativeBounds,
  relativePosition,
  strongestEdges,
  withChoice,
} from "./blend-chart";

describe("ingredient choices", () => {
  it("moves an ingredient between the lists", () => {
    let choices = { require: ["anise"], avoid: [] as string[] };
    choices = withChoice(choices, "anise", "skip");
    expect(choices).toEqual({ require: [], avoid: ["anise"] });
    expect(choiceOf(choices, "anise")).toBe("skip");
    expect(withChoice(choices, "anise", "auto")).toEqual({ require: [], avoid: [] });
  });

  it("cycles auto, must, skip", () => {
    expect([nextChoice("auto"), nextChoice("must"), nextChoice("skip")]).toEqual(["must", "skip", "auto"]);
  });
});

describe("range scales", () => {
  it("puts 1% and 100% far apart on the log axis", () => {
    const bounds = logBounds([0.5, 2, 100]);
    expect(bounds).toEqual([-1, 2]);
    expect(logTicks(bounds)).toEqual([0.1, 1, 10, 100]);
    expect(logPosition(1, bounds)).toBeCloseTo(33.33, 1);
    expect(logPosition(100, bounds)).toBe(100);
    expect(logPosition(0, bounds)).toBe(0);
  });

  it("gives every ingredient its own padded axis", () => {
    const bounds = relativeBounds(1, 3);
    expect(relativePosition(2, bounds)).toBeCloseTo(50);
    expect(relativePosition(1, bounds)).toBeGreaterThan(5);
    expect(relativePosition(3, bounds)).toBeLessThan(95);
    expect(relativePosition(2, relativeBounds(2, 2))).toBe(50);
  });
});

describe("network layout", () => {
  const nodes = [
    { id: "onion", cluster: 0, size: 1 },
    { id: "carrot", cluster: 0, size: 1 },
    { id: "celery", cluster: 0, size: 1 },
    { id: "cinnamon", cluster: 1, size: 1 },
    { id: "nutmeg", cluster: 1, size: 1 },
  ];
  const edges = [
    { source: "onion", target: "carrot", strength: 0.8 },
    { source: "carrot", target: "celery", strength: 0.8 },
    { source: "cinnamon", target: "nutmeg", strength: 0.9 },
  ];

  it("is deterministic, stays in the box, and keeps clusters together", () => {
    const first = forceLayout(nodes, edges, { width: 600, height: 400 });
    expect(forceLayout(nodes, edges, { width: 600, height: 400 })).toEqual(first);
    for (const point of Object.values(first)) {
      expect(point.x).toBeGreaterThanOrEqual(0);
      expect(point.x).toBeLessThanOrEqual(600);
      expect(point.y).toBeGreaterThanOrEqual(0);
      expect(point.y).toBeLessThanOrEqual(400);
    }
    const distance = (a: string, b: string) => Math.hypot(first[a]!.x - first[b]!.x, first[a]!.y - first[b]!.y);
    expect(distance("onion", "carrot")).toBeLessThan(distance("onion", "cinnamon"));
  });

  it("keeps nodes without a cluster near the middle", () => {
    const points = forceLayout([...nodes, { id: "salt", cluster: -1, size: 1 }], edges, { width: 600, height: 400 });
    const xs = Object.values(points).map(p => p.x);
    expect(points.salt!.x).toBeGreaterThan(Math.min(...xs));
    expect(points.salt!.x).toBeLessThan(Math.max(...xs));
  });

  it("keeps the strongest links of each ingredient", () => {
    const kept = strongestEdges(
      [
        { source: "a", target: "b", strength: 0.9 },
        { source: "a", target: "c", strength: 0.5 },
        { source: "a", target: "d", strength: 0.4 },
        { source: "c", target: "d", strength: 0.05 },
      ],
      1,
      0.1,
    );
    expect(kept.map(e => `${e.source}-${e.target}`)).toEqual(["a-b", "a-c", "a-d"]);
  });
});

describe("formatting", () => {
  it("formats grams and clocks", () => {
    expect(formatGrams(0.25)).toBe("0.25 g");
    expect(formatGrams(1250)).toBe("1.25 kg");
    expect(formatClock(75)).toBe("1:15");
    expect(formatClock(3725)).toBe("1:02:05");
  });
});
