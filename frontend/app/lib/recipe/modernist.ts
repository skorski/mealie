// Layout of a recipe as a Modernist Cuisine "parametric" table: each numbered step sits next to the
// ingredients it uses, in the order they are used, with grams and the percentage of the base ingredient.

export interface ModernistIngredient {
  referenceId: string;
  /** Words that name the ingredient in a step: the food, the canonical name. */
  keywords: string[];
}

export interface ModernistStep {
  references: string[];
  text: string;
}

export interface ModernistBlock {
  /** Index of the step, or -1 for the ingredients of a recipe without steps. */
  step: number;
  ingredients: string[];
}

const GENERIC_WORDS = new Set([
  "and", "the", "for", "with", "without", "large", "small", "medium", "fresh", "dried", "ground", "whole", "chopped",
  "minced", "sliced", "diced", "cup", "cups", "tablespoon", "tablespoons", "teaspoon", "teaspoons", "pound", "ounce",
  "ounces", "grams", "room", "temperature", "taste", "optional", "divided", "plus", "more", "extra", "pure", "about",
]); // prettier-ignore

/** Words of a name that can identify it in a step ("all-purpose flour" -> ["purpose", "flour"]). */
export function keywordsOf(...names: (string | null | undefined)[]): string[] {
  const words = new Set<string>();
  for (const name of names) {
    for (const word of (name ?? "").toLowerCase().split(/[^\p{L}]+/u)) {
      if (word.length > 2 && !GENERIC_WORDS.has(word)) {
        words.add(word);
      }
    }
  }
  return [...words];
}

export function mentions(text: string, keyword: string) {
  const stem = keyword.replace(/(es|s)$/, "");
  return new RegExp(`(^|[^\\p{L}])${stem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(s|es)?([^\\p{L}]|$)`, "u").test(text);
}

/**
 * Put each ingredient next to the first step that uses it: a linked reference first, else the step that
 * names most of its words. An ingredient that no step names stays with the ingredient before it in the list.
 */
export function modernistBlocks(ingredients: ModernistIngredient[], steps: ModernistStep[]): ModernistBlock[] {
  if (!steps.length) {
    return ingredients.length ? [{ step: -1, ingredients: ingredients.map(i => i.referenceId) }] : [];
  }
  const texts = steps.map(step => step.text.toLowerCase());
  const stepOf = new Map<string, number>();
  let previous = 0;
  for (const ingredient of ingredients) {
    let found = steps.findIndex(step => step.references.includes(ingredient.referenceId));
    if (found < 0) {
      // The step that names most of its words: "powdered sugar" goes to the step that says "powdered sugar",
      // not to the first step that says "sugar". A tie goes to the earlier step.
      let best = 0;
      texts.forEach((text, index) => {
        const hits = ingredient.keywords.filter(keyword => mentions(text, keyword)).length;
        if (hits > best) {
          best = hits;
          found = index;
        }
      });
    }
    previous = found >= 0 ? found : previous;
    stepOf.set(ingredient.referenceId, previous);
  }
  return steps.map((_, step) => ({
    step,
    ingredients: ingredients.filter(i => stepOf.get(i.referenceId) === step).map(i => i.referenceId),
  }));
}

/** Grams as Modernist Cuisine prints them: one decimal under 10 g, else whole grams. */
export function formatGrams(grams: number) {
  if (grams < 0.1) {
    return "< 0.1 g";
  }
  return grams < 10 ? `${grams.toFixed(1)} g` : `${Math.round(grams).toLocaleString()} g`;
}

export function formatScaling(percent: number) {
  if (percent < 0.1) {
    return "< 0.1%";
  }
  return percent < 10 ? `${percent.toFixed(1)}%` : `${Math.round(percent)}%`;
}
