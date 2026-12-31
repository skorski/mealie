<template>
  <InsightPanel :title="$t('pizza.batch.recent')" :icon="$globals.icons.clockOutline">
    <p v-if="!recent.length" class="batches__empty">
      {{ $t("pizza.batch.none") }}
    </p>
    <ul v-else class="batches">
      <li v-for="batch in recent" :key="batch.id" class="batches__row">
        <div class="batches__text">
          <span class="batches__name">{{ batch.name }}</span>
          <span v-if="batch.readyBy" class="batches__when">
            {{ $t("pizza.batch.ready-at", { time: when(batch.readyBy) }) }}
          </span>
        </div>
        <div class="batches__actions">
          <v-btn variant="text" size="small" rounded="lg" @click="emit('open', batch)">
            {{ $t("pizza.batch.open") }}
          </v-btn>
          <v-btn variant="text" size="small" rounded="lg" :to="`/g/${groupSlug}/pizza?batch=${batch.id}`">
            {{ $t("pizza.batch.use-in-builder") }}
          </v-btn>
          <v-btn
            icon
            variant="text"
            size="x-small"
            :aria-label="$t('pizza.batch.delete', { name: batch.name })"
            @click="remove(batch.id)"
          >
            <v-icon :icon="$globals.icons.delete" size="16" />
          </v-btn>
        </div>
      </li>
    </ul>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import { useDoughBatches } from "~/composables/use-dough-batches";
import type { DoughBatchOut } from "~/lib/api/types/baking";

const props = defineProps<{
  /** Batches from this recipe, or all of them when null. */
  recipeId: string | null;
  groupSlug: string;
}>();

const emit = defineEmits<{
  open: [batch: DoughBatchOut];
}>();

const LIMIT = 5;
const i18n = useI18n();
const { batches, load, remove } = useDoughBatches();

const recent = computed(() => batches.value.slice(0, LIMIT));

watch(() => props.recipeId, id => load(id), { immediate: true });

function when(iso: string) {
  return new Date(iso).toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}
</script>

<style scoped>
.batches {
  margin: 0;
  padding: 0;
  list-style: none;
}

.batches__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 4px 12px;
  padding: 8px 0;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.batches__row:first-child {
  border-top: 0;
  padding-top: 0;
}

.batches__text {
  display: grid;
  min-width: 0;
}

.batches__name {
  font-size: 14px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.batches__when,
.batches__empty {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.batches__empty {
  margin: 0;
}

.batches__actions {
  display: flex;
  align-items: center;
}
</style>
