<template>
  <div class="recipe-blend">
    <v-row>
      <v-col cols="12" md="5">
        <v-card variant="outlined" class="h-100">
          <v-card-title class="d-flex align-center flex-wrap ga-2">
            <v-icon :icon="$globals.icons.scaleBalance" />
            {{ $t("recipe-insights.combined-recipe") }}
          </v-card-title>
          <v-card-text>
            <template v-if="blend.baseIngredient && blend.standardBaseGrams">
              <p class="text-body-2 mb-4">
                {{ $t("recipe-insights.combined-recipe-description", { grams: formatNumber(blend.standardBaseGrams), base: baseLabel }) }}
              </p>
              <v-number-input
                :model-value="blend.standardBaseGrams"
                :label="$t('recipe-insights.base-weight')"
                :min="10"
                :max="100000"
                :step="50"
                control-variant="split"
                density="compact"
                variant="outlined"
                class="mt-2 mb-2"
                hide-details
                @update:model-value="updateBaseGrams"
              />
              <v-table density="compact" class="bg-transparent">
                <tbody>
                  <tr v-if="blend.baseIsGroup" class="font-italic">
                    <td class="text-right font-weight-bold text-no-wrap pr-2">
                      {{ formatGrams(blend.standardBaseGrams) }}
                    </td>
                    <td>{{ baseLabel }}</td>
                    <td class="text-right text-medium-emphasis text-no-wrap">
                      100%
                    </td>
                  </tr>
                  <tr v-for="item in combined" :key="item.canonical">
                    <td class="text-right font-weight-bold text-no-wrap pr-2">
                      {{ formatGrams(item.combinedGrams) }}
                    </td>
                    <td class="text-capitalize">
                      {{ item.canonical }}
                    </td>
                    <td class="text-right text-medium-emphasis text-no-wrap">
                      {{ formatNumber(item.percentMedian) }}%
                    </td>
                  </tr>
                </tbody>
              </v-table>
            </template>
            <v-alert v-else type="info" variant="tonal" density="compact">
              {{ $t("recipe-insights.no-base") }}
            </v-alert>
          </v-card-text>
        </v-card>
      </v-col>

      <v-col cols="12" md="7">
        <v-card variant="outlined" class="h-100">
          <v-card-title>{{ $t("recipe-insights.versions") }}</v-card-title>
          <v-card-subtitle>{{ $t("recipe-insights.versions-description") }}</v-card-subtitle>
          <v-card-text>
            <v-list density="compact" class="bg-transparent py-0">
              <v-list-item
                v-for="(recipe, i) in blend.recipes"
                :key="recipe.id"
                class="px-0"
              >
                <template #prepend>
                  <v-checkbox-btn
                    :model-value="recipe.included"
                    :color="versionColor(i)"
                    :aria-label="recipe.name"
                    @update:model-value="toggleVersion(recipe.id, Boolean($event))"
                  />
                  <span class="version-badge mr-3" :style="{ backgroundColor: versionColor(i) }">{{ i + 1 }}</span>
                </template>
                <v-list-item-title>
                  <NuxtLink :to="`/g/${groupSlug}/r/${recipe.slug}`" class="text-decoration-none">
                    {{ recipe.name }}
                  </NuxtLink>
                </v-list-item-title>
                <v-list-item-subtitle>
                  <span v-if="recipe.variant">{{ recipe.variant }}</span>
                  <span v-if="recipe.baseGrams && blend.baseIngredient">
                    <span v-if="recipe.variant"> · </span>{{ formatGrams(recipe.baseGrams) }} {{ baseLabel }}
                  </span>
                  <span v-if="!recipe.labeled"> · {{ $t("recipe-insights.rule-based") }}</span>
                </v-list-item-subtitle>
              </v-list-item>
            </v-list>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <v-card v-if="ranged.length" variant="outlined" class="mt-4">
      <v-card-title>{{ $t("recipe-insights.ratios") }}</v-card-title>
      <v-card-subtitle class="text-wrap">
        {{ $t("recipe-insights.base-explanation", { base: baseLabel }) }}
        {{ $t("recipe-insights.ratios-description") }}
      </v-card-subtitle>
      <v-card-text>
        <div v-for="item in ranged" :key="item.canonical" class="range-row">
          <div class="range-label">
            <div class="text-capitalize font-weight-medium">
              {{ item.canonical }}
              <v-chip :color="tierColor(item.tier)" size="x-small" variant="tonal" class="ml-1">
                {{ tierLabel(item.tier) }}
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis">
              {{ $t("recipe-insights.median-range", {
                median: formatNumber(item.percentMedian),
                min: formatNumber(item.percentMin),
                max: formatNumber(item.percentMax),
              }) }}
              · {{ $t("recipe-insights.used-in", { count: item.recipeCount, total: includedCount }) }}
            </div>
          </div>
          <div class="range-track" role="img" :aria-label="`${item.canonical}: ${formatNumber(item.percentMin)}–${formatNumber(item.percentMax)}%`">
            <div class="range-whisker" :style="spanStyle(item.percentMin, item.percentMax)" />
            <div class="range-box" :style="spanStyle(item.percentQ1, item.percentQ3)" />
            <div class="range-median" :style="{ left: position(item.percentMedian) }" />
            <div
              v-for="amount in amountsWithPercent(item)"
              :key="amount.recipeId"
              class="range-dot"
              :style="{ left: position(amount.percent), backgroundColor: versionColor(versionIndex[amount.recipeId] ?? 0) }"
            />
          </div>
        </div>
        <div class="range-row">
          <div class="range-label" />
          <div class="range-axis">
            <span v-for="tick in ticks" :key="tick" :style="{ left: position(tick) }">{{ tick }}%</span>
          </div>
        </div>
      </v-card-text>
    </v-card>

    <v-card variant="outlined" class="mt-4">
      <v-card-title>{{ $t("recipe-insights.presence") }}</v-card-title>
      <v-card-text class="overflow-x-auto">
        <v-table density="compact" class="bg-transparent presence-table">
          <thead>
            <tr>
              <th />
              <th v-for="(recipe, i) in includedRecipes" :key="recipe.id" class="text-center">
                <span class="version-badge" :style="{ backgroundColor: versionColor(versionIndex[recipe.id] ?? i) }" :title="recipe.name">
                  {{ (versionIndex[recipe.id] ?? i) + 1 }}
                </span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in blend.ingredients" :key="item.canonical">
              <td class="text-capitalize text-no-wrap">
                <span class="tier-dot" :class="`bg-${tierColor(item.tier)}`" />
                {{ item.canonical }}
              </td>
              <td v-for="recipe in includedRecipes" :key="recipe.id" class="text-center text-no-wrap">
                <template v-if="amountFor(item, recipe.id)">
                  <span v-if="amountFor(item, recipe.id)?.percent != null" class="text-caption font-weight-medium">
                    {{ formatNumber(amountFor(item, recipe.id)?.percent) }}%
                  </span>
                  <v-icon
                    v-else
                    size="small"
                    :icon="$globals.icons.check"
                    :aria-label="$t('recipe-insights.no-weight')"
                  />
                </template>
                <span v-else class="text-disabled">·</span>
              </td>
            </tr>
          </tbody>
        </v-table>
      </v-card-text>
    </v-card>
  </div>
</template>

<script setup lang="ts">
import type { BlendAmountOut, BlendIngredientOut, BlendOut } from "~/lib/api/types/insights";
import { blendBaseLabel } from "~/lib/recipe/blend";

const props = defineProps<{
  blend: BlendOut;
  groupSlug: string;
}>();

const emit = defineEmits<{
  (e: "update:baseGrams", value: number): void;
  (e: "update:excluded", value: string[]): void;
}>();

const i18n = useI18n();
const baseLabel = computed(() => blendBaseLabel(props.blend, key => i18n.t(key)));

const VERSION_COLORS = ["#E57373", "#64B5F6", "#81C784", "#FFB74D", "#BA68C8", "#4DB6AC", "#F06292", "#A1887F", "#90A4AE", "#DCE775", "#7986CB", "#FF8A65"];

function versionColor(index: number) {
  return VERSION_COLORS[index % VERSION_COLORS.length];
}

const versionIndex = computed<Record<string, number>>(() =>
  Object.fromEntries(props.blend.recipes.map((recipe, i) => [recipe.id, i])),
);
const includedRecipes = computed(() => props.blend.recipes.filter(recipe => recipe.included));
const includedCount = computed(() => includedRecipes.value.length);

const combined = computed(() =>
  props.blend.ingredients
    .filter(item => item.inCombined && item.combinedGrams)
    .sort((a, b) => (b.combinedGrams ?? 0) - (a.combinedGrams ?? 0)),
);
const ranged = computed(() => props.blend.ingredients.filter(item => !item.isBase && item.percentMedian != null && item.recipeCount >= 2));

const scaleMax = computed(() => {
  const highest = Math.max(100, ...ranged.value.map(item => item.percentMax ?? 0));
  const step = highest > 200 ? 50 : 25;
  return Math.ceil(highest / step) * step;
});
const ticks = computed(() => {
  const step = scaleMax.value > 200 ? 50 : 25;
  return Array.from({ length: scaleMax.value / step + 1 }, (_, i) => i * step);
});

function position(value: number | null | undefined) {
  return `${Math.min(100, Math.max(0, ((value ?? 0) / scaleMax.value) * 100))}%`;
}

function spanStyle(from: number | null | undefined, to: number | null | undefined) {
  const start = ((from ?? 0) / scaleMax.value) * 100;
  const end = ((to ?? 0) / scaleMax.value) * 100;
  return { left: `${start}%`, width: `${Math.max(end - start, 0.6)}%` };
}

function amountsWithPercent(item: BlendIngredientOut) {
  return item.amounts.filter((amount): amount is BlendAmountOut & { percent: number } => amount.percent != null);
}

function amountFor(item: BlendIngredientOut, recipeId: string) {
  return item.amounts.find(amount => amount.recipeId === recipeId);
}

function tierColor(tier: string) {
  return tier === "core" ? "primary" : tier === "common" ? "secondary" : "grey";
}

function tierLabel(tier: string) {
  return i18n.t(`recipe-insights.tier-${tier}`);
}

function formatNumber(value: number | null | undefined) {
  if (value == null) {
    return "–";
  }
  return value >= 10 ? Math.round(value).toString() : (Math.round(value * 10) / 10).toString();
}

function formatGrams(value: number | null | undefined) {
  if (value == null) {
    return "–";
  }
  return `${value >= 10 ? Math.round(value) : Math.round(value * 10) / 10} g`;
}

function updateBaseGrams(value: number | null) {
  if (value && value > 0) {
    emit("update:baseGrams", value);
  }
}

function toggleVersion(recipeId: string, included: boolean) {
  const excluded = props.blend.recipes.filter(recipe => !recipe.included).map(recipe => recipe.id);
  const next = included ? excluded.filter(id => id !== recipeId) : [...excluded, recipeId];
  if (props.blend.recipes.length - next.length < 2) {
    return;
  }
  emit("update:excluded", next);
}
</script>

<style scoped>
.version-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 22px;
  border-radius: 11px;
  color: #000;
  font-size: 12px;
  font-weight: 700;
}

.range-row {
  display: grid;
  grid-template-columns: minmax(150px, 28%) 1fr;
  gap: 16px;
  align-items: center;
  padding: 6px 0;
}

.range-track {
  position: relative;
  height: 26px;
  border-radius: 4px;
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.range-whisker {
  position: absolute;
  top: 12px;
  height: 2px;
  background: rgba(var(--v-theme-on-surface), 0.45);
}

.range-box {
  position: absolute;
  top: 6px;
  height: 14px;
  border-radius: 3px;
  background: rgba(var(--v-theme-primary), 0.45);
}

.range-median {
  position: absolute;
  top: 2px;
  width: 3px;
  height: 22px;
  margin-left: -1.5px;
  border-radius: 2px;
  background: rgb(var(--v-theme-primary));
}

.range-dot {
  position: absolute;
  top: 9px;
  width: 8px;
  height: 8px;
  margin-left: -4px;
  border-radius: 50%;
  border: 1px solid rgba(0, 0, 0, 0.6);
}

.range-axis {
  position: relative;
  height: 18px;
  margin-right: 16px;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.range-axis span {
  position: absolute;
  transform: translateX(-50%);
}

.tier-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}

.presence-table th,
.presence-table td {
  padding: 0 8px !important;
}
</style>
