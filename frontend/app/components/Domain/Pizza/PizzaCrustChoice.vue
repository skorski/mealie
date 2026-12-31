<template>
  <div class="crust-choice">
    <v-select
      :model-value="crust"
      :items="items"
      item-props
      :label="$t('pizza.crust.label')"
      density="compact"
      variant="outlined"
      hide-details
      @update:model-value="pick"
    />
    <p class="crust-choice__dough">
      <span class="crust-choice__label">{{ $t("pizza.dough") }}</span>
      <template v-if="recent.length">
        <span class="crust-choice__muted">{{ $t("pizza.crust.use-batch") }}</span>
        <button
          v-for="batch in recent"
          :key="batch.id"
          type="button"
          class="crust-choice__batch"
          :class="{ 'crust-choice__batch--on': batch.id === usedBatch }"
          :aria-pressed="batch.id === usedBatch"
          @click="useBatch(batch)"
        >
          {{ batchText(batch) }}
        </button>
      </template>
      <NuxtLink v-else :to="calculatorLink" class="crust-choice__link">
        {{ $t("pizza.crust.make-batch") }} ↗
      </NuxtLink>
    </p>
  </div>
</template>

<script setup lang="ts">
import { useLocalStorage } from "@vueuse/core";
import { useCrusts } from "~/composables/use-crusts";
import { useDoughBatches } from "~/composables/use-dough-batches";
import type { SizeInput } from "~/composables/use-pizza-builder";
import type { DoughBatchOut } from "~/lib/api/types/baking";
import type { CrustOut, PizzaStyleOut } from "~/lib/api/types/pizza";
import { crustThickness } from "~/lib/pizza/crusts";

const props = defineProps<{
  pizzaStyle: PizzaStyleOut;
  /** Where "Make a Batch" goes: the Dough Calculator with this crust and size. */
  calculatorLink: { path: string; query: Record<string, string> };
  /** A batch to start from, from the builder's `?batch=` link. */
  batchId: string | null;
}>();

const size = defineModel<SizeInput>("size", { required: true });
/** The chosen crust's slug, or null for the style's own dough. */
const crust = defineModel<string | null>("crust", { required: true });

const MAX_BATCHES = 3;
const i18n = useI18n();
const crusts = useCrusts();
const { batches, load: loadBatches, get: getBatch } = useDoughBatches();
const remembered = useLocalStorage<Record<string, string | null>>("pizza-crust-by-style", {});
const usedBatch = ref<string | null>(null);
/** The `?batch=` batch, used once. */
let pendingBatch = props.batchId;

function option(c: CrustOut) {
  const family = crusts.familyOf(c)?.label ?? "";
  return { title: c.name, value: c.slug, subtitle: c.isMine ? `${family} · ${i18n.t("pizza.crust.mine")}` : family };
}

/** The style's dough, then its crusts, then every other crust. */
const items = computed(() => {
  const mine = crusts.crustsForStyle(props.pizzaStyle.key);
  const others = crusts.crusts.value.filter(c => !mine.includes(c));
  return [
    { title: i18n.t("pizza.crust.style-dough"), value: null },
    ...(mine.length ? [{ type: "subheader", title: i18n.t("pizza.crust.for-style", { style: props.pizzaStyle.name }) }, ...mine.map(option)] : []),
    ...(others.length ? [{ type: "subheader", title: i18n.t("pizza.crust.other-crusts") }, ...others.map(option)] : []),
  ];
});

const chosen = computed(() => crusts.crustBySlug(crust.value));
const recent = computed(() => (chosen.value ? batches.value.slice(0, MAX_BATCHES) : []));

function pick(slug: string | null) {
  crust.value = slug;
  usedBatch.value = null;
  remembered.value = { ...remembered.value, [props.pizzaStyle.key]: slug };
  const c = crusts.crustBySlug(slug);
  const load = c ? crustThickness(c, crusts.familyOf(c)) : props.pizzaStyle.doughGPerSqin;
  size.value = { ...size.value, doughGPerSqin: load ?? size.value.doughGPerSqin };
}

function useBatch(batch: DoughBatchOut) {
  usedBatch.value = batch.id;
  const shape = batch.form === "pan"
    ? { lengthIn: batch.lengthIn, widthIn: batch.widthIn }
    : { diameterIn: batch.diameterIn };
  size.value = {
    ...size.value,
    ...shape,
    pizzaCount: batch.ballCount,
    doughGPerSqin: batch.thicknessGPerSqin ?? size.value.doughGPerSqin,
  };
}

function batchText(batch: DoughBatchOut) {
  if (!batch.readyBy) return batch.name;
  const time = new Date(batch.readyBy).toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
  return `${batch.name} · ${i18n.t("pizza.batch.ready-at", { time })}`;
}

watch(() => chosen.value?.recipeId, id => (id ? loadBatches(id) : undefined), { immediate: true });

/** Starts from the `?batch=` batch, else the crust last chosen for this style. */
async function restore() {
  await crusts.load();
  const id = pendingBatch;
  pendingBatch = null;
  const batch = id ? await getBatch(id) : null;
  const fromBatch = batch ? crusts.crustByRecipe(batch.recipeId) : null;
  if (fromBatch && batch) {
    pick(fromBatch.slug);
    useBatch(batch);
    return;
  }
  const slug = remembered.value[props.pizzaStyle.key];
  if (slug && crusts.crustBySlug(slug)) pick(slug);
}

watch(() => props.pizzaStyle.key, () => {
  crust.value = null;
  void restore();
}, { immediate: true });
</script>

<style scoped>
.crust-choice {
  margin-top: 12px;
}

.crust-choice__dough {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 8px;
  margin: 6px 2px 0;
  font-size: 13px;
}

.crust-choice__label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.crust-choice__muted {
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.crust-choice__batch {
  padding: 1px 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 999px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.8);
  background: transparent;
  cursor: pointer;
}

.crust-choice__batch--on {
  border-color: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
}

.crust-choice__link {
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  text-decoration: none;
}
</style>
