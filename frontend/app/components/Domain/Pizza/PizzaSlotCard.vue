<template>
  <section class="pz-slot" :class="{ 'pz-slot--locked': locked.length > 0 }" :aria-label="title">
    <header class="pz-slot__head">
      <div class="pz-slot__title">
        <v-icon :icon="icon" size="18" />
        {{ title }}
      </div>
      <div v-if="hint" class="pz-slot__hint">
        {{ hint }}
      </div>
    </header>

    <ul v-if="locked.length || noneActive" class="pz-slot__locked">
      <li v-if="noneActive">
        <button type="button" class="pz-slot__lock-chip" :aria-label="$t('pizza.unlock', { name: noneLabel })" @click="$emit('toggleNone')">
          <v-icon :icon="$globals.icons.lock" size="15" />
          {{ noneLabel }}
        </button>
      </li>
      <li v-for="item in locked" :key="item.id" class="pz-slot__locked-row">
        <button type="button" class="pz-slot__lock-chip" :aria-label="$t('pizza.unlock', { name: item.name })" @click="$emit('toggle', item.id)">
          <v-icon :icon="$globals.icons.lock" size="15" />
          {{ item.name }}
        </button>
        <v-btn
          v-if="item.foodId"
          icon
          size="x-small"
          variant="text"
          :aria-label="$t('pizza.open-pairings', { name: item.name })"
          @click="$emit('explore', item.foodId)"
        >
          <v-icon :icon="$globals.icons.graph" size="16" />
        </v-btn>
        <div v-if="kind === 'accent' && placement" class="pz-slot__placement" role="radiogroup" :aria-label="$t('pizza.placement.title')">
          <button
            v-for="p in PLACEMENTS"
            :key="p"
            type="button"
            role="radio"
            class="pz-slot__place"
            :class="{ 'pz-slot__place--on': p === placement }"
            :aria-checked="p === placement"
            :title="$t(`pizza.placement.${p}-description`)"
            @click="$emit('placement', p)"
          >
            {{ $t(`pizza.placement.${p}`) }}
          </button>
        </div>
      </li>
    </ul>

    <div v-if="showOptions" class="pz-slot__options">
      <button
        v-if="(kind === 'cheese' || kind === 'accent') && !noneActive"
        type="button"
        class="pz-slot__option pz-slot__option--plain"
        @click="$emit('toggleNone')"
      >
        <span class="pz-slot__name">{{ noneLabel }}</span>
        <span class="pz-slot__meta">{{ kind === "accent" ? $t("pizza.no-accent-description") : $t("pizza.no-cheese-description") }}</span>
      </button>

      <div v-for="o in visibleMain" :key="idOf(o)" class="pz-slot__option-row">
        <button
          type="button"
          class="pz-slot__option"
          :disabled="full"
          :aria-label="$t('pizza.lock', { name: nameOf(o) })"
          @click="$emit('toggle', idOf(o))"
        >
          <span class="pz-slot__name">{{ nameOf(o) }}</span>
          <span class="pz-slot__badges">
            <span v-if="o.label" class="pz-slot__label" :class="`pz-slot__label--${o.label}`">
              {{ $t(`pizza.label.${o.label}`) }}
            </span>
            <span v-if="o.bestScore !== null" class="pz-slot__score">{{ o.bestScore.toFixed(0) }}</span>
          </span>
        </button>
        <v-btn
          v-if="foodOf(o)"
          icon
          size="x-small"
          variant="text"
          class="pz-slot__explore"
          :aria-label="$t('pizza.open-pairings', { name: nameOf(o) })"
          @click="$emit('explore', foodOf(o)!)"
        >
          <v-icon :icon="$globals.icons.graph" size="16" />
        </v-btn>
      </div>

      <v-btn
        v-if="groups.main.length > collapsedCount"
        variant="text"
        size="small"
        rounded="lg"
        block
        class="mt-1"
        @click="expanded = !expanded"
      >
        {{ expanded ? $t("pizza.show-fewer") : $t("general.show-all") }}
        <span v-if="!expanded" class="ml-1 text-medium-emphasis">({{ groups.main.length }})</span>
      </v-btn>

      <details v-if="groups.unlikely.length" class="pz-slot__group">
        <summary>{{ $t("pizza.unlikely", { count: groups.unlikely.length }) }}</summary>
        <div v-for="o in groups.unlikely" :key="idOf(o)" class="pz-slot__option-row">
          <button
            type="button"
            class="pz-slot__option pz-slot__option--unlikely"
            :disabled="full"
            :aria-label="$t('pizza.lock', { name: nameOf(o) })"
            @click="$emit('toggle', idOf(o))"
          >
            <span class="pz-slot__name">{{ nameOf(o) }}</span>
            <span class="pz-slot__reason">{{ o.blockedReason ? reasonText(o.blockedReason) : $t("pizza.no-suggestions") }}</span>
          </button>
          <v-btn
            v-if="foodOf(o)"
            icon
            size="x-small"
            variant="text"
            class="pz-slot__explore"
            :aria-label="$t('pizza.open-pairings', { name: nameOf(o) })"
            @click="$emit('explore', foodOf(o)!)"
          >
            <v-icon :icon="$globals.icons.graph" size="16" />
          </v-btn>
        </div>
      </details>

      <details v-if="groups.filtered.length" class="pz-slot__group">
        <summary>{{ $t("pizza.filtered", { count: groups.filtered.length }) }}</summary>
        <div v-for="o in groups.filtered" :key="idOf(o)" class="pz-slot__option-row">
          <button type="button" class="pz-slot__option pz-slot__option--unlikely" :disabled="full" @click="$emit('toggle', idOf(o))">
            <span class="pz-slot__name">{{ nameOf(o) }}</span>
          </button>
        </div>
      </details>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { OptionGroups } from "~/composables/use-pizza-builder";
import type { PizzaOptionOut, PizzaPlacement, PizzaReasonOut } from "~/lib/api/types/pizza";
import { PLACEMENTS, type BuilderSlot } from "~/lib/pizza/locks";

const props = defineProps<{
  kind: BuilderSlot;
  title: string;
  icon: string;
  groups: OptionGroups;
  locked: { id: string; name: string; foodId?: string }[];
  nameOf: (o: PizzaOptionOut) => string;
  foodOf: (o: PizzaOptionOut) => string | undefined;
  reasonText: (r: PizzaReasonOut | null | undefined) => string;
  noCheese?: boolean;
  noAccent?: boolean;
  /** The locked accent cheese's placement. */
  placement?: PizzaPlacement | null;
  /** The slot takes no more parts; the options stay visible but cannot be locked. */
  full?: boolean;
  /** Hide the options when the slot is complete. */
  complete?: boolean;
  hint?: string;
}>();

defineEmits<{
  (e: "toggle" | "explore", id: string): void;
  (e: "toggleNone"): void;
  (e: "placement", placement: PizzaPlacement): void;
}>();

const i18n = useI18n();
const noneActive = computed(() => (props.kind === "accent" ? !!props.noAccent : !!props.noCheese));
const noneLabel = computed(() => i18n.t(props.kind === "accent" ? "pizza.no-accent" : "pizza.no-cheese"));

const collapsedCount = 8;
const expanded = ref(false);

const showOptions = computed(() => !props.complete);
const visibleMain = computed(() => (expanded.value ? props.groups.main : props.groups.main.slice(0, collapsedCount)));

function idOf(o: PizzaOptionOut) {
  return (o.componentId ?? o.styleId)!;
}
</script>

<style scoped>
.pz-slot {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
}

.pz-slot--locked {
  border-color: rgba(var(--v-theme-primary), 0.4);
}

.pz-slot__head {
  margin-bottom: 8px;
}

.pz-slot__title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.pz-slot__hint {
  margin-top: 2px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-slot__locked {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0 0 8px;
  padding: 0;
  list-style: none;
}

.pz-slot__locked-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px;
}

.pz-slot__placement {
  display: grid;
  flex: 1 0 100%;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin-top: 6px;
}

.pz-slot__place {
  min-height: 30px;
  padding: 4px 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.14);
  border-radius: 8px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 12.5px;
  cursor: pointer;
}

.pz-slot__place:hover {
  border-color: rgba(var(--v-theme-primary), 0.5);
}

.pz-slot__place--on {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
}

.pz-slot__lock-chip {
  display: inline-flex;
  flex: 1 1 auto;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 6px 10px;
  border: 0;
  border-radius: 10px;
  background: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-on-primary));
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.pz-slot__lock-chip:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.pz-slot__options {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pz-slot__option-row {
  display: flex;
  align-items: center;
  gap: 2px;
}

.pz-slot__option {
  display: flex;
  flex: 1 1 auto;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 2px 8px;
  min-width: 0;
  min-height: 36px;
  padding: 6px 10px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 14px;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s ease;
}

.pz-slot__option:hover:not(:disabled),
.pz-slot__option:focus-visible {
  background: rgba(var(--v-theme-on-surface), 0.06);
  outline: none;
}

.pz-slot__option:disabled {
  cursor: default;
  opacity: 0.55;
}

.pz-slot__option--plain .pz-slot__meta {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-slot__option--unlikely {
  flex-direction: column;
  align-items: flex-start;
}

.pz-slot__name {
  font-weight: 500;
}

.pz-slot__badges {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.pz-slot__label {
  padding: 1px 7px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.pz-slot__label--classic {
  background: rgba(var(--v-theme-primary), 0.14);
  color: rgb(var(--v-theme-primary));
}

.pz-slot__label--works {
  background: rgba(var(--v-theme-success), 0.14);
  color: rgb(var(--v-theme-success));
}

/* untested is new, not bad: a neutral tag, never a warning color */
.pz-slot__label--untested {
  background: rgba(var(--v-theme-info), 0.12);
  color: rgb(var(--v-theme-info));
}

.pz-slot__score {
  min-width: 24px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  text-align: right;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-slot__reason {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.pz-slot__explore {
  flex: 0 0 auto;
  opacity: 0.6;
}

.pz-slot__group {
  margin-top: 8px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  padding-top: 6px;
}

.pz-slot__group summary {
  padding: 6px 10px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.65);
  cursor: pointer;
}

.pz-slot__group summary:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
}
</style>
