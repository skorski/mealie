import { useLocalStorage } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import type { BakingRecipeOut, DoughBatchOut } from "~/lib/api/types/baking";
import type { PizzaStyleOut } from "~/lib/api/types/pizza";
import {
  DOUGH_PRODUCTS,
  PREFERMENT_HYDRATION,
  PRODUCT_WEIGHTS_STORAGE_KEY,
  productMixTotal,
  splitPreferment,
  withWeightOverrides,
} from "~/lib/baking/preferment";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import { useBakeTiming } from "~/composables/use-bake-timing";
import { useCrusts } from "~/composables/use-crusts";
import { bakeNote, crustFormula, crustSetup } from "~/lib/pizza/crusts";
import { fitBake, fixedHours, pizzaTimeline, type BakeFit, type PrefermentBuild } from "~/lib/baking/timeline";
import {
  calculateYeast,
  isCommercialPreferment,
  PREFERMENT_DEFAULTS,
  type CommercialPreferment,
  type FermentationPlan,
  type YeastResult,
} from "~/lib/baking/yeast";
import {
  areaSqIn,
  ballWeightFromThickness,
  calculateDough,
  convertYeastPct,
  doughToMix,
  fermentationSchedule,
  formulaFromBaking,
  formulaFromStyle,
  formulaTotalPct,
  PREFERMENT_KINDS,
  prefermentTarget,
  roundedStarterPct,
  sizeFromStyle,
  thicknessFromBall,
  type DoughFormula,
  type FormulaLine,
  type FormulaSource,
  type PizzaShape,
  type PrefermentKind,
  type RowNames,
  type SizeMode,
  type YeastType,
} from "~/lib/pizza/dough-calculator";

export interface DoughCalculatorState {
  initialized: boolean;
  ballCount: number;
  sizeMode: SizeMode;
  styleKey: string | null;
  shape: PizzaShape;
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  gPerSqIn: number | null;
  ballG: number | null;
  source: FormulaSource;
  recipeSlug: string | null;
  recipeName: string | null;
  flours: FormulaLine[];
  hydrationPct: number | null;
  saltPct: number | null;
  oilPct: number | null;
  sugarPct: number | null;
  oilName: string | null;
  sugarName: string | null;
  extras: FormulaLine[];
  yeastType: YeastType;
  yeastPctOverride: number | null;
  roomHours: number | null;
  coldHours: number | null;
  roomTempF: number | null;
  coldTempF: number | null;
  /** Dough temperature at the end of mixing. Null to use the chart's baseline. */
  mixTempF: number | null;
  /** Hours of the room time that are the final proof or warm-up. Null for the usual split. */
  proofHours?: number | null;
  wastePct: number | null;
  /** How many of each product, by key, for scaling by products. */
  productCounts: Record<string, number>;
  prefermentKind: PrefermentKind;
  prefermentFlourPct: number | null;
  prefermentHydrationPct: number | null;
  /** Grams of preferment on hand. Null to use what the formula calls for. */
  onHandG: number | null;
  /** The preferment build. Null for the kind's usual time and temperature. */
  prefermentHours: number | null;
  prefermentTempF: number | null;
  /** Fridge time after the preferment's warm build. */
  prefermentColdHours?: number | null;
  prefermentColdTempF?: number | null;
  /** The crust recipe the formula, size, rise and bake came from. */
  crustSlug?: string | null;
  /** Hours at the end of the fridge time that a rolled crust cures uncovered. */
  cureHours?: number | null;
  /** The crust's own yeast over what the chart gives for its schedule, so the yeast follows the time from there. */
  yeastAnchor?: number | null;
  bakeTempF?: number | null;
  bakeMinutes?: number | null;
}

/** The crust fields when the formula does not come from a crust. */
const NO_CRUST = { crustSlug: null, cureHours: null, yeastAnchor: null, bakeTempF: null, bakeMinutes: null };
/** How far a crust's yeast may sit from the chart's, either way. */
const ANCHOR_LIMITS = [0.2, 5] as const;

const STORAGE_KEY = "pizza-dough-calculator";

function defaults(): DoughCalculatorState {
  return {
    initialized: false,
    ballCount: 4,
    sizeMode: "size",
    styleKey: null,
    shape: "round",
    diameterIn: 12,
    lengthIn: 14,
    widthIn: 10,
    gPerSqIn: 2.65,
    ballG: 250,
    source: "style",
    recipeSlug: null,
    recipeName: null,
    flours: [],
    hydrationPct: 62,
    saltPct: 2.5,
    oilPct: 0,
    sugarPct: 0,
    oilName: null,
    sugarName: null,
    extras: [],
    yeastType: "instant",
    yeastPctOverride: null,
    roomHours: 2,
    coldHours: 24,
    roomTempF: 70,
    coldTempF: 38,
    mixTempF: 77,
    wastePct: 2,
    productCounts: {},
    prefermentKind: "none",
    prefermentFlourPct: 30,
    prefermentHydrationPct: 100,
    onHandG: null,
    prefermentHours: null,
    prefermentTempF: null,
    proofHours: null,
    prefermentColdHours: null,
    prefermentColdTempF: null,
    ...NO_CRUST,
  };
}

/** A cleared number field gives an empty string or null. */
function num(value: number | string | null | undefined, fallback = 0): number {
  const n = typeof value === "string" ? Number.parseFloat(value) : value;
  return typeof n === "number" && Number.isFinite(n) ? n : fallback;
}

function queryNumber(value: unknown): number | null {
  const raw = Array.isArray(value) ? value[0] : value;
  if (typeof raw !== "string" || raw === "") {
    return null;
  }
  const n = Number.parseFloat(raw);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function queryString(value: unknown): string | null {
  const raw = Array.isArray(value) ? value[0] : value;
  return typeof raw === "string" && raw ? raw : null;
}

/** State and data for the pizza dough ball calculator. The inputs persist in local storage. */
export function useDoughCalculator() {
  const api = useUserApi();
  const i18n = useI18n();
  const route = useRoute();
  const router = useRouter();
  const crusts = useCrusts();

  const state = useLocalStorage<DoughCalculatorState>(STORAGE_KEY, defaults(), { mergeDefaults: true });
  const productWeights = useLocalStorage<Record<string, number>>(PRODUCT_WEIGHTS_STORAGE_KEY, {});
  const styles = ref<PizzaStyleOut[]>([]);
  const recipes = ref<BakingRecipeOut[]>([]);
  const loaded = ref(false);
  const loadingRecipe = ref(false);
  const recipeError = ref("");

  const rowNames = computed<RowNames>(() => ({
    flour: i18n.t("pizza.dough-calc.flour"),
    water: i18n.t("pizza.dough-calc.water"),
    salt: i18n.t("pizza.dough-calc.salt"),
    oil: i18n.t("pizza.dough-calc.oil"),
    sugar: i18n.t("pizza.dough-calc.sugar"),
    yeast: {
      instant: i18n.t("pizza.dough-calc.yeast-type.instant"),
      active_dry: i18n.t("pizza.dough-calc.yeast-type.active_dry"),
      fresh: i18n.t("pizza.dough-calc.yeast-type.fresh"),
      starter: i18n.t("pizza.dough-calc.yeast-type.starter"),
    },
    preferment: Object.fromEntries(
      PREFERMENT_KINDS.map(k => [k, k === "none" ? i18n.t("baking.preferment") : i18n.t(`baking.preferment-${k}`)]),
    ) as Record<PrefermentKind, string>,
  }));

  const style = computed(() => styles.value.find(s => s.key === state.value.styleKey) ?? null);

  // ------------------------------------------------------------------ size

  const area = computed(() =>
    areaSqIn({
      shape: state.value.shape,
      diameterIn: num(state.value.diameterIn),
      lengthIn: num(state.value.lengthIn),
      widthIn: num(state.value.widthIn),
    }),
  );

  // ------------------------------------------------------------------ products

  const products = computed(() =>
    withWeightOverrides(DOUGH_PRODUCTS, productWeights.value).map(p => ({
      ...p,
      count: Math.max(0, Math.floor(num(state.value.productCounts[p.key]))),
    })),
  );
  const productsG = computed(() => productMixTotal(products.value));

  function setProductCount(key: string, count: number | string | null) {
    state.value.productCounts = { ...state.value.productCounts, [key]: Math.max(0, Math.floor(num(count))) };
  }

  function setProductWeight(key: string, weight: number | string | null) {
    const w = num(weight);
    if (w > 0) {
      productWeights.value = { ...productWeights.value, [key]: w };
    }
  }

  function clearProducts() {
    state.value.productCounts = {};
  }

  const ballG = computed(() => {
    if (state.value.sizeMode === "products") return productsG.value;
    return state.value.sizeMode === "size"
      ? ballWeightFromThickness(area.value, num(state.value.gPerSqIn))
      : Math.max(0, num(state.value.ballG));
  });

  const thickness = computed(() => {
    if (state.value.sizeMode === "products") return null;
    return state.value.sizeMode === "size" ? num(state.value.gPerSqIn) || null : thicknessFromBall(ballG.value, area.value);
  });

  // ------------------------------------------------------------------ formula

  const { adjustmentPct } = useYeastSettings();

  const plan = computed<FermentationPlan>(() => ({
    roomHours: num(state.value.roomHours),
    coldHours: num(state.value.coldHours),
    roomTempF: num(state.value.roomTempF, 70),
    coldTempF: num(state.value.coldTempF, 38),
    mixTempF: state.value.mixTempF === null || (state.value.mixTempF as unknown) === "" ? null : num(state.value.mixTempF, 77),
    proofHours: state.value.proofHours === null || state.value.proofHours === undefined ? null : num(state.value.proofHours),
  }));

  function setPlan(next: FermentationPlan) {
    Object.assign(state.value, next);
  }

  const timing = useBakeTiming();

  /** The commercial-yeast preferment on its own clock, or null. A "levain" with commercial yeast counts as a generic preferment. */
  const prefermentClockKind = computed<CommercialPreferment | null>(() => {
    const kind = state.value.prefermentKind;
    if (state.value.yeastType === "starter" || kind === "none") return null;
    return isCommercialPreferment(kind) ? kind : "preferment";
  });

  const prefermentBuild = computed(() => {
    const kind = prefermentClockKind.value;
    if (!kind) return null;
    const d = PREFERMENT_DEFAULTS[kind];
    return {
      hours: num(state.value.prefermentHours, d.hours),
      tempF: num(state.value.prefermentTempF, d.tempF),
      coldHours: num(state.value.prefermentColdHours, 0),
      coldTempF: num(state.value.prefermentColdTempF, num(state.value.coldTempF, 38)),
    };
  });

  function setPrefermentBuild(next: PrefermentBuild) {
    state.value.prefermentHours = next.hours;
    state.value.prefermentTempF = next.tempF;
    state.value.prefermentColdHours = next.coldHours;
    state.value.prefermentColdTempF = next.coldTempF;
  }

  /** Flour in the formula without yeast, so the yeast clock does not depend on its own answer. */
  const flourBeforeYeastG = computed(() => {
    const total = formulaTotalPct({ ...formulaBase.value, yeastPct: 0 });
    return (doughToMix(ballCount.value, ballG.value, num(state.value.wastePct)) * 100) / total;
  });

  /** Share of the total flour in the preferment that goes in the bowl: on hand, or the formula's. */
  const prefermentSharePct = computed(() => {
    if (!prefermentClockKind.value) return 0;
    if (onHandG.value !== null && flourBeforeYeastG.value > 0) {
      return (splitPreferment(onHandG.value, num(state.value.prefermentHydrationPct, 100)).flourG * 100) / flourBeforeYeastG.value;
    }
    return num(state.value.prefermentFlourPct);
  });

  function timelineFor(p: FermentationPlan, preferment = prefermentBuild.value) {
    return pizzaTimeline({
      plan: p,
      preferment,
      prefermentReady: onHandG.value !== null,
      showPreferment: state.value.yeastType !== "starter",
      bakeNote: state.value.crustSlug ? bakeNote(num(state.value.bakeTempF), num(state.value.bakeMinutes)) : style.value?.bakeNote,
      cureHours: state.value.cureHours,
    });
  }

  /** The rise fitted to the time until ready-by, when the baker asks for it. */
  const fit = computed<BakeFit | null>(() => {
    if (!timing.fitting.value) return null;
    const built = onHandG.value !== null ? null : prefermentBuild.value;
    return fitBake(plan.value, built, fixedHours(timelineFor(plan.value)), timing.availableHours.value);
  });

  /** The plan the yeast and the timeline use: the baker's, or the fitted one. */
  const effectivePlan = computed(() => (fit.value?.possible ? fit.value.plan : plan.value));
  /** The preferment build the yeast and the timeline use, with its fridge time fitted. */
  const effectivePreferment = computed(() => (fit.value?.possible && fit.value.preferment ? fit.value.preferment : prefermentBuild.value));

  const yeastResult = computed<YeastResult | null>(() => {
    const type = state.value.yeastType;
    const build = effectivePreferment.value;
    if (type === "starter") return null;
    return calculateYeast({
      plan: effectivePlan.value,
      yeastType: type,
      doughMassG: ballG.value,
      preferment: build && prefermentClockKind.value
        ? { kind: prefermentClockKind.value, flourPct: prefermentSharePct.value, ...build }
        : null,
      adjustmentPct: ((1 + num(adjustmentPct.value) / 100) * num(state.value.yeastAnchor, 1) - 1) * 100,
    });
  });

  /** Suggested yeast for the final mix to 0.001%, or starter to 0.5%. */
  const suggestedPct = computed(() =>
    state.value.yeastType === "starter"
      ? roundedStarterPct(effectivePlan.value)
      : Math.round((yeastResult.value?.finalPct ?? 0) * 1000) / 1000,
  );
  const yeastPct = computed(() => state.value.yeastPctOverride ?? suggestedPct.value);

  const formulaBase = computed<DoughFormula>(() => ({
    flours: state.value.flours.map(f => ({ ...f, pct: num(f.pct) })),
    hydrationPct: num(state.value.hydrationPct),
    saltPct: num(state.value.saltPct),
    oilPct: num(state.value.oilPct),
    sugarPct: num(state.value.sugarPct),
    extras: state.value.extras.map(e => ({ ...e, pct: num(e.pct) })),
    yeastType: state.value.yeastType,
    yeastPct: state.value.yeastType === "starter" ? num(yeastPct.value) : 0,
    oilName: state.value.oilName,
    sugarName: state.value.sugarName,
    prefermentKind: state.value.prefermentKind,
    prefermentFlourPct: num(state.value.prefermentFlourPct),
    prefermentHydrationPct: num(state.value.prefermentHydrationPct, 100),
  }));

  const formula = computed<DoughFormula>(() => ({ ...formulaBase.value, yeastPct: num(yeastPct.value) }));

  /** Flour in the preferment the formula builds, for the yeast that goes into it. */
  const prefermentFlourG = computed(() => {
    const r = result.value;
    return r ? (prefermentTarget(formula.value, r.flourG)?.flourG ?? 0) : 0;
  });

  const ballCount = computed(() =>
    state.value.sizeMode === "products" ? 1 : Math.max(0, Math.floor(num(state.value.ballCount))),
  );

  const result = computed(() => {
    if (!(ballCount.value > 0) || !(ballG.value > 0)) {
      return null;
    }
    return calculateDough(
      {
        ballCount: ballCount.value,
        ballG: ballG.value,
        wastePct: num(state.value.wastePct),
        formula: formula.value,
        onHandG: onHandG.value,
      },
      rowNames.value,
    );
  });

  const schedule = computed(() => fermentationSchedule(effectivePlan.value));
  const timeline = computed(() => timelineFor(effectivePlan.value, effectivePreferment.value));

  // ------------------------------------------------------------------ preferment

  const onHandG = computed(() => {
    const raw = state.value.onHandG as number | string | null;
    if (raw === null || raw === "") return null;
    const n = num(raw, -1);
    return n >= 0 ? n : null;
  });

  /** The formula uses a starter or a preferment. */
  const hasPreferment = computed(() => state.value.yeastType === "starter" || state.value.prefermentKind !== "none");

  const onHandSplit = computed(() =>
    onHandG.value === null ? null : splitPreferment(onHandG.value, num(state.value.prefermentHydrationPct, 100)),
  );

  function setPrefermentKind(kind: PrefermentKind) {
    state.value.prefermentKind = kind;
    state.value.prefermentHours = null;
    state.value.prefermentTempF = null;
    state.value.prefermentColdHours = null;
    state.value.prefermentColdTempF = null;
    if (kind !== "none") {
      state.value.prefermentHydrationPct = PREFERMENT_HYDRATION[kind] ?? 100;
    }
  }

  function setOnHand(value: number | string | null) {
    const n = typeof value === "string" ? Number.parseFloat(value) : value;
    state.value.onHandG = typeof n === "number" && Number.isFinite(n) && n >= 0 ? n : null;
  }

  function useTargetPreferment() {
    const target = result.value?.prefermentTargetG ?? 0;
    state.value.onHandG = target > 0 ? Math.round(target) : null;
  }

  // ------------------------------------------------------------------ actions

  function applyStyleFormula(s: PizzaStyleOut) {
    const f = formulaFromStyle(s, {
      bread: i18n.t("pizza.dough-calc.bread-flour"),
      tipo00: i18n.t("pizza.dough-calc.tipo-00-flour"),
    });
    Object.assign(state.value, f, { recipeSlug: null, recipeName: null }, NO_CRUST);
  }

  function selectStyle(key: string | null) {
    state.value.styleKey = key;
    const s = style.value;
    if (!s) {
      return;
    }
    Object.assign(state.value, sizeFromStyle(s), { gPerSqIn: s.doughGPerSqin });
    if (state.value.source === "style") {
      applyStyleFormula(s);
    }
  }

  function setSource(source: FormulaSource) {
    state.value.source = source;
    if (source === "style") {
      state.value.yeastPctOverride = null;
      if (style.value) {
        applyStyleFormula(style.value);
      }
    }
    else if (!state.value.recipeSlug && style.value?.doughRecipeSlug) {
      void selectRecipe(style.value.doughRecipeSlug);
    }
  }

  async function selectRecipe(slug: string | null) {
    recipeError.value = "";
    if (crusts.crustBySlug(slug)) {
      selectCrust(slug!);
      return;
    }
    Object.assign(state.value, NO_CRUST);
    if (!slug) {
      state.value.recipeSlug = null;
      state.value.recipeName = null;
      return;
    }
    loadingRecipe.value = true;
    const { data } = await api.baking.getRecipe(slug);
    loadingRecipe.value = false;
    if (!data) {
      recipeError.value = i18n.t("pizza.dough-calc.recipe-load-failed");
      return;
    }
    const f = formulaFromBaking(data.lines, data.profile.hydrationEffective);
    if (!f.flours.length) {
      recipeError.value = i18n.t("pizza.dough-calc.recipe-no-flour");
      return;
    }
    Object.assign(state.value, {
      source: "recipe",
      recipeSlug: data.recipe.slug,
      recipeName: data.recipe.name,
      flours: f.flours,
      hydrationPct: round2(f.hydrationPct),
      saltPct: round2(f.saltPct),
      oilPct: round2(f.oilPct),
      sugarPct: round2(f.sugarPct),
      oilName: f.oilName ?? null,
      sugarName: f.sugarName ?? null,
      extras: f.extras.map(e => ({ ...e, pct: round2(e.pct) })),
      yeastType: f.yeastType,
      yeastPctOverride: f.yeastPct > 0 ? round2(f.yeastPct) : null,
      prefermentKind: f.yeastType === "starter" || !f.prefermentFlourPct ? "none" : recipePrefermentKind(data.profile.prefermentKind),
      prefermentFlourPct: f.prefermentFlourPct ? round2(f.prefermentFlourPct) : state.value.prefermentFlourPct,
      prefermentHydrationPct: f.prefermentHydrationPct ?? 100,
    });
  }

  function ingredientName(key: string) {
    const path = `pizza.crust.ingredient.${key}`;
    return i18n.te(path) ? i18n.t(path) : key.replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
  }

  /** Loads a crust from the catalog: its formula, size, dough load, rise with any cure, and bake. */
  function selectCrust(slug: string) {
    const crust = crusts.crustBySlug(slug);
    if (!crust) return;
    const f = crustFormula(crust, ingredientName);
    Object.assign(state.value, f, crustSetup(crust, crusts.familyOf(crust)), {
      source: "recipe",
      recipeSlug: crust.slug,
      recipeName: crust.name,
      prefermentKind: "none",
      onHandG: null,
      yeastAnchor: null,
      yeastPctOverride: f.yeastPct > 0 ? null : 0,
    });
    const fits = crust.styleKeys.includes(state.value.styleKey ?? "");
    const own = styles.value.find(s => crust.styleKeys.includes(s.key));
    if (!fits && own) state.value.styleKey = own.key;
    anchorYeast(f.yeastPct);
  }

  /** Lets the yeast follow the time from the crust's own amount at its own schedule. */
  function anchorYeast(crustPct: number) {
    const chartPct = yeastResult.value?.finalPct ?? 0;
    if (!(crustPct > 0) || !(chartPct > 0)) return;
    const [low, high] = ANCHOR_LIMITS;
    state.value.yeastAnchor = Math.min(high, Math.max(low, crustPct / chartPct));
  }

  /** Puts a saved batch's recipe, size and count back in the calculator. */
  async function restoreBatch(batch: DoughBatchOut) {
    const recipe = recipes.value.find(r => r.recipe.id === batch.recipeId)?.recipe.slug
      ?? crusts.crustByRecipe(batch.recipeId)?.slug;
    if (recipe) await selectRecipe(recipe);
    const size = batch.form === "pan"
      ? { shape: "pan", lengthIn: batch.lengthIn, widthIn: batch.widthIn }
      : { shape: "round", diameterIn: batch.diameterIn };
    Object.assign(state.value, size, { ballCount: batch.ballCount });
    if (batch.thicknessGPerSqin) Object.assign(state.value, { sizeMode: "size", gPerSqIn: batch.thicknessGPerSqin });
    else Object.assign(state.value, { sizeMode: "weight", ballG: batch.ballG });
  }

  function setYeastType(type: YeastType) {
    const from = state.value.yeastType;
    const override = state.value.yeastPctOverride;
    state.value.yeastType = type;
    if ((type === "starter") !== (from === "starter")) {
      state.value.prefermentHydrationPct = type === "starter" ? 100 : PREFERMENT_HYDRATION[state.value.prefermentKind] ?? 100;
    }
    if (override === null || from === type) {
      return;
    }
    state.value.yeastPctOverride = from !== "starter" && type !== "starter"
      ? Math.round(convertYeastPct(override, from, type) * 1000) / 1000
      : null;
  }

  function setYeastPct(value: number | string | null | undefined) {
    const n = typeof value === "string" ? Number.parseFloat(value) : value;
    state.value.yeastPctOverride = typeof n === "number" && Number.isFinite(n) && n >= 0 ? n : null;
  }

  function resetYeastPct() {
    state.value.yeastPctOverride = null;
  }

  function reset() {
    state.value = defaults();
    initialize();
  }

  function initialize() {
    if (state.value.initialized) {
      return;
    }
    state.value.initialized = true;
    const first = styles.value.find(s => s.key === "new_york") ?? styles.value[0];
    if (first) {
      selectStyle(first.key);
    }
    else {
      state.value.flours = [{ key: "flour", name: i18n.t("pizza.dough-calc.bread-flour"), pct: 100 }];
    }
  }

  /** Reads `style`, `recipe` or `crust`, `count`, `d` or `diameter`, `l`, `w` and `tf` from the URL, then clears them. */
  async function applyQuery() {
    const q = route.query;
    // The Bread menu opens the calculator by product, for rolls and loaves.
    if (queryString(q.mode) === "products") {
      state.value.sizeMode = "products";
    }
    const styleKey = queryString(q.style);
    const recipe = queryString(q.recipe) ?? queryString(q.crust);
    if (!styleKey && !recipe && !q.count) {
      return;
    }
    if (styleKey && styles.value.some(s => s.key === styleKey)) {
      state.value.source = recipe ? "recipe" : "style";
      selectStyle(styleKey);
    }
    if (recipe) {
      await selectRecipe(recipe);
    }
    const count = queryNumber(q.count);
    if (count) state.value.ballCount = Math.round(count);
    const d = queryNumber(q.d) ?? queryNumber(q.diameter);
    const l = queryNumber(q.l);
    const w = queryNumber(q.w);
    if (d) Object.assign(state.value, { shape: "round", diameterIn: d });
    if (l && w) Object.assign(state.value, { shape: "pan", lengthIn: l, widthIn: w });
    const tf = queryNumber(q.tf);
    if (tf) Object.assign(state.value, { sizeMode: "size", gPerSqIn: tf });
    await router.replace({ query: {} });
  }

  async function load() {
    const [s, r] = await Promise.all([
      api.pizza.getStyles(),
      api.baking.getRecipes({ kind: "pizza", status: "ready" }),
      crusts.load(),
    ]);
    styles.value = s.data ?? [];
    recipes.value = (r.data?.items ?? []).slice().sort((a, b) => a.recipe.name.localeCompare(b.recipe.name));
    initialize();
    await applyQuery();
    loaded.value = true;
  }

  return {
    state,
    styles,
    style,
    recipes,
    loaded,
    loadingRecipe,
    recipeError,
    area,
    ballG,
    ballCount,
    thickness,
    plan,
    setPlan,
    prefermentBuild,
    setPrefermentBuild,
    prefermentFlourG,
    yeastResult,
    suggestedPct,
    yeastPct,
    result,
    schedule,
    timeline,
    timing,
    fit,
    effectivePlan,
    effectivePreferment,
    products,
    productsG,
    setProductCount,
    setProductWeight,
    clearProducts,
    onHandG,
    onHandSplit,
    hasPreferment,
    setPrefermentKind,
    setOnHand,
    useTargetPreferment,
    load,
    reset,
    selectStyle,
    setSource,
    selectRecipe,
    restoreBatch,
    setYeastType,
    setYeastPct,
    resetYeastPct,
  };
}

function recipePrefermentKind(kind: string | null | undefined): PrefermentKind {
  const known: PrefermentKind[] = ["poolish", "biga", "sponge", "levain", "pate_fermentee"];
  return known.includes(kind as PrefermentKind) ? (kind as PrefermentKind) : "preferment";
}

function round2(value: number) {
  return Math.round(value * 100) / 100;
}
