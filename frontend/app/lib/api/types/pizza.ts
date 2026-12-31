/* tslint:disable */
/* eslint-disable */
/**
/* This file was automatically generated from pydantic models by running pydantic2ts.
/* Do not modify it by hand - just update the pydantic models and then re-run the script
*/

export type PizzaPartRole = "accent";
export type PizzaPlacement = "under" | "mixed" | "dollops" | "after";
export type PizzaSlot = "sauce" | "cheese" | "topping" | "finish";
export type PizzaTexture = "crisp" | "creamy" | "chewy" | "juicy" | "leafy" | "none";
export type PizzaForm = "round" | "pan";
export type PizzaLayer = "sauce" | "cheese" | "toppings";
export type PizzaCut = "wedge" | "square" | "whole";

export interface CrustCatalogOut {
  families: CrustFamilyOut[];
  crusts: CrustOut[];
  sources: CrustSourceOut[];
}
export interface CrustFamilyOut {
  key: string;
  label: string;
  reference: boolean;
  sources: number;
  lowConfidence: boolean;
  houseRecipeKeys: string[];
  params: {
    [k: string]: CrustParamRange;
  };
  choices: {
    [k: string]: CrustParamChoice;
  };
}
export interface CrustParamRange {
  min: number;
  sweet: [number, number];
  max: number;
  effect: string | null;
}
export interface CrustParamChoice {
  options: string[];
  default: string;
}
export interface CrustOut {
  recipeId: string;
  slug: string;
  name: string;
  description: string | null;
  family: string;
  styleKeys: string[];
  thicknessGPerSqin: number | null;
  form: string;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  sizeLabel: string | null;
  bakersPercent: {
    [k: string]: number;
  };
  bakeTempF: number | null;
  bakeMinutes: number | null;
  bakeContainer: string | null;
  process: {
    [k: string]: number;
  };
  flex: {
    [k: string]: CrustFlexRange;
  };
  isMine: boolean;
  basedOnRecipeId: string | null;
}
export interface CrustFlexRange {
  min: number;
  sweet: [number, number];
  max: number;
  effect: string | null;
  step: string;
}
export interface CrustSourceOut {
  n: string;
  src: string;
  url: string | null;
  style: string;
  family: string;
  water: number | null;
  salt: number | null;
  fat: number | null;
  yeast: number | null;
  tf: number | null;
  bakeF: number | null;
  bakeMin: number | null;
  flag: string | null;
  note: string | null;
}
export interface PizzaBuildIn {
  name: string;
  styleId: string;
  pizzaCount?: number;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  doughGPerSqin?: number | null;
  parts?:
    | []
    | [PizzaBuildPartIn]
    | [PizzaBuildPartIn, PizzaBuildPartIn]
    | [PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn]
    | [PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn]
    | [PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn]
    | [PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn, PizzaBuildPartIn]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ]
    | [
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn,
        PizzaBuildPartIn
      ];
  rating?: number | null;
  notes?: string | null;
}
export interface PizzaBuildPartIn {
  componentId: string;
  wasLocked?: boolean;
  amountG?: number | null;
  role?: PizzaPartRole | null;
  placement?: PizzaPlacement | null;
}
export interface PizzaBuildOut {
  id: string;
  groupId: string;
  householdId: string;
  userId: string | null;
  name: string;
  style: PizzaStyleRef | null;
  pizzaCount: number;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  doughGPerSqin: number | null;
  recipeId: string | null;
  recipeSlug: string | null;
  rating: number | null;
  notes: string | null;
  bestRating: number | null;
  bakeCount: number;
  score: number | null;
  scoreDetail: {
    [k: string]: unknown;
  };
  parts: PizzaBuildPartOut[];
  createdAt: string | null;
  updateAt: string | null;
}
export interface PizzaStyleRef {
  id: string;
  key: string;
  name: string;
}
export interface PizzaBuildPartOut {
  component: PizzaComponentRef;
  position: number;
  wasLocked: boolean;
  amountG: number | null;
  role: PizzaPartRole | null;
  placement: PizzaPlacement | null;
}
export interface PizzaComponentRef {
  id: string;
  key: string;
  name: string;
  slot: PizzaSlot;
}
export interface PizzaComponentIn {
  key: string;
  name: string;
  slot: PizzaSlot;
  foodId: string;
  recipeId?: string | null;
  amountGPerSqin?: number | null;
  precook?: boolean;
  precookNote?: string | null;
  accentOnly?: boolean;
  moisture?: number | null;
  texture?: PizzaTexture | null;
  melt?: number | null;
  accentPlacement?: PizzaPlacement | null;
}
export interface PizzaComponentOut {
  key: string;
  name: string;
  slot: PizzaSlot;
  foodId: string;
  recipeId?: string | null;
  amountGPerSqin?: number | null;
  precook?: boolean;
  precookNote?: string | null;
  accentOnly?: boolean;
  moisture?: number | null;
  texture?: PizzaTexture | null;
  melt?: number | null;
  accentPlacement?: PizzaPlacement | null;
  id: string;
  groupId: string;
  foodName?: string;
  recipeSlug?: string | null;
  tastes?: PizzaTastes;
  intensity?: number;
  effectiveMoisture?: number;
  effectiveTexture?: string;
  dietFlags?: string[];
  hasProfile?: boolean;
  onHand?: boolean;
}
export interface PizzaTastes {
  salt: number;
  sweet: number;
  acid: number;
  bitter: number;
  umami: number;
  fat: number;
  heat: number;
}
export interface PizzaExploreGapFiller {
  foodId: string;
  foodName: string;
  jobs: string[];
}
export interface PizzaExploreGroup {
  id: string;
  name: string;
  level: number | null;
  members: PizzaExploreGroupMember[];
}
export interface PizzaExploreGroupMember {
  foodId: string;
  foodName: string;
}
export interface PizzaExploreLink {
  foodId: string;
  foodName: string;
  level: number | null;
  isClash: boolean;
  source: string | null;
  curatedLevel: number | null;
  curatedClash: boolean;
  cooccurrence: boolean;
  reference: boolean;
  isComponent: boolean;
}
export interface PizzaExploreOut {
  foodId: string;
  foodName: string;
  tastes: PizzaTastes;
  hasProfile: boolean;
  jobs: string[];
  components: PizzaComponentRef[];
  links: PizzaExploreLink[];
  groups: PizzaExploreGroup[];
  gapFillers: PizzaExploreGapFiller[];
  references: PizzaReferenceRef[];
}
export interface PizzaReferenceRef {
  recipeId: string;
  name: string;
  slug: string;
}
export interface PizzaLibraryOut {
  doughRecipes: PizzaLibraryRecipe[];
  sauceRecipes: PizzaLibraryRecipe[];
}
export interface PizzaLibraryRecipe {
  id: string;
  slug: string;
  name: string;
  image: string | null;
}
export interface PizzaOptionOut {
  componentId: string | null;
  styleId: string | null;
  label: string | null;
  bestScore: number | null;
  blockedReason: PizzaReasonOut | null;
  excluded: boolean;
}
export interface PizzaReasonOut {
  code: string;
  componentIds: string[];
  styleId: string | null;
  slot: string | null;
  taste: string | null;
}
export interface PizzaPlanDoughLine {
  section: string;
  name: string;
  pct: number;
  grams: number;
}
export interface PizzaPlanOut {
  form: PizzaForm;
  sizeLabel: string;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  areaSqin: number;
  pizzaCount: number;
  doughGPerSqin: number;
  ballG: number;
  doughTotalG: number;
  doughRecipe: PizzaLibraryRecipe | null;
  dough: PizzaPlanDoughLine[];
  parts: PizzaPlanPart[];
  steps: PizzaPlanStep[];
}
export interface PizzaPlanPart {
  section: string;
  component: PizzaComponentRef;
  gramsEach: number | null;
  gramsTotal: number | null;
  precook: boolean;
  role: PizzaPartRole | null;
  placement: PizzaPlacement | null;
}
export interface PizzaPlanStep {
  summary: string;
  text: string;
  title: string;
}
export interface PizzaPlanPartIn {
  componentId: string;
  amountG?: number | null;
  role?: PizzaPartRole | null;
  placement?: PizzaPlacement | null;
}
export interface PizzaPlanRequest {
  styleId: string;
  pizzaCount?: number;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  doughGPerSqin?: number | null;
  parts?:
    | []
    | [PizzaPlanPartIn]
    | [PizzaPlanPartIn, PizzaPlanPartIn]
    | [PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn]
    | [PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn]
    | [PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn]
    | [PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn, PizzaPlanPartIn]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ]
    | [
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn,
        PizzaPlanPartIn
      ];
}
export interface PizzaProfilePartOut {
  component: PizzaComponentRef;
  slot: PizzaSlot;
  grams: number | null;
}
export interface PizzaRecipeOut {
  recipeId: string;
  slug: string;
  name: string;
  image: string | null;
  orgUrl: string | null;
  householdId: string | null;
  styleId: string | null;
  styleOverrideId: string | null;
  status: string;
  useAsReference: boolean;
  parts: PizzaProfilePartOut[];
  unmatchedFoods: PizzaUnmatchedFood[];
  score: number | null;
  rejected: PizzaReasonOut | null;
}
export interface PizzaUnmatchedFood {
  foodId: string;
  name: string;
}
export interface PizzaRecipeUpdate {
  styleOverrideId?: string | null;
  useAsReference?: boolean;
}
export interface PizzaRecommendOut {
  builds: PizzaSuggestionOut[];
  options: {
    [k: string]: PizzaOptionOut[];
  };
  wildcards: PizzaWildcardOut[];
  emptyReason: PizzaReasonOut | null;
  candidates: number;
  shortlisted: boolean;
}
export interface PizzaSuggestionOut {
  style: PizzaStyleRef;
  sauce: PizzaComponentRef;
  cheese: PizzaComponentRef | null;
  accentCheese: PizzaComponentRef | null;
  accentPlacement: PizzaPlacement | null;
  toppings: PizzaComponentRef[];
  finish: PizzaComponentRef | null;
  score: number;
  detail: PizzaScoreDetail;
  tastes: PizzaTastes;
  reasons: PizzaReasonOut[];
}
export interface PizzaScoreDetail {
  affinity: number | null;
  balance: number;
  texture: number;
  styleFit: number;
}
export interface PizzaWildcardOut {
  style: PizzaStyleRef;
  sauce: PizzaComponentRef;
  cheese: PizzaComponentRef | null;
  accentCheese: PizzaComponentRef | null;
  accentPlacement: PizzaPlacement | null;
  toppings: PizzaComponentRef[];
  finish: PizzaComponentRef | null;
  score: number;
  detail: PizzaScoreDetail;
  tastes: PizzaTastes;
  reasons: PizzaReasonOut[];
  parts: PizzaComponentRef[];
  jobs: {
    [k: string]: string[];
  };
  newPairs: string[][];
  closestReferenceId: string | null;
  closestReference: PizzaReferenceRef | null;
}
export interface PizzaRecommendRequest {
  styleId?: string | null;
  sauceId?: string | null;
  cheeseId?: string | null;
  noCheese?: boolean;
  accentCheeseId?: string | null;
  noAccent?: boolean;
  toppingIds?:
    | []
    | [string]
    | [string, string]
    | [string, string, string]
    | [string, string, string, string]
    | [string, string, string, string, string]
    | [string, string, string, string, string, string];
  finishId?: string | null;
  includeWildcards?: boolean;
  onHandOnly?: boolean;
  excludeDietFlags?: string[];
  excludeFoodIds?: string[];
  useCooccurrence?: boolean;
  limit?: number;
}
export interface PizzaScoreOut {
  score: number | null;
  detail: PizzaScoreDetail;
  tastes: PizzaTastes;
  rejected: PizzaReasonOut | null;
  tip: PizzaReasonOut | null;
  reasons: PizzaReasonOut[];
}
export interface PizzaScoreRequest {
  styleId?: string | null;
  sauceId?: string | null;
  cheeseId?: string | null;
  accentCheeseId?: string | null;
  toppingIds?:
    | []
    | [string]
    | [string, string]
    | [string, string, string]
    | [string, string, string, string]
    | [string, string, string, string, string]
    | [string, string, string, string, string, string];
  finishId?: string | null;
  excludeDietFlags?: string[];
  excludeFoodIds?: string[];
  useCooccurrence?: boolean;
}
export interface PizzaSeedRequest {
  includeReferences?: boolean;
}
export interface PizzaStyleIn {
  key: string;
  name: string;
  description?: string | null;
  position?: number;
  doughRecipeId?: string | null;
  form?: PizzaForm;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  hydrationPct?: number | null;
  saltPct?: number | null;
  oilPct?: number | null;
  doughGPerSqin: number;
  sauceGPerSqin: number;
  cheeseGPerSqin: number;
  layerOrder?: PizzaLayer[];
  cheeseToEdge?: boolean;
  cut?: PizzaCut;
  bakeNote?: string | null;
  moistureBudget: number;
  maxToppings: number;
  preferredSauces?: string[];
  preferredCheeses?: string[];
}
export interface PizzaStyleOut {
  key: string;
  name: string;
  description?: string | null;
  position?: number;
  doughRecipeId?: string | null;
  form?: PizzaForm;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  hydrationPct?: number | null;
  saltPct?: number | null;
  oilPct?: number | null;
  doughGPerSqin: number;
  sauceGPerSqin: number;
  cheeseGPerSqin: number;
  layerOrder?: PizzaLayer[];
  cheeseToEdge?: boolean;
  cut?: PizzaCut;
  bakeNote?: string | null;
  moistureBudget: number;
  maxToppings: number;
  preferredSauces?: string[];
  preferredCheeses?: string[];
  id: string;
  groupId: string;
  doughRecipeSlug?: string | null;
  doughRecipeName?: string | null;
}
export interface MealieOutModel {}
