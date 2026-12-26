<template>
  <div class="pre">
    <p class="pre__summary">
      <template v-if="kind">
        {{ $t("baking.preferment-summary", { kind: $t(`baking.preferment-${kind}`), pct: prefermentedPct.toFixed(1) }) }}
      </template>
      <template v-else>
        {{ $t("baking.preferment-starter-only") }}
      </template>
    </p>
    <v-switch
      :model-value="starterOn"
      :label="$t('baking.have-starter')"
      hide-details
      density="compact"
      color="primary"
      @update:model-value="emit('update:starterOn', !!$event)"
    />
    <div v-if="starterOn" class="pre__inputs">
      <label class="pre__field">
        <span>{{ $t("baking.starter-weight") }}</span>
        <span class="pre__input">
          <input
            type="number"
            min="0"
            step="1"
            inputmode="decimal"
            :value="starterG"
            @change="emit('update:starterG', Number(($event.target as HTMLInputElement).value) || 0)"
          >
          g
        </span>
      </label>
      <label class="pre__field">
        <span>{{ $t("baking.starter-hydration") }}</span>
        <span class="pre__input">
          <input
            type="number"
            min="0"
            max="300"
            step="5"
            inputmode="decimal"
            :value="starterHydration"
            @change="emit('update:starterHydration', Number(($event.target as HTMLInputElement).value) || 0)"
          >
          %
        </span>
      </label>
      <p v-if="starterG > 0" class="pre__split">
        {{ $t("baking.starter-split", { flour: displayGrams(starterFlour), water: displayGrams(starterG - starterFlour) }) }}
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { displayGrams } from "~/lib/baking/math";

const props = defineProps<{
  kind: string | null;
  prefermentedPct: number;
  starterOn: boolean;
  starterG: number;
  starterHydration: number;
}>();

const emit = defineEmits<{
  "update:starterOn": [value: boolean];
  "update:starterG": [value: number];
  "update:starterHydration": [value: number];
}>();

const starterFlour = computed(() => (props.starterG * 100) / (100 + Math.max(0, props.starterHydration)));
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

.pre__inputs {
  display: grid;
  gap: 8px;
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

.pre__split {
  margin: 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}
</style>
