<template>
  <section class="shelf" :aria-labelledby="`shelf-${shelf}`">
    <header class="shelf__header">
      <h2 :id="`shelf-${shelf}`" class="shelf__title">
        {{ $t(`baking.shelf-${shelf}`) }}
        <span class="shelf__count">{{ items.length }}</span>
      </h2>
      <p class="shelf__rule">
        {{ $t(`baking.shelf-${shelf}-rule`) }}
      </p>
    </header>
    <div class="shelf__row">
      <BakingRecipeCard
        v-for="item in items"
        :key="item.recipe.id"
        class="shelf__card"
        :item="item"
        :group-slug="groupSlug"
        :selectable="selectable"
        :selected="selectedIds.includes(item.recipe.id)"
        @toggle-compare="emit('toggle-compare', $event)"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import type { BakingRecipeOut } from "~/lib/api/types/baking";
import BakingRecipeCard from "./BakingRecipeCard.vue";

defineProps<{
  shelf: string;
  items: BakingRecipeOut[];
  groupSlug: string;
  selectable?: boolean;
  selectedIds: string[];
}>();

const emit = defineEmits<{
  (e: "toggle-compare", item: BakingRecipeOut): void;
}>();
</script>

<style scoped>
.shelf {
  min-width: 0;
}

.shelf__header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 12px;
  margin-bottom: 10px;
}

.shelf__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.015em;
}

.shelf__count {
  display: inline-grid;
  place-items: center;
  min-width: 22px;
  height: 20px;
  padding: 0 6px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.shelf__rule {
  margin: 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.shelf__row {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 272px;
  align-items: start;
  gap: 14px;
  overflow-x: auto;
  padding: 2px 2px 10px;
  margin: 0 -2px;
  scroll-snap-type: x proximity;
  overscroll-behavior-x: contain;
}

.shelf__card {
  scroll-snap-align: start;
}

@media (max-width: 600px) {
  .shelf__row {
    grid-auto-columns: 78%;
  }
}
</style>
