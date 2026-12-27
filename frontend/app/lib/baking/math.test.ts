import { describe, expect, test } from "vitest";
import fixture from "../../../../tests/data/baking/scaling-cases.json";
import { displayGrams, enrichmentLevel, scaleFormula, shelfFor, strandWeight, summarize } from "./math";

interface FixtureLine {
  name: string;
  pct: number;
  prefermentPct?: number;
}

function expectGrams(actual: number, expected: number) {
  if (expected < 10) {
    expect(Math.abs(actual - expected)).toBeLessThanOrEqual(0.1);
  }
  else {
    expect(displayGrams(actual)).toBe(expected.toFixed(0));
  }
}

describe("shared scaling fixture", () => {
  test.each(fixture.cases.map(c => [c.name, c] as const))("%s", (_, c) => {
    const formula = c.formula as FixtureLine[];
    const { doughG, flourG, grams } = scaleFormula(c.items, formula.map(l => l.pct));
    const expected = c.expected as Record<string, any>;
    expect(doughG).toBeCloseTo(expected.doughG, 6);
    expectGrams(flourG, expected.flourG);

    const byName: Record<string, number> = {};
    let prefermentG = 0;
    formula.forEach((line, i) => {
      const pre = (flourG * (line.prefermentPct ?? 0)) / 100;
      prefermentG += pre;
      if (pre && line.name === "bread flour") {
        byName["levain flour"] = pre;
        byName["final bread flour"] = grams[i]! - pre;
      }
      else if (pre && line.name === "water" && c.name === "sourdough") {
        byName["levain water"] = pre;
        byName["final water"] = grams[i]! - pre;
      }
      else {
        byName[line.name] = grams[i]!;
      }
    });
    for (const [name, value] of Object.entries(expected.grams as Record<string, number>)) {
      expectGrams(byName[name]!, value);
    }
    if (expected.prefermentG !== undefined) {
      expectGrams(prefermentG, expected.prefermentG);
    }
    if (expected.strandG !== undefined) {
      expectGrams(strandWeight((c as any).strandItemWeightG, (c as any).strands), expected.strandG);
    }
    const displayed = grams.reduce((sum, g) => sum + Number(displayGrams(g)), 0);
    expect((Math.abs(displayed - doughG) / doughG) * 100).toBeLessThanOrEqual(fixture.tolerancePct);
  });
});

describe("live totals", () => {
  test("challah lands on the sweet and rich shelf", () => {
    const totals = summarize([
      { pct: 100, role: "flour" },
      { pct: 32.5, role: "liquid", waterFrac: 1, isListedLiquid: true },
      { pct: 16.1, role: "egg", waterFrac: 0.75, fatFrac: 0.1 },
      { pct: 5.8, role: "egg", waterFrac: 0.52, fatFrac: 0.27 },
      { pct: 7.1, role: "fat", fatFrac: 1 },
      { pct: 10.6, role: "sugar", sugarFrac: 1 },
      { pct: 1.9, role: "salt" },
      { pct: 1.8, role: "yeast" },
    ]);
    expect(totals.totalPct).toBeCloseTo(175.8, 6);
    expect(totals.hydrationListed).toBeCloseTo(32.5, 6);
    expect(enrichmentLevel(totals.fatPct, totals.sugarPct, totals.eggPct)).toBe("moderate");
    expect(shelfFor(totals.wholeGrainPct, totals.fatPct, totals.sugarPct, totals.hydrationEffective)).toBe("sweet_rich");
  });

  test("display rounding", () => {
    expect(displayGrams(7.44)).toBe("7.4");
    expect(displayGrams(9.96)).toBe("10.0");
    expect(displayGrams(1091.6)).toBe("1092");
  });
});
