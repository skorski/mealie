import type { Ref } from "vue";
import { useLocalStorage } from "@vueuse/core";
import type { BakingScaleBody } from "~/lib/api/user/baking";
import type { BakingRecipeDetailOut, BakingScaleMode, DoughItemTypeOut, FlourClass } from "~/lib/api/types/baking";
import {
  computeWorkbench,
  currentFlourMix,
  rebalanceMix,
  rowKey,
  workLines,
  type ScaleMode,
  type WorkItem,
  yieldNoun,
} from "~/lib/baking/workbench";
import { bakerScaleFactor, recipeItemSize } from "~/lib/baking/scale";
import { PRODUCT_WEIGHTS_STORAGE_KEY, prefermentHydration } from "~/lib/baking/preferment";
import { useBakerYeast } from "~/composables/use-baker-yeast";
import type { RecipeStepLike } from "~/lib/baking/timeline";

/** Preferment on hand per recipe slug. Kept in this browser only. */
export const ON_HAND_STORAGE_KEY = "baker-preferment-on-hand";

export interface OnHandEntry {
  grams: number | null;
  hydration: number | null;
}

export const RECIPE_ITEM_KEY = "recipe";

export interface WorkbenchLabels {
  recipeItem: string;
  recipeItemPlural: string;
  batch: string;
  /** Name for the preferment row, from the recipe's preferment kind. */
  preferment: () => string;
  water: string;
}

/** State for the bread workbench. All scaling runs in the browser; only saving sends a request. */
export function useDoughWorkbench(
  detail: Ref<BakingRecipeDetailOut | null>,
  itemTypes: Ref<DoughItemTypeOut[]>,
  labels: WorkbenchLabels,
  steps?: Ref<RecipeStepLike[]>,
) {
  const items = ref<WorkItem[]>([]);
  const mode = ref<ScaleMode>("items");
  const doughInput = ref(0);
  const flourInput = ref(0);
  const wastePct = ref(0);
  const rowEdits = ref<Record<string, number>>({});
  const flourMix = ref<Record<string, number> | null>(null);
  const onHandStore = useLocalStorage<Record<string, OnHandEntry>>(ON_HAND_STORAGE_KEY, {});
  const productWeights = useLocalStorage<Record<string, number>>(PRODUCT_WEIGHTS_STORAGE_KEY, {});

  const lines = computed(() => (detail.value ? workLines(detail.value.lines) : []));

  function recipeItem(): WorkItem {
    const profile = detail.value?.profile;
    const { count, weightG } = recipeItemSize(profile?.doughG ?? 0, detail.value?.recipe.recipeYieldQuantity, profile?.pieceG);
    const noun = yieldNoun(detail.value?.recipe.recipeYield);
    return {
      key: RECIPE_ITEM_KEY,
      name: noun ?? labels.recipeItem,
      pluralName: noun ?? labels.recipeItemPlural,
      count,
      weightG,
      strandOptions: [],
      strands: null,
    };
  }

  function fromType(type: DoughItemTypeOut, count = 0): WorkItem {
    const strands = [...(type.strandOptions ?? [])];
    return {
      key: type.key,
      name: type.name,
      pluralName: type.pluralName,
      count,
      weightG: productWeights.value[type.key] ?? type.defaultWeightG,
      strandOptions: strands,
      strands: strands[0] ?? null,
    };
  }

  function reset() {
    const shape = detail.value?.profile.shapeFamily;
    const own = recipeItem();
    const sameName = (t: DoughItemTypeOut) =>
      [t.name, t.pluralName].some(n => n && n.toLowerCase() === own.name.toLowerCase());
    // the recipe's own yield already covers a type with the same name; keep its strand choices
    const twin = itemTypes.value.find(t => t.shape === shape && sameName(t));
    if (twin?.strandOptions?.length) {
      own.strandOptions = [...twin.strandOptions];
      own.strands = twin.strandOptions[0] ?? null;
    }
    items.value = [
      own,
      ...itemTypes.value.filter(t => shape && t.shape === shape && t !== twin).map(t => fromType(t)),
    ];
    mode.value = "items";
    wastePct.value = 0;
    rowEdits.value = {};
    flourMix.value = null;
    doughInput.value = 0;
    flourInput.value = 0;
  }

  const slug = computed(() => detail.value?.recipe.slug ?? "");
  const onHandEntry = computed<OnHandEntry>(() => onHandStore.value[slug.value] ?? { grams: null, hydration: null });

  function setOnHand(patch: Partial<OnHandEntry>) {
    if (!slug.value) return;
    const next = { ...onHandEntry.value, ...patch };
    const { [slug.value]: _, ...rest } = onHandStore.value;
    onHandStore.value = next.grams === null && next.hydration === null ? rest : { ...rest, [slug.value]: next };
  }

  /** Grams of preferment on hand, or null to use what the recipe builds. */
  const onHandG = computed({
    get: () => onHandEntry.value.grams,
    set: (grams: number | null) => setOnHand({ grams: grams !== null && Number.isFinite(grams) && grams >= 0 ? grams : null }),
  });

  function workbench(lineEdits: Record<string, number>) {
    return computeWorkbench({
      lines: lines.value,
      items: items.value,
      mode: mode.value,
      doughG: doughInput.value,
      flourG: flourInput.value,
      wastePct: wastePct.value,
      rowEdits: Object.keys(lineEdits).length ? withoutYeastRows(rowEdits.value) : rowEdits.value,
      lineEdits,
      flourMix: flourMix.value,
      onHand: onHandG.value === null
        ? null
        : { grams: onHandG.value, hydration: onHandHydration.value, name: labels.preferment(), waterName: labels.water },
    });
  }

  /** Row edits without the yeast rows, which the yeast clock sets instead. */
  function withoutYeastRows(edits: Record<string, number>) {
    const keys = new Set([...yeast.info.value.final, ...yeast.info.value.preferment].map(rowKey));
    return Object.fromEntries(Object.entries(edits).filter(([key]) => !keys.has(key)));
  }

  /** The formula without the yeast clock's edits. The yeast clock reads this one. */
  const baseResult = computed(() => workbench({}));
  const yeast = useBakerYeast(detail, lines, baseResult, steps);
  const result = computed(() => (yeast.active.value ? workbench(yeast.lineEdits.value) : baseResult.value));

  /** The recipe preferment's own hydration, rounded, or 100 without one. */
  const targetHydration = computed(() => {
    const h = prefermentHydration(baseResult.value.prefermentTarget);
    return h === null ? 100 : Math.round(h);
  });

  const onHandHydration = computed({
    get: () => onHandEntry.value.hydration ?? targetHydration.value,
    set: (h: number) => setOnHand({ hydration: Number.isFinite(h) && h >= 0 ? h : null }),
  });

  function useTarget() {
    onHandG.value = Math.round(result.value.prefermentTarget.grams);
  }

  function clearOnHand() {
    setOnHand({ grams: null, hydration: null });
  }

  const availableTypes = computed(() => itemTypes.value.filter(t => !items.value.some(i => i.key === t.key)));

  function setMode(next: ScaleMode) {
    doughInput.value = Math.round(result.value.doughG);
    flourInput.value = Math.round(result.value.flourG);
    mode.value = next;
  }

  function setDough(grams: number) {
    doughInput.value = grams;
    mode.value = "dough";
  }

  function setFlour(grams: number) {
    flourInput.value = grams;
    mode.value = "flour";
  }

  function setCount(key: string, count: number) {
    const target = items.value.find(i => i.key === key);
    if (target) {
      target.count = Math.max(0, Math.round(count));
      mode.value = "items";
    }
  }

  function setWeight(key: string, weightG: number) {
    const target = items.value.find(i => i.key === key);
    if (target && weightG >= 0) {
      target.weightG = weightG;
      mode.value = "items";
      if (key !== RECIPE_ITEM_KEY && weightG > 0) {
        productWeights.value = { ...productWeights.value, [key]: weightG };
      }
    }
  }

  function setStrands(key: string, strands: number) {
    const target = items.value.find(i => i.key === key);
    if (target) {
      target.strands = strands;
    }
  }

  function addType(type: DoughItemTypeOut) {
    items.value.push(fromType(type, 1));
    mode.value = "items";
  }

  function removeItem(key: string) {
    items.value = items.value.filter(i => i.key !== key);
  }

  function setRowPct(key: string, pct: number) {
    rowEdits.value = { ...rowEdits.value, [key]: pct };
  }

  function resetRow(key: string) {
    const { [key]: _, ...rest } = rowEdits.value;
    rowEdits.value = rest;
  }

  function startMix() {
    flourMix.value = { ...currentFlourMix(lines.value) };
  }

  function setMix(cls: string, value: number) {
    flourMix.value = rebalanceMix(flourMix.value ?? currentFlourMix(lines.value), cls, value);
  }

  function addMixClass(cls: string) {
    const mix = { ...(flourMix.value ?? currentFlourMix(lines.value)) };
    if (!(cls in mix)) {
      mix[cls] = 0;
    }
    flourMix.value = rebalanceMix(mix, cls, 10);
  }

  function removeMixClass(cls: string) {
    if (!flourMix.value) {
      return;
    }
    const { [cls]: removed = 0, ...rest } = flourMix.value;
    const keys = Object.keys(rest);
    if (!keys.length) {
      return;
    }
    rest[keys[0]!] = (rest[keys[0]!] ?? 0) + removed;
    flourMix.value = rest;
  }

  function clearMix() {
    flourMix.value = null;
  }

  function scaleBody(saveMode: BakingScaleMode): BakingScaleBody {
    const r = result.value;
    const scaleItems
      = mode.value === "items"
        ? items.value
            .filter(i => i.count > 0 && i.weightG > 0)
            .map(i => ({ name: i.name, pluralName: i.pluralName, count: i.count, weightG: i.weightG }))
        : [{ name: labels.batch, pluralName: labels.batch, count: 1, weightG: Math.round(r.doughG * 10) / 10 }];
    const mix = flourMix.value
      ? (Object.fromEntries(
          Object.entries(flourMix.value)
            .filter(([, v]) => v > 0)
            .map(([k, v]) => [k, Math.round(v * 1000) / 1000]),
        ) as Partial<Record<FlourClass, number>>)
      : null;
    if (mix) {
      // rounding can leave the sum a hair off 100; give the difference to the largest class
      const keys = Object.keys(mix) as FlourClass[];
      const largest = keys.sort((a, b) => (mix[b] ?? 0) - (mix[a] ?? 0))[0]!;
      mix[largest] = (mix[largest] ?? 0) + 100 - Object.values(mix).reduce((a, b) => a + (b ?? 0), 0);
    }
    const percentEdits = Object.fromEntries(Object.entries(r.percentEdits).filter(([ref]) => !ref.startsWith("mix:")));
    return { items: scaleItems, wastePct: wastePct.value, percentEdits, flourMix: mix, mode: saveMode };
  }

  /** How much bigger this batch is than the recipe as written. Shopping lists use it. */
  const scaleFactor = computed(() => bakerScaleFactor(result.value.doughG, detail.value?.profile.doughG));

  watch([detail, itemTypes], reset, { immediate: true });

  return {
    items,
    mode,
    doughInput,
    flourInput,
    wastePct,
    rowEdits,
    flourMix,
    onHandG,
    onHandHydration,
    targetHydration,
    useTarget,
    clearOnHand,
    result,
    yeast,
    availableTypes,
    scaleFactor,
    reset,
    setMode,
    setDough,
    setFlour,
    setCount,
    setWeight,
    setStrands,
    addType,
    removeItem,
    setRowPct,
    resetRow,
    startMix,
    setMix,
    addMixClass,
    removeMixClass,
    clearMix,
    scaleBody,
  };
}
