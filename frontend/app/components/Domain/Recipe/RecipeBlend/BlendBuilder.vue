<template>
  <InsightPanel
    :title="$t('recipe-insights.build-title')"
    :subtitle="$t('recipe-insights.build-description', { base: baseLabel })"
    :icon="$globals.icons.scaleBalance"
  >
    <template #actions>
      <InsightSegmented
        :model-value="scale"
        :options="scaleOptions"
        :label="$t('recipe-insights.scale')"
        @update:model-value="emit('update:scale', $event)"
      />
    </template>

    <div class="legend">
      <span class="legend__item"><span class="legend__whisker" />{{ $t("recipe-insights.legend-range") }}</span>
      <span class="legend__item"><span class="legend__box" />{{ $t("recipe-insights.legend-middle") }}</span>
      <span class="legend__item"><span class="legend__median" />{{ $t("recipe-insights.legend-median") }}</span>
      <span class="legend__item"><span class="legend__combined" />{{ $t("recipe-insights.legend-yours") }}</span>
      <span class="legend__item"><span class="legend__dot" />{{ $t("recipe-insights.legend-version") }}</span>
    </div>

    <div v-for="section in sections" :key="section.tier" class="tier">
      <div class="tier__header">
        <span class="tier__dot" :class="`tier__dot--${section.tier}`" />
        {{ $t(`recipe-insights.tier-${section.tier}`) }}
        <span class="tier__hint">{{ $t(`recipe-insights.tier-${section.tier}-hint`) }}</span>
      </div>
      <div
        v-for="item in section.items"
        :key="item.canonical"
        class="row"
        :class="`row--${choiceOf(choices, item.canonical)}`"
      >
        <InsightSegmented
          small
          icon-only
          :model-value="choiceOf(choices, item.canonical)"
          :options="choiceOptions"
          :label="item.canonical"
          @update:model-value="setChoice(item.canonical, $event)"
        />
        <div class="row__name">
          <div class="row__title">
            {{ item.canonical }}
          </div>
          <div class="row__meta">
            {{ $t("recipe-insights.used-in", { count: item.recipeCount, total: includedCount }) }}
            · {{ $t("recipe-insights.median-short", { median: formatNumber(item.percentMedian) }) }}
          </div>
        </div>
        <div class="row__chart">
          <div
            class="track"
            role="img"
            :aria-label="$t('recipe-insights.range-aria', { name: item.canonical, min: formatNumber(item.percentMin), max: formatNumber(item.percentMax) })"
          >
            <div v-for="tick in grid" :key="tick" class="track__grid" :style="{ left: `${tick}%` }" />
            <div class="track__whisker" :style="span(item, item.percentMin, item.percentMax)" />
            <div class="track__box" :style="span(item, item.percentQ1, item.percentQ3)" />
            <div class="track__median" :style="{ left: `${pos(item, item.percentMedian)}%` }" />
            <div
              v-for="amount in weighed(item)"
              :key="amount.recipeId"
              class="track__dot"
              :title="versionName(amount.recipeId)"
              :style="{ left: `${pos(item, amount.percent)}%`, backgroundColor: versionColors[amount.recipeId] }"
            />
            <div
              v-if="combinedPercent(item) != null"
              class="track__combined"
              :style="{ left: `${pos(item, combinedPercent(item))}%` }"
            />
          </div>
          <div v-if="scale === 'relative'" class="track__ends">
            <span>{{ formatNumber(item.percentMin) }}%</span>
            <span>{{ formatNumber(item.percentMax) }}%</span>
          </div>
        </div>
        <div class="row__amount">
          <template v-if="item.inCombined && item.combinedGrams != null">
            <div class="row__grams">
              {{ formatGrams(item.combinedGrams) }}
            </div>
            <div class="row__percent">
              {{ formatNumber(combinedPercent(item)) }}%
            </div>
          </template>
          <span v-else class="row__out">{{ $t("recipe-insights.not-in-yours") }}</span>
        </div>
      </div>
      <v-btn
        v-if="section.hidden || expanded.includes(section.tier)"
        variant="text"
        size="small"
        color="primary"
        class="mt-1 px-1"
        @click="toggleTier(section.tier)"
      >
        {{ section.hidden ? $t("recipe-insights.show-all", { count: section.total }) : $t("recipe-insights.show-fewer") }}
      </v-btn>
    </div>

    <div v-if="scale === 'log' && sections.length" class="axis">
      <div />
      <div />
      <div class="axis__ticks">
        <span v-for="tick in logTicks(bounds)" :key="tick" :style="{ left: `${logPosition(tick, bounds)}%` }">
          {{ formatNumber(tick) }}%
        </span>
      </div>
      <div />
    </div>

    <div v-if="unweighed.length" class="unweighed">
      <div class="tier__header">
        {{ $t("recipe-insights.without-weights") }}
        <span class="tier__hint">{{ $t("recipe-insights.without-weights-hint") }}</span>
      </div>
      <div class="d-flex flex-wrap ga-2">
        <button
          v-for="item in unweighed"
          :key="item.canonical"
          type="button"
          class="pill"
          :class="`pill--${choiceOf(choices, item.canonical)}`"
          :title="$t('recipe-insights.cycle-choice')"
          @click="setChoice(item.canonical, nextChoice(choiceOf(choices, item.canonical)))"
        >
          <v-icon v-if="choiceOf(choices, item.canonical) !== 'auto'" size="14" :icon="choiceIcon(choiceOf(choices, item.canonical))" />
          {{ item.canonical }}
          <span class="pill__count">{{ item.recipeCount }}/{{ includedCount }}</span>
        </button>
      </div>
    </div>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "./InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "./InsightSegmented.vue";
import type { BlendAmountOut, BlendIngredientOut, BlendOut } from "~/lib/api/types/insights";
import {
  type Choices,
  type IngredientChoice,
  type RangeScale,
  choiceOf,
  formatGrams,
  formatNumber,
  logBounds,
  logPosition,
  logTicks,
  nextChoice,
  relativeBounds,
  relativePosition,
  withChoice,
} from "~/lib/recipe/blend-chart";

const props = defineProps<{
  blend: BlendOut;
  choices: Choices;
  scale: RangeScale;
  baseLabel: string;
  versionColors: Record<string, string>;
}>();

const emit = defineEmits<{
  (e: "update:choices", value: Choices): void;
  (e: "update:scale", value: RangeScale): void;
}>();

const i18n = useI18n();
const { $globals } = useNuxtApp();

const TIERS = ["core", "common", "occasional"] as const;

const scaleOptions = computed<SegmentedOption<RangeScale>[]>(() => [
  { value: "log", label: i18n.t("recipe-insights.scale-log"), title: i18n.t("recipe-insights.scale-log-hint") },
  { value: "relative", label: i18n.t("recipe-insights.scale-relative"), title: i18n.t("recipe-insights.scale-relative-hint") },
]);

const choiceOptions = computed<SegmentedOption<IngredientChoice>[]>(() => [
  { value: "skip", icon: $globals.icons.cancel, title: i18n.t("recipe-insights.choice-skip"), tone: "negative" },
  { value: "auto", icon: $globals.icons.circleOutline, title: i18n.t("recipe-insights.choice-auto") },
  { value: "must", icon: $globals.icons.check, title: i18n.t("recipe-insights.choice-must"), tone: "positive" },
]);

function choiceIcon(choice: IngredientChoice) {
  return choice === "must" ? $globals.icons.check : $globals.icons.cancel;
}

const includedCount = computed(() => props.blend.recipes.filter(r => r.included).length);
const ranged = computed(() =>
  props.blend.ingredients.filter(item => !item.isBase && item.percentMedian != null && item.percentMax != null),
);
const unweighed = computed(() =>
  props.blend.ingredients.filter(item => !item.isBase && (item.percentMedian == null || item.percentMax == null)),
);

const SHOWN = 8;
const expanded = ref<string[]>([]);

const sections = computed(() =>
  TIERS.map((tier) => {
    const all = ranged.value
      .filter(item => item.tier === tier)
      .sort((a, b) =>
        tier === "occasional"
          ? b.recipeCount - a.recipeCount || (b.percentMedian ?? 0) - (a.percentMedian ?? 0)
          : (b.percentMedian ?? 0) - (a.percentMedian ?? 0),
      );
    const open = tier !== "occasional" || all.length <= SHOWN + 2 || expanded.value.includes(tier);
    const items = open
      ? all
      : all.filter((item, i) => i < SHOWN || choiceOf(props.choices, item.canonical) !== "auto");
    return { tier, items, hidden: all.length - items.length, total: all.length };
  }).filter(section => section.total),
);

function toggleTier(tier: string) {
  expanded.value = expanded.value.includes(tier) ? expanded.value.filter(t => t !== tier) : [...expanded.value, tier];
}

const bounds = computed(() => logBounds(ranged.value.flatMap(item => [item.percentMin ?? 0, item.percentMax ?? 0])));

function combinedPercent(item: BlendIngredientOut) {
  if (!item.inCombined || item.combinedGrams == null || !props.blend.standardBaseGrams) {
    return null;
  }
  return (item.combinedGrams / props.blend.standardBaseGrams) * 100;
}

function rowBounds(item: BlendIngredientOut): [number, number] {
  const combined = combinedPercent(item);
  const low = Math.min(item.percentMin ?? 0, combined ?? Infinity);
  const high = Math.max(item.percentMax ?? 0, combined ?? 0);
  return relativeBounds(low, high);
}

function pos(item: BlendIngredientOut, value: number | null | undefined) {
  return props.scale === "log" ? logPosition(value, bounds.value) : relativePosition(value, rowBounds(item));
}

function span(item: BlendIngredientOut, from: number | null | undefined, to: number | null | undefined) {
  const start = pos(item, from);
  const end = pos(item, to);
  return { left: `${start}%`, width: `${Math.max(end - start, 0.8)}%` };
}

const grid = computed(() =>
  props.scale === "log" ? logTicks(bounds.value).map(tick => logPosition(tick, bounds.value)) : [],
);

function weighed(item: BlendIngredientOut) {
  const included = new Set(props.blend.recipes.filter(r => r.included).map(r => r.id));
  return item.amounts.filter(
    (amount): amount is BlendAmountOut & { percent: number } => amount.percent != null && included.has(amount.recipeId),
  );
}

function versionName(recipeId: string) {
  return props.blend.recipes.find(r => r.id === recipeId)?.name ?? "";
}

function setChoice(canonical: string, choice: IngredientChoice) {
  emit("update:choices", withChoice(props.choices, canonical, choice));
}
</script>

<style scoped>
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  margin-bottom: 12px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.legend__item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.legend__whisker {
  width: 18px;
  height: 2px;
  background: rgba(var(--v-theme-on-surface), 0.35);
}

.legend__box {
  width: 18px;
  height: 10px;
  border-radius: 3px;
  background: rgba(var(--v-theme-primary), 0.28);
}

.legend__median {
  width: 2px;
  height: 14px;
  border-radius: 1px;
  background: rgb(var(--v-theme-primary));
}

.legend__combined {
  width: 10px;
  height: 10px;
  transform: rotate(45deg);
  border-radius: 2px;
  background: rgb(var(--v-theme-on-surface));
}

.legend__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #ff9500;
}

.tier {
  margin-top: 8px;
}

.tier__header {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 10px 0 6px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.tier__hint {
  font-weight: 400;
  letter-spacing: 0;
  text-transform: none;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.tier__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  align-self: center;
}

.tier__dot--core {
  background: rgb(var(--v-theme-primary));
}

.tier__dot--common {
  background: rgb(var(--v-theme-secondary));
}

.tier__dot--occasional {
  background: rgba(var(--v-theme-on-surface), 0.3);
}

.row,
.axis {
  display: grid;
  grid-template-columns: 84px minmax(120px, 200px) minmax(0, 1fr) 72px;
  gap: 14px;
  align-items: center;
}

.row {
  position: relative;
  padding: 7px 8px;
  margin: 0 -8px;
  border-radius: 10px;
  transition:
    background-color 0.15s ease,
    opacity 0.15s ease;
}

.row:hover {
  background: rgba(var(--v-theme-on-surface), 0.035);
}

.row--must {
  background: rgba(var(--v-theme-primary), 0.07);
}

.row--skip {
  opacity: 0.45;
}

.row--skip .row__title {
  text-decoration: line-through;
}

.row__title {
  font-size: 14px;
  font-weight: 500;
  text-transform: capitalize;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__meta {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.row__amount {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.row__grams {
  font-size: 14px;
  font-weight: 600;
}

.row__percent,
.row__out {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.track {
  position: relative;
  height: 24px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.track__grid {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1px;
  background: rgba(var(--v-theme-on-surface), 0.07);
}

.track__whisker {
  position: absolute;
  top: 11px;
  height: 2px;
  border-radius: 1px;
  background: rgba(var(--v-theme-on-surface), 0.3);
}

.track__box {
  position: absolute;
  top: 6px;
  height: 12px;
  border-radius: 4px;
  background: rgba(var(--v-theme-primary), 0.28);
}

.track__median {
  position: absolute;
  top: 3px;
  width: 2px;
  height: 18px;
  margin-left: -1px;
  border-radius: 1px;
  background: rgb(var(--v-theme-primary));
}

.track__dot {
  position: absolute;
  top: 8px;
  width: 8px;
  height: 8px;
  margin-left: -4px;
  border-radius: 50%;
  box-shadow: 0 0 0 1.5px rgb(var(--v-theme-surface));
}

.track__combined {
  position: absolute;
  top: 7px;
  width: 10px;
  height: 10px;
  margin-left: -5px;
  border-radius: 2px;
  transform: rotate(45deg);
  background: rgb(var(--v-theme-on-surface));
  box-shadow: 0 0 0 2px rgb(var(--v-theme-surface));
}

.track__ends {
  display: flex;
  justify-content: space-between;
  margin-top: 2px;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.45);
  font-variant-numeric: tabular-nums;
}

.axis {
  padding: 4px 0 0;
}

.axis__ticks {
  position: relative;
  height: 16px;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.axis__ticks span {
  position: absolute;
  transform: translateX(-50%);
}

.unweighed {
  margin-top: 14px;
  padding-top: 6px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.pill {
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px;
  border-radius: 14px;
  font-size: 13px;
  text-transform: capitalize;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  transition: all 0.15s ease;
}

.pill:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.3);
}

.pill--must {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.1);
}

.pill--skip {
  opacity: 0.5;
  text-decoration: line-through;
}

.pill__count {
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.5);
  font-variant-numeric: tabular-nums;
}

@media (max-width: 760px) {
  .row,
  .axis {
    grid-template-columns: 84px minmax(0, 1fr) 64px;
  }

  .row__chart {
    grid-column: 1 / -1;
    grid-row: 2;
  }

  .axis > div:nth-child(1),
  .axis > div:nth-child(2) {
    display: none;
  }
}
</style>
