<template>
  <div class="pz-strip-wrap">
    <div class="pz-strip" role="list" :aria-label="$t('pizza.balance')">
      <div v-for="taste in TASTES" :key="taste" class="pz-strip__item" role="listitem">
        <div class="pz-strip__track">
          <div
            class="pz-strip__bar"
            :class="`pz-strip__bar--${taste}`"
            :style="{ height: `${Math.min(100, (value(taste) / scale) * 100)}%` }"
          />
        </div>
        <div class="pz-strip__value">
          {{ value(taste) }}
        </div>
        <div class="pz-strip__label">
          {{ $t(`pizza.taste.${taste}`) }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { PizzaTastes } from "~/lib/api/types/pizza";
import { TASTES, type Taste } from "~/lib/pizza/reasons";

const props = defineProps<{ tastes: PizzaTastes | null | undefined; max?: number }>();

const scale = computed(() => Math.max(props.max ?? 9, ...TASTES.map(t => props.tastes?.[t] ?? 0)));

function value(taste: Taste) {
  return props.tastes?.[taste] ?? 0;
}
</script>

<style scoped>
.pz-strip-wrap {
  container-type: inline-size;
}

.pz-strip {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 4px;
}

.pz-strip__item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 0;
}

.pz-strip__track {
  display: flex;
  align-items: flex-end;
  width: 100%;
  max-width: 22px;
  height: 30px;
  border-radius: 5px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  overflow: hidden;
}

.pz-strip__bar {
  width: 100%;
  border-radius: 5px 5px 0 0;
  background: rgb(var(--v-theme-primary));
  transition: height 0.25s ease;
}

.pz-strip__bar--salt {
  background: #6b8fb3;
}
.pz-strip__bar--sweet {
  background: #d9a441;
}
.pz-strip__bar--acid {
  background: #9bbf3a;
}
.pz-strip__bar--bitter {
  background: #5f8a6b;
}
.pz-strip__bar--umami {
  background: #a8673f;
}
.pz-strip__bar--fat {
  background: #e0c068;
}
.pz-strip__bar--heat {
  background: #d6553b;
}

.pz-strip__value {
  margin-top: 2px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.pz-strip__label {
  max-width: 100%;
  overflow: hidden;
  font-size: 9.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

/* in a narrow card, seven columns cut the names short; use two rows */
@container (max-width: 240px) {
  .pz-strip {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    row-gap: 6px;
  }
}
</style>
