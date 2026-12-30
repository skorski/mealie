import type {
  PizzaComponentOut,
  PizzaOptionOut,
  PizzaPlacement,
  PizzaPlanOut,
  PizzaPlanRequest,
  PizzaReasonOut,
  PizzaRecommendOut,
  PizzaRecommendRequest,
  PizzaScoreOut,
  PizzaStyleOut,
} from "~/lib/api/types/pizza";
import { useUserApi } from "~/composables/api";
import { describeReason, type ReasonContext } from "~/lib/pizza/reasons";
import {
  controlsFromQuery,
  emptyControls,
  emptyLocks,
  fromSuggestion,
  isLocked,
  lockCount,
  locksFromQuery,
  MAX_TOPPINGS,
  partIds,
  setPlacement as setLockPlacement,
  toggle as toggleLock,
  toggleNoAccent as toggleNoAccentLock,
  toggleNoCheese as toggleNone,
  toQuery,
  VEGETARIAN_EXCLUDES,
  type BuilderSlot,
  type Controls,
  type Locks,
} from "~/lib/pizza/locks";

export interface SizeInput {
  diameterIn: number | null;
  lengthIn: number | null;
  widthIn: number | null;
  pizzaCount: number;
  doughGPerSqin: number | null;
}

/** A cleared number field gives an empty string. */
function blank(value: number | string | null) {
  return value === null || value === "";
}

export interface OptionGroups {
  main: PizzaOptionOut[];
  unlikely: PizzaOptionOut[];
  filtered: PizzaOptionOut[];
}

const DEBOUNCE_MS = 180;

/** State for the Pizza Builder. Every change of locks or options asks the server again; stale answers are dropped. */
export function usePizzaBuilder() {
  const api = useUserApi();
  const i18n = useI18n();
  const route = useRoute();
  const router = useRouter();

  const styles = ref<PizzaStyleOut[]>([]);
  const components = ref<PizzaComponentOut[]>([]);
  const loaded = ref(false);

  const locks = ref<Locks>(locksFromQuery(route.query as Record<string, string>));
  const controls = ref<Controls>(controlsFromQuery(route.query as Record<string, string>));

  const recommendation = ref<PizzaRecommendOut | null>(null);
  const recommending = ref(false);
  const current = ref<PizzaScoreOut | null>(null);
  const plan = ref<PizzaPlanOut | null>(null);
  const planError = ref("");
  const size = ref<SizeInput>({ diameterIn: null, lengthIn: null, widthIn: null, pizzaCount: 1, doughGPerSqin: null });

  const componentsById = computed(() => new Map(components.value.map(c => [c.id, c])));
  const stylesById = computed(() => new Map(styles.value.map(s => [s.id, s])));
  const style = computed(() => (locks.value.styleId ? stylesById.value.get(locks.value.styleId) ?? null : null));
  const maxToppings = computed(() => Math.min(style.value?.maxToppings ?? MAX_TOPPINGS, MAX_TOPPINGS));
  const lockedCount = computed(() => lockCount(locks.value));
  const parts = computed(() => partIds(locks.value));
  /** Where the locked accent cheese goes: the chosen placement, else the cheese's own. */
  const accentPlacement = computed<PizzaPlacement | null>(() => {
    const id = locks.value.accentId;
    if (!id) {
      return null;
    }
    return locks.value.accentPlacement ?? componentsById.value.get(id)?.accentPlacement ?? "mixed";
  });

  /** The locked parts with the accent cheese marked, for the plan and a saved build. */
  function roledParts() {
    const accent = locks.value.accentId;
    return parts.value.map(componentId =>
      componentId === accent
        ? { componentId, role: "accent" as const, placement: accentPlacement.value }
        : { componentId },
    );
  }

  const reasonContext: ReasonContext = {
    t: (key, values) => i18n.t(key, values ?? {}),
    componentName: id => componentsById.value.get(id)?.name,
    styleName: id => stylesById.value.get(id)?.name,
  };

  function reasonText(reason: PizzaReasonOut | null | undefined) {
    return describeReason(reason, reasonContext);
  }

  function excludeDietFlags() {
    return controls.value.vegetarian ? VEGETARIAN_EXCLUDES : [];
  }

  // ------------------------------------------------------------------ load

  async function load() {
    const [s, c] = await Promise.all([api.pizza.getStyles(), api.pizza.getComponents()]);
    styles.value = s.data ?? [];
    components.value = c.data ?? [];
    // drop locks that point at parts this group does not have
    const known = new Set(components.value.map(x => x.id));
    const l = locks.value;
    locks.value = {
      ...l,
      styleId: l.styleId && stylesById.value.has(l.styleId) ? l.styleId : null,
      sauceId: l.sauceId && known.has(l.sauceId) ? l.sauceId : null,
      cheeseId: l.cheeseId && known.has(l.cheeseId) ? l.cheeseId : null,
      accentId: l.accentId && known.has(l.accentId) ? l.accentId : null,
      toppingIds: l.toppingIds.filter(t => known.has(t)),
      finishId: l.finishId && known.has(l.finishId) ? l.finishId : null,
    };
    resetSize();
    loaded.value = true;
    await refresh();
  }

  // --------------------------------------------------------------- refresh

  let ticket = 0;
  let planTicket = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let planTimer: ReturnType<typeof setTimeout> | undefined;

  function request(): PizzaRecommendRequest {
    const l = locks.value;
    return {
      styleId: l.styleId,
      sauceId: l.sauceId,
      cheeseId: l.cheeseId,
      noCheese: l.noCheese,
      accentCheeseId: l.accentId,
      noAccent: l.noAccent,
      toppingIds: l.toppingIds as PizzaRecommendRequest["toppingIds"],
      finishId: l.finishId,
      includeWildcards: controls.value.wildcards,
      onHandOnly: controls.value.onHand,
      excludeDietFlags: excludeDietFlags(),
      excludeFoodIds: controls.value.excludeFoodIds,
      limit: 5,
    };
  }

  async function refresh() {
    if (!components.value.length) {
      return;
    }
    const mine = ++ticket;
    recommending.value = true;
    const l = locks.value;
    const [rec, score] = await Promise.all([
      api.pizza.recommend(request()),
      parts.value.length
        ? api.pizza.score({
            styleId: l.styleId,
            sauceId: l.sauceId,
            cheeseId: l.cheeseId,
            accentCheeseId: l.accentId,
            toppingIds: l.toppingIds as PizzaRecommendRequest["toppingIds"],
            finishId: l.finishId,
            excludeDietFlags: excludeDietFlags(),
            excludeFoodIds: controls.value.excludeFoodIds,
          })
        : Promise.resolve({ data: null }),
    ]);
    if (mine !== ticket) {
      return;
    }
    recommendation.value = rec.data ?? null;
    current.value = score.data ?? null;
    recommending.value = false;
    await refreshPlan();
  }

  /** The size the plan can use, or a message saying what is missing. */
  function sizeProblem(): string {
    const s = size.value;
    const positive = (v: number | null) => typeof v === "number" && v > 0;
    if (style.value?.form === "pan") {
      return positive(s.lengthIn) && positive(s.widthIn) ? "" : i18n.t("pizza.size-pan-needed");
    }
    if (!positive(s.diameterIn)) {
      return i18n.t("pizza.size-round-needed");
    }
    if (!(s.pizzaCount >= 1)) {
      return i18n.t("pizza.size-count-needed");
    }
    return blank(s.doughGPerSqin) || positive(s.doughGPerSqin) ? "" : i18n.t("pizza.size-load-needed");
  }

  async function refreshPlan() {
    const mine = ++planTicket;
    planError.value = "";
    if (!locks.value.styleId || !parts.value.length) {
      plan.value = null;
      return;
    }
    const problem = sizeProblem();
    if (problem) {
      plan.value = null;
      planError.value = problem;
      return;
    }
    const s = size.value;
    const round = style.value?.form !== "pan";
    const { data, error } = await api.pizza.plan({
      styleId: locks.value.styleId,
      pizzaCount: Math.max(1, Math.round(s.pizzaCount || 1)),
      diameterIn: round ? s.diameterIn : null,
      lengthIn: round ? null : s.lengthIn,
      widthIn: round ? null : s.widthIn,
      doughGPerSqin: blank(s.doughGPerSqin) ? null : s.doughGPerSqin,
      parts: roledParts() as PizzaPlanRequest["parts"],
    });
    if (mine !== planTicket) {
      return;
    }
    plan.value = data ?? null;
    if (!data) {
      const detail = (error as { response?: { data?: { detail?: { message?: string } } } } | null)?.response?.data?.detail;
      planError.value = detail?.message ?? "";
    }
  }

  function schedule() {
    clearTimeout(timer);
    timer = setTimeout(refresh, DEBOUNCE_MS);
  }

  function schedulePlan() {
    clearTimeout(planTimer);
    planTimer = setTimeout(refreshPlan, DEBOUNCE_MS);
  }

  watch(
    [locks, controls],
    () => {
      router.replace({ query: toQuery(locks.value, controls.value) });
      if (loaded.value) {
        schedule();
      }
    },
    { deep: true },
  );

  watch(
    () => locks.value.styleId,
    () => resetSize(),
  );

  watch(size, () => loaded.value && schedulePlan(), { deep: true });

  function resetSize() {
    const s = style.value;
    size.value = {
      diameterIn: s?.diameterIn ?? null,
      lengthIn: s?.lengthIn ?? null,
      widthIn: s?.widthIn ?? null,
      pizzaCount: size.value.pizzaCount || 1,
      doughGPerSqin: s?.doughGPerSqin ?? null,
    };
  }

  // ----------------------------------------------------------------- locks

  function toggle(slot: BuilderSlot, id: string) {
    locks.value = toggleLock(locks.value, slot, id, maxToppings.value);
  }

  function toggleNoCheese() {
    locks.value = toggleNone(locks.value);
  }

  function toggleNoAccent() {
    locks.value = toggleNoAccentLock(locks.value);
  }

  function setPlacement(placement: PizzaPlacement | null) {
    locks.value = setLockPlacement(locks.value, placement);
  }

  function unlockAll() {
    locks.value = emptyLocks();
  }

  function useSuggestion(s: Parameters<typeof fromSuggestion>[0]) {
    locks.value = fromSuggestion(s);
  }

  function locked(slot: BuilderSlot, id: string) {
    return isLocked(locks.value, slot, id);
  }

  function resetControls() {
    controls.value = emptyControls();
  }

  /** Options for one column: the main list, the unlikely group (clash or blocked) and parts the filters removed. */
  function optionGroups(slot: BuilderSlot): OptionGroups {
    const list = recommendation.value?.options?.[slot] ?? [];
    const out: OptionGroups = { main: [], unlikely: [], filtered: [] };
    for (const o of list) {
      if (o.excluded) {
        out.filtered.push(o);
      }
      else if (o.label === "clash" || o.blockedReason || o.bestScore === null) {
        out.unlikely.push(o);
      }
      else {
        out.main.push(o);
      }
    }
    return out;
  }

  return {
    styles,
    components,
    componentsById,
    stylesById,
    style,
    loaded,
    locks,
    controls,
    size,
    recommendation,
    recommending,
    current,
    plan,
    planError,
    maxToppings,
    lockedCount,
    parts,
    accentPlacement,
    roledParts,
    load,
    refresh,
    toggle,
    toggleNoCheese,
    toggleNoAccent,
    setPlacement,
    unlockAll,
    useSuggestion,
    locked,
    resetControls,
    resetSize,
    optionGroups,
    reasonText,
  };
}
