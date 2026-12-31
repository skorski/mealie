<template>
  <div class="picker">
    <div class="picker__items" :class="{ 'picker__items--inactive': mode !== 'items' }">
      <div v-for="item in items" :key="item.key" class="picker__row">
        <div class="picker__name">
          {{ item.count === 1 ? item.name : item.pluralName || item.name }}
        </div>
        <div class="picker__stepper" role="group" :aria-label="$t('baking.count-of', { name: item.pluralName || item.name })">
          <v-btn
            icon
            size="small"
            variant="tonal"
            :disabled="item.count <= 0"
            :aria-label="$t('baking.fewer', { name: item.pluralName || item.name })"
            @click="emit('count', item.key, item.count - 1)"
          >
            <v-icon :icon="$globals.icons.minus" size="16" />
          </v-btn>
          <input
            class="picker__count"
            type="text"
            inputmode="numeric"
            :value="show(item.count)"
            :aria-label="$t('baking.count-of', { name: item.pluralName || item.name })"
            @change="emit('count', item.key, read(($event.target as HTMLInputElement).value) || 0)"
          >
          <v-btn
            icon
            size="small"
            variant="tonal"
            :aria-label="$t('baking.more-of', { name: item.pluralName || item.name })"
            @click="emit('count', item.key, item.count + 1)"
          >
            <v-icon :icon="$globals.icons.createAlt" size="16" />
          </v-btn>
        </div>
        <label class="picker__weight">
          <span class="picker__times">×</span>
          <input
            type="text"
            inputmode="decimal"
            :value="show(item.weightG)"
            :aria-label="$t('baking.weight-of', { name: item.name })"
            @change="emit('weight', item.key, read(($event.target as HTMLInputElement).value) || 0)"
          >
          <span>g</span>
        </label>
        <v-btn
          v-if="item.key !== RECIPE_ITEM_KEY"
          class="picker__remove"
          icon
          size="small"
          variant="text"
          :aria-label="$t('baking.remove-item', { name: item.name })"
          @click="emit('remove', item.key)"
        >
          <v-icon :icon="$globals.icons.close" size="16" />
        </v-btn>
        <span v-else class="picker__spacer" />
      </div>
      <v-menu v-if="availableTypes.length">
        <template #activator="{ props: menu }">
          <v-btn
            v-bind="menu"
            variant="text"
            size="small"
            rounded="lg"
            :prepend-icon="$globals.icons.createAlt"
            class="picker__add"
          >
            {{ $t("baking.add-item") }}
          </v-btn>
        </template>
        <v-list density="compact">
          <v-list-item v-for="t in availableTypes" :key="t.id" :title="t.name" :subtitle="`${t.defaultWeightG} g`" @click="emit('add', t)" />
        </v-list>
      </v-menu>
    </div>

    <div class="picker__other">
      <div class="picker__other-title">
        {{ $t("baking.other-ways") }}
      </div>
      <label class="picker__field" :class="{ 'picker__field--active': mode === 'dough' }">
        <span>{{ $t("baking.total-dough") }}</span>
        <span class="picker__input">
          <input
            type="text"
            inputmode="decimal"
            :value="show(Math.round(doughG))"
            @change="emit('dough', read(($event.target as HTMLInputElement).value) || 0)"
          >
          g
        </span>
      </label>
      <label class="picker__field" :class="{ 'picker__field--active': mode === 'flour' }">
        <span>{{ $t("baking.have-flour") }}</span>
        <span class="picker__input">
          <input
            type="text"
            inputmode="decimal"
            :value="show(Math.round(flourG))"
            @change="emit('flour', read(($event.target as HTMLInputElement).value) || 0)"
          >
          g
        </span>
      </label>
      <label class="picker__field">
        <span>{{ $t("baking.waste") }}</span>
        <span class="picker__input">
          <input
            type="text"
            inputmode="decimal"
            :value="show(wastePct)"
            @change="emit('waste', Math.min(50, Math.max(0, read(($event.target as HTMLInputElement).value) || 0)))"
          >
          %
        </span>
      </label>
      <p v-if="mode !== 'items'" class="picker__mode-note">
        {{ $t("baking.scaling-by", { what: mode === "dough" ? $t("baking.total-dough") : $t("baking.have-flour") }) }}
        <button type="button" class="picker__link" @click="emit('mode', 'items')">
          {{ $t("baking.use-items") }}
        </button>
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { RECIPE_ITEM_KEY } from "~/composables/use-dough-workbench";
import { useNumberText } from "~/composables/use-number-text";
import type { DoughItemTypeOut } from "~/lib/api/types/baking";
import type { ScaleMode, WorkItem } from "~/lib/baking/workbench";

defineProps<{
  items: WorkItem[];
  availableTypes: DoughItemTypeOut[];
  mode: ScaleMode;
  doughG: number;
  flourG: number;
  wastePct: number;
}>();

const emit = defineEmits<{
  count: [key: string, count: number];
  weight: [key: string, weight: number];
  remove: [key: string];
  add: [type: DoughItemTypeOut];
  dough: [grams: number];
  flour: [grams: number];
  waste: [pct: number];
  mode: [mode: ScaleMode];
}>();

const { read, show } = useNumberText();
</script>

<style scoped>
.picker {
  display: grid;
  gap: 18px;
  container-type: inline-size;
}

.picker__items {
  display: grid;
  gap: 8px;
  transition: opacity 0.2s ease;
}

.picker__items--inactive {
  opacity: 0.55;
}

.picker__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto 36px;
  align-items: center;
  gap: 10px;
}

.picker__name {
  font-size: 14px;
  font-weight: 500;
  min-width: 0;
  overflow-wrap: break-word;
}

.picker__stepper {
  display: flex;
  align-items: center;
  gap: 6px;
}

.picker__count {
  width: 44px;
  height: 32px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  text-align: center;
  font: inherit;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: inherit;
  background: transparent;
}

.picker__weight,
.picker__input {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.picker__weight input,
.picker__input input {
  width: 72px;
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

.picker__times {
  opacity: 0.5;
}

.picker__spacer {
  width: 36px;
}

.picker__add {
  justify-self: start;
}

.picker__other {
  display: grid;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.picker__other-title {
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.picker__field {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13.5px;
  padding: 2px 6px;
  margin: 0 -6px;
  border-radius: 8px;
}

.picker__field--active {
  background: rgba(var(--v-theme-primary), 0.08);
}

.picker__mode-note {
  margin: 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.picker__link {
  border: 0;
  background: none;
  padding: 0;
  font: inherit;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  cursor: pointer;
}

/* In a narrow column the name gets its own line above the count and weight. */
@container (max-width: 420px) {
  .picker__row {
    grid-template-columns: auto minmax(0, 1fr) 36px;
    grid-template-areas:
      "name name remove"
      "stepper weight weight";
    row-gap: 6px;
    padding-bottom: 6px;
  }

  .picker__name {
    grid-area: name;
  }

  .picker__stepper {
    grid-area: stepper;
  }

  .picker__weight {
    grid-area: weight;
    justify-self: end;
  }

  .picker__remove {
    grid-area: remove;
  }
}
</style>
