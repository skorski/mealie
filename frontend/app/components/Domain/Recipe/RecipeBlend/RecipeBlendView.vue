<template>
  <div class="blend">
    <section class="hero">
      <div class="hero__text">
        <div class="hero__overline">
          {{ $t("recipe-insights.blend-overline") }}
        </div>
        <h1 class="hero__title">
          {{ blend.dish }}
        </h1>
        <div class="hero__meta">
          <span>{{ $t("recipe-insights.versions-count", { count: blend.recipes.length }) }}</span>
          <span v-if="blend.baseIngredient">{{ $t("recipe-insights.base-ingredient", { base: baseLabel }) }}</span>
          <span>{{ humanize(blend.family) }} › {{ humanize(blend.kind) }}</span>
        </div>
        <div class="hero__actions">
          <v-btn color="primary" variant="flat" rounded="lg" :prepend-icon="$globals.icons.potSteam" @click="emit('cook')">
            {{ $t("recipe-insights.cook-this") }}
          </v-btn>
          <v-btn
            v-if="choiceCount"
            variant="tonal"
            rounded="lg"
            :prepend-icon="$globals.icons.refresh"
            @click="emit('update:choices', { require: [], avoid: [] })"
          >
            {{ $t("recipe-insights.reset-choices", { count: choiceCount }) }}
          </v-btn>
        </div>
      </div>
      <div class="mosaic" :class="`mosaic--${Math.min(mosaic.length, 5)}`">
        <NuxtLink
          v-for="(recipe, i) in mosaic"
          :key="recipe.id"
          :to="`/g/${groupSlug}/r/${recipe.slug}`"
          class="mosaic__tile"
          :class="{ 'mosaic__tile--lead': i === 0 }"
          :title="recipe.name"
        >
          <img :src="recipeImage(recipe.id, recipe.image ?? '')" :alt="recipe.name" loading="lazy">
          <span class="mosaic__dot" :style="{ backgroundColor: versionColors[recipe.id] }" />
        </NuxtLink>
      </div>
    </section>

    <div class="layout">
      <div class="layout__main">
        <BlendBuilder
          :blend="blend"
          :choices="choices"
          :scale="scale"
          :base-label="baseLabel"
          :version-colors="versionColors"
          @update:choices="emit('update:choices', $event)"
          @update:scale="emit('update:scale', $event)"
        />

        <BlendNetwork
          v-if="network"
          :network="network"
          :choices="choices"
          :version-count="includedCount"
          @update:choices="emit('update:choices', $event)"
        />

        <InsightPanel :title="$t('recipe-insights.versions')" :subtitle="versionsSubtitle" :icon="$globals.icons.cards">
          <div class="versions">
            <article
              v-for="recipe in blend.recipes"
              :key="recipe.id"
              class="version"
              :class="{ 'version--out': !recipe.included }"
            >
              <NuxtLink :to="`/g/${groupSlug}/r/${recipe.slug}`" class="version__image">
                <img :src="recipeSmallImage(recipe.id, recipe.image ?? '')" :alt="recipe.name" loading="lazy">
              </NuxtLink>
              <div class="version__body">
                <div class="version__head">
                  <span class="version__dot" :style="{ backgroundColor: versionColors[recipe.id] }" />
                  <NuxtLink :to="`/g/${groupSlug}/r/${recipe.slug}`" class="version__name">
                    {{ recipe.name }}
                  </NuxtLink>
                </div>
                <div class="version__meta">
                  <span v-if="recipe.variant">{{ recipe.variant }}</span>
                  <span v-if="recipe.baseGrams && blend.baseIngredient">{{ formatGrams(recipe.baseGrams) }} {{ baseLabel }}</span>
                  <span v-if="!recipe.labeled">{{ $t("recipe-insights.rule-based") }}</span>
                </div>
                <div v-if="choiceCount && recipe.included" class="version__match">
                  <div class="version__match-track">
                    <div class="version__match-fill" :style="{ width: `${Math.round(recipe.weight * 100)}%` }" />
                  </div>
                  <span>{{ recipe.weight >= 1 ? $t("recipe-insights.match-full") : $t("recipe-insights.match-partial") }}</span>
                </div>
              </div>
              <v-switch
                :model-value="recipe.included"
                color="primary"
                density="compact"
                hide-details
                inset
                class="version__switch"
                :aria-label="$t('recipe-insights.include-version', { name: recipe.name })"
                @update:model-value="toggleVersion(recipe.id, Boolean($event))"
              />
            </article>
          </div>
        </InsightPanel>

        <InsightPanel :title="$t('recipe-insights.presence')" :subtitle="$t('recipe-insights.presence-description')" flush>
          <div class="matrix-wrap">
            <table class="matrix">
              <thead>
                <tr>
                  <th />
                  <th v-for="recipe in includedRecipes" :key="recipe.id">
                    <NuxtLink :to="`/g/${groupSlug}/r/${recipe.slug}`" :title="recipe.name" class="matrix__thumb" :style="{ borderColor: versionColors[recipe.id] }">
                      <img :src="recipeSmallImage(recipe.id, recipe.image ?? '')" :alt="recipe.name" loading="lazy">
                    </NuxtLink>
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in matrixRows" :key="item.canonical" :class="{ 'matrix__row--must': item.required, 'matrix__row--skip': item.avoided }">
                  <td class="matrix__name">
                    <span class="matrix__tier" :class="`matrix__tier--${item.tier}`" />
                    {{ item.canonical }}
                  </td>
                  <td v-for="recipe in includedRecipes" :key="recipe.id" class="matrix__cell">
                    <template v-if="amountFor(item, recipe.id)">
                      <span v-if="amountFor(item, recipe.id)?.percent != null" class="matrix__value" :style="cellStyle(item, recipe.id)">
                        {{ formatNumber(amountFor(item, recipe.id)?.percent) }}
                      </span>
                      <v-icon v-else size="14" :icon="$globals.icons.check" :aria-label="$t('recipe-insights.no-weight')" />
                    </template>
                    <span v-else class="matrix__none" />
                  </td>
                </tr>
              </tbody>
            </table>
            <v-btn
              v-if="matrixHidden || matrixAll"
              variant="text"
              size="small"
              color="primary"
              class="mt-2"
              @click="matrixAll = !matrixAll"
            >
              {{ matrixHidden ? $t("recipe-insights.show-all", { count: blend.ingredients.length }) : $t("recipe-insights.show-fewer") }}
            </v-btn>
          </div>
        </InsightPanel>

        <ElevatePanel :elevate="elevate" :loading="elevateLoading" />
      </div>

      <aside class="layout__side">
        <div class="yours">
          <div class="yours__title">
            {{ $t("recipe-insights.your-recipe") }}
          </div>
          <div class="yours__subtitle">
            {{ choiceCount ? $t("recipe-insights.your-recipe-weighted", { count: includedCount }) : $t("recipe-insights.your-recipe-median", { count: includedCount }) }}
          </div>
          <template v-if="blend.baseIngredient && blend.standardBaseGrams">
            <v-number-input
              :model-value="blend.standardBaseGrams"
              :label="$t('recipe-insights.base-weight-of', { base: baseLabel })"
              :min="10"
              :max="100000"
              :step="50"
              control-variant="split"
              density="compact"
              variant="outlined"
              rounded="lg"
              class="my-3"
              hide-details
              @update:model-value="updateBaseGrams"
            />
            <div class="yours__list">
              <div v-if="blend.baseIsGroup" class="yours__line yours__line--base">
                <span class="yours__grams">{{ formatGrams(blend.standardBaseGrams) }}</span>
                <span class="yours__name">{{ baseLabel }}</span>
                <span class="yours__percent">100%</span>
              </div>
              <div v-for="item in combined" :key="item.canonical" class="yours__line" :class="{ 'yours__line--must': item.required }">
                <span class="yours__grams">{{ formatGrams(item.combinedGrams) }}</span>
                <span class="yours__name">{{ item.canonical }}</span>
                <span class="yours__percent">{{ formatNumber(percentOf(item)) }}%</span>
              </div>
              <div v-for="item in combinedUnweighed" :key="item.canonical" class="yours__line">
                <span class="yours__grams yours__grams--unknown">{{ $t("recipe-insights.to-taste") }}</span>
                <span class="yours__name">{{ item.canonical }}</span>
                <span />
              </div>
            </div>
          </template>
          <p v-else class="yours__subtitle mt-3">
            {{ $t("recipe-insights.no-base") }}
          </p>
          <v-btn
            block
            color="primary"
            variant="flat"
            rounded="lg"
            class="mt-4"
            :prepend-icon="$globals.icons.potSteam"
            @click="emit('cook')"
          >
            {{ $t("recipe-insights.cook-this") }}
          </v-btn>
          <p class="yours__foot">
            {{ $t("recipe-insights.base-explanation", { base: baseLabel }) }}
          </p>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import BlendBuilder from "./BlendBuilder.vue";
import BlendNetwork from "./BlendNetwork.vue";
import ElevatePanel from "./ElevatePanel.vue";
import InsightPanel from "./InsightPanel.vue";
import { useStaticRoutes } from "~/composables/api";
import type { BlendIngredientOut, BlendOut, ElevateOut, NetworkOut } from "~/lib/api/types/insights";
import { blendBaseLabel } from "~/lib/recipe/blend";
import { type Choices, type RangeScale, formatGrams, formatNumber } from "~/lib/recipe/blend-chart";

const props = defineProps<{
  blend: BlendOut;
  network: NetworkOut | null;
  elevate: ElevateOut | null;
  elevateLoading: boolean;
  groupSlug: string;
  choices: Choices;
  scale: RangeScale;
}>();

const emit = defineEmits<{
  (e: "update:baseGrams", value: number): void;
  (e: "update:excluded", value: string[]): void;
  (e: "update:choices", value: Choices): void;
  (e: "update:scale", value: RangeScale): void;
  (e: "cook"): void;
}>();

const i18n = useI18n();
const { recipeImage, recipeSmallImage } = useStaticRoutes();
const baseLabel = computed(() => blendBaseLabel(props.blend, key => i18n.t(key)));

const VERSION_COLORS = ["#FF3B30", "#007AFF", "#34C759", "#FF9500", "#AF52DE", "#00C7BE", "#FF2D55", "#A2845E", "#5856D6", "#FFCC00", "#32ADE6", "#8E8E93"];

const versionColors = computed<Record<string, string>>(() =>
  Object.fromEntries(props.blend.recipes.map((recipe, i) => [recipe.id, VERSION_COLORS[i % VERSION_COLORS.length]!])),
);
const includedRecipes = computed(() => props.blend.recipes.filter(recipe => recipe.included));
const includedCount = computed(() => includedRecipes.value.length);
const choiceCount = computed(() => props.choices.require.length + props.choices.avoid.length);

const mosaic = computed(() => {
  const withImages = props.blend.recipes.filter(recipe => recipe.image);
  return [...withImages].sort((a, b) => b.weight - a.weight || Number(b.included) - Number(a.included)).slice(0, 5);
});

const versionsSubtitle = computed(() =>
  choiceCount.value ? i18n.t("recipe-insights.versions-weighted") : i18n.t("recipe-insights.versions-description"),
);

const combined = computed(() =>
  props.blend.ingredients
    .filter(item => item.inCombined && item.combinedGrams)
    .sort((a, b) => (b.combinedGrams ?? 0) - (a.combinedGrams ?? 0)),
);
const combinedUnweighed = computed(() =>
  props.blend.ingredients.filter(item => item.inCombined && !item.combinedGrams && !item.isBase),
);

const matrixAll = ref(false);
const matrixRows = computed(() => {
  if (matrixAll.value) {
    return props.blend.ingredients;
  }
  const minimum = Math.max(2, Math.ceil(includedCount.value * 0.15));
  const shared = props.blend.ingredients.filter(item => item.recipeCount >= minimum || item.required || item.avoided);
  return shared.length >= 8 ? shared : props.blend.ingredients;
});
const matrixHidden = computed(() => props.blend.ingredients.length - matrixRows.value.length);

function percentOf(item: BlendIngredientOut) {
  return props.blend.standardBaseGrams && item.combinedGrams ? (item.combinedGrams / props.blend.standardBaseGrams) * 100 : null;
}

function amountFor(item: BlendIngredientOut, recipeId: string) {
  return item.amounts.find(amount => amount.recipeId === recipeId);
}

function cellStyle(item: BlendIngredientOut, recipeId: string) {
  const value = amountFor(item, recipeId)?.percent;
  const median = item.percentMedian;
  if (value == null || !median || item.isBase) {
    return {};
  }
  const ratio = Math.log2(value / median);
  const strength = Math.min(1, Math.abs(ratio) / 1.5) * 0.28;
  const rgb = ratio > 0 ? "255, 149, 0" : "0, 122, 255";
  return { backgroundColor: `rgba(${rgb}, ${strength})` };
}

function humanize(value: string) {
  return value.replace(/-/g, " ");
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
.blend {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr);
  gap: 28px;
  align-items: center;
  padding: 28px;
  border-radius: 20px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background:
    radial-gradient(circle at 0% 0%, rgba(var(--v-theme-primary), 0.1), transparent 55%), rgb(var(--v-theme-surface));
}

.hero__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.hero__title {
  margin: 4px 0 8px;
  font-size: clamp(30px, 4vw, 44px);
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.025em;
  text-transform: capitalize;
}

.hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), 0.6);
  text-transform: capitalize;
}

.hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 20px;
}

.mosaic {
  display: grid;
  gap: 8px;
  height: 260px;
  grid-template-columns: repeat(4, 1fr);
  grid-template-rows: repeat(2, 1fr);
}

.mosaic--1 .mosaic__tile--lead {
  grid-column: 1 / -1;
  grid-row: 1 / -1;
}

.mosaic--2 .mosaic__tile,
.mosaic--3 .mosaic__tile {
  grid-row: 1 / -1;
}

.mosaic--2 .mosaic__tile {
  grid-column: span 2;
}

.mosaic--3 .mosaic__tile--lead {
  grid-column: span 2;
}

.mosaic--4 .mosaic__tile--lead,
.mosaic--5 .mosaic__tile--lead {
  grid-column: span 2;
  grid-row: span 2;
}

.mosaic--4 .mosaic__tile:nth-child(4) {
  grid-column: span 2;
}

.mosaic__tile {
  position: relative;
  overflow: hidden;
  border-radius: 14px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.mosaic__tile img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.4s ease;
}

.mosaic__tile:hover img {
  transform: scale(1.04);
}

.mosaic__dot {
  position: absolute;
  top: 10px;
  left: 10px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.9);
}

.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 20px;
  align-items: start;
}

.layout__main {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.layout__side {
  position: sticky;
  top: 80px;
}

.yours {
  padding: 20px;
  border-radius: 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.yours__title {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.yours__subtitle {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.yours__list {
  display: flex;
  flex-direction: column;
}

.yours__line {
  display: grid;
  grid-template-columns: 70px minmax(0, 1fr) 46px;
  gap: 10px;
  align-items: baseline;
  padding: 6px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.05);
  font-size: 14px;
}

.yours__line:last-child {
  border-bottom: 0;
}

.yours__line--base {
  font-style: italic;
}

.yours__line--must .yours__name::after {
  content: "";
  display: inline-block;
  width: 6px;
  height: 6px;
  margin-left: 6px;
  border-radius: 50%;
  vertical-align: middle;
  background: rgb(var(--v-theme-primary));
}

.yours__grams {
  text-align: right;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.yours__grams--unknown {
  font-size: 12px;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.yours__name {
  text-transform: capitalize;
}

.yours__percent {
  text-align: right;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.5);
  font-variant-numeric: tabular-nums;
}

.yours__foot {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.versions {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 10px;
}

.version {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 8px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  transition: opacity 0.2s ease;
}

.version--out {
  opacity: 0.45;
}

.version__image {
  display: block;
  width: 64px;
  height: 64px;
  overflow: hidden;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.version__image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.version__head {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.version__dot {
  flex: none;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.version__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  text-overflow: ellipsis;
  color: inherit;
  text-decoration: none;
}

.version__name:hover {
  text-decoration: underline;
}

.version__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 8px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.version__match {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.version__match-track {
  flex: 0 0 60px;
  height: 4px;
  border-radius: 2px;
  background: rgba(var(--v-theme-on-surface), 0.08);
}

.version__match-fill {
  height: 100%;
  border-radius: 2px;
  background: rgb(var(--v-theme-primary));
}

.version__switch {
  flex: none;
}

.matrix-wrap {
  overflow-x: auto;
  padding: 0 12px 12px;
}

.matrix {
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
}

.matrix th {
  position: sticky;
  top: 0;
  padding: 4px;
  background: rgb(var(--v-theme-surface));
}

.matrix__thumb {
  display: block;
  width: 34px;
  height: 34px;
  margin: 0 auto;
  overflow: hidden;
  border-radius: 50%;
  border: 2px solid;
}

.matrix__thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.matrix td {
  padding: 3px 4px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.05);
}

.matrix__name {
  position: sticky;
  left: 0;
  min-width: 170px;
  padding-right: 12px !important;
  white-space: nowrap;
  text-transform: capitalize;
  background: rgb(var(--v-theme-surface));
}

.matrix__row--must .matrix__name {
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
}

.matrix__row--skip {
  opacity: 0.4;
}

.matrix__tier {
  display: inline-block;
  width: 7px;
  height: 7px;
  margin-right: 6px;
  border-radius: 50%;
  vertical-align: middle;
}

.matrix__tier--core {
  background: rgb(var(--v-theme-primary));
}

.matrix__tier--common {
  background: rgb(var(--v-theme-secondary));
}

.matrix__tier--occasional {
  background: rgba(var(--v-theme-on-surface), 0.3);
}

.matrix__cell {
  min-width: 46px;
  text-align: center;
}

.matrix__value {
  display: inline-block;
  min-width: 38px;
  padding: 1px 4px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.matrix__none {
  display: inline-block;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: rgba(var(--v-theme-on-surface), 0.15);
}

@media (max-width: 1180px) {
  .layout {
    grid-template-columns: 1fr;
  }

  .layout__side {
    position: static;
    order: -1;
  }
}

@media (max-width: 900px) {
  .hero {
    grid-template-columns: 1fr;
    padding: 20px;
  }

  .mosaic {
    height: 200px;
  }
}
</style>
