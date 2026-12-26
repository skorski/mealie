<template>
  <div class="segmented" role="radiogroup" :aria-label="label" :class="{ 'segmented--small': small }">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      role="radio"
      class="segmented__option"
      :class="[{ 'segmented__option--active': modelValue === option.value }, option.value && `segmented__option--${option.tone ?? 'default'}`]"
      :aria-checked="modelValue === option.value"
      :title="option.title ?? option.label"
      @click="emit('update:modelValue', option.value)"
    >
      <v-icon v-if="option.icon" :icon="option.icon" :size="small ? 14 : 16" />
      <span v-if="option.label && !iconOnly">{{ option.label }}</span>
    </button>
  </div>
</template>

<script setup lang="ts" generic="T extends string">
export interface SegmentedOption<V extends string = string> {
  value: V;
  label?: string;
  title?: string;
  icon?: string;
  tone?: "default" | "positive" | "negative";
}

defineProps<{
  modelValue: T;
  options: SegmentedOption<T>[];
  label?: string;
  small?: boolean;
  iconOnly?: boolean;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: T): void;
}>();
</script>

<style scoped>
.segmented {
  display: inline-flex;
  padding: 2px;
  gap: 2px;
  border-radius: 9px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.segmented__option {
  border: 0;
  background: transparent;
  cursor: pointer;
  font: inherit;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-width: 28px;
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.66);
  transition:
    background-color 0.15s ease,
    color 0.15s ease,
    box-shadow 0.15s ease;
}

.segmented__option:hover {
  color: rgb(var(--v-theme-on-surface));
}

.segmented__option:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 1px;
}

.segmented__option--active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-on-surface));
  box-shadow:
    0 1px 2px rgba(0, 0, 0, 0.12),
    0 0 0 0.5px rgba(0, 0, 0, 0.06);
}

.segmented__option--active.segmented__option--positive {
  background: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-on-primary));
}

.segmented__option--active.segmented__option--negative {
  background: rgba(var(--v-theme-error), 0.9);
  color: rgb(var(--v-theme-on-error));
}

.segmented--small .segmented__option {
  min-width: 24px;
  height: 22px;
  padding: 0 6px;
  font-size: 12px;
}
</style>
