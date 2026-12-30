<template>
  <section v-if="detail && isDough" class="baker mb-4 d-print-none" :aria-label="$t('baking.baker')">
    <button
      type="button"
      class="baker__toggle"
      :aria-expanded="open"
      :aria-controls="bodyId"
      @click="open = !open"
    >
      <v-icon :icon="$globals.icons.breadSlice" size="18" class="baker__icon" />
      <span class="baker__title">{{ $t("baking.baker") }}</span>
      <span class="baker__summary">
        <span>{{ displayGrams(bench.result.value.doughG) }} g {{ $t("baking.dough").toLowerCase() }}</span>
        <span>{{ $t("baking.metric-hydration-effective") }} {{ pct(bench.result.value.summary.hydrationEffective) }}</span>
        <span v-if="detail.profile.status === 'needs_review'" class="baker__chip baker__chip--warn">{{ $t("baking.check") }}</span>
        <span v-else-if="detail.profile.isEstimated" class="baker__chip">{{ $t("baking.estimated") }}</span>
      </span>
      <v-icon :icon="open ? $globals.icons.chevronUp : $globals.icons.chevronDown" size="18" class="baker__chevron" />
    </button>

    <div v-show="open" :id="bodyId" class="baker__body">
      <div class="baker__chips">
        <span v-if="detail.profile.shelf" class="baker__chip">{{ $t(`baking.shelf-${detail.profile.shelf}`) }}</span>
        <span v-if="detail.profile.leavening" class="baker__chip">{{ $t(`baking.leavening-${detail.profile.leavening}`) }}</span>
        <span v-if="detail.profile.enrichmentLevel" class="baker__chip">{{ $t(`baking.enrichment-${detail.profile.enrichmentLevel}`) }}</span>
        <span v-for="s in detail.similar" :key="s.direction" class="baker__similar">
          {{ $t(`baking.direction-${s.direction}`) }}:
          <NuxtLink :to="`/g/${groupSlug}/r/${s.recipe.slug}`">{{ s.recipe.name }}</NuxtLink>
        </span>
      </div>

      <v-alert v-if="detail.profile.status === 'needs_review'" type="warning" variant="tonal" density="compact" class="mb-4">
        {{ $t("baking.check-description") }}
        <NuxtLink :to="`/g/${groupSlug}/bread?review=1`">{{ $t("baking.review") }}</NuxtLink>
      </v-alert>

      <v-alert
        v-if="bench.result.value.error"
        type="error"
        variant="tonal"
        density="compact"
        class="mb-4"
        role="alert"
      >
        {{ bench.result.value.error }}
      </v-alert>

      <div class="baker__layout">
        <div class="baker__col">
          <InsightPanel :title="$t('baking.what-making')" :subtitle="$t('baking.scale-description')" :icon="$globals.icons.breadSlice">
            <BakingItemPicker
              :items="bench.items.value"
              :available-types="bench.availableTypes.value"
              :mode="bench.mode.value"
              :dough-g="bench.result.value.doughG"
              :flour-g="bench.result.value.flourG"
              :waste-pct="bench.wastePct.value"
              @count="bench.setCount"
              @weight="bench.setWeight"
              @remove="bench.removeItem"
              @add="bench.addType"
              @dough="bench.setDough"
              @flour="bench.setFlour"
              @waste="bench.wastePct.value = $event"
              @mode="bench.setMode"
            />
          </InsightPanel>

          <InsightPanel v-if="bench.result.value.pieces.length" :title="$t('baking.divide-shape')" :icon="$globals.icons.scaleBalance">
            <div v-for="piece in bench.result.value.pieces" :key="piece.key" class="baker__piece">
              <div class="baker__piece-line">
                <span>{{ piece.count }} {{ piece.name }}</span>
                <strong>{{ displayGrams(piece.weightG) }} g {{ $t("baking.each") }}</strong>
              </div>
              <div v-if="pieceStrandOptions(piece.key).length" class="baker__strands">
                <span>{{ $t("baking.strands") }}</span>
                <InsightSegmented
                  :model-value="String(piece.strands ?? '')"
                  :options="pieceStrandOptions(piece.key)"
                  :label="$t('baking.strands')"
                  small
                  @update:model-value="bench.setStrands(piece.key, Number($event))"
                />
                <strong v-if="piece.strandG">{{ $t("baking.strand-weight", { grams: displayGrams(piece.strandG) }) }}</strong>
              </div>
            </div>
          </InsightPanel>

          <InsightPanel :title="$t('baking.preferment')" :icon="$globals.icons.timer">
            <BakingPrefermentPanel
              v-model:on-hand-g="bench.onHandG.value"
              v-model:hydration="bench.onHandHydration.value"
              :kind="detail.profile.prefermentKind"
              :prefermented-pct="detail.profile.prefermentedFlourPct ?? 0"
              :target-g="bench.result.value.prefermentTarget.grams"
              :mix="bench.result.value.onHand"
              @use-target="bench.useTarget"
              @clear="bench.clearOnHand"
            />
          </InsightPanel>

          <InsightPanel :title="$t('baking.yeast-clock.title')" :subtitle="$t('baking.yeast-description')" :icon="$globals.icons.clockOutline">
            <p v-if="yeast.info.value.block" class="baker__hint mb-0">
              {{ $t(yeast.info.value.block === "sourdough" ? "baking.yeast-sourdough" : "baking.yeast-no-yeast") }}
            </p>
            <template v-else>
              <InsightSegmented
                v-model="yeast.mode.value"
                :options="yeastModes"
                :label="$t('baking.yeast-mode')"
                small
                class="mb-3"
              />
              <BakingYeastClock
                v-if="yeast.active.value"
                :plan="yeast.plan.value"
                :preferment="yeast.prefermentBuild.value"
                :result="yeast.result.value"
                :yeast-name="yeastName"
                :preferment-name="bench.result.value.onHand ? '' : prefermentName"
                :flour-g="bench.result.value.flourG"
                :preferment-flour-g="bench.result.value.onHand ? 0 : yeast.prefermentFlourG.value"
                @update:plan="yeast.setPlan"
                @update:preferment="yeast.setPrefermentBuild"
              />
              <p v-if="yeast.missingFinalG.value > 0" class="baker__hint mt-2 mb-0">
                {{ $t("baking.yeast-no-final-line", { grams: displayRowGrams("yeast", yeast.missingFinalG.value), name: yeastName }) }}
              </p>
            </template>
          </InsightPanel>

          <InsightPanel :title="$t('baking.flour-mix')" :subtitle="$t('baking.flour-mix-description')" :icon="$globals.icons.tune">
            <BakingFlourMix
              :mix="bench.result.value.flourMix"
              :active="!!bench.flourMix.value"
              @set="bench.setMix"
              @add="bench.addMixClass"
              @remove="bench.removeMixClass"
              @start="bench.startMix"
              @clear="bench.clearMix"
            />
          </InsightPanel>

          <InsightPanel v-if="hasDurations" :title="$t('baking.ready-by')" :icon="$globals.icons.clockOutline">
            <template #actions>
              <input v-model="readyBy" type="datetime-local" class="baker__ready" :aria-label="$t('baking.ready-by')">
            </template>
            <ol class="baker__schedule">
              <li v-for="(row, i) in schedule" :key="i" class="baker__schedule-row">
                <span class="baker__schedule-num">{{ row.number }}</span>
                <span class="baker__schedule-name">{{ row.title }}</span>
                <span class="baker__schedule-time">{{ formatTime(row.start) }}</span>
              </li>
            </ol>
          </InsightPanel>
        </div>

        <div class="baker__col">
          <InsightPanel :title="$t('baking.formula')" :subtitle="$t('baking.formula-description')" :icon="$globals.icons.scaleBalance">
            <template #actions>
              <v-btn v-if="Object.keys(bench.rowEdits.value).length" variant="text" size="small" rounded="lg" @click="bench.rowEdits.value = {}">
                {{ $t("baking.reset-edits") }}
              </v-btn>
            </template>
            <div class="baker__stats">
              <div v-for="stat in stats" :key="stat.key" class="baker__stat">
                <span class="baker__stat-label">{{ stat.label }}</span>
                <span class="baker__stat-value">{{ stat.value }}</span>
              </div>
            </div>
            <BakingFormulaTable
              :rows="bench.result.value.rows"
              :total-pct="bench.result.value.totalPct"
              :dough-g="bench.result.value.doughG"
              :show-build="bench.result.value.hasPreferment && !bench.result.value.onHand"
              :show-final="!!bench.result.value.onHand"
              :locked-keys="yeastRowKeys"
              @pct="bench.setRowPct"
              @reset="bench.resetRow"
            />
            <div v-if="extraGroups.length" class="baker__extras">
              <div class="baker__extras-title">
                {{ $t("baking.extras") }}
              </div>
              <p class="baker__hint">
                {{ $t("baking.extras-description") }}
              </p>
              <div v-for="group in extraGroups" :key="group.kind" class="baker__extras-group">
                <span class="baker__extras-kind">{{ $t(`baking.extra-${group.kind}`) }}</span>
                <span class="baker__extras-names">{{ group.names.join(", ") }}</span>
              </div>
            </div>
          </InsightPanel>

          <div v-if="formulaChanged || detail.canEdit" class="baker__save">
            <p v-if="formulaChanged" class="baker__hint">
              {{ $t("baking.formula-changes-note") }}
            </p>
            <div class="baker__save-actions">
              <v-btn
                v-if="detail.canEdit"
                variant="tonal"
                rounded="lg"
                :loading="saving === 'update'"
                :disabled="!canSave"
                :prepend-icon="$globals.icons.save"
                @click="save('update')"
              >
                {{ $t("baking.save-changes") }}
              </v-btn>
              <v-btn
                color="primary"
                variant="flat"
                rounded="lg"
                :loading="saving === 'new'"
                :disabled="!canSave"
                :prepend-icon="$globals.icons.contentCopy"
                @click="save('new')"
              >
                {{ $t("baking.save-as-new") }}
              </v-btn>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useLocalStorage } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { RECIPE_ITEM_KEY, useDoughWorkbench } from "~/composables/use-dough-workbench";
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakingFlourMix from "~/components/Domain/Baking/BakingFlourMix.vue";
import BakingFormulaTable from "~/components/Domain/Baking/BakingFormulaTable.vue";
import BakingItemPicker from "~/components/Domain/Baking/BakingItemPicker.vue";
import BakingPrefermentPanel from "~/components/Domain/Baking/BakingPrefermentPanel.vue";
import BakingYeastClock from "~/components/Domain/Baking/BakingYeastClock.vue";
import type { BakerYeastMode } from "~/composables/use-baker-yeast";
import type { BakingRecipeDetailOut, BakingScaleMode, DoughItemTypeOut } from "~/lib/api/types/baking";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { displayGrams, displayRowGrams } from "~/lib/baking/math";
import { countForScale, recipeItemSize, sameScale } from "~/lib/baking/scale";
import { COUNTED_STAGES, scheduleSteps } from "~/lib/baking/workbench";

const props = defineProps<{ recipe: RecipeOut }>();
const scale = defineModel<number>("scale", { default: 1 });
const emit = defineEmits<{
  (e: "saved"): void;
}>();

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const groupSlug = computed(() => route.params.groupSlug as string);
const bodyId = `baker-${Math.random().toString(36).slice(2, 8)}`;
const open = useLocalStorage("baker-panel-open", true);

const detail = ref<BakingRecipeDetailOut | null>(null);
const itemTypes = ref<DoughItemTypeOut[]>([]);
const saving = ref<BakingScaleMode | null>(null);
const isDough = computed(() => !!detail.value && detail.value.profile.kind !== "none" && detail.value.profile.status !== "failed");

const bench = useDoughWorkbench(detail, itemTypes, {
  recipeItem: i18n.t("baking.recipe-item"),
  recipeItemPlural: i18n.t("baking.recipe-item-plural"),
  batch: i18n.t("baking.batch"),
  preferment: () => {
    const kind = detail.value?.profile.prefermentKind;
    return kind ? i18n.t(`baking.preferment-${kind}`) : i18n.t("baking.preferment");
  },
  water: i18n.t("pizza.dough-calc.water"),
});

async function load() {
  if (!props.recipe.slug) {
    return;
  }
  const [d, types] = await Promise.all([api.baking.getRecipe(props.recipe.slug), api.baking.getItemTypes()]);
  itemTypes.value = types.data ?? [];
  detail.value = d.data ?? null;
  await nextTick();
  applyPageScale(scale.value);
}

watch(() => `${props.recipe.slug}:${props.recipe.dateUpdated ?? ""}`, load, { immediate: true });

/** Make the panel show the page scale. Whole piece counts stay as pieces; other scales become a dough weight. */
function applyPageScale(value: number) {
  const profile = detail.value?.profile;
  if (!profile?.doughG || !(value > 0) || sameScale(bench.scaleFactor.value, value)) {
    return;
  }
  const active = bench.items.value.filter(i => i.count > 0);
  if (bench.mode.value === "items" && active.length === 1 && active[0]!.key === RECIPE_ITEM_KEY) {
    const base = recipeItemSize(profile.doughG, detail.value?.recipe.recipeYieldQuantity, profile.pieceG).count;
    const count = countForScale(base, value);
    if (count !== null) {
      bench.setCount(RECIPE_ITEM_KEY, count);
      if (sameScale(bench.scaleFactor.value, value)) {
        return;
      }
    }
  }
  bench.setDough(Math.round(profile.doughG * value * 10) / 10);
}

watch(scale, applyPageScale);
watch(bench.scaleFactor, (factor) => {
  if (isDough.value && !sameScale(factor, scale.value)) {
    scale.value = factor;
  }
});

const yeast = bench.yeast;
const yeastModes = computed<SegmentedOption<BakerYeastMode>[]>(() => [
  { value: "manual", label: i18n.t("baking.yeast-manual") },
  { value: "calculate", label: i18n.t("baking.yeast-calculate") },
]);
const yeastName = computed(() => {
  const line = yeast.info.value.final[0] ?? yeast.info.value.preferment[0];
  return line?.name ?? i18n.t("pizza.dough-calc.yeast-type.instant");
});
const prefermentName = computed(() => {
  const kind = yeast.info.value.prefermentKind;
  return kind ? i18n.t(`baking.preferment-${kind}`) : i18n.t("baking.preferment");
});
/** Rows the yeast clock sets, locked in the formula table. */
const yeastRowKeys = computed(() => {
  const edits = yeast.lineEdits.value;
  return bench.result.value.rows.filter(r => r.lines.some(l => l.ref in edits)).map(r => r.key);
});

const canSave = computed(() => !bench.result.value.error && bench.result.value.doughG > 0);
const formulaChanged = computed(
  () => Object.keys(bench.rowEdits.value).length > 0 || !!bench.flourMix.value || Object.keys(yeast.lineEdits.value).length > 0,
);

function pct(n: number) {
  return `${n.toFixed(1)}%`;
}

const stats = computed(() => {
  const s = bench.result.value.summary;
  return [
    { key: "dough", label: i18n.t("baking.total-dough"), value: `${displayGrams(bench.result.value.doughG)} g` },
    { key: "flour", label: i18n.t("baking.total-flour"), value: `${displayGrams(bench.result.value.flourG)} g` },
    { key: "he", label: i18n.t("baking.metric-hydration-effective"), value: pct(s.hydrationEffective) },
    { key: "hl", label: i18n.t("baking.metric-hydration-listed"), value: pct(s.hydrationListed) },
    { key: "fat", label: i18n.t("baking.metric-fat"), value: pct(s.fatPct) },
    { key: "sugar", label: i18n.t("baking.metric-sugar"), value: pct(s.sugarPct) },
    { key: "wg", label: i18n.t("baking.metric-whole-grain"), value: pct(s.wholeGrainPct) },
  ];
});

const EXTRA_ORDER = ["topping", "filling", "glaze", "wash", "boil", "greasing", "frying", "sauce", "serving", "other"];

/** Lines outside the dough, grouped by what they are for. Lines "as needed" in the dough go under "other". */
const extraGroups = computed(() => {
  const groups = new Map<string, string[]>();
  for (const line of detail.value?.lines ?? []) {
    const counted = (COUNTED_STAGES as readonly string[]).includes(line.stage);
    if (counted && line.percent !== null) {
      continue;
    }
    const kind = line.extraKind && EXTRA_ORDER.includes(line.extraKind) ? line.extraKind : "other";
    groups.set(kind, [...(groups.get(kind) ?? []), line.displayName]);
  }
  return EXTRA_ORDER.filter(k => groups.has(k)).map(kind => ({ kind, names: groups.get(kind)! }));
});

function pieceStrandOptions(key: string): SegmentedOption<string>[] {
  const item = bench.items.value.find(i => i.key === key);
  return (item?.strandOptions ?? []).map(n => ({ value: String(n), label: String(n) }));
}

const steps = computed(() => props.recipe.recipeInstructions ?? []);
const hasDurations = computed(() => steps.value.some(s => (s.durationSeconds ?? 0) > 0));

function defaultReadyBy() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(18, 0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
const readyBy = ref(defaultReadyBy());

/** Start times for the steps, worked back from the ready-by time. The steps themselves stay in the recipe. */
const schedule = computed(() => {
  const target = new Date(readyBy.value);
  if (Number.isNaN(target.getTime())) {
    return [];
  }
  const starts = scheduleSteps(steps.value.map(s => s.durationSeconds), target);
  return steps.value.map((step, i) => ({
    number: i + 1,
    title: step.summary || stepTitle(step.text),
    start: starts[i]!,
  }));
});

function stepTitle(text: string | undefined) {
  const plain = (text ?? "").replace(/[#*_`>[\]()]/g, "").trim();
  const sentence = plain.split(/(?<=[.!?])\s/)[0] ?? plain;
  return sentence.length > 70 ? `${sentence.slice(0, 67)}...` : sentence;
}

function formatTime(date: Date) {
  return date.toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}

async function save(mode: BakingScaleMode) {
  if (!detail.value) {
    return;
  }
  saving.value = mode;
  const { data } = await api.baking.scale(detail.value.recipe.slug, bench.scaleBody(mode));
  saving.value = null;
  if (!data) {
    return;
  }
  scale.value = 1;
  if (mode === "new" && data.slug) {
    alert.success(i18n.t("baking.saved-new", { name: data.name }));
    await router.push(`/g/${groupSlug.value}/r/${data.slug}`);
  }
  else {
    alert.success(i18n.t("baking.saved-changes"));
    emit("saved");
  }
}
</script>

<style scoped>
.baker {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgba(var(--v-theme-primary), 0.03);
}

.baker__toggle {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  width: 100%;
  padding: 12px 16px;
  border: 0;
  border-radius: 14px;
  background: none;
  text-align: left;
  color: inherit;
  cursor: pointer;
}

.baker__toggle:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: -2px;
}

.baker__icon {
  color: rgb(var(--v-theme-primary));
}

.baker__title {
  font-size: 15px;
  font-weight: 600;
}

.baker__summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__chevron {
  margin-left: auto;
}

.baker__body {
  padding: 0 16px 16px;
}

.baker__chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-bottom: 14px;
  font-size: 13px;
}

.baker__chip {
  padding: 2px 9px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.baker__chip--warn {
  background: rgba(var(--v-theme-warning), 0.15);
  color: rgb(var(--v-theme-warning));
}

.baker__similar {
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__similar a {
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
  text-decoration: none;
}

.baker__layout {
  display: grid;
  grid-template-columns: minmax(300px, 400px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.baker__col {
  display: grid;
  gap: 16px;
  min-width: 0;
}

.baker__piece {
  display: grid;
  gap: 6px;
  padding: 8px 0;
}

.baker__piece + .baker__piece {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.baker__piece-line {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.baker__strands {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
  gap: 8px;
  margin-bottom: 14px;
}

.baker__stat {
  display: flex;
  flex-direction: column;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.baker__stat-label {
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__stat-value {
  font-size: 16px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.baker__extras {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.baker__extras-title {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.baker__extras-group {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  gap: 12px;
  padding: 3px 0;
  font-size: 13.5px;
}

.baker__extras-kind {
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__hint {
  margin: 4px 0 8px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__ready {
  height: 32px;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  font: inherit;
  font-size: 13px;
  color: rgb(var(--v-theme-on-surface));
  background: transparent;
  color-scheme: light dark;
}

.baker__schedule {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 6px;
}

.baker__schedule-row {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) auto;
  gap: 10px;
  align-items: baseline;
  font-size: 13.5px;
}

.baker__schedule-num {
  font-size: 12px;
  font-weight: 700;
  color: rgb(var(--v-theme-primary));
}

.baker__schedule-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.baker__schedule-time {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.baker__save {
  display: grid;
  gap: 6px;
}

.baker__save-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 960px) {
  .baker__layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
