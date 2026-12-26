/* tslint:disable */
/* eslint-disable */
/**
/* This file was automatically generated from pydantic models by running pydantic2ts.
/* Do not modify it by hand - just update the pydantic models and then re-run the script
*/

export type DiscoverChoice = "like" | "dislike" | "skip";

export interface BlendAmountOut {
  recipeId: string;
  grams: number | null;
  percent: number | null;
  lines: string[];
}
export interface BlendDishOut {
  dish: string;
  family: string;
  kind: string;
  recipeCount: number;
  labeledCount: number;
  recipeSlugs: string[];
}
export interface BlendIngredientOut {
  canonical: string;
  role: string;
  recipeCount: number;
  presence: number;
  tier: string;
  isBase: boolean;
  percentMin: number | null;
  percentQ1: number | null;
  percentMedian: number | null;
  percentQ3: number | null;
  percentMax: number | null;
  combinedGrams: number | null;
  inCombined: boolean;
  amounts: BlendAmountOut[];
}
export interface BlendOut {
  available: boolean;
  dish: string;
  family: string;
  kind: string;
  baseIngredient: string | null;
  baseRole: string | null;
  baseIsGroup: boolean;
  standardBaseGrams: number | null;
  medianBaseGrams: number | null;
  recipes: BlendRecipeOut[];
  ingredients: BlendIngredientOut[];
}
export interface BlendRecipeOut {
  id: string;
  slug: string;
  name: string;
  variant: string;
  image: string | null;
  baseGrams: number | null;
  included: boolean;
  labeled: boolean;
}
export interface DiscoverCardOut {
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  dish: string;
  family: string;
  kind: string;
  cuisine: string;
  mainIngredient: string;
  predictedLike: number;
  information: number;
  learning: string;
}
export interface DiscoverRecommendationOut {
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  family: string;
  kind: string;
  cuisine: string;
  predictedLike: number;
}
export interface DiscoverStateOut {
  swipes: number;
  likes: number;
  dislikes: number;
  skips: number;
  progress: number;
  determined: boolean;
  traits: DiscoverTraitOut[];
  recommendations: DiscoverRecommendationOut[];
  nextCards: DiscoverCardOut[];
}
export interface DiscoverTraitOut {
  facet: string;
  value: string;
  parent: string | null;
  likeProbability: number;
  confidence: number;
  swipes: number;
  status: string;
}
export interface DiscoverSwipeCreate {
  recipeId: string;
  choice: DiscoverChoice;
}
export interface InsightIngredientCreate {
  index: number;
  line: string;
  canonical?: string | null;
  grams?: number | null;
  optional?: boolean;
  role?: string;
}
export interface InsightLabelCreate {
  recipeId: string;
  fingerprint: string;
  model: string;
  dish: string;
  variant?: string;
  family: string;
  kind: string;
  cuisine: string;
  mainIngredient: string;
  vegetarian?: boolean;
  ingredients: InsightIngredientCreate[];
}
export interface InsightLabelsResultOut {
  stored: number;
  stale: number;
  unknown: number;
  invalid: number;
}
export interface InsightLabelsUpdate {
  labels: InsightLabelCreate[];
}
export interface InsightStatusOut {
  recipes: number;
  labeled: number;
  ruleBased: number;
  dishesWithVersions: number;
  syncing: boolean;
}
export interface MealieOutModel {}
