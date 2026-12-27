<template>
  <v-container class="dough" fluid>
    <header class="dough__header">
      <div>
        <div class="dough__overline">
          {{ $t("pizza.overline") }}
        </div>
        <h1 class="dough__title">
          {{ $t("pizza.dough-calc.title") }}
        </h1>
        <p class="dough__subtitle">
          {{ $t("pizza.dough-calc.description") }}
        </p>
      </div>
      <div class="dough__actions dough__no-print">
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.pizza" :to="`/g/${groupSlug}/pizza`">
          {{ $t("pizza.open-builder") }}
        </v-btn>
        <v-btn variant="text" rounded="lg" :prepend-icon="$globals.icons.bookshelf" :to="`/g/${groupSlug}/pizza/builds`">
          {{ $t("pizza.builds") }}
        </v-btn>
      </div>
    </header>

    <v-progress-linear v-if="!c.loaded.value" indeterminate height="2" class="mb-4" />

    <div v-else class="dough__columns">
      <!-- Inputs -->
      <div class="dough__inputs dough__no-print">
        <InsightPanel :title="$t('pizza.dough-calc.balls-and-size')" :icon="$globals.icons.pizza">
          <div class="dough__grid">
            <v-text-field
              v-if="s.sizeMode !== 'products'"
              v-model.number="s.ballCount"
              type="number"
              min="1"
              step="1"
              :label="$t('pizza.dough-calc.ball-count')"
              density="compact"
              variant="outlined"
              hide-details="auto"
            />
            <v-select
              :model-value="s.styleKey"
              :items="styleItems"
              :label="$t('pizza.dough-calc.style')"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.selectStyle"
            />
          </div>

          <v-btn-toggle
            v-model="s.sizeMode"
            mandatory
            density="compact"
            rounded="lg"
            variant="outlined"
            divided
            color="primary"
            class="dough__toggle"
          >
            <v-btn value="size">
              {{ $t("pizza.dough-calc.by-size") }}
            </v-btn>
            <v-btn value="weight">
              {{ $t("pizza.dough-calc.by-weight") }}
            </v-btn>
            <v-btn value="products">
              {{ $t("pizza.dough-calc.by-product") }}
            </v-btn>
          </v-btn-toggle>

          <div v-if="s.sizeMode === 'products'" class="dough__products">
            <div v-for="p in c.products.value" :key="p.key" class="dough__product">
              <span class="dough__product-name">{{ productName(p.key) }}</span>
              <div class="dough__stepper" role="group" :aria-label="$t('baking.count-of', { name: productName(p.key) })">
                <v-btn
                  icon
                  size="x-small"
                  variant="tonal"
                  :disabled="p.count <= 0"
                  :aria-label="$t('baking.fewer', { name: productName(p.key) })"
                  @click="c.setProductCount(p.key, p.count - 1)"
                >
                  <v-icon :icon="$globals.icons.minus" size="14" />
                </v-btn>
                <input
                  class="dough__count"
                  type="number"
                  min="0"
                  inputmode="numeric"
                  :value="p.count"
                  :aria-label="$t('baking.count-of', { name: productName(p.key) })"
                  @input="c.setProductCount(p.key, ($event.target as HTMLInputElement).value)"
                >
                <v-btn
                  icon
                  size="x-small"
                  variant="tonal"
                  :aria-label="$t('baking.more-of', { name: productName(p.key) })"
                  @click="c.setProductCount(p.key, p.count + 1)"
                >
                  <v-icon :icon="$globals.icons.createAlt" size="14" />
                </v-btn>
              </div>
              <label class="dough__product-weight">
                <span>×</span>
                <input
                  type="number"
                  min="1"
                  step="5"
                  inputmode="decimal"
                  :value="p.weightG"
                  :aria-label="$t('baking.weight-of', { name: productName(p.key) })"
                  @change="c.setProductWeight(p.key, ($event.target as HTMLInputElement).value)"
                >
                <span>g</span>
              </label>
            </div>
            <div class="dough__suggest">
              <span class="dough__muted">{{ $t("pizza.dough-calc.products-total", { grams: fmt(c.productsG.value, 0) }) }}</span>
              <v-btn v-if="c.productsG.value > 0" variant="text" size="small" rounded="lg" @click="c.clearProducts()">
                {{ $t("pizza.dough-calc.clear-products") }}
              </v-btn>
            </div>
          </div>

          <div v-else class="dough__grid">
            <v-select
              v-model="s.shape"
              :items="shapeItems"
              :label="$t('pizza.dough-calc.shape')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-if="s.shape === 'round'"
              v-model.number="s.diameterIn"
              type="number"
              min="1"
              step="0.5"
              :label="$t('pizza.diameter')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <template v-else>
              <v-text-field
                v-model.number="s.lengthIn"
                type="number"
                min="1"
                step="0.5"
                :label="$t('pizza.length')"
                density="compact"
                variant="outlined"
                hide-details
              />
              <v-text-field
                v-model.number="s.widthIn"
                type="number"
                min="1"
                step="0.5"
                :label="$t('pizza.width')"
                density="compact"
                variant="outlined"
                hide-details
              />
            </template>
            <v-text-field
              v-if="s.sizeMode === 'size'"
              v-model.number="s.gPerSqIn"
              type="number"
              min="0.5"
              step="0.05"
              :label="$t('pizza.dough-load')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-else
              v-model.number="s.ballG"
              type="number"
              min="1"
              step="5"
              :label="$t('pizza.dough-calc.ball-weight')"
              density="compact"
              variant="outlined"
              hide-details
            />
          </div>
          <p v-if="s.sizeMode !== 'products'" class="dough__muted dough__note">
            {{ $t("pizza.dough-calc.ball-summary", { grams: fmt(c.ballG.value, 0) }) }}
            <template v-if="c.area.value > 0">
              · {{ fmt(c.area.value, 1) }} in²
            </template>
            <template v-if="c.thickness.value">
              · {{ $t("pizza.dough-calc.thickness-summary", { g: fmt(c.thickness.value, 2), oz: fmt(ozPerSqIn(c.thickness.value), 3) }) }}
            </template>
          </p>
        </InsightPanel>

        <InsightPanel :title="$t('pizza.dough-calc.formula')" :icon="$globals.icons.scaleBalance">
          <v-btn-toggle
            :model-value="s.source"
            mandatory
            density="compact"
            rounded="lg"
            variant="outlined"
            divided
            color="primary"
            class="dough__toggle"
            @update:model-value="c.setSource"
          >
            <v-btn value="style">
              {{ $t("pizza.dough-calc.style-defaults") }}
            </v-btn>
            <v-btn value="recipe">
              {{ $t("pizza.dough-calc.from-a-recipe") }}
            </v-btn>
          </v-btn-toggle>

          <template v-if="s.source === 'recipe'">
            <v-autocomplete
              :model-value="s.recipeSlug"
              :items="recipeItems"
              :label="$t('pizza.dough-calc.recipe')"
              :loading="c.loadingRecipe.value"
              :hint="recipeItems.length ? $t('pizza.dough-calc.recipe-hint') : $t('pizza.dough-calc.no-recipes')"
              persistent-hint
              density="compact"
              variant="outlined"
              class="mb-2"
              @update:model-value="c.selectRecipe"
            />
            <v-alert v-if="c.recipeError.value" type="warning" variant="tonal" density="compact" class="mb-2 text-body-2">
              {{ c.recipeError.value }}
            </v-alert>
            <NuxtLink v-if="s.recipeSlug" :to="`/g/${groupSlug}/r/${s.recipeSlug}`" class="dough__link">
              {{ $t("pizza.open-recipe") }}
            </NuxtLink>
          </template>

          <div v-if="s.flours.length > 1 || s.extras.length" class="dough__lines">
            <v-text-field
              v-for="flour in s.flours"
              :key="flour.key"
              v-model.number="flour.pct"
              type="number"
              min="0"
              step="1"
              suffix="%"
              :label="flour.name"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-for="extra in s.extras"
              :key="extra.key"
              v-model.number="extra.pct"
              type="number"
              min="0"
              step="0.1"
              suffix="%"
              :label="extra.name"
              density="compact"
              variant="outlined"
              hide-details
            />
          </div>

          <div class="dough__grid">
            <v-text-field
              v-model.number="s.hydrationPct"
              type="number"
              min="0"
              step="0.5"
              suffix="%"
              :label="$t('pizza.dough-calc.hydration')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.saltPct"
              type="number"
              min="0"
              step="0.1"
              suffix="%"
              :label="$t('pizza.dough-calc.salt')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.oilPct"
              type="number"
              min="0"
              step="0.5"
              suffix="%"
              :label="s.oilName || $t('pizza.dough-calc.oil')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.sugarPct"
              type="number"
              min="0"
              step="0.5"
              suffix="%"
              :label="s.sugarName || $t('pizza.dough-calc.sugar')"
              density="compact"
              variant="outlined"
              hide-details
            />
          </div>
        </InsightPanel>

        <InsightPanel :title="$t('pizza.dough-calc.yeast-and-time')" :icon="$globals.icons.clockOutline">
          <div class="dough__grid">
            <v-text-field
              v-model.number="s.roomHours"
              type="number"
              min="0"
              step="0.5"
              :label="$t('pizza.dough-calc.room-hours')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.coldHours"
              type="number"
              min="0"
              step="1"
              :label="$t('pizza.dough-calc.cold-hours')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.roomTempF"
              type="number"
              min="50"
              max="95"
              step="1"
              suffix="°F"
              :label="$t('pizza.dough-calc.room-temp')"
              density="compact"
              variant="outlined"
              hide-details
            />
          </div>
          <div class="dough__grid mt-3">
            <v-select
              :model-value="s.yeastType"
              :items="yeastItems"
              :label="$t('pizza.dough-calc.yeast')"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.setYeastType"
            />
            <v-text-field
              :model-value="c.yeastPct.value"
              type="number"
              min="0"
              :step="s.yeastType === 'starter' ? 1 : 0.01"
              suffix="%"
              :label="s.yeastType === 'starter' ? $t('pizza.dough-calc.starter-pct') : $t('pizza.dough-calc.yeast-pct')"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.setYeastPct"
            />
          </div>
          <div class="dough__suggest">
            <span class="dough__muted">
              {{ $t("pizza.dough-calc.suggested", { pct: fmt(c.suggestedPct.value, 2) }) }}
            </span>
            <v-btn
              v-if="s.yeastPctOverride !== null"
              variant="text"
              size="small"
              rounded="lg"
              @click="c.resetYeastPct()"
            >
              {{ $t("pizza.dough-calc.use-suggested") }}
            </v-btn>
          </div>

          <v-expansion-panels variant="accordion" class="dough__help">
            <v-expansion-panel>
              <v-expansion-panel-title>
                <v-icon :icon="$globals.icons.informationOutline" size="18" class="mr-2" />
                {{ $t("pizza.dough-calc.how-title") }}
              </v-expansion-panel-title>
              <v-expansion-panel-text>
                <p>{{ $t("pizza.dough-calc.how-reference", { pct: YEAST_MODEL.referenceIdyPct, hours: YEAST_MODEL.referenceHours, temp: YEAST_MODEL.referenceTempF }) }}</p>
                <p>{{ $t("pizza.dough-calc.how-temperature") }}</p>
                <p>{{ $t("pizza.dough-calc.how-cold", { weight: YEAST_MODEL.coldWeight }) }}</p>
                <p>{{ $t("pizza.dough-calc.how-types") }}</p>
                <p>{{ $t("pizza.dough-calc.how-starter", { pct: YEAST_MODEL.referenceStarterPct, hours: YEAST_MODEL.referenceHours, min: YEAST_MODEL.minStarterPct, max: YEAST_MODEL.maxStarterPct }) }}</p>
                <p class="mb-0">
                  {{ $t("pizza.dough-calc.how-limits") }}
                </p>
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>

          <v-text-field
            v-model.number="s.wastePct"
            type="number"
            min="0"
            step="0.5"
            suffix="%"
            :label="$t('pizza.dough-calc.waste')"
            :hint="$t('pizza.dough-calc.waste-hint')"
            persistent-hint
            density="compact"
            variant="outlined"
            class="mt-4"
          />
        </InsightPanel>

        <InsightPanel :title="$t('baking.preferment')" :icon="$globals.icons.timer">
          <p v-if="s.yeastType === 'starter'" class="dough__muted dough__lead">
            {{ $t("pizza.dough-calc.starter-is-preferment", { pct: fmt(c.yeastPct.value, 1) }) }}
          </p>
          <div class="dough__grid">
            <v-select
              v-if="s.yeastType !== 'starter'"
              :model-value="s.prefermentKind"
              :items="prefermentItems"
              :label="$t('pizza.dough-calc.preferment-kind')"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.setPrefermentKind"
            />
            <v-text-field
              v-if="s.yeastType !== 'starter' && s.prefermentKind !== 'none'"
              v-model.number="s.prefermentFlourPct"
              type="number"
              min="0"
              max="100"
              step="5"
              suffix="%"
              :label="$t('pizza.dough-calc.preferment-flour-pct')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              v-model.number="s.prefermentHydrationPct"
              type="number"
              min="0"
              max="300"
              step="5"
              suffix="%"
              :label="$t('pizza.dough-calc.preferment-hydration')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <v-text-field
              :model-value="s.onHandG ?? ''"
              type="number"
              min="0"
              step="1"
              suffix="g"
              :label="$t('pizza.dough-calc.on-hand')"
              :placeholder="targetG > 0 ? fmt(targetG, 0) : ''"
              persistent-placeholder
              clearable
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.setOnHand"
            />
          </div>
          <div v-if="targetG > 0" class="dough__suggest">
            <span class="dough__muted">{{ $t("pizza.dough-calc.preferment-needs", { grams: fmt(targetG, 0) }) }}</span>
            <v-btn
              v-if="c.onHandG.value === null || Math.round(c.onHandG.value) !== Math.round(targetG)"
              variant="text"
              size="small"
              rounded="lg"
              @click="c.useTargetPreferment()"
            >
              {{ $t("baking.preferment-use-target") }}
            </v-btn>
          </div>
          <p v-if="c.onHandSplit.value" class="dough__muted dough__note">
            {{ $t("baking.starter-split", { flour: fmt(c.onHandSplit.value.flourG, 0), water: fmt(c.onHandSplit.value.waterG, 0) }) }}
            <template v-if="bowlChange">
              · {{ bowlChange }}
            </template>
          </p>
          <p v-else class="dough__muted dough__note">
            {{ c.hasPreferment.value ? $t("pizza.dough-calc.on-hand-hint") : $t("pizza.dough-calc.on-hand-none-hint") }}
          </p>
        </InsightPanel>

        <v-btn variant="text" rounded="lg" size="small" class="align-self-start" @click="c.reset()">
          {{ $t("pizza.dough-calc.reset") }}
        </v-btn>
      </div>

      <!-- Results -->
      <div class="dough__results">
        <InsightPanel :title="$t('pizza.dough-calc.dough')" :icon="$globals.icons.formatListCheck">
          <template #actions>
            <div class="dough__no-print">
              <v-btn
                variant="text"
                size="small"
                rounded="lg"
                :prepend-icon="$globals.icons.contentCopy"
                :disabled="!result"
                @click="copy"
              >
                {{ $t("pizza.dough-calc.copy") }}
              </v-btn>
              <v-btn
                variant="text"
                size="small"
                rounded="lg"
                :prepend-icon="$globals.icons.printer"
                :disabled="!result"
                @click="print"
              >
                {{ $t("general.print") }}
              </v-btn>
            </div>
          </template>

          <div v-if="!result" class="dough__muted">
            {{ $t("pizza.dough-calc.empty") }}
          </div>
          <template v-else>
            <div class="dough__headline">
              <div>
                <div class="dough__big">
                  {{ $t("pizza.dough-calc.total", { grams: fmt(result.doughG, 0) }) }}
                </div>
                <div class="dough__muted">
                  {{ sizeLabel }}
                  <template v-if="wastePct > 0">
                    · {{ $t("pizza.dough-calc.with-waste", { pct: fmt(wastePct, 1) }) }}
                  </template>
                </div>
                <div class="dough__muted">
                  {{ formulaLabel }}
                  <template v-if="c.thickness.value">
                    · {{ fmt(c.thickness.value, 2) }} g/in²
                  </template>
                </div>
              </div>
            </div>

            <v-alert v-if="result.excessFlourG > 0.05" type="warning" variant="tonal" density="compact" class="mt-3 text-body-2">
              {{ $t("baking.preferment-too-much-flour", { grams: fmt(result.excessFlourG, 0) }) }}
            </v-alert>
            <v-alert v-if="result.excessWaterG > 0.05" type="warning" variant="tonal" density="compact" class="mt-3 text-body-2">
              {{ $t("baking.preferment-too-much-water", { grams: fmt(result.excessWaterG, 0) }) }}
            </v-alert>

            <table class="dough__table">
              <thead>
                <tr>
                  <th>{{ $t("pizza.dough-calc.ingredient") }}</th>
                  <th class="dough__num">
                    {{ $t("pizza.dough-calc.bakers-pct") }}
                  </th>
                  <th class="dough__num">
                    {{ result.onHand ? $t("pizza.dough-calc.formula-grams") : $t("pizza.dough-calc.grams") }}
                  </th>
                  <th v-if="result.onHand" class="dough__num">
                    {{ $t("pizza.dough-calc.bowl-grams") }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in result.rows" :key="row.key">
                  <th scope="row">
                    {{ row.name }}
                  </th>
                  <td class="dough__num dough__muted">
                    {{ fmt(row.pct, 2) }}%
                  </td>
                  <td v-if="result.onHand" class="dough__num dough__muted">
                    {{ grams(row, row.formulaG) }} g
                  </td>
                  <td class="dough__num" :class="{ dough__changed: result.onHand && Math.abs(row.grams - row.formulaG) > 0.05 }">
                    {{ grams(row) }} g
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">
                    {{ $t("pizza.total") }}
                  </th>
                  <td class="dough__num dough__muted">
                    {{ fmt(result.totalPct, 2) }}%
                  </td>
                  <td v-if="result.onHand" class="dough__num dough__muted">
                    {{ fmt(result.doughG, 0) }} g
                  </td>
                  <td class="dough__num">
                    {{ fmt(result.onHand ? result.bowlG : result.doughG, 0) }} g
                  </td>
                </tr>
              </tfoot>
            </table>
            <p v-if="result.onHand" class="dough__muted dough__note">
              {{ $t("pizza.dough-calc.bowl-note") }}
            </p>
            <p v-if="result.starterFlourG > 0" class="dough__muted dough__note">
              {{ $t("pizza.dough-calc.starter-note", { flour: fmt(result.starterFlourG, 0), water: fmt(result.starterWaterG, 0) }) }}
            </p>
          </template>
        </InsightPanel>

        <InsightPanel :title="$t('pizza.dough-calc.schedule')" :icon="$globals.icons.timer">
          <ol class="dough__steps">
            <li v-for="step in c.schedule.value" :key="step.key">
              <span class="dough__when">{{ stepTime(step) }}</span>
              <span>{{ $t(`pizza.dough-calc.step.${step.key}`) }}</span>
            </li>
          </ol>
        </InsightPanel>
      </div>
    </div>
  </v-container>
</template>

<script setup lang="ts">
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import { useCopy } from "~/composables/use-copy";
import { useDoughCalculator } from "~/composables/use-dough-calculator";
import {
  ozPerSqIn,
  PREFERMENT_KINDS,
  roundRowGrams,
  YEAST_MODEL,
  YEAST_TYPES,
  type IngredientRow,
  type ScheduleStep,
} from "~/lib/pizza/dough-calculator";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const route = useRoute();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("pizza.dough-calc.title") });

const c = useDoughCalculator();
const s = c.state;
const result = computed(() => c.result.value);
const wastePct = computed(() => Number(s.value.wastePct) || 0);
const { copyText } = useCopy();

onMounted(() => c.load());

const styleItems = computed(() => [
  { title: i18n.t("pizza.dough-calc.custom"), value: null },
  ...c.styles.value.map(x => ({ title: x.name, value: x.key })),
]);

const shapeItems = computed(() => [
  { title: i18n.t("pizza.dough-calc.round"), value: "round" },
  { title: i18n.t("pizza.dough-calc.pan"), value: "pan" },
]);

const prefermentItems = computed(() => PREFERMENT_KINDS.map(k => ({ title: i18n.t(`baking.preferment-${k}`), value: k })));

const targetG = computed(() => result.value?.prefermentTargetG ?? 0);

function productName(key: string) {
  return i18n.t(`pizza.dough-calc.product.${key}`);
}

const sizeLabel = computed(() => {
  const r = result.value;
  if (!r) return "";
  if (s.value.sizeMode === "products") {
    return c.products.value
      .filter(p => p.count > 0)
      .map(p => `${p.count} × ${productName(p.key)} (${fmt(p.weightG, 0)} g)`)
      .join(", ");
  }
  return i18n.t("pizza.dough-calc.balls-of", { count: r.ballCount, grams: fmt(r.ballG, 0) });
});

function signed(g: number) {
  return `${g > 0 ? "+" : "−"}${fmt(Math.abs(g), 0)} g`;
}

/** How the bowl's flour and water change with the preferment on hand. */
const bowlChange = computed(() => {
  const r = result.value;
  if (!r?.onHand) return "";
  const change = (kind: string) => r.rows.filter(row => row.kind === kind).reduce((t, row) => t + row.grams - row.formulaG, 0);
  const flour = change("flour");
  const water = change("water");
  if (Math.abs(flour) < 0.5 && Math.abs(water) < 0.5) return "";
  return i18n.t("baking.preferment-bowl-change", { flour: signed(flour), water: signed(water) });
});

const yeastItems = computed(() => YEAST_TYPES.map(t => ({ title: i18n.t(`pizza.dough-calc.yeast-type.${t}`), value: t })));

const recipeItems = computed(() => {
  const items = c.recipes.value.map(r => ({ title: r.recipe.name, value: r.recipe.slug }));
  if (s.value.recipeSlug && !items.some(i => i.value === s.value.recipeSlug)) {
    items.unshift({ title: s.value.recipeName ?? s.value.recipeSlug, value: s.value.recipeSlug });
  }
  return items;
});

const formulaLabel = computed(() => {
  if (s.value.source === "recipe" && s.value.recipeName) {
    return i18n.t("pizza.from-recipe", { name: s.value.recipeName });
  }
  return c.style.value ? i18n.t("pizza.dough-calc.style-formula", { name: c.style.value.name }) : i18n.t("pizza.dough-calc.custom");
});

function fmt(value: number, digits: number) {
  return Number(value.toFixed(digits)).toLocaleString(undefined, { maximumFractionDigits: digits });
}

function grams(row: IngredientRow, value = row.grams) {
  const g = roundRowGrams(row.kind, value);
  return g.toLocaleString(undefined, { minimumFractionDigits: g < 10 || row.kind === "yeast" ? 1 : 0, maximumFractionDigits: 1 });
}

function hoursText(h: number) {
  const total = Math.round(h * 60);
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  if (!hours) {
    return i18n.t("pizza.dough-calc.minutes", { m: minutes });
  }
  return minutes ? i18n.t("pizza.dough-calc.hours-minutes", { h: hours, m: minutes }) : i18n.t("pizza.dough-calc.hours", { h: hours });
}

function stepTime(step: ScheduleStep) {
  const start = step.startH > 0 ? hoursText(step.startH) : i18n.t("pizza.dough-calc.start");
  return step.endH > step.startH ? `${start} – ${hoursText(step.endH)}` : start;
}

function copy() {
  const r = result.value;
  if (!r) {
    return;
  }
  const lines = [
    `${i18n.t("pizza.dough-calc.title")}: ${sizeLabel.value}`,
    `${i18n.t("pizza.dough-calc.total", { grams: fmt(r.doughG, 0) })}${wastePct.value > 0 ? ` (${i18n.t("pizza.dough-calc.with-waste", { pct: fmt(wastePct.value, 1) })})` : ""}`,
    formulaLabel.value,
    "",
    ...r.rows.map(row => `${row.name}: ${grams(row)} g (${fmt(row.pct, 2)}%)`),
  ];
  if (r.onHand) {
    lines.push("", i18n.t("pizza.dough-calc.bowl-note"));
  }
  if (r.starterFlourG > 0) {
    lines.push(i18n.t("pizza.dough-calc.starter-note", { flour: fmt(r.starterFlourG, 0), water: fmt(r.starterWaterG, 0) }));
  }
  lines.push("", `${i18n.t("pizza.dough-calc.schedule")}:`);
  lines.push(...c.schedule.value.map(step => `${stepTime(step)}: ${i18n.t(`pizza.dough-calc.step.${step.key}`)}`));
  copyText(lines.join("\n"));
}

function print() {
  window.print();
}
</script>

<style scoped>
.dough {
  max-width: 1280px;
  padding-top: 24px;
}

.dough__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.dough__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.dough__title {
  margin: 2px 0 4px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.15;
}

.dough__subtitle {
  max-width: 680px;
  margin: 0;
  font-size: 14.5px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.dough__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.dough__columns {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 6fr);
  gap: 16px;
  align-items: start;
}

.dough__inputs,
.dough__results {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.dough__results {
  position: sticky;
  top: 80px;
}

.dough__grid,
.dough__lines {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 8px;
}

.dough__lines {
  margin-bottom: 8px;
}

.dough__toggle {
  margin: 12px 0;
}

.dough__lead {
  margin: 0 0 12px;
}

.dough__products {
  display: grid;
  gap: 6px;
}

.dough__product {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 10px;
  font-size: 14px;
}

.dough__product-name {
  min-width: 0;
  overflow-wrap: anywhere;
}

.dough__stepper,
.dough__product-weight {
  display: flex;
  align-items: center;
  gap: 6px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.dough__count,
.dough__product-weight input {
  height: 30px;
  padding: 0 6px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  text-align: right;
  font: inherit;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-on-surface));
  background: transparent;
}

.dough__count {
  width: 46px;
}

.dough__product-weight input {
  width: 68px;
}

.dough__changed {
  font-weight: 700;
  color: rgb(var(--v-theme-primary));
}

.dough__muted {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.dough__note {
  margin: 10px 0 0;
}

.dough__link {
  display: inline-block;
  margin-bottom: 12px;
  font-size: 13px;
  color: rgb(var(--v-theme-primary));
}

.dough__suggest {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  margin-top: 8px;
}

.dough__help {
  margin-top: 12px;
}

.dough__help p {
  margin-bottom: 8px;
  font-size: 13.5px;
  line-height: 1.5;
}

.dough__headline {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

.dough__big {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.dough__table {
  width: 100%;
  margin-top: 16px;
  border-collapse: collapse;
  font-size: 14px;
}

.dough__table th,
.dough__table td {
  padding: 6px 4px;
  text-align: left;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.dough__table thead th {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.dough__table tbody th {
  font-weight: 500;
}

.dough__table tfoot th,
.dough__table tfoot td {
  font-weight: 700;
  border-bottom: none;
}

.dough__table .dough__num {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.dough__steps {
  margin: 0;
  padding-left: 0;
  list-style: none;
}

.dough__steps li {
  display: grid;
  grid-template-columns: minmax(110px, auto) 1fr;
  gap: 12px;
  padding: 6px 0;
  font-size: 14px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.dough__steps li:last-child {
  border-bottom: none;
}

.dough__when {
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

@media (max-width: 960px) {
  .dough__columns {
    grid-template-columns: minmax(0, 1fr);
  }

  .dough__results {
    position: static;
  }

  .dough__title {
    font-size: 26px;
  }
}

@media print {
  .dough {
    padding: 0;
  }

  .dough__no-print {
    display: none !important;
  }

  .dough__columns {
    display: block;
  }

  .dough__results {
    position: static;
  }

  .dough__results > * {
    margin-bottom: 16px;
    break-inside: avoid;
  }
}
</style>

<style>
@media print {
  body:has(.dough) .v-navigation-drawer,
  body:has(.dough) .v-app-bar,
  body:has(.dough) .v-footer {
    display: none !important;
  }

  body:has(.dough) .v-main {
    padding: 0 !important;
  }
}
</style>
