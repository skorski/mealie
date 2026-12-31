import type { ComputedRef, Ref } from "vue";
import { useLocalStorage } from "@vueuse/core";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import type { BakingRecipeDetailOut } from "~/lib/api/types/baking";
import { bakerYeastLines, spreadPct } from "~/lib/baking/baker-yeast";
import { useBakeTiming } from "~/composables/use-bake-timing";
import { breadTimeline, fitBake, fixedHours, timingFromSteps, type BakeFit, type PrefermentBuild, type RecipeStepLike } from "~/lib/baking/timeline";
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
  /** Changes to the timing the recipe's steps give. */
  plan: Partial<FermentationPlan>;
  prefermentHours: number | null;
  prefermentTempF: number | null;
  prefermentColdHours?: number | null;
  prefermentColdTempF?: number | null;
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
 * The yeast clock and bake timeline for the Baker panel. The recipe's own steps give the starting
 * times and temperatures. In Calculate mode, the default for commercial yeast, it gives new
 * percentages for the recipe's yeast lines; the workbench applies them like any other edit, so
 * Save Changes writes them. It reads a workbench result without its own edits, so it never depends
 * on its own answer.
 */
export function useBakerYeast(
  detail: Ref<BakingRecipeDetailOut | null>,
  lines: ComputedRef<WorkLine[]>,
  base: ComputedRef<WorkbenchResult>,
  steps: Ref<RecipeStepLike[]> = ref([]),
) {
  const store = useLocalStorage<Record<string, BakerYeastEntry>>(BAKER_YEAST_STORAGE_KEY, {});
  const { adjustmentPct } = useYeastSettings();
  const slug = computed(() => detail.value?.recipe.slug ?? "");

  const info = computed(() => bakerYeastLines(lines.value, detail.value?.profile.prefermentKind));
  const available = computed(() => info.value.block === null);

  /** What the recipe's steps say, before any changes here. */
  const fromSteps = computed(() => {
    const kind = info.value.prefermentKind;
    return timingFromSteps(steps.value, DEFAULT_BREAD_PLAN, kind ? PREFERMENT_DEFAULTS[kind] : null);
  });

  const saved = computed(() => store.value[slug.value]);
  /** True after the baker changes the timing or the mode for this recipe. */
  const touched = computed(() => !!saved.value);

  function save(patch: Partial<BakerYeastEntry>) {
    if (!slug.value) return;
    const current: BakerYeastEntry = saved.value ?? { mode: "calculate", plan: {}, prefermentHours: null, prefermentTempF: null };
    store.value = { ...store.value, [slug.value]: { ...current, ...patch } };
  }

  /** Back to the recipe's own times and the calculated yeast. */
  function reset() {
    if (!slug.value) return;
    const { [slug.value]: _, ...rest } = store.value;
    store.value = rest;
  }

  const mode = computed({
    get: () => (available.value ? saved.value?.mode ?? "calculate" : "manual"),
    set: (m: BakerYeastMode) => save({ mode: m }),
  });
  const active = computed(() => mode.value === "calculate");

  const plan = computed<FermentationPlan>(() => ({ ...fromSteps.value.plan, ...saved.value?.plan }));
  function setPlan(next: FermentationPlan) {
    save({ plan: next });
  }

  const prefermentBuild = computed<PrefermentBuild | null>(() => {
    const d = fromSteps.value.preferment;
    if (!info.value.prefermentKind || !d) return null;
    const e = saved.value;
    return {
      hours: e?.prefermentHours ?? d.hours,
      tempF: e?.prefermentTempF ?? d.tempF,
      coldHours: e?.prefermentColdHours ?? d.coldHours,
      coldTempF: e?.prefermentColdTempF ?? d.coldTempF,
    };
  });

  function setPrefermentBuild(next: PrefermentBuild) {
    save({
      prefermentHours: next.hours,
      prefermentTempF: next.tempF,
      prefermentColdHours: next.coldHours,
      prefermentColdTempF: next.coldTempF,
    });
  }

  const timing = useBakeTiming();

  function timelineFor(p: FermentationPlan, preferment = prefermentBuild.value) {
    return breadTimeline({
      steps: steps.value,
      plan: p,
      preferment,
      timed: active.value,
      prefermentReady: !!base.value.onHand,
      hasPreferment: !!detail.value?.profile.prefermentKind || base.value.prefermentTarget.grams > 0,
    });
  }

  /** The rise fitted to the time until ready-by, when the baker asks for it and the yeast is calculated. */
  const fit = computed<BakeFit | null>(() => {
    if (!timing.fitting.value || !active.value) return null;
    const built = base.value.onHand ? null : prefermentBuild.value;
    return fitBake(plan.value, built, fixedHours(timelineFor(plan.value)), timing.availableHours.value);
  });

  /** The plan the yeast and the timeline use: the baker's, or the fitted one. */
  const effectivePlan = computed(() => (fit.value?.possible ? fit.value.plan : plan.value));
  /** The preferment build the yeast and the timeline use, with its fridge time fitted. */
  const effectivePreferment = computed(() => (fit.value?.possible && fit.value.preferment ? fit.value.preferment : prefermentBuild.value));

  /** The recipe's steps, with the fermentation timed by the plan in Calculate mode. */
  const timeline = computed(() => timelineFor(effectivePlan.value, effectivePreferment.value));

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
    const build = effectivePreferment.value;
    const kind = info.value.prefermentKind;
    return calculateYeast({
      plan: effectivePlan.value,
      yeastType: info.value.finalType,
      doughMassG: base.value.doughG,
      preferment: build && kind ? { kind, flourPct: prefermentSharePct.value, ...build } : null,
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
    touched,
    reset,
    plan,
    setPlan,
    prefermentBuild,
    setPrefermentBuild,
    timeline,
    timing,
    fit,
    effectivePlan,
    effectivePreferment,
    prefermentFlourG,
    result,
    lineEdits,
    missingFinalG,
  };
}
