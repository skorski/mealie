import { describe, expect, test } from "vitest";
import type { CrustFamilyOut, CrustSourceOut } from "~/lib/api/types/pizza";
import { leverRange, leverSweetText, orderedFamilies, scatterData, sweetText } from "./report";
import { closestFamilies, PRESETS, scoreFamily } from "./report-match";

const range = (min: number, lo: number, hi: number, max: number) => ({ min, sweet: [lo, hi] as [number, number], max, effect: null });

function family(key: string, params: CrustFamilyOut["params"], reference = false): CrustFamilyOut {
  return { key, label: key, reference, sources: 4, lowConfidence: false, houseRecipeKeys: [], params, choices: {} };
}

const tavern = family("cracker_cured", {
  hydration_pct: range(45, 48, 52, 56),
  fat_pct: range(6, 8, 10, 15),
  thickness_g_per_sqin: range(1.2, 1.6, 2, 2.3),
  bake_temp_f: range(450, 500, 550, 550),
});
const stLouis = family("cracker_chemical", {
  hydration_pct: range(38, 42, 47, 50),
  fat_pct: range(6, 8, 12, 15),
  thickness_g_per_sqin: range(1.2, 1.5, 2, 2.2),
  bake_temp_f: range(450, 475, 500, 550),
});
const detroit = family("pan_detroit", {
  hydration_pct: range(65, 70, 75, 80),
  dough_oil_pct: range(0, 0, 2, 4),
  thickness_g_per_sqin: range(3, 3.5, 4.5, 5),
  bake_temp_f: range(475, 500, 550, 550),
});
const newYork = family("ref_new_york", { hydration_pct: range(58, 60, 65, 68) }, true);

describe("report ranges", () => {
  test("fat falls back to the oil in the dough", () => {
    expect(leverRange(detroit, "fat")?.sweet).toEqual([0, 2]);
    expect(leverRange(newYork, "fat")).toBeNull();
  });

  test("sweet spots read as one number or a range", () => {
    expect(sweetText(range(0, 2, 2, 3))).toBe("2");
    expect(sweetText(range(45, 48, 52, 56))).toBe("48–52");
    expect(sweetText(null)).toBe("—");
  });

  test("families come in report order and unknown keys drop out", () => {
    const out = orderedFamilies([detroit, newYork, family("mystery", {}), tavern, stLouis]);
    expect(out.map(f => f.key)).toEqual(["cracker_chemical", "cracker_cured", "ref_new_york", "pan_detroit"]);
  });

  test("scatter data skips families without both ranges and flagged sources", () => {
    const source = (family: string, water: number | null, flag: string | null = null) => (
      { n: "x", src: "x", url: null, style: "x", family, water, salt: null, fat: 9, yeast: null, tf: null, bakeF: null, bakeMin: null, flag, note: null }
    ) as CrustSourceOut;
    const data = scatterData(
      [tavern, newYork],
      [source("cracker_cured", 50), source("cracker_cured", 50, "outlier"), source("cracker_cured", null), source("nope", 50)],
      { x: "water", y: "fat" },
      { nameOf: key => key.toUpperCase() },
    );
    expect(data.families.map(f => f.name)).toEqual(["CRACKER_CURED"]);
    expect(data.dots).toEqual([{ key: "cracker_cured", x: 50, y: 9, color: expect.any(String) }]);
  });

  test("oven temperatures follow the baker's unit", () => {
    expect(leverSweetText("temp", leverRange(tavern, "temp"), "F")).toBe("500–550°F");
    expect(leverSweetText("temp", leverRange(tavern, "temp"), "C")).toBe("260–290°C");
    expect(leverSweetText("water", leverRange(tavern, "water"), "C")).toBe("48–52%");

    const source = { n: "x", src: "x", url: null, style: "x", family: "cracker_cured", water: null, salt: null, fat: null, yeast: null, tf: null, bakeF: 550, bakeMin: 10, flag: null, note: null } as CrustSourceOut;
    const oven = family("cracker_cured", { bake_temp_f: range(450, 500, 550, 550), bake_minutes: range(6, 8, 12, 14) });
    const data = scatterData([oven], [source], { x: "bakeF", y: "bakeMin" }, { nameOf: key => key, temp: "C" });
    expect(data.dots[0]).toMatchObject({ x: 290, y: 10 });
    expect(data.families[0]!.rx).toMatchObject({ min: 230, sweet: [260, 290], max: 290 });
  });
});

describe("What am I making?", () => {
  const families = [tavern, stLouis, detroit];

  test("the tavern preset is squarely a tavern crust", () => {
    const [best] = closestFamilies(families, PRESETS.tavern!);
    expect(best!.key).toBe("cracker_cured");
    expect(best!.percent).toBe(100);
    expect(best!.fixes).toEqual([]);
  });

  test("baking powder points to St. Louis", () => {
    expect(closestFamilies(families, PRESETS["st-louis"]!)[0]!.key).toBe("cracker_chemical");
  });

  test("lists what to change, and whether it's still in range", () => {
    const match = scoreFamily(tavern, { ...PRESETS.tavern!, water: 54, pan: "pan" });
    expect(match.fixes).toEqual([
      { kind: "lower", lever: "water", target: expect.objectContaining({ sweet: [48, 52] }), inRange: true },
      { kind: "roll-round" },
    ]);
    expect(match.percent).toBeLessThan(100);
  });

  test("a value past the range counts four times as much", () => {
    const near = scoreFamily(tavern, { ...PRESETS.tavern!, water: 55 });
    const far = scoreFamily(tavern, { ...PRESETS.tavern!, water: 58 });
    expect(near.distance).toBeCloseTo(3 / 11);
    expect(far.fixes[0]).toMatchObject({ kind: "lower", inRange: false });
    expect(far.distance).toBeCloseTo((6 / 11) * 2);
  });

  test("returns at most three, closest first", () => {
    const out = closestFamilies([...families, newYork], PRESETS.detroit!);
    expect(out).toHaveLength(3);
    expect(out[0]!.key).toBe("pan_detroit");
    expect(out[0]!.distance).toBeLessThanOrEqual(out[1]!.distance);
  });
});
