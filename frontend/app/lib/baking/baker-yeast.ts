// Which lines of a bread formula the yeast clock may set. No Vue, no requests.
import type { WorkLine } from "./workbench";
import { isCommercialPreferment, yeastTypeFromName, type CommercialPreferment, type CommercialYeast } from "./yeast";

/** Why the yeast clock cannot run on a recipe, or null when it can. */
export type BakerYeastBlock = "sourdough" | "no-yeast" | null;

export interface BakerYeastLines {
  block: BakerYeastBlock;
  /** Yeast lines in the final mix. */
  final: WorkLine[];
  /** Yeast lines in the preferment build. */
  preferment: WorkLine[];
  finalType: CommercialYeast;
  prefermentType: CommercialYeast;
  /** The preferment on its own clock, or null without one. */
  prefermentKind: CommercialPreferment | null;
  /** Preferment flour as a share of the total flour, 0 to 100. */
  prefermentFlourPct: number;
}

/**
 * Sorts a formula's yeast lines into the final mix and the preferment build. A starter or a levain
 * means sourdough, which the yeast clock does not cover. Preferment flour with no known kind counts
 * as a generic preferment.
 */
export function bakerYeastLines(lines: WorkLine[], prefermentKind: string | null | undefined): BakerYeastLines {
  const yeast = lines.filter(l => l.role === "yeast");
  const final = yeast.filter(l => l.stage !== "preferment");
  const preferment = yeast.filter(l => l.stage === "preferment");
  const flourPct = (stage?: string) =>
    lines.filter(l => l.role === "flour" && (!stage || l.stage === stage)).reduce((s, l) => s + l.pct, 0);
  const totalFlour = flourPct();
  const prefermentFlourPct = totalFlour > 0 ? (flourPct("preferment") * 100) / totalFlour : 0;
  const sourdough = prefermentKind === "levain" || lines.some(l => l.role === "starter");
  const typeOf = (group: WorkLine[], fallback: CommercialYeast) => (group[0] ? yeastTypeFromName(group[0].name) : fallback);
  const finalType = typeOf(final, typeOf(preferment, "instant"));

  let kind: CommercialPreferment | null = null;
  if (!sourdough && prefermentFlourPct > 0) {
    kind = isCommercialPreferment(prefermentKind) ? prefermentKind : "preferment";
  }
  return {
    block: sourdough ? "sourdough" : yeast.length ? null : "no-yeast",
    final,
    preferment,
    finalType,
    prefermentType: typeOf(preferment, finalType),
    prefermentKind: kind,
    prefermentFlourPct,
  };
}

/** Spread a total percentage over lines in their current proportions, or evenly when they are all 0. */
export function spreadPct(lines: WorkLine[], totalPct: number): Record<string, number> {
  const current = lines.reduce((s, l) => s + l.pct, 0);
  return Object.fromEntries(
    lines.map(l => [l.ref, current > 0 ? (totalPct * l.pct) / current : totalPct / lines.length]),
  );
}
