// Mirrors mealie/services/baking/formula.py and scaling.py. Both run tests/data/baking/scaling-cases.json.

export interface ScaleItem {
  count: number;
  weightG: number;
}

export interface FormulaLinePct {
  pct: number;
  waterFrac?: number;
  fatFrac?: number;
  sugarFrac?: number;
  role?: string;
  isListedLiquid?: boolean;
  isWholeGrain?: boolean;
}

export interface FormulaSummary {
  totalPct: number;
  hydrationListed: number;
  hydrationEffective: number;
  fatPct: number;
  sugarPct: number;
  eggPct: number;
  saltPct: number;
  wholeGrainPct: number;
}

export type Enrichment = "lean" | "light" | "moderate" | "rich";
export type Shelf = "crusty_lean" | "wet_open" | "stiff_chewy" | "soft_everyday" | "sweet_rich" | "whole_grain";

export function doughTarget(items: ScaleItem[], wastePct = 0): number {
  return items.reduce((sum, i) => sum + i.count * i.weightG, 0) * (1 + wastePct / 100);
}

export function flourFor(doughG: number, totalPct: number): number {
  if (totalPct <= 0) {
    throw new Error("total percentage must be positive");
  }
  return (doughG * 100) / totalPct;
}

export function gramsFor(flourG: number, pct: number): number {
  return (flourG * pct) / 100;
}

export function strandWeight(itemWeightG: number, strands: number): number {
  if (strands <= 0) {
    throw new Error("strand count must be positive");
  }
  return itemWeightG / strands;
}

/** 0.1 g under 10 g, whole grams from 10 g up. */
export function displayGrams(grams: number): string {
  if (Math.abs(grams) < 10) {
    return (Math.round(grams * 10) / 10).toFixed(1);
  }
  return Math.round(grams).toFixed(0);
}

/** Like `displayGrams`, but yeast to 0.01 g: doses under a gram matter. */
export function displayRowGrams(role: string, grams: number): string {
  return role === "yeast" ? (Math.round(grams * 100) / 100).toFixed(2) : displayGrams(grams);
}

export function formatPct(pct: number): string {
  return `${Number(pct.toFixed(2))}%`;
}

export function pieceWeight(doughG: number, yieldQuantity: number | null | undefined, fallbackG: number | null): number | null {
  if (yieldQuantity && yieldQuantity > 0 && doughG > 0) {
    return doughG / yieldQuantity;
  }
  return fallbackG;
}

export function enrichmentLevel(fat: number, sugar: number, egg: number): Enrichment {
  if (fat <= 3 && sugar <= 3 && egg <= 0) return "lean";
  if (fat <= 10 && sugar <= 10 && egg <= 15) return "light";
  if (fat <= 20 && sugar <= 16) return "moderate";
  return "rich";
}

/** The first shelf that matches. This is the rule order, not the display order. */
export function shelfFor(wholeGrain: number, fat: number, sugar: number, hydrationEffective: number): Shelf {
  if (wholeGrain >= 30) return "whole_grain";
  if (fat + sugar >= 20) return "sweet_rich";
  if (hydrationEffective < 55) return "stiff_chewy";
  if (hydrationEffective >= 74) return "wet_open";
  if (fat + sugar >= 4) return "soft_everyday";
  return "crusty_lean";
}

/** Totals for live editing, from counted lines expressed as baker's percentages. */
export function summarize(lines: FormulaLinePct[]): FormulaSummary {
  const sum = (pick: (l: FormulaLinePct) => number) => lines.reduce((total, l) => total + pick(l), 0);
  return {
    totalPct: sum(l => l.pct),
    hydrationListed: sum(l => (l.isListedLiquid ? l.pct : 0)),
    hydrationEffective: sum(l => l.pct * (l.waterFrac ?? 0)),
    fatPct: sum(l => l.pct * (l.fatFrac ?? 0)),
    sugarPct: sum(l => l.pct * (l.sugarFrac ?? 0)),
    eggPct: sum(l => (l.role === "egg" ? l.pct : 0)),
    saltPct: sum(l => (l.role === "salt" ? l.pct : 0)),
    wholeGrainPct: sum(l => ((l.role === "flour" || l.role === "starter_flour") && l.isWholeGrain ? l.pct : 0)),
  };
}

/** Grams for each line when a set of items must come out of one batch. */
export function scaleFormula(items: ScaleItem[], pcts: number[], wastePct = 0): { doughG: number; flourG: number; grams: number[] } {
  const doughG = doughTarget(items, wastePct);
  const flourG = flourFor(doughG, pcts.reduce((a, b) => a + b, 0));
  return { doughG, flourG, grams: pcts.map(p => gramsFor(flourG, p)) };
}
