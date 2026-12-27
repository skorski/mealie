<template>
  <section
    v-if="notes?.available && notes.elevations.length"
    id="chef-elevations"
    class="chef mt-6 mb-2"
    :aria-labelledby="headingId"
  >
    <header class="chef__head">
      <div class="chef__overline">
        <v-icon size="16" :icon="$globals.icons.chefHat" />
        <span :id="headingId">{{ $t("recipe-insights.chef-title") }}</span>
      </div>
      <p class="chef__subtitle">
        {{ $t("recipe-insights.chef-subtitle") }}
      </p>
      <p v-if="notes.summary" class="chef__summary">
        {{ notes.summary }}
      </p>
    </header>

    <v-alert v-if="notes.stale" type="info" variant="tonal" density="compact" class="mb-4">
      {{ $t("recipe-insights.chef-stale") }}
    </v-alert>

    <div class="chef__grid">
      <article
        v-for="item in notes.elevations"
        :key="item.category"
        class="chef-card"
        :class="`chef-card--${item.category}`"
      >
        <div class="chef-card__category">
          <v-icon size="15" :icon="categoryIcon(item.category)" />
          {{ $t(`recipe-insights.chef-category-${item.category}`) }}
        </div>
        <h3 class="chef-card__title">
          {{ item.title }}
        </h3>
        <div class="chef-card__label">
          {{ $t("recipe-insights.chef-why") }}
        </div>
        <p class="chef-card__text">
          {{ item.why }}
        </p>
        <div class="chef-card__label">
          {{ $t("recipe-insights.chef-how") }}
        </div>
        <p class="chef-card__text">
          {{ item.how }}
        </p>
        <template v-if="item.ingredients.length">
          <div class="chef-card__label">
            {{ $t("recipe-insights.chef-you-need") }}
          </div>
          <ul class="chef-card__needs">
            <li v-for="need in item.ingredients" :key="need.name">
              <span class="chef-card__need-name">{{ need.name }}</span>
              <span v-if="need.amount" class="chef-card__need-amount">{{ need.amount }}</span>
            </li>
          </ul>
        </template>
        <div class="chef-card__when">
          <template v-if="item.stepIndex !== null && item.stepIndex !== undefined && notes.steps[item.stepIndex]">
            {{ $t("recipe-insights.chef-in-step", { number: item.stepIndex + 1, title: notes.steps[item.stepIndex]!.title }) }}
          </template>
          <template v-else>
            {{ $t("recipe-insights.chef-separate") }}
          </template>
        </div>
      </article>
    </div>

    <p class="chef__foot">
      {{ $t("recipe-insights.chef-ai-note", { model: notes.model }) }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { useRecipeChefNotes } from "~/composables/recipe-page/use-recipe-chef-notes";
import type { RecipeOut } from "~/lib/api/types/recipe";

const props = defineProps<{ recipe: RecipeOut }>();

const { $globals } = useNuxtApp();
const notes = useRecipeChefNotes(() => props.recipe);
const headingId = useId();

function categoryIcon(category: string) {
  switch (category) {
    case "texture":
      return $globals.icons.silverwareForkKnife;
    case "sauce":
      return $globals.icons.potSteam;
    default:
      return $globals.icons.sparkles;
  }
}
</script>

<style scoped>
.chef {
  --chef-rule: rgba(var(--v-theme-on-surface), 0.1);
  --chef-muted: rgba(var(--v-theme-on-surface), 0.62);
  --texture: #a85a00;
  --sauce: #0b62b0;
  --flavor: #2b7a34;
  scroll-margin-top: 80px;
}

.v-theme--dark .chef {
  --texture: #ffb45c;
  --sauce: #7cc0ff;
  --flavor: #86d88f;
}

.chef__head {
  padding-bottom: 12px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--chef-rule);
}

.chef__overline {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.chef__subtitle {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--chef-muted);
}

.chef__summary {
  margin: 10px 0 0;
  font-size: 16px;
  line-height: 1.5;
  font-style: italic;
}

.chef__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 960px) {
  .chef__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.chef-card {
  --accent: var(--flavor);
  display: flex;
  flex-direction: column;
  padding: 16px 18px;
  border-radius: 14px;
  border: 1px solid var(--chef-rule);
  background: rgba(var(--v-theme-surface), 1);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.chef-card--texture {
  --accent: var(--texture);
}

.chef-card--sauce {
  --accent: var(--sauce);
}

.chef-card__category {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  align-self: flex-start;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent);
  background: color-mix(in srgb, var(--accent) 8%, transparent);
}

.chef-card__title {
  margin: 10px 0 8px;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.3;
}

.chef-card__label {
  margin-top: 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--chef-muted);
}

.chef-card__text {
  margin: 2px 0 0;
  font-size: 14px;
  line-height: 1.5;
}

.chef-card__needs {
  margin: 4px 0 0;
  padding: 0;
  list-style: none;
  font-size: 14px;
}

.chef-card__needs li {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 3px 0;
  border-bottom: 1px dashed var(--chef-rule);
}

.chef-card__need-amount {
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
  color: var(--chef-muted);
  text-align: right;
}

.chef-card__when {
  margin-top: auto;
  padding-top: 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
}

.chef__foot {
  margin: 12px 0 0;
  font-size: 12px;
  color: var(--chef-muted);
}

@media print {
  .chef__grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .chef-card {
    box-shadow: none;
    break-inside: avoid;
  }
}
</style>
