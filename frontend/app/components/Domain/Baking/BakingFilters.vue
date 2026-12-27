<template>
  <div class="bread-filters">
    <div class="bread-filters__head">
      <span class="bread-filters__title">{{ $t("baking.filters") }}</span>
      <v-btn
        v-if="count"
        variant="text"
        size="small"
        rounded="lg"
        @click="model = emptyFilters()"
      >
        {{ $t("baking.clear-filters") }}
      </v-btn>
    </div>

    <section v-for="group in chipGroups" :key="group.key" class="bread-filters__group">
      <h3 class="bread-filters__label">
        {{ group.label }}
      </h3>
      <v-chip-group
        :model-value="model[group.key]"
        multiple
        column
        selected-class="bread-filters__chip--on"
        @update:model-value="set(group.key, $event as string[])"
      >
        <v-chip
          v-for="option in group.options"
          :key="option.value"
          :value="option.value"
          size="small"
          variant="outlined"
          filter
          class="bread-filters__chip"
        >
          {{ option.label }}
        </v-chip>
      </v-chip-group>
      <div v-if="group.key === 'flour'" class="bread-filters__slider">
        <span>{{ $t("baking.min-whole-grain", { pct: model.minWholeGrain }) }}</span>
        <v-slider
          :model-value="model.minWholeGrain"
          :min="0"
          :max="100"
          :step="5"
          hide-details
          density="compact"
          color="primary"
          :aria-label="$t('baking.min-whole-grain-label')"
          @update:model-value="set('minWholeGrain', $event)"
        />
      </div>
    </section>

    <section class="bread-filters__group">
      <h3 class="bread-filters__label">
        {{ $t("baking.effective-hydration") }}
        <span class="bread-filters__value">{{ model.hydration[0] }}–{{ model.hydration[1] }}%</span>
      </h3>
      <v-range-slider
        :model-value="model.hydration"
        :min="HYDRATION_RANGE[0]"
        :max="HYDRATION_RANGE[1]"
        :step="1"
        hide-details
        density="compact"
        color="primary"
        :aria-label="$t('baking.effective-hydration')"
        @update:model-value="set('hydration', $event as [number, number])"
      />
    </section>

    <section class="bread-filters__group bread-filters__switches">
      <v-switch
        :model-value="model.egg"
        :label="$t('baking.contains-egg')"
        hide-details
        density="compact"
        color="primary"
        @update:model-value="set('egg', !!$event)"
      />
      <v-switch
        :model-value="model.dairy"
        :label="$t('baking.contains-dairy')"
        hide-details
        density="compact"
        color="primary"
        @update:model-value="set('dairy', !!$event)"
      />
    </section>

    <section class="bread-filters__group">
      <h3 class="bread-filters__label">
        {{ $t("baking.min-rating") }}
      </h3>
      <v-rating
        :model-value="model.minRating"
        density="compact"
        size="small"
        hover
        clearable
        color="secondary"
        active-color="secondary"
        @update:model-value="set('minRating', Number($event) || 0)"
      />
    </section>

    <section v-if="tagOptions.length" class="bread-filters__group">
      <h3 class="bread-filters__label">
        {{ $t("tag.tags") }}
      </h3>
      <v-autocomplete
        :model-value="model.tags"
        :items="tagOptions"
        multiple
        chips
        closable-chips
        density="compact"
        variant="outlined"
        hide-details
        :aria-label="$t('tag.tags')"
        @update:model-value="set('tags', $event)"
      />
    </section>
    <section v-if="categoryOptions.length" class="bread-filters__group">
      <h3 class="bread-filters__label">
        {{ $t("category.categories") }}
      </h3>
      <v-autocomplete
        :model-value="model.categories"
        :items="categoryOptions"
        multiple
        chips
        closable-chips
        density="compact"
        variant="outlined"
        hide-details
        :aria-label="$t('category.categories')"
        @update:model-value="set('categories', $event)"
      />
    </section>
  </div>
</template>

<script setup lang="ts">
import {
  activeFilterCount,
  emptyFilters,
  ENRICHMENTS,
  FLOURS,
  HYDRATION_RANGE,
  LEAVENINGS,
  PREFERMENTS,
  SHAPES,
  SOURCES,
  STATUSES,
  TIMES,
  type BreadFilters,
} from "~/lib/baking/filters";

defineProps<{
  tagOptions: string[];
  categoryOptions: string[];
}>();

const model = defineModel<BreadFilters>({ required: true });
const i18n = useI18n();

const count = computed(() => activeFilterCount(model.value));

function set<K extends keyof BreadFilters>(key: K, value: BreadFilters[K]) {
  model.value = { ...model.value, [key]: value };
}

type ListKey = "enrichment" | "flour" | "leavening" | "preferment" | "shape" | "time" | "source" | "status";

const chipGroups = computed<{ key: ListKey; label: string; options: { value: string; label: string }[] }[]>(() => [
  { key: "enrichment", label: i18n.t("baking.enrichment"), options: ENRICHMENTS.map(v => ({ value: v, label: i18n.t(`baking.enrichment-${v}`) })) },
  { key: "flour", label: i18n.t("baking.flour"), options: FLOURS.map(v => ({ value: v, label: i18n.t(`baking.flour-${v}`) })) },
  { key: "leavening", label: i18n.t("baking.leavening"), options: LEAVENINGS.map(v => ({ value: v, label: i18n.t(`baking.leavening-${v}`) })) },
  { key: "preferment", label: i18n.t("baking.preferment"), options: PREFERMENTS.map(v => ({ value: v, label: i18n.t(`baking.preferment-${v}`) })) },
  { key: "shape", label: i18n.t("baking.shape"), options: SHAPES.map(v => ({ value: v, label: i18n.t(`baking.shape-${v}`) })) },
  { key: "time", label: i18n.t("baking.total-time"), options: TIMES.map(v => ({ value: v, label: i18n.t(`baking.time-${v}`) })) },
  { key: "source", label: i18n.t("baking.source"), options: SOURCES.map(v => ({ value: v, label: i18n.t(`baking.source-${v}`) })) },
  { key: "status", label: i18n.t("baking.status"), options: STATUSES.map(v => ({ value: v, label: i18n.t(`baking.status-${v}`) })) },
]);
</script>

<style scoped>
.bread-filters {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bread-filters__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 32px;
}

.bread-filters__title {
  font-size: 15px;
  font-weight: 600;
}

.bread-filters__group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.bread-filters__label {
  display: flex;
  justify-content: space-between;
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.bread-filters__value {
  font-variant-numeric: tabular-nums;
  text-transform: none;
  letter-spacing: 0;
  color: rgba(var(--v-theme-on-surface), 0.8);
}

.bread-filters__chip--on {
  color: rgb(var(--v-theme-primary));
}

.bread-filters__slider {
  display: flex;
  flex-direction: column;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.bread-filters__switches {
  gap: 0;
}
</style>
