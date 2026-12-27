import type { Ref } from "vue";
import type { BakingScaleBody } from "~/lib/api/user/baking";
import type { BakingRecipeDetailOut, BakingScaleMode, DoughItemTypeOut, FlourClass } from "~/lib/api/types/baking";
import {
  computeWorkbench,
  currentFlourMix,
  rebalanceMix,
  workLines,
  type ScaleMode,
  type WorkItem,
  yieldNoun,
} from "~/lib/baking/workbench";

export const RECIPE_ITEM_KEY = "recipe";

export interface WorkbenchLabels {
  recipeItem: string;
  recipeItemPlural: string;
  batch: string;
}

/** State for the bread workbench. All scaling runs in the browser; only saving sends a request. */
export function useDoughWorkbench(
  detail: Ref<BakingRecipeDetailOut | null>,
  itemTypes: Ref<DoughItemTypeOut[]>,
  labels: WorkbenchLabels,
) {
  const items = ref<WorkItem[]>([]);
  const mode = ref<ScaleMode>("items");
  const doughInput = ref(0);
  const flourInput = ref(0);
  const wastePct = ref(0);
  const rowEdits = ref<Record<string, number>>({});
  const flourMix = ref<Record<string, number> | null>(null);
  const starterOn = ref(false);
  const starterG = ref(0);
  const starterHydration = ref(100);

  const lines = computed(() => (detail.value ? workLines(detail.value.lines) : []));

  function recipeItem(): WorkItem {
    const profile = detail.value?.profile;
    const count = detail.value?.recipe.recipeYieldQuantity || 1;
    const weight = profile?.pieceG || (profile?.doughG ? profile.doughG / count : 0);
    const noun = yieldNoun(detail.value?.recipe.recipeYield);
    return {
      key: RECIPE_ITEM_KEY,
      name: noun ?? labels.recipeItem,
      pluralName: noun ?? labels.recipeItemPlural,
      count,
      weightG: Math.round(weight * 10) / 10,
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
      weightG: type.defaultWeightG,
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
    starterOn.value = false;
    starterG.value = 0;
    starterHydration.value = 100;
    doughInput.value = 0;
    flourInput.value = 0;
  }

  const result = computed(() =>
    computeWorkbench({
      lines: lines.value,
      items: items.value,
      mode: mode.value,
      doughG: doughInput.value,
      flourG: flourInput.value,
      wastePct: wastePct.value,
      rowEdits: rowEdits.value,
      flourMix: flourMix.value,
      starter: starterOn.value ? { grams: starterG.value, hydration: starterHydration.value } : null,
    }),
  );

  // Start "I have this much starter" from the preferment the formula already builds.
  watch(starterOn, (on) => {
    if (!on || starterG.value > 0) return;
    const rows = result.value.rows;
    const flour = rows.filter(r => r.role === "flour").reduce((sum, r) => sum + r.buildG, 0);
    const water = rows.filter(r => r.role === "liquid").reduce((sum, r) => sum + r.buildG, 0);
    starterG.value = Math.round(rows.reduce((sum, r) => sum + r.buildG, 0));
    if (flour > 0) starterHydration.value = Math.round((water / flour) * 100);
  });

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
  const scaleFactor = computed(() => {
    const original = detail.value?.profile.doughG;
    return original && result.value.doughG ? result.value.doughG / original : 1;
  });

  watch([detail, itemTypes], reset, { immediate: true });

  return {
    items,
    mode,
    doughInput,
    flourInput,
    wastePct,
    rowEdits,
    flourMix,
    starterOn,
    starterG,
    starterHydration,
    result,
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
