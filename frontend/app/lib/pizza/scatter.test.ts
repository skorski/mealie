import { describe, expect, test } from "vitest";
import { layoutScatter, niceStep, niceTicks, overlaps, paddedDomain, placeLabels, type ScatterFamily } from "./scatter";

const range = (min: number, lo: number, hi: number, max: number) => ({ min, sweet: [lo, hi] as [number, number], max });

describe("paddedDomain", () => {
  test("pads 5% on each side", () => {
    expect(paddedDomain([40, 80])).toEqual([38, 82]);
  });

  test("never goes below zero", () => {
    expect(paddedDomain([0, 20])[0]).toBe(0);
  });

  test("pads a single value by one", () => {
    expect(paddedDomain([5, 5])).toEqual([4, 6]);
  });
});

describe("niceStep and niceTicks", () => {
  test("rounds to 1, 2 or 5 times a power of ten", () => {
    expect(niceStep(0.13)).toBe(0.1);
    expect(niceStep(2.4)).toBe(2);
    expect(niceStep(43)).toBe(50);
    expect(niceStep(8)).toBe(10);
  });

  test("ticks fall inside the domain on round values", () => {
    expect(niceTicks(38, 82)).toEqual([40, 50, 60, 70, 80]);
    expect(niceTicks(0.9, 2.1)).toEqual([1, 1.2, 1.4, 1.6, 1.8, 2]);
  });
});

describe("placeLabels", () => {
  const bounds = { x: 0, y: 0, w: 400, h: 300 };

  test("puts a label to the right of its box when there's room", () => {
    const [spot] = placeLabels([{ x: 100, y: 100, w: 20, h: 20 }], ["Detroit"], bounds);
    expect(spot!.x).toBe(124);
  });

  test("keeps labels off other boxes and other labels", () => {
    const boxes = [
      { x: 100, y: 100, w: 20, h: 20 },
      { x: 124, y: 100, w: 20, h: 20 },
      { x: 100, y: 126, w: 20, h: 20 },
    ];
    const spots = placeLabels(boxes, ["Tavern", "St. Louis", "Same-day"], bounds);
    for (const [i, spot] of spots.entries()) {
      expect(boxes.some(b => overlaps(spot, b))).toBe(false);
      expect(spots.some((other, j) => j !== i && overlaps(spot, other))).toBe(false);
    }
  });

  test("moves a label inside the plot when the right side runs out", () => {
    const [spot] = placeLabels([{ x: 380, y: 100, w: 15, h: 15 }], ["Neapolitan"], bounds);
    expect(spot!.x + spot!.w).toBeLessThanOrEqual(400);
  });
});

describe("layoutScatter", () => {
  const family = (key: string, rx: ReturnType<typeof range>, ry: ReturnType<typeof range>, reference = false): ScatterFamily => (
    { key, name: key, color: "#000", reference, rx, ry }
  );

  test("maps sweet spots to boxes, with y growing upward", () => {
    const layout = layoutScatter(
      [family("thin", range(45, 48, 52, 56), range(1.2, 1.6, 2, 2.3)), family("pan", range(65, 70, 75, 80), range(3, 3.5, 4.5, 5))],
      [{ key: "thin", x: 50, y: 1.8, color: "#000" }],
    );
    const [thin, pan] = layout.boxes;
    expect(pan!.x).toBeGreaterThan(thin!.x);
    expect(pan!.y).toBeLessThan(thin!.y);
    expect(layout.labels).toHaveLength(2);
    expect(layout.dots[0]!.cx).toBeGreaterThan(layout.plot.x);
  });

  test("a sweet spot of one value still draws a visible box", () => {
    const layout = layoutScatter([family("one", range(40, 50, 50, 60), range(1, 2, 2, 3))], []);
    expect(layout.boxes[0]!.w).toBeGreaterThanOrEqual(5);
    expect(layout.boxes[0]!.h).toBeGreaterThanOrEqual(5);
  });
});
