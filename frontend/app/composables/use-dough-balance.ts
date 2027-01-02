// State for the "Adjust the dough" dialog: the rows, the spot, the holds, and the recipe's other versions.
import { useUserApi } from "~/composables/api";
import {
  balanceEdits,
  balanceModel,
  balanceNotes,
  heldGoal,
  listedOf,
  moveToward,
  reachOutline,
  setRow,
  spotOf,
  startState,
  type BalanceHold,
  type BalanceModel,
  type BalanceState,
  type Spot,
} from "~/lib/baking/balance";
import type { WorkRow } from "~/lib/baking/workbench";

export interface BalancePeer extends Spot {
  slug: string;
  name: string;
}

export function useDoughBalance(rows: Ref<WorkRow[]>, lockedKeys: Ref<string[]>) {
  const model = shallowRef<BalanceModel>(balanceModel([]));
  const state = ref<BalanceState>({ amounts: [], free: [] });
  const hold = ref<BalanceHold>(null);
  const stopped = ref(false);

  function reset() {
    model.value = balanceModel(rows.value, lockedKeys.value);
    state.value = startState(model.value);
    stopped.value = false;
  }

  const start = computed(() => spotOf(model.value, model.value.rows.map(r => r.pct)));
  const spot = computed(() => spotOf(model.value, state.value.amounts));
  const listed = computed(() => ({
    before: listedOf(model.value, model.value.rows.map(r => r.pct)),
    after: listedOf(model.value, state.value.amounts),
  }));
  const outline = computed(() => reachOutline(model.value, state.value));
  const notes = computed(() => balanceNotes(model.value, state.value.amounts, stopped.value));
  const edits = computed(() => balanceEdits(model.value, state.value.amounts));

  function moveTo(goal: Spot) {
    const moved = moveToward(model.value, state.value, heldGoal(spot.value, goal, hold.value));
    state.value = { ...state.value, amounts: moved.amounts };
    stopped.value = moved.stopped;
  }

  function setAmount(index: number, value: number) {
    const next = setRow(model.value, state.value, index, value);
    state.value = { amounts: next.amounts, free: next.free };
    stopped.value = next.stopped;
  }

  function toggleFree(index: number) {
    state.value = { ...state.value, free: state.value.free.map((f, i) => (i === index ? !f : f)) };
  }

  return { model, state, hold, stopped, start, spot, listed, outline, notes, edits, reset, moveTo, setAmount, toggleFree };
}

/** The recipe's other versions (same dish), as spots on the chart. Empty when there are none. */
export function useBalancePeers(slug: Ref<string>) {
  const api = useUserApi();
  const peers = ref<BalancePeer[]>([]);
  let loaded = "";

  async function load() {
    if (!slug.value || loaded === slug.value) return;
    loaded = slug.value;
    const blend = await api.insights.getRecipeBlend(slug.value);
    const ids = (blend.data?.recipes ?? []).map(r => r.id);
    if (!blend.data?.available || !ids.length) {
      peers.value = [];
      return;
    }
    const { data } = await api.baking.getRecipes({
      kind: "any",
      status: "listed",
      perPage: 100,
      queryFilter: `recipeId IN [${ids.map(id => `"${id}"`).join(", ")}]`,
    });
    peers.value = (data?.items ?? [])
      .filter(item => item.recipe.slug !== slug.value && item.profile.hydrationEffective !== null && item.profile.fatPct !== null)
      .map(item => ({
        slug: item.recipe.slug ?? "",
        name: item.recipe.name ?? "",
        water: item.profile.hydrationEffective!,
        fat: item.profile.fatPct!,
      }));
  }

  return { peers, load };
}
