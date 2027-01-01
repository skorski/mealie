<template>
  <div class="crust-summary">
    <div class="crust-summary__family">
      {{ family?.label }}
    </div>
    <div class="crust-summary__values">
      <v-menu
        v-for="item in items"
        :key="item.key"
        :close-on-content-click="false"
        location="bottom start"
      >
        <template #activator="{ props: activator }">
          <button
            v-bind="activator"
            type="button"
            class="crust-summary__value"
            :aria-label="$t('pizza.crust.adjust', { name: text.label(item.key) })"
          >
            <span class="crust-summary__name">{{ text.label(item.key) }}</span>
            {{ text.value(item.key, item.value) }}
          </button>
        </template>
        <v-card rounded="lg" class="crust-summary__card">
          <PizzaDoughField
            :model-value="shown(item)"
            :hint="item.hint"
            :label="text.label(item.key)"
            :suffix="unit(item.key)"
            :min="0"
            hide-controls
            autofocus
            @update:model-value="set(item.key, $event ?? null)"
          />
        </v-card>
      </v-menu>
    </div>
  </div>
</template>

<script setup lang="ts">
import PizzaDoughField from "~/components/Domain/Pizza/PizzaDoughField.vue";
import { useParamText } from "~/composables/use-crusts";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import type { CrustFamilyOut } from "~/lib/api/types/pizza";
import { cToF, fToC } from "~/lib/baking/yeast";
import { paramRange, type RangeHint } from "~/lib/pizza/crusts";

const props = defineProps<{
  family: CrustFamilyOut | null;
  /** The crust's settings shown here, with their current values. */
  values: Record<string, number>;
  keys: string[];
}>();

const emit = defineEmits<{
  set: [key: string, value: number];
}>();

const text = useParamText();
const { tempUnit } = useYeastSettings();

interface Item {
  key: string;
  value: number;
  hint: RangeHint | null;
}

const items = computed<Item[]>(() =>
  props.keys
    .filter(key => props.values[key] !== undefined)
    .map((key) => {
      const value = props.values[key]!;
      const range = paramRange(props.family, null, key);
      return { key, value, hint: range ? text.hint(key, value, range) : null };
    }),
);

const isTemp = (key: string) => key.endsWith("_f");
const inCelsius = (key: string) => isTemp(key) && tempUnit.value === "C";

function unit(key: string) {
  if (isTemp(key)) return `°${tempUnit.value}`;
  return text.value(key, 0).replace(/^[\d.,]+\s?/, "");
}

// The field shows the exact whole degree, so the value does not jump to the nearest 5 while the baker types.
function shown(item: Item) {
  return inCelsius(item.key) ? Math.round(fToC(item.value)) : item.value;
}

function set(key: string, value: number | null) {
  if (value === null || !(value >= 0)) return;
  emit("set", key, inCelsius(key) ? Math.round(cToF(value)) : value);
}
</script>

<style scoped>
.crust-summary {
  margin: 4px 0 8px;
}

.crust-summary__family {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.crust-summary__values {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 14px;
  margin-top: 4px;
}

.crust-summary__value {
  padding: 0 1px;
  border: 0;
  border-radius: 3px;
  font: inherit;
  font-size: 13.5px;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-on-surface));
  text-decoration: underline dotted rgba(var(--v-theme-on-surface), 0.35);
  text-decoration-thickness: 1px;
  text-underline-offset: 4px;
  background: transparent;
  cursor: pointer;
  transition: text-decoration-color 0.15s;
}

.crust-summary__value:hover,
.crust-summary__value:focus-visible,
.crust-summary__value[aria-expanded="true"] {
  text-decoration-color: rgb(var(--v-theme-primary));
}

.crust-summary__name {
  margin-right: 4px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.crust-summary__card {
  width: 220px;
  padding: 12px;
}
</style>
