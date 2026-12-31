<template>
  <div class="size-chips" role="group" :aria-label="$t('pizza.crust.common-sizes')">
    <button
      v-for="chip in chips"
      :key="chip.label"
      type="button"
      class="size-chips__chip"
      :class="{ 'size-chips__chip--on': chip.on }"
      :aria-pressed="chip.on"
      @click="chip.pick()"
    >
      {{ chip.label }}
    </button>
  </div>
</template>

<script setup lang="ts">
import type { PizzaShape } from "~/lib/pizza/dough-calculator";

const props = defineProps<{
  shape: PizzaShape;
}>();

const diameter = defineModel<number | null>("diameter");
const length = defineModel<number | null>("length");
const width = defineModel<number | null>("width");

const ROUNDS = [8, 10, 12, 14, 16, 18];
const PANS: [number, number][] = [[9, 13], [10, 14], [13, 18]];

const chips = computed(() => {
  if (props.shape === "round") {
    return ROUNDS.map(d => ({
      label: `${d} in`,
      on: Number(diameter.value) === d,
      pick: () => (diameter.value = d),
    }));
  }
  return PANS.map(([w, l]) => ({
    label: `${w} × ${l} in`,
    on: Number(width.value) === w && Number(length.value) === l,
    pick: () => {
      width.value = w;
      length.value = l;
    },
  }));
});
</script>

<style scoped>
.size-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
}

.size-chips__chip {
  padding: 2px 10px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 999px;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.7);
  background: transparent;
  cursor: pointer;
  transition:
    background-color 0.15s,
    border-color 0.15s,
    color 0.15s;
}

.size-chips__chip:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.3);
}

.size-chips__chip--on {
  border-color: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
}
</style>
