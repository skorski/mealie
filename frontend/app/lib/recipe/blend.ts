import type { BlendOut } from "~/lib/api/types/insights";

/** The display name of a blend's base: one ingredient, or a group such as all flours. */
export function blendBaseLabel(blend: Pick<BlendOut, "baseIngredient" | "baseIsGroup">, t: (key: string) => string) {
  if (!blend.baseIngredient) {
    return "";
  }
  return blend.baseIsGroup ? t(`recipe-insights.group-${blend.baseIngredient}`) : blend.baseIngredient;
}
