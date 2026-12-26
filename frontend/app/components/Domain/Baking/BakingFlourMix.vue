<template>
  <div class="mix">
    <div class="mix__bar" role="img" :aria-label="summary">
      <span
        v-for="[cls, pct] in entries"
        :key="cls"
        class="mix__segment"
        :style="{ width: `${pct}%`, background: COLORS[cls] ?? '#999' }"
      />
    </div>
    <div v-for="[cls, pct] in entries" :key="cls" class="mix__row">
      <span class="mix__swatch" :style="{ background: COLORS[cls] ?? '#999' }" />
      <span class="mix__name">{{ $t(`baking.flour-${cls}`) }}</span>
      <v-slider
        :model-value="pct"
        :min="0"
        :max="100"
        :step="1"
        hide-details
        density="compact"
        color="primary"
        class="mix__slider"
        :disabled="!active"
        :aria-label="$t(`baking.flour-${cls}`)"
        @update:model-value="emit('set', cls, $event)"
      />
      <span class="mix__value">{{ Math.round(pct) }}%</span>
      <v-btn
        v-if="active && entries.length > 1"
        icon
        size="x-small"
        variant="text"
        :aria-label="$t('baking.remove-flour', { name: $t(`baking.flour-${cls}`) })"
        @click="emit('remove', cls)"
      >
        <v-icon :icon="$globals.icons.close" size="14" />
      </v-btn>
    </div>
    <div class="mix__actions">
      <template v-if="active">
        <v-menu v-if="missing.length">
          <template #activator="{ props: menu }">
            <v-btn v-bind="menu" variant="text" size="small" rounded="lg" :prepend-icon="$globals.icons.createAlt">
              {{ $t("baking.add-flour") }}
            </v-btn>
          </template>
          <v-list density="compact">
            <v-list-item v-for="cls in missing" :key="cls" :title="$t(`baking.flour-${cls}`)" @click="emit('add', cls)" />
          </v-list>
        </v-menu>
        <v-btn variant="text" size="small" rounded="lg" @click="emit('clear')">
          {{ $t("baking.use-written-flour") }}
        </v-btn>
      </template>
      <v-btn
        v-else
        variant="tonal"
        size="small"
        rounded="lg"
        :prepend-icon="$globals.icons.tune"
        @click="emit('start')"
      >
        {{ $t("baking.change-flour-mix") }}
      </v-btn>
    </div>
  </div>
</template>

<script setup lang="ts">
import { FLOUR_CLASSES } from "~/lib/baking/workbench";

const props = defineProps<{
  mix: Record<string, number>;
  active: boolean;
}>();

const emit = defineEmits<{
  set: [cls: string, value: number];
  add: [cls: string];
  remove: [cls: string];
  start: [];
  clear: [];
}>();

const i18n = useI18n();

const COLORS: Record<string, string> = {
  "bread": "#e8c48a",
  "all_purpose": "#f1dcb4",
  "00": "#f7ecd6",
  "whole_wheat": "#8b5e34",
  "rye": "#5b4636",
  "spelt": "#b07d4b",
  "semolina": "#f2c94c",
  "other": "#c9b79c",
};

const entries = computed(() => Object.entries(props.mix).filter(([, v]) => v > 0.05 || props.active));
const missing = computed(() => FLOUR_CLASSES.filter(c => c !== "other" && !(c in props.mix)));
const summary = computed(() => entries.value.map(([cls, v]) => `${i18n.t(`baking.flour-${cls}`)} ${Math.round(v)}%`).join(", "));
</script>

<style scoped>
.mix {
  display: grid;
  gap: 8px;
}

.mix__bar {
  display: flex;
  height: 10px;
  border-radius: 99px;
  overflow: hidden;
  background: rgba(var(--v-theme-on-surface), 0.06);
  margin-bottom: 4px;
}

.mix__segment {
  height: 100%;
  transition: width 0.2s ease;
}

.mix__row {
  display: grid;
  grid-template-columns: 10px minmax(90px, 140px) minmax(0, 1fr) 40px 28px;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
}

.mix__swatch {
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.mix__value {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.mix__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
</style>
