<template>
  <section class="modernist" :aria-label="$t('recipe-layout.modernist')">
    <header class="modernist__head">
      <div class="modernist__overline">
        {{ $t("recipe-layout.parametric-recipe") }}
      </div>
      <div v-if="weights?.available && weights.baseIngredient" class="modernist__base">
        {{ $t(weights.baseIsGroup ? "recipe-layout.scaling-base-group" : "recipe-layout.scaling-base", { ingredient: weights.baseIngredient }) }}
      </div>
      <InsightSegmented
        v-if="hasChefSteps"
        v-model="stepSource"
        :options="stepOptions"
        :label="$t('recipe-insights.chef-steps-label')"
        small
        class="modernist__steps-switch d-print-none"
      />
    </header>

    <table class="modernist__table">
      <colgroup>
        <col class="col-ingredient">
        <col class="col-quantity">
        <col v-if="showScaling" class="col-scaling">
        <col class="col-procedure">
      </colgroup>
      <thead>
        <tr>
          <th>{{ $t("recipe-layout.ingredient") }}</th>
          <th class="num">
            {{ $t("recipe-layout.quantity") }}
          </th>
          <th v-if="showScaling" class="num">
            {{ $t("recipe-layout.scaling") }}
          </th>
          <th>{{ $t("recipe-layout.procedure") }}</th>
        </tr>
      </thead>
      <tbody v-for="block in blocks" :key="block.step" class="block">
        <tr v-if="block.title" class="block__title">
          <td :colspan="showScaling ? 4 : 3">
            {{ block.title }}
          </td>
        </tr>
        <tr v-for="(row, r) in block.lines" :key="row?.key ?? `empty-${block.step}`">
          <template v-if="row">
            <td class="ingredient" :class="{ 'ingredient--base': row.isBase }">
              <span class="ingredient__name">{{ row.name }}</span>
              <span v-if="row.note" class="ingredient__note">{{ row.note }}</span>
            </td>
            <td class="num quantity">
              <span v-if="row.grams" class="quantity__grams">{{ row.grams }}</span>
              <span v-if="row.measure" class="quantity__measure" :class="{ 'quantity__measure--only': !row.grams }">{{ row.measure }}</span>
            </td>
            <td v-if="showScaling" class="num scaling" :class="{ 'scaling--base': row.isBase }">
              {{ row.scaling }}
            </td>
          </template>
          <template v-else>
            <td />
            <td />
            <td v-if="showScaling" />
          </template>
          <td v-if="r === 0" :rowspan="Math.max(1, block.rows.length)" class="procedure">
            <div v-if="block.step >= 0" class="procedure__step">
              <span class="procedure__number">{{ block.step + 1 }}</span>
              <div>
                <div v-if="block.stepTitle" class="procedure__title">
                  {{ block.stepTitle }}
                </div>
                <SafeMarkdown class="procedure__text" :source="block.text" />
                <a
                  v-for="item in block.elevations"
                  :key="item.category"
                  href="#chef-elevations"
                  class="procedure__elevation d-print-none"
                  :class="`procedure__elevation--${item.category}`"
                >
                  <v-icon size="14" :icon="$globals.icons.chefHat" />
                  <span class="procedure__elevation-category">{{ $t(`recipe-insights.chef-category-${item.category}`) }}</span>
                  {{ item.title }}
                </a>
              </div>
            </div>
          </td>
        </tr>
      </tbody>
    </table>

    <p class="modernist__foot">
      <template v-if="weights?.available">
        {{ $t("recipe-layout.weights-note", { count: weights.weighedLines, total: ingredientCount }) }}
      </template>
      <template v-else-if="weightsLoaded">
        {{ $t("recipe-layout.no-weights") }}
      </template>
    </p>
  </section>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import { useRecipeChefNotes } from "~/composables/recipe-page/use-recipe-chef-notes";
import type { ChefElevationOut, RecipeWeightsOut } from "~/lib/api/types/insights";
import { useIngredientTextParser } from "~/composables/recipes";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { formatGrams, formatScaling, keywordsOf, modernistBlocks } from "~/lib/recipe/modernist";

const props = defineProps<{
  recipe: RecipeOut;
  scale: number;
}>();

const api = useUserApi();
const { useParsedIngredientText } = useIngredientTextParser();
const i18n = useI18n();
const chefNotes = useRecipeChefNotes(() => props.recipe);

type StepSource = "chef" | "original";
const stepSource = ref<StepSource>("chef");
const stepOptions = computed<SegmentedOption<StepSource>[]>(() => [
  { value: "chef", label: i18n.t("recipe-insights.chef-steps") },
  { value: "original", label: i18n.t("recipe-insights.chef-original-steps") },
]);
const hasChefSteps = computed(() => !!chefNotes.value?.steps.length);
const useChefSteps = computed(() => hasChefSteps.value && stepSource.value === "chef");

const weights = ref<RecipeWeightsOut | null>(null);
const weightsLoaded = ref(false);

watch(
  () => props.recipe.slug,
  async (slug) => {
    weightsLoaded.value = false;
    weights.value = null;
    if (!slug) {
      return;
    }
    const { data } = await api.insights.getRecipeWeights(slug);
    weights.value = data;
    weightsLoaded.value = true;
  },
  { immediate: true },
);

const showScaling = computed(() => !!weights.value?.available);

const lineByReference = computed(() => new Map((weights.value?.lines ?? []).filter(l => l.referenceId).map(l => [l.referenceId as string, l])));

function stripTags(text: string) {
  return text.replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
}

interface Row {
  key: string;
  name: string;
  note: string;
  measure: string;
  grams: string;
  scaling: string;
  isBase: boolean;
  keywords: string[];
}

const ingredients = computed<Row[]>(() =>
  (props.recipe.recipeIngredient ?? [])
    .filter(ingredient => ingredient.referenceId && (ingredient.food || ingredient.note || ingredient.referencedRecipe || ingredient.display))
    .map((ingredient) => {
      const parsed = useParsedIngredientText(ingredient, props.scale, false);
      const line = lineByReference.value.get(ingredient.referenceId as string);
      const hasFood = !!(ingredient.food || ingredient.referencedRecipe);
      const name = hasFood ? parsed.name ?? "" : stripTags(parsed.note || ingredient.display || "");
      const measure = hasFood ? [parsed.quantity, parsed.unit].filter(Boolean).join(" ") : "";
      return {
        key: ingredient.referenceId as string,
        name,
        note: hasFood ? parsed.note ?? "" : "",
        measure,
        grams: line?.grams ? formatGrams(line.grams * props.scale) : "",
        scaling: line?.percent !== null && line?.percent !== undefined ? formatScaling(line.percent) : "",
        isBase: !!line?.isBase,
        keywords: keywordsOf(line?.canonical, hasFood ? parsed.name : name),
      };
    }),
);

const ingredientCount = computed(() => ingredients.value.length);

const blocks = computed(() => {
  const chefSteps = useChefSteps.value ? chefNotes.value?.steps ?? [] : [];
  const steps = chefSteps.length
    ? chefSteps.map(step => ({ text: step.text, title: "", stepTitle: step.title, references: step.references ?? [] }))
    : (props.recipe.recipeInstructions ?? []).map(step => ({
        text: step.text ?? "",
        title: step.title ?? "",
        stepTitle: "",
        references: (step.ingredientReferences ?? []).map(ref => ref.referenceId ?? "").filter(Boolean),
      }));
  const elevationsByStep = new Map<number, ChefElevationOut[]>();
  if (chefSteps.length) {
    for (const item of chefNotes.value?.elevations ?? []) {
      if (item.stepIndex !== null && item.stepIndex !== undefined) {
        elevationsByStep.set(item.stepIndex, [...(elevationsByStep.get(item.stepIndex) ?? []), item]);
      }
    }
  }
  const byKey = new Map(ingredients.value.map(row => [row.key, row]));
  return modernistBlocks(
    ingredients.value.map(row => ({ referenceId: row.key, keywords: row.keywords })),
    steps,
  ).map(block => ({
    step: block.step,
    title: block.step >= 0 ? steps[block.step]?.title ?? "" : "",
    stepTitle: block.step >= 0 ? steps[block.step]?.stepTitle ?? "" : "",
    text: block.step >= 0 ? steps[block.step]?.text ?? "" : "",
    elevations: elevationsByStep.get(block.step) ?? [],
    rows: block.ingredients.map(key => byKey.get(key)).filter((row): row is Row => !!row),
  })).map(block => ({ ...block, lines: block.rows.length ? block.rows : [null] as (Row | null)[] }));
});
</script>

<style scoped>
.modernist {
  --rule: rgba(var(--v-theme-on-surface), 0.14);
  --muted: rgba(var(--v-theme-on-surface), 0.55);
  margin: 8px 0 24px;
}

.modernist__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 2px solid rgb(var(--v-theme-on-surface));
}

.modernist__overline {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.modernist__base {
  font-size: 12px;
  color: var(--muted);
}

.modernist__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  line-height: 1.45;
}

.col-ingredient {
  width: 28%;
}

.col-quantity {
  width: 12%;
}

.col-scaling {
  width: 9%;
}

.modernist__table th {
  padding: 10px 12px 8px 0;
  text-align: left;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--muted);
  border-bottom: 1px solid var(--rule);
}

.modernist__table th.num {
  text-align: right;
}

.modernist__table td {
  padding: 7px 12px 7px 0;
  vertical-align: top;
}

.block {
  border-bottom: 1px solid var(--rule);
}

.block__title td {
  padding-top: 18px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ingredient__name {
  font-weight: 500;
}

.ingredient__note {
  display: block;
  font-size: 12px;
  color: var(--muted);
}

.ingredient--base .ingredient__name {
  font-weight: 700;
}

.quantity__grams {
  display: block;
  font-weight: 600;
}

.quantity__measure {
  display: block;
  font-size: 11.5px;
  color: var(--muted);
}

.quantity__measure--only {
  font-size: 13px;
  color: rgb(var(--v-theme-on-surface));
}

.scaling {
  color: var(--muted);
}

.scaling--base {
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
}

.procedure {
  padding-left: 16px !important;
  border-left: 1px solid var(--rule);
}

.procedure__step {
  display: grid;
  grid-template-columns: 22px 1fr;
  gap: 8px;
}

.procedure__number {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.procedure__title {
  font-weight: 650;
  margin-bottom: 2px;
}

.procedure__elevation {
  --accent: #2b7a34;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin: 2px 6px 4px 0;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--accent);
  text-decoration: none;
  border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent);
  background: color-mix(in srgb, var(--accent) 7%, transparent);
}

.procedure__elevation--texture {
  --accent: #a85a00;
}

.procedure__elevation--sauce {
  --accent: #0b62b0;
}

.v-theme--dark .procedure__elevation {
  --accent: #86d88f;
}

.v-theme--dark .procedure__elevation--texture {
  --accent: #ffb45c;
}

.v-theme--dark .procedure__elevation--sauce {
  --accent: #7cc0ff;
}

.procedure__elevation-category {
  font-weight: 650;
}

.modernist__steps-switch {
  margin-left: auto;
}

.procedure__text :deep(p) {
  margin: 0 0 6px;
}

.modernist__foot {
  margin-top: 10px;
  font-size: 12px;
  color: var(--muted);
}

@media (max-width: 700px) {
  .modernist__table,
  .modernist__table tbody,
  .modernist__table tr {
    display: block;
  }

  .modernist__table thead,
  .modernist__table colgroup {
    display: none;
  }

  .modernist__table tr {
    display: grid;
    grid-template-columns: 1fr auto auto;
    gap: 0 12px;
  }

  .modernist__table td {
    display: block;
    padding-right: 0;
  }

  .procedure {
    grid-column: 1 / -1;
    grid-row: 1;
    padding: 12px 0 6px !important;
    border-left: 0;
  }
}
</style>
