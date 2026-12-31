<template>
  <v-container class="bakes" fluid>
    <header class="bakes__header">
      <div>
        <div class="bakes__overline">
          {{ $t("pizza.overline") }}
        </div>
        <h1 class="bakes__title">
          {{ $t("pizza.bakes.title") }}
        </h1>
        <p class="bakes__subtitle">
          {{ $t("pizza.bakes.description") }}
        </p>
      </div>
      <v-btn color="primary" variant="flat" rounded="lg" :prepend-icon="$globals.icons.createAlt" @click="record(null)">
        {{ $t("pizza.bakes.log-a-bake") }}
      </v-btn>
    </header>

    <nav v-if="subjects.length > 1" class="bakes__filters" :aria-label="$t('pizza.bakes.filter')">
      <button type="button" class="bakes__chip" :class="{ 'bakes__chip--on': !filter }" @click="setFilter(null)">
        {{ $t("pizza.bakes.all") }}
      </button>
      <button
        v-for="subject in subjects"
        :key="subject.key"
        type="button"
        class="bakes__chip"
        :class="{ 'bakes__chip--on': filter === subject.key }"
        @click="setFilter(subject.key)"
      >
        {{ subject.name }} <span class="bakes__count">{{ subject.count }}</span>
      </button>
    </nav>

    <div v-if="selected.length" class="bakes__compare-bar">
      <span>{{ $t("pizza.bakes.selected", { count: selected.length }) }}</span>
      <v-spacer />
      <v-btn variant="text" size="small" rounded="lg" @click="selected = []">
        {{ $t("pizza.bakes.clear") }}
      </v-btn>
      <v-btn
        color="primary"
        :variant="comparing ? 'tonal' : 'flat'"
        size="small"
        rounded="lg"
        :prepend-icon="$globals.icons.compare"
        :disabled="selected.length < 2"
        @click="comparing = !comparing"
      >
        {{ comparing ? $t("pizza.bakes.hide-compare") : $t("pizza.bakes.compare") }}
      </v-btn>
    </div>

    <PizzaBakeCompare v-if="comparing && selectedBakes.length > 1" :bakes="selectedBakes" :name-of="nameOf" class="mb-6" @open="openBake" />

    <v-progress-linear v-if="loading" indeterminate height="2" class="mb-4" />

    <div v-else-if="!bakes.length" class="bakes__empty">
      <v-icon :icon="$globals.icons.timelineText" size="40" />
      <h2>{{ $t("pizza.bakes.empty") }}</h2>
      <p>{{ $t("pizza.bakes.empty-description") }}</p>
    </div>

    <section v-for="day in days" v-else :key="day.day" class="bakes__day">
      <h2 class="bakes__day-title">
        {{ dayText(day.bakes[0]!.bakedAt) }}
      </h2>
      <PizzaBakeRow
        v-for="bake in day.bakes"
        :key="bake.id"
        :bake="bake"
        :name="nameOf(bake)"
        :batch-name="batchNameOf(bake)"
        :summary="summaryOf(bake)"
        :selected="selected.includes(bake.id)"
        :selectable="selected.length < 3"
        @open="openBake(bake)"
        @toggle="toggleSelected(bake.id)"
      />
    </section>

    <v-dialog :model-value="!!openId" max-width="640" :fullscreen="xs" scrollable @update:model-value="v => !v && (openId = null)">
      <PizzaBakeDetail
        v-if="openBakeOut"
        :bake="openBakeOut"
        :name="nameOf(openBakeOut)"
        :batch-name="batchNameOf(openBakeOut)"
        :can-star="openBakeOut.userId === userId"
        @changed="replace"
        @deleted="removed"
        @try="tryChange"
        @close="openId = null"
      />
    </v-dialog>

    <PizzaBakeRecorder v-model="recording" :from="recordFrom" @saved="added" />
  </v-container>
</template>

<script setup lang="ts">
import PizzaBakeCompare from "~/components/Domain/Pizza/PizzaBakeCompare.vue";
import PizzaBakeDetail from "~/components/Domain/Pizza/PizzaBakeDetail.vue";
import PizzaBakeRecorder from "~/components/Domain/Pizza/PizzaBakeRecorder.vue";
import PizzaBakeRow from "~/components/Domain/Pizza/PizzaBakeRow.vue";
import { useDisplay } from "vuetify";
import { useUserApi } from "~/composables/api";
import { useMealieAuth } from "~/composables/use-mealie-auth";
import { fetchBatches, useBakeFormat, useBakeNames } from "~/composables/use-bakes";
import type { BakeLogOut } from "~/lib/api/types/baking";
import { changedFrom, groupByDay } from "~/lib/pizza/bake-compare";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const { xs } = useDisplay();
const { user } = useMealieAuth();
const { dayText, settingText } = useBakeFormat();
const { loadFor, nameOf } = useBakeNames();

useSeoMeta({ title: i18n.t("pizza.bakes.title") });

const userId = computed(() => user.value?.id);
const bakes = ref<BakeLogOut[]>([]);
const batchNames = ref<Record<string, string>>({});
const loading = ref(true);
const selected = ref<string[]>([]);
const comparing = ref(false);
const openId = ref<string | null>(null);
const recording = ref(false);
const recordFrom = ref<BakeLogOut | null>(null);

function subjectKey(bake: BakeLogOut) {
  if (bake.pizzaBuildId) return `build:${bake.pizzaBuildId}`;
  return bake.recipeId ? `recipe:${bake.recipeId}` : "other";
}

const filter = computed(() => {
  const { build, recipe } = route.query;
  if (build) return `build:${build}`;
  return recipe ? `recipe:${recipe}` : null;
});

function setFilter(key: string | null) {
  const [kind, id] = key?.split(":") ?? [];
  router.replace({ query: kind ? { [kind]: id } : {} });
}

const subjects = computed(() => {
  const found = new Map<string, { key: string; name: string; count: number }>();
  for (const bake of bakes.value) {
    const key = subjectKey(bake);
    const entry = found.get(key) ?? { key, name: nameOf(bake) || i18n.t("pizza.bakes.a-bake"), count: 0 };
    entry.count += 1;
    found.set(key, entry);
  }
  return [...found.values()];
});

const shown = computed(() => (filter.value ? bakes.value.filter(b => subjectKey(b) === filter.value) : bakes.value));
const days = computed(() => groupByDay(shown.value));
const selectedBakes = computed(() => selected.value.map(id => bakes.value.find(b => b.id === id)).filter((b): b is BakeLogOut => !!b));
const openBakeOut = computed(() => bakes.value.find(b => b.id === openId.value) ?? null);

function batchNameOf(bake: BakeLogOut) {
  return bake.batchId ? batchNames.value[bake.batchId] ?? null : null;
}

/** The experiment if there is one, otherwise what changed since the bake it started from or the best one. */
function summaryOf(bake: BakeLogOut) {
  if (bake.experiment) return bake.experiment;
  const base = bakes.value.find(b => b.id === bake.basedOnId)
    ?? bakes.value.find(b => b.isBest && subjectKey(b) === subjectKey(bake))
    ?? null;
  const changes = changedFrom(bake, base).slice(0, 3).map(settingText);
  return changes.length ? i18n.t("pizza.bakes.changed", { changes: changes.join(", ") }) : "";
}

function toggleSelected(id: string) {
  selected.value = selected.value.includes(id) ? selected.value.filter(x => x !== id) : [...selected.value, id].slice(-3);
  if (selected.value.length < 2) comparing.value = false;
}

async function loadBatches(list: BakeLogOut[]) {
  const recipeIds = [...new Set(list.filter(b => b.batchId && b.recipeId).map(b => b.recipeId!))];
  const all = (await Promise.all(recipeIds.map(fetchBatches))).flat();
  batchNames.value = Object.fromEntries(all.map(b => [b.id, b.name]));
}

async function load() {
  loading.value = true;
  const { data } = await api.bakes.list();
  bakes.value = data ?? [];
  await Promise.all([loadFor(bakes.value), loadBatches(bakes.value)]);
  loading.value = false;
}

function openBake(bake: BakeLogOut) {
  openId.value = bake.id;
}

function replace(bake: BakeLogOut) {
  bakes.value = bakes.value.map((b) => {
    if (b.id === bake.id) return bake;
    return bake.isBest && b.isBest && subjectKey(b) === subjectKey(bake) ? { ...b, isBest: false } : b;
  });
}

function removed(id: string) {
  openId.value = null;
  bakes.value = bakes.value.filter(b => b.id !== id);
  selected.value = selected.value.filter(x => x !== id);
}

function record(from: BakeLogOut | null) {
  recordFrom.value = from;
  recording.value = true;
}

function tryChange(bake: BakeLogOut) {
  openId.value = null;
  record(bake);
}

async function added(bake: BakeLogOut) {
  bakes.value = [bake, ...bakes.value];
  await Promise.all([loadFor(bakes.value), loadBatches(bakes.value)]);
  openId.value = bake.id;
}

onMounted(load);
</script>

<style scoped>
.bakes {
  max-width: 920px;
  padding-top: 24px;
}

.bakes__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.bakes__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.bakes__title {
  margin: 2px 0 4px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.025em;
}

.bakes__subtitle {
  margin: 0;
  max-width: 560px;
  font-size: 14.5px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.bakes__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 18px;
}

.bakes__chip {
  padding: 5px 12px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 999px;
  background: none;
  color: inherit;
  font: inherit;
  font-size: 13.5px;
  cursor: pointer;
}

.bakes__chip--on {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
}

.bakes__count {
  margin-left: 2px;
  font-size: 12px;
  opacity: 0.6;
}

.bakes__compare-bar {
  position: sticky;
  top: 72px;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  padding: 8px 10px 8px 16px;
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
  box-shadow:
    0 0 0 1px rgba(var(--v-theme-on-surface), 0.1),
    0 8px 24px -16px rgba(0, 0, 0, 0.3);
  font-size: 14px;
}

.bakes__day {
  margin-bottom: 22px;
}

.bakes__day-title {
  margin: 0 0 4px;
  padding: 0 0 6px 44px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.bakes__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 56px 16px;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.bakes__empty h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}
</style>
