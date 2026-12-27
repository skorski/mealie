<template>
  <v-container class="bench" fluid>
    <NuxtLink :to="`/g/${groupSlug}/bread`" class="bench__back">
      <v-icon :icon="$globals.icons.chevronLeft" size="18" />
      {{ $t("baking.bread") }}
    </NuxtLink>

    <v-progress-linear v-if="loading" indeterminate height="2" class="my-6" />
    <v-alert v-else-if="!detail" type="warning" variant="tonal" class="my-6">
      {{ $t("baking.not-found") }}
    </v-alert>

    <template v-else>
      <header class="bench__header">
        <img
          v-if="detail.recipe.image"
          :src="recipeSmallImage(detail.recipe.id, detail.recipe.image)"
          alt=""
          class="bench__thumb"
        >
        <div class="bench__heading">
          <div class="bench__chips">
            <span v-if="detail.profile.shelf" class="bench__chip">{{ $t(`baking.shelf-${detail.profile.shelf}`) }}</span>
            <span v-if="detail.profile.leavening" class="bench__chip">{{ $t(`baking.leavening-${detail.profile.leavening}`) }}</span>
            <span v-if="detail.profile.enrichmentLevel" class="bench__chip">{{ $t(`baking.enrichment-${detail.profile.enrichmentLevel}`) }}</span>
            <span v-if="detail.profile.isEstimated" class="bench__chip bench__chip--warn">{{ $t("baking.estimated") }}</span>
            <span v-if="detail.profile.status === 'needs_review'" class="bench__chip bench__chip--warn">{{ $t("baking.needs-review") }}</span>
          </div>
          <h1 class="bench__title">
            {{ detail.recipe.name }}
          </h1>
          <div class="bench__links">
            <NuxtLink :to="`/g/${groupSlug}/r/${detail.recipe.slug}`">
              {{ $t("baking.open-recipe") }}
            </NuxtLink>
            <span v-for="s in detail.similar" :key="s.direction" class="bench__similar">
              {{ $t(`baking.direction-${s.direction}`) }}:
              <NuxtLink :to="`/g/${groupSlug}/bread/${s.recipe.slug}`">{{ s.recipe.name }}</NuxtLink>
            </span>
          </div>
        </div>
      </header>

      <div class="bench__actions">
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
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.calendarMultiselect" @click="mealPlanOpen = true">
          {{ $t("baking.add-to-meal-plan") }}
        </v-btn>
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.cartCheck" :disabled="!fullRecipe" @click="openShopping">
          {{ $t("baking.add-to-shopping-list") }}
        </v-btn>
        <RecipeLastMade v-if="fullRecipe" :recipe="fullRecipe" class="bench__made" />
      </div>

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

      <div class="bench__layout">
        <div class="bench__col">
          <InsightPanel :title="$t('baking.what-making')" :icon="$globals.icons.breadSlice">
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
            <div v-for="piece in bench.result.value.pieces" :key="piece.key" class="bench__piece">
              <div class="bench__piece-line">
                <span>{{ piece.count }} {{ piece.name }}</span>
                <strong>{{ displayGrams(piece.weightG) }} g {{ $t("baking.each") }}</strong>
              </div>
              <div v-if="pieceStrandOptions(piece.key).length" class="bench__strands">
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

          <InsightPanel v-if="bench.result.value.hasPreferment" :title="$t('baking.preferment')" :icon="$globals.icons.timer">
            <BakingPrefermentPanel
              v-model:starter-on="bench.starterOn.value"
              v-model:starter-g="bench.starterG.value"
              v-model:starter-hydration="bench.starterHydration.value"
              :kind="detail.profile.prefermentKind"
              :prefermented-pct="detail.profile.prefermentedFlourPct ?? 0"
            />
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
        </div>

        <div class="bench__col">
          <InsightPanel :title="$t('baking.formula')" :subtitle="$t('baking.formula-description')" :icon="$globals.icons.scaleBalance">
            <template #actions>
              <v-btn v-if="Object.keys(bench.rowEdits.value).length" variant="text" size="small" rounded="lg" @click="bench.rowEdits.value = {}">
                {{ $t("baking.reset-edits") }}
              </v-btn>
            </template>
            <div class="bench__stats">
              <div v-for="stat in stats" :key="stat.key" class="bench__stat">
                <span class="bench__stat-label">{{ stat.label }}</span>
                <span class="bench__stat-value">{{ stat.value }}</span>
              </div>
            </div>
            <BakingFormulaTable
              :rows="bench.result.value.rows"
              :total-pct="bench.result.value.totalPct"
              :dough-g="bench.result.value.doughG"
              :show-build="bench.result.value.hasPreferment"
              @pct="bench.setRowPct"
              @reset="bench.resetRow"
            />
            <div v-if="otherLines.length" class="bench__other">
              <div class="bench__other-title">
                {{ $t("baking.not-in-dough") }}
              </div>
              <div v-for="line in otherLines" :key="line.referenceId ?? line.position" class="bench__other-line">
                <span>{{ line.displayName }}</span>
                <span class="bench__other-stage">{{ $t(`baking.stage-${line.stage}`) }}</span>
              </div>
            </div>
          </InsightPanel>

          <InsightPanel v-if="steps.length" :title="$t('baking.steps')" :icon="$globals.icons.clockOutline">
            <template #actions>
              <label v-if="hasDurations" class="bench__ready">
                <span>{{ $t("baking.ready-by") }}</span>
                <input v-model="readyBy" type="datetime-local">
              </label>
            </template>
            <p v-if="!hasDurations" class="bench__hint">
              {{ $t("baking.no-durations") }}
            </p>
            <ol class="bench__steps">
              <li v-for="(step, i) in steps" :key="step.id ?? i" class="bench__step">
                <span class="bench__step-num">{{ i + 1 }}</span>
                <div class="bench__step-body">
                  <div v-if="step.summary || (startTimes[i] && hasDurations)" class="bench__step-head">
                    <span v-if="step.summary" class="bench__step-title">{{ step.summary }}</span>
                    <span v-if="startTimes[i] && hasDurations" class="bench__step-time">{{ formatTime(startTimes[i]!) }}</span>
                  </div>
                  <SafeMarkdown class="bench__step-text" :source="step.text" />
                </div>
              </li>
            </ol>
          </InsightPanel>
        </div>
      </div>

      <MealPlanAddRecipeDialog v-model="mealPlanOpen" :recipe-id="detail.recipe.id" :recipe-scale="Number(bench.scaleFactor.value.toFixed(3))" />
      <RecipeDialogAddToShoppingList
        v-if="shoppingLists && fullRecipe"
        v-model="shoppingOpen"
        :recipes="[{ ...fullRecipe, scale: bench.scaleFactor.value }]"
        :shopping-lists="shoppingLists"
        @list-created="addShoppingList"
      />
    </template>
  </v-container>
</template>

<script setup lang="ts">
import { useStaticRoutes, useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { useAddToShoppingListDialog } from "~/composables/shopping-list-page/use-add-to-shopping-list-dialog";
import { useDoughWorkbench } from "~/composables/use-dough-workbench";
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakingFlourMix from "~/components/Domain/Baking/BakingFlourMix.vue";
import BakingFormulaTable from "~/components/Domain/Baking/BakingFormulaTable.vue";
import BakingItemPicker from "~/components/Domain/Baking/BakingItemPicker.vue";
import BakingPrefermentPanel from "~/components/Domain/Baking/BakingPrefermentPanel.vue";
import MealPlanAddRecipeDialog from "~/components/Domain/Mealplan/MealPlanAddRecipeDialog.vue";
import RecipeDialogAddToShoppingList from "~/components/Domain/Recipe/RecipeDialogAddToShoppingList.vue";
import RecipeLastMade from "~/components/Domain/Recipe/RecipeLastMade.vue";
import type { BakingRecipeDetailOut, BakingScaleMode, DoughItemTypeOut } from "~/lib/api/types/baking";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { displayGrams } from "~/lib/baking/math";
import { COUNTED_STAGES, scheduleSteps } from "~/lib/baking/workbench";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const { recipeSmallImage } = useStaticRoutes();
const groupSlug = computed(() => route.params.groupSlug as string);
const slug = computed(() => route.params.slug as string);

const detail = ref<BakingRecipeDetailOut | null>(null);
const fullRecipe = ref<RecipeOut | null>(null);
const itemTypes = ref<DoughItemTypeOut[]>([]);
const loading = ref(true);
const saving = ref<BakingScaleMode | null>(null);
const mealPlanOpen = ref(false);
const { open: shoppingOpen, shoppingLists, getShoppingLists, addShoppingList } = useAddToShoppingListDialog();

useSeoMeta({ title: () => detail.value?.recipe.name ?? i18n.t("baking.bread") });

const bench = useDoughWorkbench(detail, itemTypes, {
  recipeItem: i18n.t("baking.recipe-item"),
  recipeItemPlural: i18n.t("baking.recipe-item-plural"),
  batch: i18n.t("baking.batch"),
});

async function load() {
  loading.value = true;
  const [d, types, recipe] = await Promise.all([
    api.baking.getRecipe(slug.value),
    api.baking.getItemTypes(),
    api.recipes.getOne(slug.value),
  ]);
  itemTypes.value = types.data ?? [];
  fullRecipe.value = recipe.data ?? null;
  detail.value = d.data ?? null;
  loading.value = false;
}

watch(slug, load, { immediate: true });

const canSave = computed(() => !bench.result.value.error && bench.result.value.doughG > 0);

const stats = computed(() => {
  const s = bench.result.value.summary;
  const fmt = (n: number) => `${n.toFixed(1)}%`;
  return [
    { key: "dough", label: i18n.t("baking.total-dough"), value: `${displayGrams(bench.result.value.doughG)} g` },
    { key: "flour", label: i18n.t("baking.total-flour"), value: `${displayGrams(bench.result.value.flourG)} g` },
    { key: "he", label: i18n.t("baking.metric-hydration-effective"), value: fmt(s.hydrationEffective) },
    { key: "hl", label: i18n.t("baking.metric-hydration-listed"), value: fmt(s.hydrationListed) },
    { key: "fat", label: i18n.t("baking.metric-fat"), value: fmt(s.fatPct) },
    { key: "sugar", label: i18n.t("baking.metric-sugar"), value: fmt(s.sugarPct) },
    { key: "wg", label: i18n.t("baking.metric-whole-grain"), value: fmt(s.wholeGrainPct) },
  ];
});

const otherLines = computed(() =>
  (detail.value?.lines ?? []).filter(l => !(COUNTED_STAGES as readonly string[]).includes(l.stage) || l.percent === null),
);

function pieceStrandOptions(key: string): SegmentedOption<string>[] {
  const item = bench.items.value.find(i => i.key === key);
  return (item?.strandOptions ?? []).map(n => ({ value: String(n), label: String(n) }));
}

const steps = computed(() => fullRecipe.value?.recipeInstructions ?? []);
const hasDurations = computed(() => steps.value.some(s => (s.durationSeconds ?? 0) > 0));

function defaultReadyBy() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(18, 0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
const readyBy = ref(defaultReadyBy());
const startTimes = computed(() => {
  const target = new Date(readyBy.value);
  if (Number.isNaN(target.getTime())) {
    return [];
  }
  return scheduleSteps(steps.value.map(s => s.durationSeconds), target);
});

function formatTime(date: Date) {
  return date.toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}

async function openShopping() {
  await getShoppingLists();
  shoppingOpen.value = true;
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
  if (mode === "new" && data.slug) {
    alert.success(i18n.t("baking.saved-new", { name: data.name }));
    await router.push(`/g/${groupSlug.value}/bread/${data.slug}`);
  }
  else {
    alert.success(i18n.t("baking.saved-changes"));
    await load();
  }
}
</script>

<style scoped>
.bench {
  max-width: 1400px;
  padding-top: 18px;
}

.bench__back {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-bottom: 12px;
  font-size: 13.5px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  text-decoration: none;
}

.bench__header {
  display: flex;
  align-items: center;
  gap: 18px;
  margin-bottom: 16px;
}

.bench__thumb {
  flex: none;
  width: 88px;
  height: 88px;
  border-radius: 16px;
  object-fit: cover;
}

.bench__heading {
  min-width: 0;
}

.bench__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.bench__chip {
  padding: 2px 9px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.bench__chip--warn {
  background: rgba(var(--v-theme-warning), 0.15);
  color: rgb(var(--v-theme-warning));
}

.bench__title {
  margin: 6px 0 4px;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.15;
}

.bench__links {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  font-size: 13px;
}

.bench__links a {
  color: rgb(var(--v-theme-primary));
  text-decoration: none;
  font-weight: 600;
}

.bench__similar {
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bench__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 18px;
}

.bench__made {
  display: inline-flex;
}

.bench__layout {
  display: grid;
  grid-template-columns: minmax(320px, 420px) minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.bench__col {
  display: grid;
  gap: 18px;
  min-width: 0;
}

.bench__piece {
  display: grid;
  gap: 6px;
  padding: 8px 0;
}

.bench__piece + .bench__piece {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.bench__piece-line {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.bench__strands {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.bench__stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
  gap: 8px;
  margin-bottom: 14px;
}

.bench__stat {
  display: flex;
  flex-direction: column;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.bench__stat-label {
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bench__stat-value {
  font-size: 16px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.bench__other {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.bench__other-title {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
  margin-bottom: 6px;
}

.bench__other-line {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 3px 0;
  font-size: 13.5px;
}

.bench__other-stage {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.bench__ready {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.bench__ready input {
  height: 32px;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  font: inherit;
  color: rgb(var(--v-theme-on-surface));
  background: transparent;
  color-scheme: light dark;
}

.bench__hint {
  margin: 0 0 8px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bench__steps {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 14px;
}

.bench__step {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr);
  column-gap: 10px;
  align-items: start;
}

.bench__step-head {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 24px;
  margin-bottom: 4px;
}

.bench__step-num {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 700;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
}

.bench__step-title {
  font-weight: 600;
}

.bench__step-time {
  margin-left: auto;
  font-size: 12.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.bench__step-text {
  padding-top: 1px;
  font-size: 14px;
  line-height: 1.55;
}

.bench__step-text :deep(p:last-child) {
  margin-bottom: 0;
}

@media (max-width: 960px) {
  .bench__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .bench__title {
    font-size: 23px;
  }

  .bench__thumb {
    width: 64px;
    height: 64px;
    border-radius: 12px;
  }
}
</style>
