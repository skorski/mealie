import { useUserApi } from "~/composables/api";
import type { DoughBatchCreate, DoughBatchGrams, DoughBatchOut, DoughBatchStep } from "~/lib/api/types/baking";
import type { DoughCalculatorState } from "~/composables/use-dough-calculator";

const batches = ref<DoughBatchOut[]>([]);

interface BatchDraftInput {
  name: string;
  recipeId: string | null;
  state: DoughCalculatorState;
  ballCount: number;
  ballG: number;
  yeastPct: number;
  grams: DoughBatchGrams[];
  steps: DoughBatchStep[];
  process: Record<string, number>;
  /** When the dough is ready to bake, from the timeline. */
  readyBy: string | null;
  readyByMode: boolean;
}

function size(state: DoughCalculatorState) {
  return state.shape === "pan"
    ? { form: "pan" as const, diameterIn: null, lengthIn: state.lengthIn, widthIn: state.widthIn }
    : { form: "round" as const, diameterIn: state.diameterIn, lengthIn: null, widthIn: null };
}

function formulaOf(state: DoughCalculatorState, yeastPct: number): Record<string, number> {
  const lines = [...state.flours, ...state.extras].map(l => [l.name, Number(l.pct) || 0] as const);
  return {
    ...Object.fromEntries(lines),
    hydration_pct: Number(state.hydrationPct) || 0,
    salt_pct: Number(state.saltPct) || 0,
    fat_pct: Number(state.oilPct) || 0,
    sugar_pct: Number(state.sugarPct) || 0,
    yeast_pct: yeastPct,
  };
}

/** A batch from the calculator as it stands: size, formula, rise, grams and the timeline. */
export function batchDraft(input: BatchDraftInput): DoughBatchCreate {
  const { state } = input;
  const thickness = state.sizeMode === "size" ? Number(state.gPerSqIn) || null : null;
  return {
    name: input.name,
    recipeId: input.recipeId,
    ballCount: input.ballCount,
    ...size(state),
    ballG: Math.round(input.ballG),
    thicknessGPerSqin: thickness,
    formula: formulaOf(state, input.yeastPct),
    process: input.process,
    grams: input.grams,
    timeline: input.steps,
    mode: input.readyByMode ? "ready_by" : "now",
    readyBy: input.readyBy,
    startedAt: input.steps[0]?.startAt ?? null,
    status: input.readyByMode ? "planned" : "in_progress",
  };
}

/** The household's dough batches, newest first, shared between the calculator and the builder. */
export function useDoughBatches() {
  const api = useUserApi();

  async function load(recipeId?: string | null) {
    const { data } = await api.batches.list(recipeId);
    batches.value = data ?? [];
    return batches.value;
  }

  async function create(draft: DoughBatchCreate) {
    const { data } = await api.batches.create(draft);
    if (data) batches.value = [data, ...batches.value];
    return data ?? null;
  }

  async function remove(id: string) {
    const { response } = await api.batches.remove(id);
    if (response && response.status < 300) batches.value = batches.value.filter(b => b.id !== id);
  }

  async function get(id: string) {
    const { data } = await api.batches.get(id);
    return data ?? null;
  }

  return { batches, load, create, remove, get };
}
