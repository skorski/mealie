import type { BakeLogCreate, BakeLogOut, BakeLogUpdate, BakePhotoOut, BakePhotoTag } from "~/lib/api/types/baking";

/** One-tap words for how a bake came out, stored on the bake as these keys. */
export const QUICK_TAGS = [
  "crisp",
  "cracker-snap",
  "chewy",
  "bready",
  "gummy-center",
  "pale-bottom",
  "burnt-bottom",
  "dark-edge",
  "stuck-to-pan",
  "tore-when-rolling",
  "shrank-back",
  "perfect",
] as const;

export const SURFACES = ["steel", "stone", "sheet-pan", "cast-iron", "detroit-pan", "deep-dish-pan"] as const;

export const PHOTO_TAGS: BakePhotoTag[] = ["top", "underside", "crumb", "slice", "dough"];

/** The oven settings a bake records in its own columns. */
const OVEN_KEYS = ["ovenTempF", "bakeMinutes", "surface", "rack", "preheatMinutes"] as const;
type OvenKey = (typeof OVEN_KEYS)[number];

export type SettingValue = number | string | null;

/** A setting of a bake: an oven column, or a key of its process or formula, as `process:cure_hours`. */
export interface BakeSetting {
  key: string;
  value: SettingValue;
}

const SETTING_FIELDS: (keyof BakeLogCreate)[] = [
  "recipeId",
  "batchId",
  "pizzaBuildId",
  "basedOnId",
  "title",
  "bakedAt",
  ...OVEN_KEYS,
  "formula",
  "process",
  "experiment",
  "rating",
  "tags",
  "notes",
];

/** The whole bake as an update body: the server replaces every field, so nothing may be left out. */
export function updateBody(bake: BakeLogOut, patch: BakeLogUpdate = {}): BakeLogUpdate {
  const body = Object.fromEntries(SETTING_FIELDS.map(field => [field, bake[field as keyof BakeLogOut]]));
  return { ...body, ...patch } as BakeLogUpdate;
}

/** A new bake that starts from another: the same subject, formula, process and oven, nothing about how it came out. */
export function startFrom(bake: BakeLogOut | null): BakeLogCreate {
  if (!bake) return { tags: [] };
  return {
    recipeId: bake.recipeId,
    batchId: bake.batchId,
    pizzaBuildId: bake.pizzaBuildId,
    ovenTempF: bake.ovenTempF,
    bakeMinutes: bake.bakeMinutes,
    surface: bake.surface,
    rack: bake.rack,
    preheatMinutes: bake.preheatMinutes,
    formula: bake.formula ? { ...bake.formula } : null,
    process: bake.process ? { ...bake.process } : null,
    tags: [],
  };
}

/** Every setting a bake has a value for, oven first, then process, then formula. */
function settingsOf(bake: Pick<BakeLogOut, OvenKey | "process" | "formula">): BakeSetting[] {
  const oven = OVEN_KEYS.map(key => ({ key, value: bake[key] ?? null })).filter(s => s.value !== null && s.value !== "");
  const process = Object.entries(bake.process ?? {}).map(([k, value]) => ({ key: `process:${k}`, value }));
  const formula = Object.entries(bake.formula ?? {}).map(([k, value]) => ({ key: `formula:${k}`, value }));
  return [...oven, ...process, ...formula];
}

function settingMap(bake: BakeLogOut) {
  return new Map(settingsOf(bake).map(s => [s.key, s.value]));
}

/** The settings of `bake` whose value differs from `base`, in the order the bake lists them. */
export function changedFrom(bake: BakeLogOut, base: BakeLogOut | null): BakeSetting[] {
  if (!base || base.id === bake.id) return [];
  const before = settingMap(base);
  return settingsOf(bake).filter(s => before.get(s.key) !== s.value);
}

export interface CompareRow {
  key: string;
  values: SettingValue[];
}

/** One row per setting that isn't the same in every bake, so a comparison shows only what changed. */
export function compareRows(bakes: BakeLogOut[]): CompareRow[] {
  const maps = bakes.map(settingMap);
  const keys = [...new Set(bakes.flatMap(b => settingsOf(b).map(s => s.key)))];
  return keys
    .map(key => ({ key, values: maps.map(m => m.get(key) ?? null) }))
    .filter(row => new Set(row.values).size > 1);
}

/** The photo tags that at least one of the bakes has, in the usual order, so photos line up by tag. */
export function photoTagsIn(bakes: BakeLogOut[]): BakePhotoTag[] {
  const present = new Set(bakes.flatMap(b => b.photos.map(p => p.tag)));
  return [...PHOTO_TAGS, "other" as BakePhotoTag].filter(tag => present.has(tag));
}

export function firstPhoto(bake: BakeLogOut, tag: BakePhotoTag): BakePhotoOut | null {
  return bake.photos.find(p => p.tag === tag) ?? null;
}

/** The underside first, the way you check a crust, then the rest in order. */
export function thumbnails(bake: BakeLogOut, count = 3): BakePhotoOut[] {
  const rank = (p: BakePhotoOut) => (p.tag === "underside" ? -1 : PHOTO_TAGS.indexOf(p.tag));
  return [...bake.photos].sort((a, b) => rank(a) - rank(b) || a.position - b.position).slice(0, count);
}

export interface BakeDay {
  day: string;
  bakes: BakeLogOut[];
}

function localDay(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Bakes grouped by the local day they were baked, keeping their order. */
export function groupByDay(bakes: BakeLogOut[]): BakeDay[] {
  const days: BakeDay[] = [];
  for (const bake of bakes) {
    const day = localDay(bake.bakedAt);
    const last = days.at(-1);
    if (last?.day === day) last.bakes.push(bake);
    else days.push({ day, bakes: [bake] });
  }
  return days;
}

/** Adds the tag if it's missing and removes it if it's there. */
export function toggleTag(tags: string[], tag: string): string[] {
  return tags.includes(tag) ? tags.filter(t => t !== tag) : [...tags, tag];
}
