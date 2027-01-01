/** "What am I making?": how close a dough is to each crust family, and what to change to land in one. */
import type { CrustFamilyOut, CrustParamRange } from "~/lib/api/types/pizza";
import { leverRange, type Lever } from "~/lib/pizza/report";

export interface Dough {
  water: number;
  fat: number;
  tf: number;
  temp: number;
  pan: "round" | "pan";
  leavening: "yeast" | "powder";
}

export type MatchLever = "water" | "fat" | "tf" | "temp";

export const MATCH_LEVERS: { lever: MatchLever; min: number; max: number; step: number }[] = [
  { lever: "water", min: 35, max: 85, step: 1 },
  { lever: "fat", min: 0, max: 30, step: 0.5 },
  { lever: "tf", min: 1, max: 8, step: 0.1 },
  { lever: "temp", min: 400, max: 900, step: 25 },
];

export const PRESETS: Record<string, Dough> = {
  "tavern": { water: 48, fat: 9, tf: 1.8, temp: 550, pan: "round", leavening: "yeast" },
  "ny-slice": { water: 62, fat: 3, tf: 2.6, temp: 525, pan: "round", leavening: "yeast" },
  "detroit": { water: 72, fat: 1, tf: 4, temp: 525, pan: "pan", leavening: "yeast" },
  "deep-dish": { water: 64, fat: 22, tf: 6, temp: 425, pan: "pan", leavening: "yeast" },
  "st-louis": { water: 45, fat: 9, tf: 1.9, temp: 475, pan: "round", leavening: "powder" },
};

export type Fix
  = | { kind: "raise" | "lower"; lever: Lever; target: CrustParamRange; inRange: boolean }
    | { kind: "use-pan" | "roll-round" | "use-powder" | "use-yeast" };

export interface Match {
  key: string;
  distance: number;
  percent: number;
  fixes: Fix[];
}

const CHEMICAL_FAMILY = "cracker_chemical";
const MIN_WIDTH: Record<MatchLever, number> = { water: 6, fat: 6, tf: 1, temp: 100 };

function leverMiss(family: CrustFamilyOut, lever: MatchLever, value: number): { d2: number; fix: Fix } | null {
  const range = leverRange(family, lever);
  if (!range) return null;
  const [lo, hi] = range.sweet;
  const gap = value < lo ? lo - value : value > hi ? hi - value : 0;
  if (!gap) return null;
  const width = Math.max(range.max - range.min, MIN_WIDTH[lever]);
  const outside = value < range.min || value > range.max;
  return {
    d2: (gap / width) ** 2 * (outside ? 4 : 1),
    fix: { kind: gap > 0 ? "raise" : "lower", lever, target: range, inRange: !outside },
  };
}

function shapeMisses(family: CrustFamilyOut, dough: Dough): { d2: number; fix: Fix }[] {
  const misses: { d2: number; fix: Fix }[] = [];
  const isPan = family.key.startsWith("pan_");
  if ((dough.pan === "pan") !== isPan) {
    misses.push({ d2: 1.2, fix: { kind: isPan ? "use-pan" : "roll-round" } });
  }
  const isChemical = family.key === CHEMICAL_FAMILY;
  if ((dough.leavening === "powder") !== isChemical) {
    misses.push({ d2: 1.5, fix: { kind: isChemical ? "use-powder" : "use-yeast" } });
  }
  return misses;
}

/** How far the dough is from the family's sweet spots, scaled by each range, with what to change. */
export function scoreFamily(family: CrustFamilyOut, dough: Dough): Match {
  const misses = [
    ...MATCH_LEVERS.map(({ lever }) => leverMiss(family, lever, dough[lever])),
    ...shapeMisses(family, dough),
  ].filter(m => m !== null);
  const distance = Math.sqrt(misses.reduce((sum, m) => sum + m.d2, 0));
  return {
    key: family.key,
    distance,
    percent: Math.max(0, Math.round(100 * Math.exp(-distance * 1.1))),
    fixes: misses.map(m => m.fix),
  };
}

/** The closest families, best first. */
export function closestFamilies(families: CrustFamilyOut[], dough: Dough, count = 3): Match[] {
  return families.map(f => scoreFamily(f, dough)).sort((a, b) => a.distance - b.distance).slice(0, count);
}
