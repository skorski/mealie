import { useUserApi } from "~/composables/api";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import type { CrustCatalogOut, CrustFamilyOut, CrustOut } from "~/lib/api/types/pizza";
import { formatParam, formatRange, rangeHint, type RangeLike } from "~/lib/pizza/crusts";

const catalog = ref<CrustCatalogOut | null>(null);
let request: Promise<void> | null = null;

/** House crusts before the user's own, then by name. */
function byHouseThenName(a: CrustOut, b: CrustOut): number {
  return Number(a.isMine) - Number(b.isMine) || a.name.localeCompare(b.name);
}

/** The crust catalog: families with their ranges and the crust recipes, fetched once and shared. */
export function useCrusts() {
  const api = useUserApi();

  function load(): Promise<void> {
    request ??= api.pizza.getCrusts().then(({ data }) => {
      catalog.value = data ?? null;
      if (!data) request = null;
    });
    return request;
  }

  const crusts = computed(() => [...(catalog.value?.crusts ?? [])].sort(byHouseThenName));
  const families = computed(() => new Map((catalog.value?.families ?? []).map(f => [f.key, f])));

  function crustBySlug(slug: string | null | undefined): CrustOut | null {
    return crusts.value.find(c => c.slug === slug) ?? null;
  }

  function crustByRecipe(recipeId: string | null | undefined): CrustOut | null {
    return crusts.value.find(c => c.recipeId === recipeId) ?? null;
  }

  /** The crusts made for a style, house first then the user's own. */
  function crustsForStyle(styleKey: string | null | undefined): CrustOut[] {
    return styleKey ? crusts.value.filter(c => c.styleKeys.includes(styleKey)) : [];
  }

  function familyOf(crust: CrustOut | null | undefined): CrustFamilyOut | null {
    return crust ? (families.value.get(crust.family) ?? null) : null;
  }

  return { crusts, load, crustBySlug, crustByRecipe, crustsForStyle, familyOf };
}

/** A crust setting's name and value as the baker reads them, in their temperature unit. */
export function useParamText() {
  const i18n = useI18n();
  const { tempUnit } = useYeastSettings();

  function label(key: string): string {
    const path = `pizza.crust.param.${key}`;
    return i18n.te(path) ? i18n.t(path) : key;
  }

  const value = (key: string, v: number) => formatParam(key, v, tempUnit.value);
  const range = (key: string, low: number, high: number) => formatRange(key, low, high, tempUnit.value);
  const hint = (key: string, v: number, r: RangeLike) => rangeHint(key, v, r, tempUnit.value);

  return { label, value, range, hint };
}
