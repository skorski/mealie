import type { ComputedRef, Ref } from "vue";
import { useLocalStorage } from "@vueuse/core";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import type { BakingRecipeDetailOut } from "~/lib/api/types/baking";
import { bakerYeastLines, spreadPct } from "~/lib/baking/baker-yeast";
import type { WorkbenchResult, WorkLine } from "~/lib/baking/workbench";
import {
  calculateYeast,
  convertYeast,
  PREFERMENT_DEFAULTS,
  type FermentationPlan,
  type YeastResult,
} from "~/lib/baking/yeast";

export type BakerYeastMode = "manual" | "calculate";

export interface BakerYeastEntry {
  mode: BakerYeastMode;
  plan: FermentationPlan;
  prefermentHours: number | null;
  prefermentTempF: number | null;
}

/** Yeast clock settings per recipe slug. Kept in this browser only. */
export const BAKER_YEAST_STORAGE_KEY = "baker-yeast-clock";

export const DEFAULT_BREAD_PLAN: FermentationPlan = {
  roomHours: 3,
  coldHours: 0,
  roomTempF: 75,
  coldTempF: 38,
  mixTempF: 77,
};

/**
 * The yeast clock for the Baker panel. In Calculate mode it gives new percentages for the recipe's
 * yeast lines; the workbench applies them like any other edit, so Save Changes writes them.
 * It reads a workbench result without its own edits, so it never depends on its own answer.
 */
export function useBakerYeast(
  detail: Ref<BakingRecipeDetailOut | null>,
  lines: ComputedRef<WorkLine[]>,
  base: ComputedRef<WorkbenchResult>,
) {
  const store = useLocalStorage<Record<string, BakerYeastEntry>>(BAKER_YEAST_STORAGE_KEY, {});
  const { adjustmentPct } = useYeastSettings();
  const slug = computed(() => detail.value?.recipe.slug ?? "");

  const entry = computed<BakerYeastEntry>(() => {
    const saved = store.value[slug.value];
    return {
      mode: saved?.mode ?? "manual",
      plan: { ...DEFAULT_BREAD_PLAN, ...saved?.plan },
      prefermentHours: saved?.prefermentHours ?? null,
      prefermentTempF: saved?.prefermentTempF ?? null,
    };
  });

  function save(patch: Partial<BakerYeastEntry>) {
    if (!slug.value) return;
    store.value = { ...store.value, [slug.value]: { ...entry.value, ...patch } };
  }

  const info = computed(() => bakerYeastLines(lines.value, detail.value?.profile.prefermentKind));
  const available = computed(() => info.value.block === null);

  const mode = computed({
    get: () => (available.value ? entry.value.mode : "manual"),
    set: (m: BakerYeastMode) => save({ mode: m }),
  });
  const active = computed(() => mode.value === "calculate");

  const plan = computed(() => entry.value.plan);
  function setPlan(next: FermentationPlan) {
    save({ plan: next });
  }

  const prefermentBuild = computed(() => {
    const kind = info.value.prefermentKind;
    if (!kind) return null;
    const d = PREFERMENT_DEFAULTS[kind];
    return { hours: entry.value.prefermentHours ?? d.hours, tempF: entry.value.prefermentTempF ?? d.tempF };
  });

  function setPrefermentBuild(next: { hours: number; tempF: number }) {
    save({ prefermentHours: next.hours, prefermentTempF: next.tempF });
  }

  /** Preferment flour that goes in the bowl, as a share of the total flour: on hand, or the recipe's. */
  const prefermentSharePct = computed(() => {
    const r = base.value;
    if (r.onHand && r.flourG > 0) {
      return (r.onHand.prefermentFlourG * 100) / r.flourG;
    }
    return info.value.prefermentFlourPct;
  });

  const result = computed<YeastResult | null>(() => {
    if (!available.value) return null;
    const build = prefermentBuild.value;
    const kind = info.value.prefermentKind;
    return calculateYeast({
      plan: plan.value,
      yeastType: info.value.finalType,
      doughMassG: base.value.doughG,
      preferment: build && kind ? { kind, flourPct: prefermentSharePct.value, hours: build.hours, tempF: build.tempF } : null,
      adjustmentPct: Number(adjustmentPct.value) || 0,
    });
  });

  /** Flour in the preferment the recipe builds. */
  const prefermentFlourG = computed(() => (base.value.flourG * info.value.prefermentFlourPct) / 100);

  /** New percentages for the yeast lines, by line reference. Empty in Manual mode. */
  const lineEdits = computed<Record<string, number>>(() => {
    const r = result.value;
    if (!active.value || !r) return {};
    const i = info.value;
    const edits = spreadPct(i.final, r.finalPct);
    if (i.preferment.length && i.prefermentFlourPct > 0) {
      const inType = convertYeast(r.prefermentPct, i.finalType, i.prefermentType);
      Object.assign(edits, spreadPct(i.preferment, (inType * i.prefermentFlourPct) / 100));
    }
    return edits;
  });

  /** Grams to add when the final mix has no yeast line of its own. */
  const missingFinalG = computed(() => {
    const r = result.value;
    if (!active.value || !r || info.value.final.length) return 0;
    return (r.finalPct * base.value.flourG) / 100;
  });

  return {
    info,
    available,
    mode,
    active,
    plan,
    setPlan,
    prefermentBuild,
    setPrefermentBuild,
    prefermentFlourG,
    result,
    lineEdits,
    missingFinalG,
  };
}
