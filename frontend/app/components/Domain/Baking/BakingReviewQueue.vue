<template>
  <div class="review">
    <v-progress-linear v-if="loading" indeterminate height="2" />
    <p v-else-if="!queue.length" class="review__empty">
      <v-icon :icon="$globals.icons.check" size="18" />
      {{ $t("baking.review-empty") }}
    </p>
    <article v-for="entry in queue" :key="entry.recipe.id" class="review__item">
      <header class="review__head">
        <div>
          <NuxtLink :to="`/g/${groupSlug}/r/${entry.recipe.slug}`" class="review__name">
            {{ entry.recipe.name }}
          </NuxtLink>
          <div class="review__kind">
            {{ $t(`baking.kind-${entry.profile.kind}`) }}
          </div>
        </div>
        <v-btn variant="text" size="small" rounded="lg" :loading="busy === `${entry.recipe.slug}:kind`" @click="notDough(entry)">
          {{ $t("baking.not-a-dough") }}
        </v-btn>
      </header>

      <p v-if="entry.profile.reviewReasons.includes('no_flour_weight')" class="review__reason">
        {{ $t("baking.reason-no-flour-weight") }}
      </p>
      <p v-if="entry.profile.reviewReasons.includes('check_totals')" class="review__reason">
        {{ $t("baking.reason-check-totals", { total: Math.round(entry.profile.totalPct ?? 0), hydration: Math.round(entry.profile.hydrationEffective ?? 0) }) }}
      </p>

      <ul class="review__lines">
        <li v-for="line in flagged(entry)" :key="line.referenceId ?? line.position" class="review__line">
          <div class="review__line-name">
            {{ line.displayName }}
            <span class="review__line-why">{{ $t("baking.reason-missing-grams") }}</span>
          </div>
          <div class="review__line-actions">
            <BaseNumberInput
              v-if="line.grams === null"
              :model-value="grams[key(entry, line)] ?? null"
              :min="0"
              hide-controls
              density="compact"
              variant="outlined"
              hide-details
              suffix="g"
              :placeholder="$t('baking.grams')"
              class="review__grams"
              :aria-label="$t('baking.grams-for', { name: line.displayName })"
              @update:model-value="grams[key(entry, line)] = $event ?? undefined"
            />
            <v-btn
              v-if="line.grams === null"
              size="small"
              variant="flat"
              color="primary"
              rounded="lg"
              :disabled="!(grams[key(entry, line)]! > 0)"
              :loading="busy === key(entry, line)"
              @click="fix(entry, line, { grams: grams[key(entry, line)] })"
            >
              {{ $t("general.save") }}
            </v-btn>
            <v-btn size="small" variant="tonal" rounded="lg" :loading="busy === key(entry, line)" @click="fix(entry, line, { stage: 'dough' })">
              {{ $t("baking.stage-dough") }}
            </v-btn>
            <v-btn size="small" variant="tonal" rounded="lg" :loading="busy === key(entry, line)" @click="fix(entry, line, { stage: 'finish' })">
              {{ $t("baking.stage-finish") }}
            </v-btn>
            <v-btn size="small" variant="tonal" rounded="lg" :loading="busy === key(entry, line)" @click="fix(entry, line, { stage: 'not_dough' })">
              {{ $t("baking.stage-not_dough") }}
            </v-btn>
          </div>
        </li>
      </ul>
    </article>
  </div>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { BakingLineOut, BakingRecipeDetailOut, BakingStage } from "~/lib/api/types/baking";
import { COUNTED_STAGES } from "~/lib/baking/workbench";

defineProps<{
  groupSlug: string;
}>();

const emit = defineEmits<{
  (e: "changed", count: number): void;
}>();

const api = useUserApi();
const queue = ref<BakingRecipeDetailOut[]>([]);
const loading = ref(true);
const busy = ref<string | null>(null);
const grams = reactive<Record<string, number | undefined>>({});

function key(entry: BakingRecipeDetailOut, line: BakingLineOut) {
  return `${entry.recipe.slug}:${line.referenceId ?? line.position}`;
}

function flagged(entry: BakingRecipeDetailOut): BakingLineOut[] {
  const missing = new Set(
    entry.profile.reviewReasons.filter(r => r.startsWith("missing_grams:")).map(r => r.slice("missing_grams:".length)),
  );
  return entry.lines.filter(
    l =>
      (COUNTED_STAGES as readonly string[]).includes(l.stage)
      && l.grams === null
      && !!l.referenceId
      && missing.has(l.displayName),
  );
}

async function load() {
  loading.value = true;
  const { data } = await api.baking.getReview();
  queue.value = data ?? [];
  loading.value = false;
  emit("changed", queue.value.length);
}

function replace(updated: BakingRecipeDetailOut) {
  if (updated.profile.status === "needs_review") {
    queue.value = queue.value.map(q => (q.recipe.id === updated.recipe.id ? updated : q));
  }
  else {
    queue.value = queue.value.filter(q => q.recipe.id !== updated.recipe.id);
  }
  emit("changed", queue.value.length);
}

async function fix(entry: BakingRecipeDetailOut, line: BakingLineOut, change: { grams?: number; stage?: BakingStage }) {
  if (!line.referenceId) {
    return;
  }
  busy.value = key(entry, line);
  const { data } = await api.baking.updateOverrides(entry.recipe.slug, { lines: [{ referenceId: line.referenceId, ...change }] });
  busy.value = null;
  if (data) {
    replace(data);
  }
}

async function notDough(entry: BakingRecipeDetailOut) {
  busy.value = `${entry.recipe.slug}:kind`;
  const { data } = await api.baking.updateOverrides(entry.recipe.slug, { kind: "none" });
  busy.value = null;
  if (data) {
    replace(data);
  }
}

onMounted(load);
defineExpose({ load });
</script>

<style scoped>
.review {
  display: grid;
  gap: 12px;
}

.review__empty {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.review__item {
  padding: 14px 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
}

.review__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.review__name {
  font-weight: 600;
  color: inherit;
  text-decoration: none;
}

.review__kind,
.review__reason {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.review__reason {
  margin: 6px 0 0;
}

.review__lines {
  list-style: none;
  padding: 0;
  margin: 10px 0 0;
  display: grid;
  gap: 8px;
}

.review__line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.review__line-name {
  font-size: 13.5px;
  min-width: 160px;
}

.review__line-why {
  display: block;
  font-size: 11.5px;
  color: rgb(var(--v-theme-warning));
}

.review__line-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.review__grams {
  width: 110px;
  flex: none;
}
</style>
