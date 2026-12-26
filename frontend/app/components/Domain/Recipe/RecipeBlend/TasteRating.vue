<template>
  <div class="taste-rating" role="radiogroup" :aria-label="label" :class="{ 'taste-rating--small': small }">
    <button
      v-for="step in steps"
      :key="step.value"
      type="button"
      role="radio"
      class="taste-rating__step"
      :class="[`taste-rating__step--${step.tone}`, { 'taste-rating__step--active': modelValue === step.value }]"
      :aria-checked="modelValue === step.value"
      :aria-label="step.title"
      :title="step.title"
      :disabled="disabled"
      @click="emit('update:modelValue', modelValue === step.value ? null : step.value)"
    >
      <span class="taste-rating__dot" />
    </button>
    <span v-if="showLabel" class="taste-rating__label">
      {{ current?.title ?? $t("recipe-insights.rating-unrated") }}
    </span>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{
  modelValue: number | null;
  label?: string;
  small?: boolean;
  showLabel?: boolean;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: number | null): void;
}>();

const i18n = useI18n();

const steps = computed(() => [
  { value: -2, tone: "hate", title: i18n.t("recipe-insights.rating-hate") },
  { value: -1, tone: "dislike", title: i18n.t("recipe-insights.rating-dislike") },
  { value: 0, tone: "neutral", title: i18n.t("recipe-insights.rating-neutral") },
  { value: 1, tone: "like", title: i18n.t("recipe-insights.rating-like") },
  { value: 2, tone: "love", title: i18n.t("recipe-insights.rating-love") },
]);

const current = computed(() => steps.value.find(step => step.value === props.modelValue));
</script>

<style scoped>
.taste-rating {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.taste-rating__step {
  --tone: 142, 142, 147;
  border: 0;
  background: transparent;
  cursor: pointer;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: inline-grid;
  place-items: center;
  transition: background-color 0.15s ease;
}

.taste-rating__step:disabled {
  cursor: default;
  opacity: 0.5;
}

.taste-rating__step:hover:not(:disabled) {
  background: rgba(var(--tone), 0.16);
}

.taste-rating__step:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 1px;
}

.taste-rating__step--hate {
  --tone: 255, 59, 48;
}

.taste-rating__step--dislike {
  --tone: 255, 149, 0;
}

.taste-rating__step--like {
  --tone: 52, 199, 89;
}

.taste-rating__step--love {
  --tone: 36, 138, 61;
}

.taste-rating__dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  border: 1.5px solid rgba(var(--tone), 0.75);
  transition:
    transform 0.15s ease,
    background-color 0.15s ease;
}

.taste-rating__step--hate .taste-rating__dot,
.taste-rating__step--love .taste-rating__dot {
  width: 13px;
  height: 13px;
}

.taste-rating__step--active .taste-rating__dot {
  background: rgb(var(--tone));
  border-color: rgb(var(--tone));
  transform: scale(1.15);
}

.taste-rating__label {
  padding: 0 10px 0 6px;
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.taste-rating--small .taste-rating__step {
  width: 20px;
  height: 20px;
}

.taste-rating--small .taste-rating__dot {
  width: 8px;
  height: 8px;
}

.taste-rating--small .taste-rating__step--hate .taste-rating__dot,
.taste-rating--small .taste-rating__step--love .taste-rating__dot {
  width: 10px;
  height: 10px;
}
</style>
