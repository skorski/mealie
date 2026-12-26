<template>
  <dl class="fingerprint" :class="{ 'fingerprint--compact': compact }">
    <div v-for="bar in bars" :key="bar.key" class="fingerprint__row">
      <dt class="fingerprint__label">
        {{ bar.label }}
      </dt>
      <dd class="fingerprint__track" :aria-label="`${bar.label}: ${bar.text}`">
        <span class="fingerprint__fill" :class="`fingerprint__fill--${bar.key}`" :style="{ width: `${bar.width}%` }" />
      </dd>
      <dd class="fingerprint__value">
        {{ bar.text }}
      </dd>
    </div>
  </dl>
</template>

<script setup lang="ts">
import type { BakingProfileOut } from "~/lib/api/types/baking";

const props = defineProps<{
  profile: BakingProfileOut;
  compact?: boolean;
}>();

const i18n = useI18n();

// every card uses the same scales so differences read at a glance
const SCALES = {
  water: [40, 90],
  fat: [0, 30],
  sugar: [0, 25],
  eggDairy: [0, 60],
  wholeGrain: [0, 100],
} as const;

function width(value: number, [low, high]: readonly [number, number]) {
  return Math.max(2, Math.min(100, ((value - low) / (high - low)) * 100));
}

const bars = computed(() => {
  const p = props.profile;
  const values = {
    water: p.hydrationEffective ?? 0,
    fat: p.fatPct ?? 0,
    sugar: p.sugarPct ?? 0,
    eggDairy: (p.eggPct ?? 0) + (p.dairyPct ?? 0),
    wholeGrain: p.wholeGrainPct ?? 0,
  };
  return (Object.keys(SCALES) as (keyof typeof SCALES)[]).map(key => ({
    key,
    label: i18n.t(`baking.trait-${key}`),
    width: width(values[key], SCALES[key]),
    text: `${Math.round(values[key])}%`,
  }));
});
</script>

<style scoped>
.fingerprint {
  display: grid;
  gap: 5px;
  margin: 0;
}

.fingerprint__row {
  display: grid;
  grid-template-columns: 76px 1fr 34px;
  align-items: center;
  gap: 8px;
}

.fingerprint__label {
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.62);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.fingerprint__track {
  position: relative;
  height: 6px;
  margin: 0;
  border-radius: 99px;
  background: rgba(var(--v-theme-on-surface), 0.07);
  overflow: hidden;
}

.fingerprint__fill {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: 99px;
  transition: width 0.25s ease;
}

.fingerprint__fill--water {
  background: #3b82f6;
}
.fingerprint__fill--fat {
  background: #f59e0b;
}
.fingerprint__fill--sugar {
  background: #ec4899;
}
.fingerprint__fill--eggDairy {
  background: #eab308;
}
.fingerprint__fill--wholeGrain {
  background: #8b5e34;
}

.fingerprint__value {
  margin: 0;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  text-align: right;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.fingerprint--compact .fingerprint__row {
  grid-template-columns: 64px 1fr 30px;
}
</style>
