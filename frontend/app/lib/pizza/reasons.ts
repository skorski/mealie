import type { PizzaReasonOut } from "~/lib/api/types/pizza";

export type Translate = (key: string, values?: Record<string, unknown>) => string;

export interface ReasonContext {
  t: Translate;
  componentName: (id: string) => string | undefined;
  styleName: (id: string) => string | undefined;
}

export const TASTES = ["salt", "sweet", "acid", "bitter", "umami", "fat", "heat"] as const;
export type Taste = (typeof TASTES)[number];

export const JOBS = ["rich", "savory", "sharp", "sweet", "kick", "crunch"] as const;
export type Job = (typeof JOBS)[number];

const KNOWN = new Set([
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
]);

/** "a", "a and b", "a, b and c". */
export function nameList(names: string[], t: Translate): string {
  if (names.length <= 1) {
    return names.join("");
  }
  return t("pizza.name-list", { items: names.slice(0, -1).join(", "), last: names[names.length - 1] });
}

/**
 * The en-US sentence for a reason code from the recommender. Codes that carry no component names
 * (an empty result, for example) use the "-any" form of the message.
 */
export function describeReason(reason: PizzaReasonOut | null | undefined, ctx: ReasonContext): string {
  if (!reason) {
    return "";
  }
  const { t } = ctx;
  const names = reason.componentIds.map(id => ctx.componentName(id) ?? "").filter(Boolean);
  const style = reason.styleId ? ctx.styleName(reason.styleId) ?? "" : "";
  const code = KNOWN.has(reason.code) ? reason.code : "unknown";
  const list = nameList(names, t);

  switch (code) {
    case "classic-partner":
    case "good-partner":
    case "works-with":
    case "seen-together":
      if (names.length < 2) {
        return t(`pizza.reason.${code}-any`);
      }
      return t(`pizza.reason.${code}`, { a: names[0], b: names[1] });
    case "sweet-heat-balance":
      if (names.length === 1) {
        return t("pizza.reason.sweet-heat-balance-one", { a: names[0] });
      }
      if (names.length >= 2) {
        return t("pizza.reason.sweet-heat-balance", { a: names[0], b: names[1] });
      }
      return t("pizza.reason.sweet-heat-balance-any");
    case "style-classic":
      return style ? t("pizza.reason.style-classic", { style }) : t("pizza.reason.style-classic-any");
    case "missing-taste": {
      const taste = reason.taste ? t(`pizza.taste-word.${reason.taste}`) : "";
      return names.length
        ? t("pizza.reason.missing-taste", { taste, list })
        : t("pizza.reason.missing-taste-any", { taste });
    }
    case "clash":
      if (names.length >= 2) {
        return t("pizza.reason.clash", { a: names[0], b: names[1] });
      }
      return t("pizza.reason.clash-any");
    case "too-wet":
    case "too-many-toppings": {
      const key = names.length ? code : `${code}-any`;
      return style
        ? t(`pizza.reason.${key}`, { style, list })
        : t(`pizza.reason.${key}-no-style`, { list });
    }
    case "filtered-out": {
      const slot = reason.slot ? t(`pizza.slot-word.${reason.slot}`) : "";
      return t("pizza.reason.filtered-out", { slot });
    }
    case "unknown":
      return t("pizza.reason.unknown");
    default:
      return names.length ? t(`pizza.reason.${code}`, { a: names[0], list }) : t(`pizza.reason.${code}-any`);
  }
}
