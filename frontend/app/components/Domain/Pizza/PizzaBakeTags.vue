<template>
  <div class="bake-tags" role="group" :aria-label="$t('pizza.bakes.how-it-came-out')">
    <button
      v-for="tag in quickTags"
      :key="tag.value"
      type="button"
      class="bake-tags__tag"
      :class="{ 'bake-tags__tag--on': modelValue.includes(tag.value) }"
      :aria-pressed="modelValue.includes(tag.value)"
      @click="emit('update:modelValue', toggleTag(modelValue, tag.value))"
    >
      {{ tag.title }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { useBakeFormat } from "~/composables/use-bakes";
import { toggleTag } from "~/lib/pizza/bake-compare";

defineProps<{ modelValue: string[] }>();

const emit = defineEmits<{ "update:modelValue": [tags: string[]] }>();

const { quickTags } = useBakeFormat();
</script>

<style scoped>
.bake-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.bake-tags__tag {
  padding: 4px 11px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.14);
  border-radius: 999px;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.75);
  font: inherit;
  font-size: 13px;
  cursor: pointer;
  transition:
    background-color 0.15s,
    border-color 0.15s;
}

.bake-tags__tag:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.35);
}

.bake-tags__tag--on {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.bake-tags__tag:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}
</style>
