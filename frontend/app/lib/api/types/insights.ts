/* tslint:disable */
/* eslint-disable */
/**
/* This file was automatically generated from pydantic models by running pydantic2ts.
/* Do not modify it by hand - just update the pydantic models and then re-run the script
*/

export type DiscoverChoice = "like" | "dislike" | "skip";
export type FindSort = "best" | "newest" | "quick" | "name" | "random";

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
  weightedPresence: number;
  required: boolean;
  avoided: boolean;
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
  weight: number;
}
export interface ChefElevationCreate {
  category: "texture" | "sauce" | "flavor";
  title: string;
  why: string;
  how: string;
  ingredients?:
    | []
    | [ChefIngredient]
    | [ChefIngredient, ChefIngredient]
    | [ChefIngredient, ChefIngredient, ChefIngredient]
    | [ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient]
    | [ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient]
    | [ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient]
    | [ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient, ChefIngredient]
    | [
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient
      ]
    | [
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient
      ]
    | [
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient,
        ChefIngredient
      ];
  step?: string | null;
}
export interface ChefIngredient {
  name: string;
  amount?: string;
}
export interface ChefElevationOut {
  category: "texture" | "sauce" | "flavor";
  title: string;
  why: string;
  how: string;
  ingredients: ChefIngredient[];
  stepIndex: number | null;
}
export interface ChefNotesCreate {
  recipeId: string;
  fingerprint: string;
  model: string;
  summary: string;
  elevations:
    | []
    | [ChefElevationCreate]
    | [ChefElevationCreate, ChefElevationCreate]
    | [ChefElevationCreate, ChefElevationCreate, ChefElevationCreate];
  steps: ChefStepCreate[];
}
export interface ChefStepCreate {
  title: string;
  text: string;
  ingredients?: number[];
}
export interface ChefNotesListItem {
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  summary: string;
  elevations: ChefElevationOut[];
}
export interface ChefNotesOut {
  available: boolean;
  stale: boolean;
  model: string;
  summary: string;
  elevations: ChefElevationOut[];
  steps: ChefStepOut[];
}
export interface ChefStepOut {
  title: string;
  text: string;
  references: string[];
}
export interface ChefNotesUpdate {
  notes: ChefNotesCreate[];
}
export interface CookIngredientOut {
  canonical: string;
  grams: number | null;
  percent: number | null;
  isBase: boolean;
}
export interface CookOut {
  available: boolean;
  dish: string;
  baseLabel: string | null;
  baseIsGroup: boolean;
  baseGrams: number | null;
  ingredients: CookIngredientOut[];
  steps: CookStepOut[];
  source: string;
  lead: CookRecipeOut | null;
  references: CookRecipeOut[];
  leaveOut: string[];
  add: string[];
  aiAvailable: boolean;
  aiError: string | null;
}
export interface CookStepOut {
  title: string;
  text: string;
  ingredients: string[];
  timers: CookTimerOut[];
  temperatures: string[];
}
export interface CookTimerOut {
  label: string;
  seconds: number;
}
export interface CookRecipeOut {
  id: string;
  slug: string;
  name: string;
  image: string | null;
}
export interface CookRequest {
  exclude?: string[];
  require?: string[];
  avoid?: string[];
  baseGrams?: number | null;
  useAi?: boolean;
}
export interface DiscoverAskOptionOut {
  facet: string;
  value: string;
  recipes: number;
}
export interface DiscoverAsksUpdate {
  cravings?: PlanTraitIn[];
  avoid?: PlanTraitIn[];
}
export interface PlanTraitIn {
  facet: string;
  value: string;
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
  craved: boolean;
}
export interface DiscoverRateableOut {
  facet: string;
  value: string;
  parent: string | null;
  recipes: number;
}
export interface DiscoverRatingUpdate {
  facet: string;
  value: string;
  parent?: string | null;
  rating?: number | null;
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
  craved: boolean;
  favorite: boolean;
}
export interface DiscoverStateOut {
  sessionStarted: string | null;
  swipes: number;
  likes: number;
  dislikes: number;
  skips: number;
  progress: number;
  determined: boolean;
  traits: DiscoverTraitOut[];
  recommendations: DiscoverRecommendationOut[];
  nextCards: DiscoverCardOut[];
  cravings: PlanTraitIn[];
  avoid: PlanTraitIn[];
  askOptions: DiscoverAskOptionOut[];
  rateable: DiscoverRateableOut[];
  excludedRecipes: number;
}
export interface DiscoverTraitOut {
  facet: string;
  value: string;
  parent: string | null;
  likeProbability: number;
  confidence: number;
  swipes: number;
  status: string;
  rating: number | null;
}
export interface DiscoverSwipeCreate {
  recipeId: string;
  choice: DiscoverChoice;
}
export interface ElevateOut {
  available: boolean;
  family: string;
  kind: string;
  balance: FlavorElementOut[];
  suggestions: ElevateSuggestionOut[];
}
export interface FlavorElementOut {
  element: string;
  score: number;
  typical: number;
  percentile: number;
  status: string;
}
export interface ElevateSuggestionOut {
  ingredient: string;
  kind: string;
  score: number;
  element: string | null;
  partners: string[];
  sharedCompounds: number;
  compoundPartner: string | null;
  kindShare: number;
  tip: string;
  amount: string;
  category: string;
  inSeason: boolean;
}
export interface FindFacetOut {
  name: string;
  values: FindFacetValueOut[];
}
export interface FindFacetValueOut {
  value: string;
  label: string;
  count: number;
  selected: boolean;
}
export interface FindFlagsOut {
  liked: number;
  untried: number;
  quick: number;
  vegetarian: number;
  passed: number;
}
export interface FindOut {
  total: number;
  page: number;
  perPage: number;
  totalPages: number;
  seed: number;
  items: FindRecipeOut[];
  facets: FindFacetOut[];
  flags: FindFlagsOut;
}
export interface FindRecipeOut {
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  favorite: boolean;
  passed: boolean;
  rating: number | null;
  totalMinutes: number | null;
  lastMade: string | null;
  source: string;
  sourceName: string;
  family: string;
  kind: string;
  cuisine: string;
  mainIngredient: string;
  vegetarian: boolean;
}
export interface FindQuery {
  cuisine?: string[];
  family?: string[];
  kind?: string[];
  mainIngredient?: string[];
  source?: string[];
  liked?: boolean;
  untried?: boolean;
  quick?: boolean;
  vegetarian?: boolean;
  includePassed?: boolean;
  q?: string;
  sort?: FindSort;
  seed?: number;
  page?: number;
  perPage?: number;
}
export interface IngredientGroupOut {
  name: string;
  members: string[];
  missing: string[];
  named: boolean;
  strength: number;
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
export interface NetworkEdgeOut {
  source: string;
  target: string;
  strength: number;
  together: number;
  inDish: number;
}
export interface NetworkNodeOut {
  canonical: string;
  role: string;
  presence: number;
  recipeCount: number;
  corpusCount: number;
  cluster: number;
  staple: boolean;
}
export interface NetworkOut {
  dish: string;
  nodes: NetworkNodeOut[];
  edges: NetworkEdgeOut[];
  groups: IngredientGroupOut[];
  clusters: string[][];
}
export interface PlanNightOut {
  date: string;
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  family: string;
  kind: string;
  cuisine: string;
  mainIngredient: string;
  predictedLike: number;
  reasons: PlanReasonOut[];
  perishables: string[];
  twist: ElevateSuggestionOut | null;
  locked: boolean;
}
export interface PlanReasonOut {
  kind: string;
  values: string[];
  number: number | null;
}
export interface PlanOut {
  nights: PlanNightOut[];
  shared: PlanSharedOut[];
  singleUse: string[];
  cravings: PlanTraitIn[];
  avoid: PlanTraitIn[];
  candidates: number;
}
export interface PlanSharedOut {
  ingredient: string;
  nights: number[];
}
export interface PlanRequest {
  nights?: number;
  startDate?: string | null;
  cravings?: PlanTraitIn[];
  avoid?: PlanTraitIn[];
  useProfile?: boolean;
  families?:
    | []
    | [string]
    | [string, string]
    | [string, string, string]
    | [string, string, string, string]
    | [string, string, string, string, string]
    | [string, string, string, string, string, string]
    | [string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string];
  slots?:
    | []
    | [string | null]
    | [string | null, string | null]
    | [string | null, string | null, string | null]
    | [string | null, string | null, string | null, string | null]
    | [string | null, string | null, string | null, string | null, string | null]
    | [string | null, string | null, string | null, string | null, string | null, string | null]
    | [string | null, string | null, string | null, string | null, string | null, string | null, string | null];
  exclude?: string[];
  nightTerms?:
    | []
    | [string[]]
    | [string[], string[]]
    | [string[], string[], string[]]
    | [string[], string[], string[], string[]]
    | [string[], string[], string[], string[], string[]]
    | [string[], string[], string[], string[], string[], string[]]
    | [string[], string[], string[], string[], string[], string[], string[]];
}
export interface RecipeWeightLineOut {
  referenceId: string | null;
  index: number;
  canonical: string | null;
  grams: number | null;
  percent: number | null;
  role: string;
  isBase: boolean;
}
export interface RecipeWeightsOut {
  available: boolean;
  baseIngredient: string | null;
  baseRole: string | null;
  baseIsGroup: boolean;
  baseGrams: number | null;
  totalGrams: number | null;
  weighedLines: number;
  lines: RecipeWeightLineOut[];
}
export interface MealieOutModel {}
