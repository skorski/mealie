/* tslint:disable */
/* eslint-disable */
/**
/* This file was automatically generated from pydantic models by running pydantic2ts.
/* Do not modify it by hand - just update the pydantic models and then re-run the script
*/

export type BakePhotoTag = "top" | "underside" | "crumb" | "slice" | "dough" | "other";
export type BakingRole =
  "flour" | "liquid" | "egg" | "fat" | "sugar" | "salt" | "yeast" | "starter" | "improver" | "inclusion" | "other";
export type BakingStage = "preferment" | "dough" | "inclusion" | "finish" | "not_dough";
export type BakingKind = "bread" | "pizza" | "none";
export type BakingScaleMode = "update" | "new";
export type BakingSourceMode = "browser_capture" | "single_url";
export type DoughBatchForm = "round" | "pan";
export type DoughBatchMode = "now" | "ready_by";
export type DoughBatchStatus = "planned" | "in_progress" | "ready" | "done";
export type FlourClass = "bread" | "all_purpose" | "00" | "whole_wheat" | "rye" | "spelt" | "semolina" | "other";

export interface BakeCrustRecipeOut {
  id: string;
  slug: string;
  name: string;
}
export interface BakeLogCreate {
  recipeId?: string | null;
  batchId?: string | null;
  pizzaBuildId?: string | null;
  basedOnId?: string | null;
  title?: string | null;
  bakedAt?: string | null;
  ovenTempF?: number | null;
  bakeMinutes?: number | null;
  surface?: string | null;
  rack?: string | null;
  preheatMinutes?: number | null;
  formula?: {
    [k: string]: number;
  } | null;
  process?: {
    [k: string]: number | string;
  } | null;
  experiment?: string | null;
  rating?: number | null;
  tags?: string[];
  notes?: string | null;
}
export interface BakeLogOut {
  recipeId: string | null;
  batchId: string | null;
  pizzaBuildId: string | null;
  basedOnId: string | null;
  title: string | null;
  bakedAt: string;
  ovenTempF: number | null;
  bakeMinutes: number | null;
  surface: string | null;
  rack: string | null;
  preheatMinutes: number | null;
  formula: {
    [k: string]: number;
  } | null;
  process: {
    [k: string]: number | string;
  } | null;
  experiment: string | null;
  rating: number | null;
  tags: string[];
  notes: string | null;
  id: string;
  groupId: string;
  householdId: string;
  userId: string | null;
  userName: string | null;
  isBest: boolean;
  photos: BakePhotoOut[];
  createdAt: string | null;
  updateAt: string | null;
}
export interface BakePhotoOut {
  id: string;
  tag: BakePhotoTag;
  position: number;
  url: string;
}
export interface BakeLogUpdate {
  recipeId?: string | null;
  batchId?: string | null;
  pizzaBuildId?: string | null;
  basedOnId?: string | null;
  title?: string | null;
  bakedAt?: string | null;
  ovenTempF?: number | null;
  bakeMinutes?: number | null;
  surface?: string | null;
  rack?: string | null;
  preheatMinutes?: number | null;
  formula?: {
    [k: string]: number;
  } | null;
  process?: {
    [k: string]: number | string;
  } | null;
  experiment?: string | null;
  rating?: number | null;
  tags?: string[];
  notes?: string | null;
}
export interface BakeSaveAsCrustCreate {
  name: string;
}
export interface BakeSummaryOut {
  last: BakeLogOut | null;
  best: BakeLogOut | null;
  count: number;
}
export interface BakingImportOut {
  slug: string;
  status: string;
  profile: BakingProfileOut | null;
}
export interface BakingProfileOut {
  recipeId: string;
  kind: string;
  kindOverride: string | null;
  status: string;
  reviewReasons: string[];
  isEstimated: boolean;
  flourG: number | null;
  doughG: number | null;
  pieceG: number | null;
  totalPct: number | null;
  hydrationListed: number | null;
  hydrationEffective: number | null;
  fatPct: number | null;
  sugarPct: number | null;
  eggPct: number | null;
  dairyPct: number | null;
  saltPct: number | null;
  wholeGrainPct: number | null;
  prefermentedFlourPct: number | null;
  flourMix: {
    [k: string]: number;
  };
  enrichmentLevel: string | null;
  shelf: string | null;
  leavening: string | null;
  prefermentKind: string | null;
  shapeFamily: string | null;
  totalMinutes: number | null;
  sourceKey: string | null;
  derivedAt: string | null;
  rulesVersion: number;
}
export interface BakingImportRequest {
  url?: string | null;
  text?: string | null;
}
export interface BakingLineOut {
  referenceId: string | null;
  position: number;
  foodId: string | null;
  displayName: string;
  section: string | null;
  role: string;
  stage: string;
  prefermentKind: string | null;
  grams: number | null;
  percent: number | null;
  gramsSource: string;
  isEstimated: boolean;
  waterG: number | null;
  fatG: number | null;
  sugarG: number | null;
  flourClass: string | null;
  isWholeGrain: boolean;
  isDairy: boolean;
  isListedLiquid: boolean;
  extraKind: string | null;
}
export interface BakingLineOverrideIn {
  referenceId: string;
  grams?: number | null;
  role?: BakingRole | null;
  stage?: BakingStage | null;
  hydration?: number | null;
}
export interface BakingLineOverrideOut {
  referenceId: string;
  grams: number | null;
  role: string | null;
  stage: string | null;
  hydration: number | null;
}
export interface BakingOverridesUpdate {
  lines?: BakingLineOverrideIn[];
  clearReferenceIds?: string[];
  kind?: BakingKind | null;
  clearKind?: boolean;
}
export interface BakingRecipeDetailOut {
  recipe: BakingRecipeSummary;
  profile: BakingProfileOut;
  lines: BakingLineOut[];
  overrides: BakingLineOverrideOut[];
  similar: BakingSimilarOut[];
  canEdit: boolean;
}
export interface BakingRecipeSummary {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  image: string | null;
  recipeYield: string | null;
  recipeYieldQuantity: number;
  totalTime: string | null;
  orgUrl: string | null;
  rating: number | null;
  lastMade: string | null;
  dateAdded: string | null;
  householdId: string | null;
  tags: string[];
  categories: string[];
}
export interface BakingSimilarOut {
  direction: string;
  recipe: BakingRecipeSummary;
  profile: BakingProfileOut;
}
export interface BakingRecipeOut {
  recipe: BakingRecipeSummary;
  profile: BakingProfileOut;
}
export interface BakingRecipePagination {
  page: number;
  perPage: number;
  total: number;
  totalPages: number;
  pending: number;
  items: BakingRecipeOut[];
}
export interface BakingRescanOut {
  started: boolean;
  reportId: string | null;
}
export interface BakingScaleItem {
  name: string;
  pluralName?: string | null;
  count: number;
  weightG: number;
}
export interface BakingScaleRequest {
  items:
    | [BakingScaleItem]
    | [BakingScaleItem, BakingScaleItem]
    | [BakingScaleItem, BakingScaleItem, BakingScaleItem]
    | [BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem]
    | [BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem]
    | [BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem, BakingScaleItem]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ]
    | [
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem,
        BakingScaleItem
      ];
  wastePct?: number;
  percentEdits?: {
    [k: string]: number;
  };
  flourMix?: {
    [k: string]: number;
  } | null;
  mode?: BakingScaleMode;
}
export interface BakingSourceOut {
  key: string;
  name: string;
  homeUrl: string;
  domains: string[];
  mode: BakingSourceMode;
  note: string;
}
export interface BakingSyncReport {
  checked: number;
  derived: number;
  failed: number;
  byStatus: {
    [k: string]: number;
  };
}
export interface DoughBatchCreate {
  recipeId?: string | null;
  name: string;
  ballCount?: number;
  form?: DoughBatchForm;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  ballG?: number;
  thicknessGPerSqin?: number | null;
  formula?: {
    [k: string]: number;
  };
  process?: {
    [k: string]: number | string;
  };
  grams?: DoughBatchGrams[];
  timeline?: DoughBatchStep[];
  mode?: DoughBatchMode;
  readyBy?: string | null;
  startedAt?: string | null;
  status?: DoughBatchStatus;
  notes?: string | null;
}
export interface DoughBatchGrams {
  name: string;
  grams: number;
}
export interface DoughBatchStep {
  title: string;
  minutes: number;
  startAt?: string | null;
}
export interface DoughBatchOut {
  recipeId: string | null;
  name: string;
  ballCount: number;
  form: DoughBatchForm;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  ballG: number;
  thicknessGPerSqin: number | null;
  formula: {
    [k: string]: number;
  };
  process: {
    [k: string]: number | string;
  };
  grams: DoughBatchGrams[];
  timeline: DoughBatchStep[];
  mode: DoughBatchMode;
  readyBy: string | null;
  startedAt: string | null;
  status: DoughBatchStatus;
  notes: string | null;
  id: string;
  groupId: string;
  householdId: string;
  userId: string | null;
  createdAt: string | null;
  updateAt: string | null;
}
export interface DoughBatchUpdate {
  recipeId?: string | null;
  name: string;
  ballCount?: number;
  form?: DoughBatchForm;
  diameterIn?: number | null;
  lengthIn?: number | null;
  widthIn?: number | null;
  ballG?: number;
  thicknessGPerSqin?: number | null;
  formula?: {
    [k: string]: number;
  };
  process?: {
    [k: string]: number | string;
  };
  grams?: DoughBatchGrams[];
  timeline?: DoughBatchStep[];
  mode?: DoughBatchMode;
  readyBy?: string | null;
  startedAt?: string | null;
  status?: DoughBatchStatus;
  notes?: string | null;
}
export interface DoughItemTypeCreate {
  key: string;
  name: string;
  pluralName: string;
  defaultWeightG: number;
  shape?: string;
  strandOptions?:
    | []
    | [number]
    | [number, number]
    | [number, number, number]
    | [number, number, number, number]
    | [number, number, number, number, number]
    | [number, number, number, number, number, number]
    | [number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number, number];
}
export interface DoughItemTypeOut {
  key: string;
  name: string;
  pluralName: string;
  defaultWeightG: number;
  shape?: string;
  strandOptions?:
    | []
    | [number]
    | [number, number]
    | [number, number, number]
    | [number, number, number, number]
    | [number, number, number, number, number]
    | [number, number, number, number, number, number]
    | [number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number, number];
  groupId: string;
  id: string;
}
export interface DoughItemTypeSave {
  key: string;
  name: string;
  pluralName: string;
  defaultWeightG: number;
  shape?: string;
  strandOptions?:
    | []
    | [number]
    | [number, number]
    | [number, number, number]
    | [number, number, number, number]
    | [number, number, number, number, number]
    | [number, number, number, number, number, number]
    | [number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number]
    | [number, number, number, number, number, number, number, number, number, number];
  groupId: string;
}
export interface FoodAffinitiesOut {
  foodId: string;
  items: FoodAffinityOut[];
}
export interface FoodAffinityOut {
  foodId: string;
  foodName: string;
  source: string;
  level: number | null;
  strength: number | null;
  isClash: boolean;
  note: string;
}
export interface FoodAffinityIn {
  level?: number | null;
  isClash?: boolean;
  note?: string;
}
export interface FoodProfileIn {
  waterPct?: number | null;
  fatPct?: number | null;
  sugarPct?: number | null;
  proteinPct?: number | null;
  densityGPerMl?: number | null;
  pieceG?: number | null;
  flourClass?: FlourClass | null;
  isWholeGrain?: boolean;
  role?: BakingRole | null;
  salt?: number;
  sweet?: number;
  acid?: number;
  bitter?: number;
  umami?: number;
  fat?: number;
  heat?: number;
  intensity?: number;
  moisture?: number;
  texture?: string;
  melt?: number | null;
  browning?: number | null;
  seasonMonths?: number[] | null;
  dietFlags?: string[];
}
export interface FoodProfileOut {
  waterPct?: number | null;
  fatPct?: number | null;
  sugarPct?: number | null;
  proteinPct?: number | null;
  densityGPerMl?: number | null;
  pieceG?: number | null;
  flourClass?: FlourClass | null;
  isWholeGrain?: boolean;
  role?: BakingRole | null;
  salt?: number;
  sweet?: number;
  acid?: number;
  bitter?: number;
  umami?: number;
  fat?: number;
  heat?: number;
  intensity?: number;
  moisture?: number;
  texture?: string;
  melt?: number | null;
  browning?: number | null;
  seasonMonths?: number[] | null;
  dietFlags?: string[];
  foodId: string;
  isCustomized?: boolean;
}
export interface SeederOut {
  created: number;
  skipped: number;
  message: string;
}
export interface MealieOutModel {}
