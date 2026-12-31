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
            <BaseNumberInput
              v-if="s.sizeMode !== 'products'"
              :model-value="s.ballCount"
              :min="1"
              integer
              :label="$t('pizza.dough-calc.ball-count')"
              density="compact"
              variant="outlined"
              hide-details="auto"
              @update:model-value="s.ballCount = $event ?? 0"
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
                  type="text"
                  inputmode="numeric"
                  :value="show(p.count)"
                  :aria-label="$t('baking.count-of', { name: productName(p.key) })"
                  @input="c.setProductCount(p.key, read(($event.target as HTMLInputElement).value))"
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
                  type="text"
                  inputmode="decimal"
                  :value="show(p.weightG)"
                  :aria-label="$t('baking.weight-of', { name: productName(p.key) })"
                  @change="c.setProductWeight(p.key, read(($event.target as HTMLInputElement).value))"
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
            <BaseNumberInput
              v-if="s.shape === 'round'"
              v-model="s.diameterIn"
              :min="1"
              hide-controls
              :label="$t('pizza.diameter')"
              density="compact"
              variant="outlined"
              hide-details
            />
            <template v-else>
              <BaseNumberInput
                v-model="s.lengthIn"
                :min="1"
                hide-controls
                :label="$t('pizza.length')"
                density="compact"
                variant="outlined"
                hide-details
              />
              <BaseNumberInput
                v-model="s.widthIn"
                :min="1"
                hide-controls
                :label="$t('pizza.width')"
                density="compact"
                variant="outlined"
                hide-details
              />
            </template>
            <PizzaDoughField
              v-if="s.sizeMode === 'size'"
              v-model="s.gPerSqIn"
              :hint="dc.hint('thickness')"
              :min="0.5"
              hide-controls
              :label="$t('pizza.dough-load')"
            />
            <BaseNumberInput
              v-else
              v-model="s.ballG"
              :min="1"
              hide-controls
              :label="$t('pizza.dough-calc.ball-weight')"
              density="compact"
              variant="outlined"
              hide-details
            />
          </div>
          <PizzaDoughSizeChips
            v-if="s.sizeMode !== 'products'"
            v-model:diameter="s.diameterIn"
            v-model:length="s.lengthIn"
            v-model:width="s.widthIn"
            :shape="s.shape"
          />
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
              item-props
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
            <PizzaCrustSummary
              v-if="dc.crust.value"
              :family="dc.family.value"
              :values="dc.values.value"
              :keys="dc.summaryKeys.value"
              @set="dc.setParam"
            />
            <NuxtLink v-if="s.recipeSlug" :to="`/g/${groupSlug}/r/${s.recipeSlug}`" class="dough__link">
              {{ $t("pizza.open-recipe") }}
            </NuxtLink>
          </template>

          <div v-if="s.flours.length > 1 || s.extras.length" class="dough__lines">
            <BaseNumberInput
              v-for="flour in s.flours"
              :key="flour.key"
              :model-value="flour.pct"
              :min="0"
              suffix="%"
              :label="flour.name"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="flour.pct = $event ?? 0"
            />
            <BaseNumberInput
              v-for="extra in s.extras"
              :key="extra.key"
              :model-value="extra.pct"
              :min="0"
              suffix="%"
              :label="extra.name"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="extra.pct = $event ?? 0"
            />
          </div>

          <div class="dough__grid">
            <PizzaDoughField
              v-model="s.hydrationPct"
              :hint="dc.hint('hydration')"
              :min="0"
              suffix="%"
              :label="$t('pizza.dough-calc.hydration')"
            />
            <PizzaDoughField
              v-model="s.saltPct"
              :hint="dc.hint('salt')"
              :min="0"
              suffix="%"
              :label="$t('pizza.dough-calc.salt')"
            />
            <PizzaDoughField
              v-model="s.oilPct"
              :hint="dc.hint('fat')"
              :min="0"
              suffix="%"
              :label="s.oilName || $t('pizza.dough-calc.oil')"
            />
            <PizzaDoughField
              v-model="s.sugarPct"
              :hint="dc.hint('sugar')"
              :min="0"
              suffix="%"
              :label="s.sugarName || $t('pizza.dough-calc.sugar')"
            />
          </div>
          <PizzaCrustNudges v-if="dc.crust.value" :levers="dc.levers" @apply="dc.apply" />
        </InsightPanel>

        <InsightPanel :title="$t('pizza.dough-calc.yeast')" :icon="$globals.icons.breadSlice">
          <div class="dough__grid">
            <v-select
              :model-value="s.yeastType"
              :items="yeastItems"
              :label="$t('pizza.dough-calc.yeast')"
              density="compact"
              variant="outlined"
              hide-details
              @update:model-value="c.setYeastType"
            />
            <PizzaDoughField
              :model-value="c.yeastPct.value"
              :hint="dc.hint('yeast')"
              :min="0"
              hide-controls
              suffix="%"
              :label="s.yeastType === 'starter' ? $t('pizza.dough-calc.starter-pct') : $t('pizza.dough-calc.yeast-pct')"
              @update:model-value="c.setYeastPct"
            />
          </div>
          <div class="dough__suggest">
            <span class="dough__muted">
              {{ $t("pizza.dough-calc.suggested", { pct: fmt(c.suggestedPct.value, s.yeastType === 'starter' ? 1 : 3) }) }}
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
          <p v-if="s.yeastType === 'starter'" class="dough__muted mt-2 mb-0">
            {{ $t("pizza.dough-calc.starter-rule") }}
            {{ $t("pizza.dough-calc.starter-is-preferment", { pct: fmt(c.yeastPct.value, 1) }) }}
          </p>

          <BaseNumberInput
            v-model="s.wastePct"
            :min="0"
            suffix="%"
            :label="$t('pizza.dough-calc.waste')"
            :hint="$t('pizza.dough-calc.waste-hint')"
            persistent-hint
            density="compact"
            variant="outlined"
            class="mt-4"
          />
        </InsightPanel>

        <PizzaDoughBatches :recipe-id="recipeId" :group-slug="groupSlug" @open="c.restoreBatch" />

        <v-btn variant="text" rounded="lg" size="small" class="align-self-start" @click="c.reset()">
          {{ $t("pizza.dough-calc.reset") }}
        </v-btn>
      </div>

      <!-- Results -->
      <div class="dough__results">
        <InsightPanel :title="$t('baking.timeline.ingredients')" :icon="$globals.icons.formatListCheck">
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
              <PizzaDoughSaveBatch :draft="draft" :group-slug="groupSlug" />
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

            <BakingFormulaTable
              class="mt-3"
              :rows="tableRows"
              :total-pct="result.totalPct"
              :dough-g="result.doughG"
              :show-build="false"
              :show-final="!!result.onHand"
              readonly
              :note="result.onHand ? $t('pizza.dough-calc.bowl-note') : ''"
            />
            <p v-if="result.starterFlourG > 0" class="dough__muted dough__note">
              {{ $t("pizza.dough-calc.starter-note", { flour: fmt(result.starterFlourG, 0), water: fmt(result.starterWaterG, 0) }) }}
            </p>
          </template>
        </InsightPanel>
      </div>
    </div>

    <InsightPanel
      v-if="c.loaded.value"
      :title="$t('baking.timeline.title')"
      :icon="$globals.icons.clockOutline"
      class="mt-4"
    >
      <BakeTimeline
        v-model:ready-by="c.timing.readyBy.value"
        v-model:mode="c.timing.mode.value"
        v-model:fit="c.timing.fit.value"
        :fit-result="c.fit.value"
        :ingredients="ingredientsByStep"
        :steps="c.timeline.value"
        :plan="c.plan.value"
        :effective-plan="c.effectivePlan.value"
        :preferment="c.effectivePreferment.value"
        :base-preferment="c.prefermentBuild.value"
        :preferment-state="prefermentState"
        :preferment-summary="prefermentLine"
        :preferment-makes-g="targetG"
        :preferment-ready="c.onHandG.value !== null"
        :timed="true"
        :result="c.yeastResult.value"
        :yeast-name="yeastName"
        :preferment-name="prefermentName"
        :flour-g="c.result.value?.flourG ?? 0"
        :preferment-flour-g="c.onHandG.value !== null ? 0 : c.prefermentFlourG.value"
        @update:plan="c.setPlan"
        @update:preferment="c.setPrefermentBuild"
      >
        <template #preferment>
          <BakePrefermentStep
            :active="s.prefermentKind !== 'none'"
            :ready="c.onHandG.value !== null"
            :target-g="targetG"
            :on-hand-g="c.onHandG.value"
            :split="c.onHandSplit.value"
            :change="bowlChange"
            :empty-text="$t('baking.timeline.no-preferment')"
            @update:on-hand-g="c.setOnHand"
            @use-target="useTargetOrStart"
            @clear="c.setOnHand(null)"
          >
            <template #kind>
              <div class="dough__pre-fields">
                <v-select
                  :model-value="s.prefermentKind"
                  :items="prefermentItems"
                  :label="$t('pizza.dough-calc.preferment-kind')"
                  density="compact"
                  variant="underlined"
                  color="primary"
                  hide-details
                  @update:model-value="c.setPrefermentKind"
                />
                <BaseNumberInput
                  v-if="s.prefermentKind !== 'none'"
                  v-model="s.prefermentFlourPct"
                  :min="0"
                  :max="100"
                  hide-controls
                  suffix="%"
                  :label="$t('baking.timeline.flour-share')"
                  density="compact"
                  variant="underlined"
                  color="primary"
                  hide-details
                />
                <BaseNumberInput
                  v-if="s.prefermentKind !== 'none'"
                  v-model="s.prefermentHydrationPct"
                  :min="0"
                  :max="300"
                  hide-controls
                  suffix="%"
                  :label="$t('baking.preferment-hydration')"
                  density="compact"
                  variant="underlined"
                  color="primary"
                  hide-details
                />
              </div>
            </template>
          </BakePrefermentStep>
        </template>
      </BakeTimeline>
    </InsightPanel>
  </v-container>
</template>

<script setup lang="ts">
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import BakePrefermentStep from "~/components/Domain/Baking/BakePrefermentStep.vue";
import BakeTimeline, { type PrefermentState } from "~/components/Domain/Baking/BakeTimeline.vue";
import BakingFormulaTable from "~/components/Domain/Baking/BakingFormulaTable.vue";
import PizzaCrustNudges from "~/components/Domain/Pizza/PizzaCrustNudges.vue";
import PizzaCrustSummary from "~/components/Domain/Pizza/PizzaCrustSummary.vue";
import PizzaDoughBatches from "~/components/Domain/Pizza/PizzaDoughBatches.vue";
import PizzaDoughField from "~/components/Domain/Pizza/PizzaDoughField.vue";
import PizzaDoughSaveBatch from "~/components/Domain/Pizza/PizzaDoughSaveBatch.vue";
import PizzaDoughSizeChips from "~/components/Domain/Pizza/PizzaDoughSizeChips.vue";
import { useCrusts } from "~/composables/use-crusts";
import { batchDraft } from "~/composables/use-dough-batches";
import { useDoughCrust } from "~/composables/use-dough-crust";
import { useCopy } from "~/composables/use-copy";
import { useDoughCalculator } from "~/composables/use-dough-calculator";
import { useNumberText } from "~/composables/use-number-text";
import { stepIngredients, timelineFrom, timelineStarts, type MixItem } from "~/lib/baking/timeline";
import type { WorkRow } from "~/lib/baking/workbench";
import {
  ozPerSqIn,
  PREFERMENT_KINDS,
  roundRowGrams,
  YEAST_TYPES,
  type IngredientRow,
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
const crusts = useCrusts();
const dc = useDoughCrust(c);
const result = computed(() => c.result.value);
const wastePct = computed(() => Number(s.value.wastePct) || 0);
const { copyText } = useCopy();
const { read, show } = useNumberText();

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
const yeastName = computed(() => i18n.t(`pizza.dough-calc.yeast-type.${s.value.yeastType}`));
const prefermentName = computed(() => i18n.t(`baking.preferment-${s.value.prefermentKind === "none" ? "preferment" : s.value.prefermentKind}`));

/** Crust recipes first, with their family, then the other dough recipes. */
const recipeItems = computed(() => {
  const crustItems = crusts.crusts.value.map(x => ({ title: x.name, value: x.slug, subtitle: crusts.familyOf(x)?.label }));
  const slugs = new Set(crustItems.map(i => i.value));
  const items: { title: string; value?: string; subtitle?: string; type?: string }[] = c.recipes.value
    .filter(r => !slugs.has(r.recipe.slug ?? ""))
    .map(r => ({ title: r.recipe.name ?? "", value: r.recipe.slug ?? "" }));
  if (s.value.recipeSlug && !slugs.has(s.value.recipeSlug) && !items.some(i => i.value === s.value.recipeSlug)) {
    items.unshift({ title: s.value.recipeName ?? s.value.recipeSlug, value: s.value.recipeSlug });
  }
  if (!crustItems.length) return items;
  const others = items.length ? [{ type: "subheader", title: i18n.t("pizza.crust.other-recipes") }, ...items] : [];
  return [{ type: "subheader", title: i18n.t("pizza.crust.group") }, ...crustItems, ...others];
});

const recipeId = computed(() =>
  c.recipes.value.find(r => r.recipe.slug === s.value.recipeSlug)?.recipe.id ?? dc.crust.value?.recipeId ?? null,
);

function sizeText() {
  return s.value.shape === "pan" ? `${s.value.widthIn} × ${s.value.lengthIn} in` : `${s.value.diameterIn} in`;
}

/** The batch to save: the calculator as it stands, with the timeline's start times. */
const draft = computed(() => {
  const r = result.value;
  if (!r || s.value.sizeMode === "products") return null;
  const steps = c.timeline.value
    .map((step, i) => ({ step, start: starts.value[i] }))
    .filter(x => !x.step.skipped)
    .map(({ step, start }) => ({ title: step.title || i18n.t(step.titleKey ?? ""), minutes: Math.round(step.hours * 60), startAt: start?.toISOString() ?? null }));
  const recipe = s.value.source === "recipe" && s.value.recipeName ? s.value.recipeName : formulaLabel.value;
  return batchDraft({
    name: i18n.t("pizza.batch.name", { recipe, count: r.ballCount, size: sizeText() }),
    recipeId: s.value.source === "recipe" ? recipeId.value : null,
    state: s.value,
    ballCount: r.ballCount,
    ballG: r.ballG,
    yeastPct: Number(c.yeastPct.value) || 0,
    grams: r.rows.map(row => ({ name: row.name, grams: roundRowGrams(row.kind, row.grams) })),
    steps,
    process: dc.batchProcess.value,
    readyBy: steps.at(-1)?.startAt ?? null,
    readyByMode: c.timing.mode.value === "ready-by",
  });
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
  const digits = row.kind === "yeast" ? 2 : g < 10 ? 1 : 0;
  return g.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** The dough rows in the Baker's table shape: grams as the formula, the final mix as the bowl. */
const tableRows = computed<WorkRow[]>(() =>
  (result.value?.rows ?? []).map(row => ({
    key: row.key,
    name: row.name,
    role: row.kind,
    flourClass: null,
    pct: row.pct,
    grams: row.formulaG,
    buildG: 0,
    finalG: row.grams,
    isEstimated: false,
    edited: false,
    lines: [],
  })),
);

/** Where the preferment stands, for the timeline. A starter is part of the formula, not a preferment to choose. */
const prefermentState = computed<PrefermentState>(() => {
  if (s.value.yeastType === "starter") return "unavailable";
  if (s.value.prefermentKind === "none") return "none";
  const onHand = c.onHandG.value;
  if (onHand !== null) return onHand > 0 ? "on-hand" : "needs-amount";
  return "built";
});

const prefermentLine = computed(() => {
  switch (prefermentState.value) {
    case "built": return i18n.t("baking.timeline.pre-built", { grams: fmt(targetG.value, 0), pct: fmt(Number(s.value.prefermentFlourPct) || 0, 0) });
    case "on-hand": return i18n.t("baking.timeline.pre-on-hand", { grams: fmt(c.onHandG.value ?? 0, 0) });
    case "needs-amount": return i18n.t("baking.timeline.pre-needs");
    default: return i18n.t("baking.timeline.pre-none");
  }
});

/** What goes in at each step: the preferment's flour, water, and yeast, then everything in the bowl. */
const ingredientsByStep = computed(() => {
  const r = result.value;
  if (!r) return {};
  const items: MixItem[] = [];
  const build = c.prefermentBuild.value;
  const flourG = c.prefermentFlourG.value;
  if (build && c.onHandG.value === null && flourG > 0) {
    const nameOf = (kind: string, fallback: string) => r.rows.find(row => row.kind === kind)?.name ?? fallback;
    items.push(
      { key: "build:flour", name: nameOf("flour", i18n.t("pizza.dough-calc.flour")), grams: flourG, role: "flour", part: "build" },
      { key: "build:water", name: nameOf("water", i18n.t("pizza.dough-calc.water")), grams: (flourG * (s.value.prefermentHydrationPct ?? 100)) / 100, role: "liquid", part: "build" },
    );
    const yeastG = ((c.yeastResult.value?.prefermentPct ?? 0) * flourG) / 100;
    if (yeastG > 0) {
      items.push({ key: "build:yeast", name: yeastName.value, grams: yeastG, role: "yeast", part: "build" });
    }
  }
  for (const row of r.rows) {
    if (row.grams > 0.005) {
      items.push({ key: row.key, name: row.name, grams: row.grams, role: row.kind, part: row.kind === "preferment" ? "preferment" : "final" });
    }
  }
  return stepIngredients(items, c.timeline.value);
});

function formatTime(date: Date) {
  return date.toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}

/** Each step's start: forward from now, or back from the ready-by time. */
const starts = computed(() => {
  if (c.timing.mode.value === "now") return timelineFrom(c.timeline.value, c.timing.now.value);
  const target = new Date(c.timing.readyBy.value);
  return Number.isNaN(target.getTime()) ? [] : timelineStarts(c.timeline.value, target);
});

/** "I have some ready" starts at the formula's amount. */
function useTargetOrStart() {
  if (targetG.value > 0) {
    c.useTargetPreferment();
  }
  else {
    c.setOnHand(0);
  }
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
  lines.push("", `${i18n.t("baking.timeline.title")}:`);
  lines.push(
    ...c.timeline.value
      .filter(step => !step.skipped)
      .map(step => `${formatTime(starts.value[c.timeline.value.indexOf(step)]!)}: ${step.title || i18n.t(step.titleKey ?? "")}`),
  );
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

.dough__pre-fields {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 4px 20px;
}

.dough__pre-fields > * {
  flex: 0 0 132px;
}

@media (max-width: 600px) {
  .dough__pre-fields {
    gap: 4px 12px;
  }

  .dough__pre-fields > * {
    flex-basis: 96px;
  }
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
