import { useUserApi } from "~/composables/api";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import { route } from "~/lib/api/base/route";
import type { BakeLogOut, DoughBatchOut } from "~/lib/api/types/baking";
import type { CrustCatalogOut } from "~/lib/api/types/pizza";
import { cToF, fToC, ovenDegrees } from "~/lib/baking/yeast";
import { QUICK_TAGS, SURFACES, type BakeSetting, type SettingValue } from "~/lib/pizza/bake-compare";

const catalog = ref<CrustCatalogOut | null>(null);
let catalogRequest: Promise<void> | null = null;

/** The crust families, crust recipes and published formulas, fetched once and shared. */
export function useCrustCatalog() {
  const api = useUserApi();
  function load() {
    catalogRequest ??= api.pizza.getCrusts().then(({ data }) => {
      catalog.value = data ?? null;
      if (!data) catalogRequest = null;
    });
    return catalogRequest;
  }
  return { catalog, load };
}

/** The household's dough batches made from a recipe, newest first. */
export async function fetchBatches(recipeId: string): Promise<DoughBatchOut[]> {
  const api = useUserApi();
  const { data } = await api.pizza.requests.get<DoughBatchOut[]>(route("/api/baking/batches", { recipe_id: recipeId }));
  return data ?? [];
}

const UNIT_BY_SUFFIX: [string, string][] = [["_hours", " h"], ["_minutes", " min"], ["_days", " d"], ["_pct", "%"], ["_g", " g"]];
const OVEN_LABEL: Record<string, string> = {
  ovenTempF: "oven",
  bakeMinutes: "bake",
  surface: "surface",
  rack: "rack",
  preheatMinutes: "preheat",
};

function rawKey(key: string) {
  return key.includes(":") ? key.split(":")[1]! : key;
}

function humanize(key: string) {
  const words = key.replace(/_(pct|g|f)$/, "").replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Words and numbers for bakes, in the site's language and temperature unit. */
export function useBakeFormat() {
  const i18n = useI18n();
  const { tempUnit } = useYeastSettings();

  // Fields show the exact whole degree, so the value does not change while the baker types.
  const toUnit = (f: number) => Math.round(tempUnit.value === "C" ? fToC(f) : f);
  const fromUnit = (v: number) => Math.round(tempUnit.value === "C" ? cToF(v) : v);
  // Bakes record only oven temperatures, so the text reads like the oven dial on the timeline.
  const tempText = (f: number) => `${ovenDegrees(f, tempUnit.value)}°${tempUnit.value}`;

  function known(prefix: string, key: string) {
    const path = `pizza.bakes.${prefix}.${key}`;
    return i18n.te(path) ? i18n.t(path) : null;
  }

  function settingLabel(key: string) {
    if (OVEN_LABEL[key]) return i18n.t(`pizza.bakes.setting.${OVEN_LABEL[key]}`);
    const name = rawKey(key);
    return known("setting", name) ?? humanize(name);
  }

  function unitOf(key: string) {
    if (key.startsWith("formula:")) return "%";
    return UNIT_BY_SUFFIX.find(([suffix]) => key.endsWith(suffix))?.[1] ?? "";
  }

  function choiceText(prefix: string, value: string) {
    return known(prefix, value) ?? value;
  }

  function valueText(key: string, value: SettingValue) {
    if (value === null || value === "") return "—";
    if (key === "ovenTempF") return tempText(Number(value));
    if (key === "surface") return choiceText("surface", String(value));
    if (key === "bakeMinutes" || key === "preheatMinutes") return `${value} min`;
    return `${value}${unitOf(key)}`;
  }

  /** A setting as a short phrase: "550°F", "Steel", "Cure 24 h". */
  function settingText(setting: BakeSetting) {
    if (setting.key === "ovenTempF" || setting.key === "surface") return valueText(setting.key, setting.value);
    return `${settingLabel(setting.key)} ${valueText(setting.key, setting.value)}`;
  }

  const tagText = (tag: string) => choiceText("tag", tag);
  const surfaces = computed(() => SURFACES.map(value => ({ value, title: choiceText("surface", value) })));
  const quickTags = computed(() => QUICK_TAGS.map(value => ({ value, title: tagText(value) })));

  function dayText(iso: string) {
    return new Intl.DateTimeFormat(i18n.locale.value, { weekday: "long", month: "short", day: "numeric" }).format(new Date(iso));
  }

  function shortDate(iso: string) {
    return new Intl.DateTimeFormat(i18n.locale.value, { month: "short", day: "numeric" }).format(new Date(iso));
  }

  function timeText(iso: string) {
    return new Intl.DateTimeFormat(i18n.locale.value, { hour: "numeric", minute: "2-digit" }).format(new Date(iso));
  }

  return { tempUnit, toUnit, fromUnit, settingLabel, unitOf, valueText, settingText, tagText, surfaces, quickTags, dayText, shortDate, timeText };
}

/** Names for the recipes and pizza builds that bakes were made from. */
export function useBakeNames() {
  const api = useUserApi();
  const { catalog, load: loadCatalog } = useCrustCatalog();
  const recipeNames = ref<Record<string, string>>({});
  const buildNames = ref<Record<string, string>>({});

  async function loadFor(bakes: BakeLogOut[]) {
    await loadCatalog();
    const names: Record<string, string> = Object.fromEntries((catalog.value?.crusts ?? []).map(c => [c.recipeId, c.name]));
    const missing = [...new Set(bakes.map(b => b.recipeId).filter((id): id is string => !!id && !names[id]))];
    const fetched = await Promise.all(missing.map(id => api.recipes.getOne(id)));
    fetched.forEach(({ data }) => data?.id && (names[data.id] = data.name ?? ""));
    recipeNames.value = names;
    if (bakes.some(b => b.pizzaBuildId)) {
      const { data } = await api.pizza.getBuilds();
      buildNames.value = Object.fromEntries((data ?? []).map(b => [b.id, b.name]));
    }
  }

  function nameOf(bake: Pick<BakeLogOut, "recipeId" | "pizzaBuildId" | "title">) {
    return (bake.pizzaBuildId && buildNames.value[bake.pizzaBuildId])
      || (bake.recipeId && recipeNames.value[bake.recipeId])
      || bake.title
      || "";
  }

  return { recipeNames, buildNames, loadFor, nameOf };
}
