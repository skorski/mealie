<template>
  <article class="bake-row" :class="{ 'bake-row--selected': selected }">
    <v-checkbox-btn
      :model-value="selected"
      :disabled="!selected && !selectable"
      density="compact"
      class="bake-row__check"
      :aria-label="$t('pizza.bakes.select-to-compare')"
      @update:model-value="emit('toggle')"
    />
    <button type="button" class="bake-row__main" @click="emit('open')">
      <span class="bake-row__time">{{ timeText(bake.bakedAt) }}</span>
      <span class="bake-row__body">
        <span class="bake-row__name">
          <span v-if="bake.isBest" class="bake-row__best" :aria-label="$t('pizza.bakes.best')">★</span>
          {{ name || $t("pizza.bakes.a-bake") }}
          <span v-if="batchName" class="bake-row__batch">· {{ batchName }}</span>
        </span>
        <span v-if="summary" class="bake-row__summary">{{ summary }}</span>
        <span v-if="bake.tags.length" class="bake-row__tags">
          <span v-for="tag in bake.tags.slice(0, 3)" :key="tag" class="bake-row__tag">{{ tagText(tag) }}</span>
        </span>
      </span>
      <span class="bake-row__side">
        <span class="bake-row__stars" :aria-label="$t('pizza.bakes.rated', { rating: bake.rating ?? 0 })">
          {{ bake.rating ? "★".repeat(bake.rating) : "" }}<span class="bake-row__off">{{ "★".repeat(5 - (bake.rating ?? 0)) }}</span>
        </span>
        <span v-if="thumbs.length" class="bake-row__thumbs">
          <img v-for="photo in thumbs" :key="photo.id" :src="photo.url" :alt="$t(`pizza.bakes.photo-tag.${photo.tag}`)" class="bake-row__thumb">
        </span>
      </span>
    </button>
  </article>
</template>

<script setup lang="ts">
import { useBakeFormat } from "~/composables/use-bakes";
import type { BakeLogOut } from "~/lib/api/types/baking";
import { thumbnails } from "~/lib/pizza/bake-compare";

const props = defineProps<{
  bake: BakeLogOut;
  name: string;
  batchName: string | null;
  /** The experiment, or what changed since the best bake. */
  summary: string;
  selected: boolean;
  selectable: boolean;
}>();

const emit = defineEmits<{ open: []; toggle: [] }>();

const { timeText, tagText } = useBakeFormat();
const thumbs = computed(() => thumbnails(props.bake, 3));
</script>

<style scoped>
.bake-row {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  padding: 6px 8px 6px 2px;
  border-radius: 12px;
  transition: background 0.15s;
}

.bake-row:hover,
.bake-row--selected {
  background: rgba(var(--v-theme-on-surface), 0.035);
}

.bake-row--selected {
  box-shadow: inset 0 0 0 1px rgba(var(--v-theme-primary), 0.35);
}

.bake-row__check {
  flex: none;
  margin-top: 4px;
}

.bake-row__main {
  display: grid;
  flex: 1 1 auto;
  grid-template-columns: 64px 1fr auto;
  gap: 4px 14px;
  min-width: 0;
  padding: 8px 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.bake-row__time {
  padding-top: 1px;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.bake-row__body {
  display: grid;
  align-content: start;
  gap: 3px;
  min-width: 0;
}

.bake-row__name {
  font-size: 15.5px;
  font-weight: 600;
  letter-spacing: -0.005em;
}

.bake-row__best,
.bake-row__stars {
  color: rgb(var(--v-theme-warning));
}

.bake-row__batch,
.bake-row__summary {
  font-weight: 400;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.bake-row__tags {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 4px;
}

.bake-row__tag {
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 12px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.bake-row__side {
  display: grid;
  justify-items: end;
  gap: 6px;
}

.bake-row__stars {
  font-size: 13px;
  letter-spacing: 1px;
  white-space: nowrap;
}

.bake-row__off {
  color: rgba(var(--v-theme-on-surface), 0.15);
}

.bake-row__thumbs {
  display: flex;
  gap: 4px;
}

.bake-row__thumb {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: 8px;
}

@media (max-width: 600px) {
  .bake-row__main {
    grid-template-columns: 1fr auto;
  }

  .bake-row__time {
    grid-column: 1 / -1;
  }
}
</style>
