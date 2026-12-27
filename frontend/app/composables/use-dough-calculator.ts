import { useLocalStorage } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import type { BakingRecipeOut } from "~/lib/api/types/baking";
import type { PizzaStyleOut } from "~/lib/api/types/pizza";
import {
  DOUGH_PRODUCTS,
  PREFERMENT_HYDRATION,
  PRODUCT_WEIGHTS_STORAGE_KEY,
  productMixTotal,
  splitPreferment,
  withWeightOverrides,
} from "~/lib/baking/preferment";
import {
  areaSqIn,
  ballWeightFromThickness,
  calculateDough,
  convertYeastPct,
  fermentationSchedule,
  formulaFromBaking,
  formulaFromStyle,
  PREFERMENT_KINDS,
  sizeFromStyle,
  suggestedYeastPct,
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
  wastePct: number | null;
  /** How many of each product, by key, for scaling by products. */
  productCounts: Record<string, number>;
  prefermentKind: PrefermentKind;
  prefermentFlourPct: number | null;
  prefermentHydrationPct: number | null;
  /** Grams of preferment on hand. Null to use what the formula calls for. */
  onHandG: number | null;
}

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
    wastePct: 2,
    productCounts: {},
    prefermentKind: "none",
    prefermentFlourPct: 30,
    prefermentHydrationPct: 100,
    onHandG: null,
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

  const plan = computed(() => ({
    roomHours: num(state.value.roomHours),
    coldHours: num(state.value.coldHours),
    roomTempF: num(state.value.roomTempF, 70),
  }));

  const suggestedPct = computed(() => suggestedYeastPct(state.value.yeastType, plan.value));
  const yeastPct = computed(() => state.value.yeastPctOverride ?? suggestedPct.value);

  const formula = computed<DoughFormula>(() => ({
    flours: state.value.flours.map(f => ({ ...f, pct: num(f.pct) })),
    hydrationPct: num(state.value.hydrationPct),
    saltPct: num(state.value.saltPct),
    oilPct: num(state.value.oilPct),
    sugarPct: num(state.value.sugarPct),
    extras: state.value.extras.map(e => ({ ...e, pct: num(e.pct) })),
    yeastType: state.value.yeastType,
    yeastPct: num(yeastPct.value),
    oilName: state.value.oilName,
    sugarName: state.value.sugarName,
    prefermentKind: state.value.prefermentKind,
    prefermentFlourPct: num(state.value.prefermentFlourPct),
    prefermentHydrationPct: num(state.value.prefermentHydrationPct, 100),
  }));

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

  const schedule = computed(() => fermentationSchedule(plan.value));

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
    Object.assign(state.value, f, { recipeSlug: null, recipeName: null });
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
      ? Math.round(convertYeastPct(override, from, type) * 100) / 100
      : null;
  }

  function setYeastPct(value: number | string | null) {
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

  /** Reads `style`, `recipe`, `count`, `d`, `l`, `w` and `tf` from the URL, then clears them. */
  async function applyQuery() {
    const q = route.query;
    const styleKey = queryString(q.style);
    const recipe = queryString(q.recipe);
    if (!styleKey && !recipe && !q.count) {
      return;
    }
    if (styleKey && styles.value.some(s => s.key === styleKey)) {
      state.value.source = recipe ? "recipe" : "style";
      selectStyle(styleKey);
    }
    const count = queryNumber(q.count);
    if (count) state.value.ballCount = Math.round(count);
    const d = queryNumber(q.d);
    const l = queryNumber(q.l);
    const w = queryNumber(q.w);
    if (d) Object.assign(state.value, { shape: "round", diameterIn: d });
    if (l && w) Object.assign(state.value, { shape: "pan", lengthIn: l, widthIn: w });
    const tf = queryNumber(q.tf);
    if (tf) Object.assign(state.value, { sizeMode: "size", gPerSqIn: tf });
    if (recipe) {
      await selectRecipe(recipe);
    }
    await router.replace({ query: {} });
  }

  async function load() {
    const [s, r] = await Promise.all([
      api.pizza.getStyles(),
      api.baking.getRecipes({ kind: "pizza", status: "ready" }),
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
    suggestedPct,
    yeastPct,
    result,
    schedule,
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
