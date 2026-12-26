<template>
  <section class="modernist" :aria-label="$t('recipe-layout.modernist')">
    <header class="modernist__head">
      <div class="modernist__overline">
        {{ $t("recipe-layout.parametric-recipe") }}
      </div>
      <div v-if="weights?.available && weights.baseIngredient" class="modernist__base">
        {{ $t(weights.baseIsGroup ? "recipe-layout.scaling-base-group" : "recipe-layout.scaling-base", { ingredient: weights.baseIngredient }) }}
      </div>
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
              <SafeMarkdown class="procedure__text" :source="block.text" />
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
import { useIngredientTextParser } from "~/composables/recipes";
import type { RecipeWeightsOut } from "~/lib/api/types/insights";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { formatGrams, formatScaling, keywordsOf, modernistBlocks } from "~/lib/recipe/modernist";

const props = defineProps<{
  recipe: RecipeOut;
  scale: number;
}>();

const api = useUserApi();
const { useParsedIngredientText } = useIngredientTextParser();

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
      const name = hasFood ? parsed.name ?? "" : stripTags(ingredient.note || ingredient.display || "");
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
  const steps = (props.recipe.recipeInstructions ?? []).map(step => ({
    text: step.text ?? "",
    title: step.title ?? "",
    references: (step.ingredientReferences ?? []).map(ref => ref.referenceId ?? "").filter(Boolean),
  }));
  const byKey = new Map(ingredients.value.map(row => [row.key, row]));
  return modernistBlocks(
    ingredients.value.map(row => ({ referenceId: row.key, keywords: row.keywords })),
    steps,
  ).map(block => ({
    step: block.step,
    title: block.step >= 0 ? steps[block.step]?.title ?? "" : "",
    text: block.step >= 0 ? steps[block.step]?.text ?? "" : "",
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
