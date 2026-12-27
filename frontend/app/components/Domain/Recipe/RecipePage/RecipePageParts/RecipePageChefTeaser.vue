<template>
  <a
    v-if="notes?.available && notes.elevations.length"
    href="#chef-elevations"
    class="chef-teaser mb-4 d-print-none"
    @click.prevent="scrollToNotes"
  >
    <v-icon size="18" :icon="$globals.icons.chefHat" class="chef-teaser__icon" />
    <span class="chef-teaser__title">{{ $t("recipe-insights.chef-title") }}</span>
    <span class="chef-teaser__items">
      <span v-for="item in notes.elevations" :key="item.category" class="chef-teaser__item">
        <span class="chef-teaser__category">{{ $t(`recipe-insights.chef-category-${item.category}`) }}</span>
        {{ item.title }}
      </span>
    </span>
    <span class="chef-teaser__action">
      {{ $t("recipe-insights.chef-see-ideas") }}
      <v-icon size="16" :icon="$globals.icons.chevronDown" />
    </span>
  </a>
</template>

<script setup lang="ts">
import { useRecipeChefNotes } from "~/composables/recipe-page/use-recipe-chef-notes";
import type { RecipeOut } from "~/lib/api/types/recipe";

const props = defineProps<{ recipe: RecipeOut }>();

const notes = useRecipeChefNotes(() => props.recipe);

function scrollToNotes() {
  document.getElementById("chef-elevations")?.scrollIntoView({ behavior: "smooth", block: "start" });
}
</script>

<style scoped>
.chef-teaser {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  padding: 12px 16px;
  border-radius: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  background: linear-gradient(135deg, rgba(255, 149, 0, 0.06), rgba(52, 199, 89, 0.05));
  color: inherit;
  text-decoration: none;
  transition: border-color 0.15s ease;
}

.chef-teaser:hover,
.chef-teaser:focus-visible {
  border-color: rgba(var(--v-theme-on-surface), 0.3);
}

.chef-teaser__title {
  font-size: 14px;
  font-weight: 600;
}

.chef-teaser__items {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chef-teaser__item {
  padding: 1px 10px;
  border-radius: 12px;
  font-size: 13px;
  background: rgba(var(--v-theme-surface), 0.85);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.chef-teaser__category {
  font-weight: 600;
  margin-right: 4px;
}

.chef-teaser__action {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-left: auto;
  font-size: 13px;
  font-weight: 600;
  opacity: 0.75;
}
</style>
