<template>
  <div class="pre">
    <p class="pre__summary">
      <template v-if="kind">
        {{ $t("baking.preferment-summary", { kind: $t(`baking.preferment-${kind}`), pct: prefermentedPct.toFixed(1) }) }}
      </template>
      <template v-else-if="targetG > 0">
        {{ $t("baking.preferment-starter-only") }}
      </template>
      <template v-else>
        {{ $t("baking.preferment-none-in-recipe") }}
      </template>
    </p>
    <label class="pre__field">
      <span>{{ $t("baking.preferment-on-hand") }}</span>
      <span class="pre__input">
        <input
          type="number"
          min="0"
          step="1"
          inputmode="decimal"
          :value="onHandG ?? ''"
          :placeholder="targetG > 0 ? String(Math.round(targetG)) : ''"
          @input="onGrams(($event.target as HTMLInputElement).value)"
        >
        g
      </span>
    </label>
    <div v-if="targetG > 0" class="pre__target">
      <span>{{ $t("baking.preferment-needs", { grams: displayGrams(targetG) }) }}</span>
      <button v-if="onHandG === null || Math.round(onHandG) !== Math.round(targetG)" type="button" class="pre__link" @click="emit('useTarget')">
        {{ $t("baking.preferment-use-target") }}
      </button>
    </div>
    <label class="pre__field">
      <span>{{ $t("baking.preferment-hydration") }}</span>
      <span class="pre__input">
        <input
          type="number"
          min="0"
          max="300"
          step="5"
          inputmode="decimal"
          :value="hydration"
          @input="onHydration(($event.target as HTMLInputElement).value)"
        >
        %
      </span>
    </label>
    <p v-if="mix" class="pre__split">
      {{ $t("baking.starter-split", { flour: displayGrams(mix.prefermentFlourG), water: displayGrams(mix.prefermentWaterG) }) }}
      <template v-if="changeText">
        · {{ changeText }}
      </template>
    </p>
    <v-alert v-if="mix && (mix.excessFlourG > 0.05 || mix.excessWaterG > 0.05)" type="warning" variant="tonal" density="compact" class="text-body-2">
      {{ excessText }}
    </v-alert>
    <div v-if="onHandG !== null" class="pre__footer">
      <span>{{ $t("baking.preferment-saved-locally") }}</span>
      <button type="button" class="pre__link" @click="emit('clear')">
        {{ $t("baking.preferment-clear") }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { displayGrams } from "~/lib/baking/math";
import type { FinalMix } from "~/lib/baking/preferment";

const props = defineProps<{
  kind: string | null;
  prefermentedPct: number;
  targetG: number;
  onHandG: number | null;
  hydration: number;
  mix: FinalMix | null;
}>();

const emit = defineEmits<{
  "update:onHandG": [value: number | null];
  "update:hydration": [value: number];
  "useTarget": [];
  "clear": [];
}>();

const i18n = useI18n();

function onGrams(raw: string) {
  const n = Number.parseFloat(raw);
  emit("update:onHandG", raw.trim() === "" || !Number.isFinite(n) ? null : Math.max(0, n));
}

function onHydration(raw: string) {
  const n = Number.parseFloat(raw);
  if (Number.isFinite(n) && n >= 0) {
    emit("update:hydration", n);
  }
}

function signed(g: number) {
  return `${g > 0 ? "+" : "−"}${displayGrams(Math.abs(g))} g`;
}

/** How the bowl changes compared with the recipe's own preferment. */
const changeText = computed(() => {
  const m = props.mix;
  if (!m || (Math.abs(m.flourChangeG) < 0.05 && Math.abs(m.waterChangeG) < 0.05)) {
    return "";
  }
  return i18n.t("baking.preferment-bowl-change", { flour: signed(m.flourChangeG), water: signed(m.waterChangeG) });
});

const excessText = computed(() => {
  const m = props.mix;
  if (!m) return "";
  if (m.excessFlourG > 0.05) {
    return i18n.t("baking.preferment-too-much-flour", { grams: displayGrams(m.excessFlourG) });
  }
  return i18n.t("baking.preferment-too-much-water", { grams: displayGrams(m.excessWaterG) });
});
</script>

<style scoped>
.pre {
  display: grid;
  gap: 8px;
}

.pre__summary {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.pre__field {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13.5px;
}

.pre__input {
  display: flex;
  align-items: center;
  gap: 4px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pre__input input {
  width: 80px;
  height: 32px;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  text-align: right;
  font: inherit;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-on-surface));
  background: transparent;
}

.pre__target,
.pre__footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 10px;
  margin-top: -2px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pre__link {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  cursor: pointer;
}

.pre__split {
  margin: 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}
</style>
