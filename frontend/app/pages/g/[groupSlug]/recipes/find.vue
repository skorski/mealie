<template>
  <v-container fluid class="find-page">
    <div class="find-bar">
      <div class="find-bar__top">
        <h1 class="find-bar__title">
          <v-icon :icon="$globals.icons.imageSearch" size="26" />
          {{ $t("recipe-insights.find-title") }}
        </h1>
        <v-text-field
          ref="searchField"
          v-model="searchText"
          :placeholder="$t('recipe-insights.find-search')"
          :prepend-inner-icon="$globals.icons.search"
          :title="$t('recipe-insights.find-search-hint')"
          variant="solo-filled"
          density="compact"
          rounded="lg"
          flat
          clearable
          hide-details
          class="find-bar__search"
          @keydown.esc="($event.target as HTMLInputElement).blur()"
        >
          <template #append-inner>
            <kbd v-if="!searchText" class="find-bar__kbd">/</kbd>
          </template>
        </v-text-field>
        <div class="find-bar__flags">
          <v-chip
            v-for="flag in flagOptions"
            :key="flag.name"
            :prepend-icon="flag.icon"
            :color="filters.flags[flag.name] ? flag.color : undefined"
            :variant="filters.flags[flag.name] ? 'flat' : 'outlined'"
            :title="$t(`recipe-insights.find-flag-${flag.name}-hint`)"
            :aria-pressed="filters.flags[flag.name]"
            size="small"
            class="find-chip"
            @click="toggleFlag(flag.name)"
          >
            {{ $t(`recipe-insights.find-flag-${flag.name}`) }}
            <span v-if="result" class="find-chip__count">{{ result.flags[flag.count] }}</span>
          </v-chip>
          <v-btn
            size="small"
            variant="tonal"
            color="primary"
            rounded="lg"
            :prepend-icon="$globals.icons.diceMultiple"
            :title="$t('recipe-insights.find-surprise-hint')"
            @click="surprise"
          >
            {{ $t("recipe-insights.find-surprise") }}
          </v-btn>
          <v-select
            v-model="sortModel"
            :items="sortOptions"
            :aria-label="$t('recipe-insights.find-sort')"
            density="compact"
            variant="plain"
            hide-details
            class="find-bar__sort"
          />
        </div>
      </div>

      <div class="find-bar__status">
        <span v-if="result">{{ $t("recipe-insights.find-count", { count: result.total }) }}</span>
        <v-chip
          v-for="active in activeValues"
          :key="`${active.facet}:${active.value}`"
          size="x-small"
          color="primary"
          variant="flat"
          closable
          @click:close="toggleValue(active.facet, active.value)"
        >
          {{ active.label }}
        </v-chip>
        <v-btn v-if="hasFilters" size="x-small" variant="text" :prepend-icon="$globals.icons.close" @click="clearFilters">
          {{ $t("recipe-insights.find-clear") }}
        </v-btn>
        <v-progress-linear v-if="loading" indeterminate color="primary" absolute location="bottom" />
      </div>
    </div>

    <div class="find-facets">
      <div v-for="facet in shownFacets" :key="facet.name" class="find-facet">
        <span class="find-facet__label">{{ $t(`recipe-insights.find-facet-${facet.key}`) }}</span>
        <div class="find-facet__chips" :class="{ 'find-facet__chips--open': expanded[facet.key] }">
          <v-chip
            v-for="value in facet.visible"
            :key="value.value"
            :color="value.selected ? 'primary' : undefined"
            :variant="value.selected ? 'flat' : 'tonal'"
            :disabled="!value.selected && value.count === 0"
            :aria-pressed="value.selected"
            size="small"
            class="find-chip"
            :class="{ 'find-chip--empty': value.count === 0 }"
            @click="toggleValue(facet.key, value.value)"
          >
            {{ value.label }}
            <span class="find-chip__count">{{ value.count }}</span>
          </v-chip>
          <v-chip
            v-if="facet.hidden > 0 || expanded[facet.key]"
            size="small"
            variant="text"
            class="find-chip find-chip--more"
            @click="expanded[facet.key] = !expanded[facet.key]"
          >
            {{ expanded[facet.key] ? $t("recipe-insights.find-less") : $t("recipe-insights.find-more", { count: facet.hidden }) }}
          </v-chip>
        </div>
      </div>
    </div>

    <div v-if="!result && loading" class="find-grid">
      <v-skeleton-loader v-for="n in 12" :key="n" type="image, list-item-two-line" class="find-card" />
    </div>
    <v-alert v-else-if="result && !items.length" type="info" variant="tonal" class="mt-4">
      {{ $t("recipe-insights.find-no-match") }}
      <template #append>
        <v-btn v-if="hasFilters" variant="text" @click="clearFilters">
          {{ $t("recipe-insights.find-clear") }}
        </v-btn>
      </template>
    </v-alert>

    <div class="find-grid" :class="{ 'find-grid--stale': loading && !loadingMore }">
      <article v-for="item in items" :key="item.recipeId" class="find-card">
        <NuxtLink :to="recipeLink(item)" class="find-card__image" :aria-label="item.name">
          <img
            v-if="item.image"
            :src="recipeSmallImage(item.recipeId, item.image)"
            :alt="item.name"
            loading="lazy"
            decoding="async"
          >
          <v-icon v-else size="48" color="primary" :icon="$globals.icons.primary" />
          <span v-if="item.passed" class="find-card__passed">{{ $t("recipe-insights.find-passed") }}</span>
        </NuxtLink>
        <div class="find-card__heart">
          <v-defaults-provider :defaults="badgeDefaults">
            <RecipeFavoriteBadge :recipe-id="item.recipeId" show-always />
          </v-defaults-provider>
        </div>
        <div class="find-card__body">
          <NuxtLink :to="recipeLink(item)" class="find-card__name">
            {{ item.name }}
          </NuxtLink>
          <p class="find-card__meta">
            {{ metaLine(item) }}
          </p>
        </div>
        <div class="find-card__plan">
          <v-btn
            size="small"
            variant="tonal"
            color="primary"
            rounded="lg"
            class="find-card__add"
            :prepend-icon="$globals.icons.calendarPlus"
            :loading="planning === item.recipeId"
            :title="$t('recipe-insights.find-plan-hint', { date: dayLabel(nextOpen) })"
            @click="addToPlan(item)"
          >
            {{ $t("recipe-insights.find-plan") }}
          </v-btn>
          <v-menu location="bottom end" :close-on-content-click="true">
            <template #activator="{ props: menuProps }">
              <v-btn
                v-bind="menuProps"
                size="small"
                variant="tonal"
                color="primary"
                rounded="lg"
                class="find-card__pick"
                :icon="$globals.icons.menuDown"
                :aria-label="$t('recipe-insights.find-plan-pick')"
                :title="$t('recipe-insights.find-plan-pick')"
              />
            </template>
            <v-list density="compact" class="find-days">
              <v-list-subheader>{{ $t("recipe-insights.find-plan-pick") }}</v-list-subheader>
              <v-list-item
                v-for="day in days"
                :key="day.date"
                :title="dayLabel(day.date)"
                :subtitle="day.taken ? $t('recipe-insights.find-plan-taken') : undefined"
                :class="{ 'find-days__taken': day.taken }"
                @click="addToPlan(item, day.date)"
              />
            </v-list>
          </v-menu>
        </div>
      </article>
    </div>

    <div v-if="result && result.page < result.totalPages" ref="sentinel" class="d-flex justify-center my-6">
      <v-btn variant="tonal" :loading="loadingMore" @click="loadMore">
        {{ $t("recipe-insights.find-load-more") }}
      </v-btn>
    </div>

    <v-snackbar v-model="snackbar.show" :timeout="6000" location="bottom">
      {{ snackbar.text }}
      <template #actions>
        <v-btn v-if="snackbar.entryId" color="primary" variant="text" :prepend-icon="$globals.icons.undo" @click="undoPlan">
          {{ $t("general.undo") }}
        </v-btn>
      </template>
    </v-snackbar>
  </v-container>
</template>

<script setup lang="ts">
import { useEventListener, useIntersectionObserver, watchDebounced } from "@vueuse/core";
import RecipeFavoriteBadge from "~/components/Domain/Recipe/RecipeFavoriteBadge.vue";
import { useStaticRoutes, useUserApi } from "~/composables/api";
import { useUserSelfRatings } from "~/composables/use-users";
import type { FindFacetValueOut, FindFlagsOut, FindOut, FindRecipeOut, FindSort } from "~/lib/api/types/insights";
import {
  type FindFacet,
  type FindFilters,
  type FindFlag,
  emptyFilters,
  filtersToQuery,
  filtersToRequest,
  isoDate,
  nextOpenDinner,
  queryToFilters,
  upcomingDays,
} from "~/lib/recipe/recipe-find";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const PER_PAGE = 48;
// The heart is a text button on the image, as on the recipe cards.
const badgeDefaults = { VBtn: { variant: "text" } };
const PLAN_DAYS = 14;
const COLLAPSED = 14;
// The API names the facets in snake case, the URL and the request in camel case.
const FACET_KEYS: Record<string, FindFacet> = {
  cuisine: "cuisine",
  family: "family",
  kind: "kind",
  main_ingredient: "mainIngredient",
  source: "source",
};

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const { $globals } = useNuxtApp();
const { recipeSmallImage } = useStaticRoutes();
const { userRatings, refreshUserRatings } = useUserSelfRatings();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("recipe-insights.find-title") });

const filters = ref<FindFilters>(queryToFilters(route.query));
const searchText = ref(filters.value.q);
const result = ref<FindOut | null>(null);
const items = ref<FindRecipeOut[]>([]);
const loading = ref(false);
const loadingMore = ref(false);
const expanded = reactive<Record<string, boolean>>({});
const searchField = ref<{ focus: () => void } | null>(null);
const sentinel = ref<HTMLElement | null>(null);

const flagOptions: { name: FindFlag; count: keyof FindFlagsOut; icon: string; color: string }[] = [
  { name: "liked", count: "liked", icon: $globals.icons.heart, color: "secondary" },
  { name: "untried", count: "untried", icon: $globals.icons.chefHat, color: "primary" },
  { name: "quick", count: "quick", icon: $globals.icons.lightning, color: "primary" },
  { name: "vegetarian", count: "vegetarian", icon: $globals.icons.leaf, color: "success" },
  { name: "includePassed", count: "passed", icon: $globals.icons.eye, color: "primary" },
];

const sortOptions = computed(() =>
  (["best", "newest", "quick", "name", "random"] as FindSort[]).map(value => ({
    value,
    title: i18n.t(`recipe-insights.find-sort-${value}`),
  })),
);

const sortModel = computed({
  get: () => filters.value.sort,
  set: (sort: FindSort) => update({ sort, seed: sort === "random" ? randomSeed() : 0 }),
});

const hasFilters = computed(() => {
  const query = filtersToQuery(filters.value);
  delete query.sort;
  delete query.seed;
  return Object.keys(query).length > 0;
});

// Labels of all facet values, for the meta line of the cards.
const labels = computed(() => {
  const map = new Map<string, string>();
  for (const facet of result.value?.facets ?? []) {
    for (const value of facet.values) {
      map.set(`${facet.name}:${value.value}`, value.label);
    }
  }
  return map;
});

const shownFacets = computed(() =>
  (result.value?.facets ?? []).map((facet) => {
    const key = FACET_KEYS[facet.name] ?? (facet.name as FindFacet);
    let values = facet.values;
    // With a course selected, only the types of that course are useful.
    if (key === "kind" && filters.value.facets.family.length) {
      const families = filters.value.facets.family;
      values = values.filter(v => v.selected || families.includes(v.value.split("/")[0] ?? ""));
    }
    const ordered: FindFacetValueOut[] = [...values.filter(v => v.selected), ...values.filter(v => !v.selected)];
    const limit = Math.max(COLLAPSED, ordered.filter(v => v.selected).length);
    const visible = expanded[key] ? ordered : ordered.slice(0, limit);
    return { name: facet.name, key, visible, hidden: ordered.length - visible.length };
  }).filter(facet => facet.visible.length > 1 || facet.visible.some(v => v.selected)),
);

// The selected values stay visible in the sticky bar, also when the filter rows are scrolled away.
const activeValues = computed(() =>
  Object.entries(FACET_KEYS).flatMap(([name, facet]) =>
    filters.value.facets[facet].map(value => ({ facet, value, label: labels.value.get(`${name}:${value}`) ?? value })),
  ),
);

function randomSeed() {
  return Math.floor(Math.random() * 2 ** 31);
}

function update(change: Partial<FindFilters>, push = true) {
  filters.value = { ...filters.value, ...change };
  const query = filtersToQuery(filters.value);
  if (push) {
    router.push({ query });
  }
  else {
    router.replace({ query });
  }
}

function toggleFlag(flag: FindFlag) {
  update({ flags: { ...filters.value.flags, [flag]: !filters.value.flags[flag] } });
}

function toggleValue(facet: FindFacet, value: string) {
  const current = filters.value.facets[facet];
  const next = current.includes(value) ? current.filter(v => v !== value) : [...current, value];
  update({ facets: { ...filters.value.facets, [facet]: next } });
}

function surprise() {
  update({ sort: "random", seed: randomSeed() });
}

function clearFilters() {
  searchText.value = "";
  update({ ...emptyFilters(), sort: filters.value.sort, seed: filters.value.seed });
}

// Back and forward change the URL; the filters follow it.
watch(
  () => route.query,
  (query) => {
    const next = queryToFilters(query);
    if (JSON.stringify(filtersToQuery(next)) !== JSON.stringify(filtersToQuery(filters.value))) {
      filters.value = next;
      searchText.value = next.q;
    }
  },
);

watchDebounced(searchText, (text) => {
  if ((text ?? "").trim() !== filters.value.q) {
    update({ q: (text ?? "").trim() }, false);
  }
}, { debounce: 250 });

let request = 0;
async function fetchPage(page: number) {
  const id = ++request;
  const { data } = await api.insights.find(filtersToRequest(filters.value, page, PER_PAGE));
  if (id !== request || !data) {
    return;
  }
  result.value = data;
  items.value = page === 1 ? data.items : [...items.value, ...data.items];
}

async function refresh() {
  loading.value = true;
  try {
    await fetchPage(1);
  }
  finally {
    loading.value = false;
  }
}

async function loadMore() {
  if (!result.value || loadingMore.value || loading.value || result.value.page >= result.value.totalPages) {
    return;
  }
  loadingMore.value = true;
  try {
    await fetchPage(result.value.page + 1);
  }
  finally {
    loadingMore.value = false;
  }
}

watchDebounced(() => JSON.stringify(filtersToQuery(filters.value)), refresh, { debounce: 120 });

// A heart change can add or remove a recipe from the liked results.
watch(userRatings, () => {
  if (filters.value.flags.liked) {
    refresh();
  }
}, { deep: true });

useIntersectionObserver(sentinel, ([entry]) => {
  if (entry?.isIntersecting) {
    loadMore();
  }
}, { rootMargin: "600px" });

useEventListener(document, "keydown", (event: KeyboardEvent) => {
  const target = event.target as HTMLElement | null;
  const typing = target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable);
  if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    searchField.value?.focus();
  }
});

function recipeLink(item: FindRecipeOut) {
  return `/g/${groupSlug.value}/r/${item.slug}`;
}

function metaLine(item: FindRecipeOut) {
  const parts: string[] = [];
  const cuisine = labels.value.get(`cuisine:${item.cuisine}`);
  if (item.cuisine && item.cuisine !== "other" && cuisine) {
    parts.push(cuisine);
  }
  if (item.totalMinutes) {
    parts.push(i18n.t("recipe-insights.find-minutes", { count: item.totalMinutes }));
  }
  parts.push(item.sourceName);
  return parts.join(" · ");
}

// Meal plan: the dinners of the next days, and the snackbar with undo.
const today = ref(new Date());
const taken = ref<Map<string, number>>(new Map());
const planning = ref<string | null>(null);
const snackbar = reactive({ show: false, text: "", entryId: null as number | string | null, date: "" });

const takenDates = computed(() => [...taken.value].filter(([, count]) => count > 0).map(([date]) => date));
const days = computed(() => upcomingDays(today.value, PLAN_DAYS, takenDates.value));
const nextOpen = computed(() => nextOpenDinner(today.value, takenDates.value, PLAN_DAYS));

function dayLabel(date: string) {
  const [year, month, day] = date.split("-").map(Number);
  const value = new Date(year!, month! - 1, day!);
  const offset = Math.round((value.getTime() - new Date(today.value.getFullYear(), today.value.getMonth(), today.value.getDate()).getTime()) / 86_400_000);
  const text = value.toLocaleDateString(i18n.locale.value, { weekday: "short", month: "short", day: "numeric" });
  if (offset === 0) {
    return `${i18n.t("recipe-insights.find-today")}, ${text}`;
  }
  if (offset === 1) {
    return `${i18n.t("recipe-insights.find-tomorrow")}, ${text}`;
  }
  return text;
}

function changeTaken(date: string, delta: number) {
  const next = new Map(taken.value);
  next.set(date, Math.max(0, (next.get(date) ?? 0) + delta));
  taken.value = next;
}

async function loadPlan() {
  today.value = new Date();
  const end = new Date(today.value.getFullYear(), today.value.getMonth(), today.value.getDate() + PLAN_DAYS);
  const { data } = await api.mealplans.getAll(1, -1, { start_date: isoDate(today.value), end_date: isoDate(end) });
  const counts = new Map<string, number>();
  for (const entry of data?.items ?? []) {
    if (entry.entryType === "dinner" && entry.date) {
      counts.set(entry.date, (counts.get(entry.date) ?? 0) + 1);
    }
  }
  taken.value = counts;
}

async function addToPlan(item: FindRecipeOut, date?: string) {
  const day = date ?? nextOpen.value;
  planning.value = item.recipeId;
  try {
    const { data } = await api.mealplans.createOne({ date: day, entryType: "dinner", recipeId: item.recipeId });
    if (!data) {
      snackbar.text = i18n.t("recipe-insights.find-plan-failed");
      snackbar.entryId = null;
      snackbar.show = true;
      return;
    }
    changeTaken(day, 1);
    snackbar.text = i18n.t("recipe-insights.find-planned", { name: item.name, date: dayLabel(day) });
    snackbar.entryId = data.id;
    snackbar.date = day;
    snackbar.show = true;
  }
  finally {
    planning.value = null;
  }
}

async function undoPlan() {
  const { entryId, date } = snackbar;
  snackbar.show = false;
  if (entryId === null) {
    return;
  }
  await api.mealplans.deleteOne(String(entryId));
  changeTaken(date, -1);
  snackbar.text = i18n.t("recipe-insights.find-plan-removed");
  snackbar.entryId = null;
  snackbar.show = true;
}

onMounted(() => {
  refresh();
  loadPlan();
  if (!userRatings.value.length) {
    refreshUserRatings();
  }
});
</script>

<style scoped>
.find-page {
  max-width: 1440px;
  padding-top: 0;
}

.find-bar {
  position: sticky;
  top: var(--v-layout-top, 0px);
  z-index: 5;
  margin: 0 -16px;
  padding: 12px 16px 4px;
  background: rgb(var(--v-theme-background));
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.find-bar__top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
}

.find-bar__title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 22px;
  font-weight: 650;
}

.find-bar__search {
  flex: 1 1 240px;
  max-width: 420px;
}

.find-bar__kbd {
  padding: 0 6px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.25);
  border-radius: 4px;
  font-size: 12px;
  opacity: 0.6;
}

.find-bar__flags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.find-bar__sort {
  flex: 0 0 140px;
  font-size: 13px;
}

.find-bar__status {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-top: 6px;
  min-height: 26px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.find-facets {
  display: grid;
  gap: 4px;
  margin: 10px 0 16px;
}

.find-facet {
  display: grid;
  grid-template-columns: 116px minmax(0, 1fr);
  align-items: start;
  gap: 8px;
}

.find-facet__label {
  padding-top: 4px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.find-facet__chips {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 4px;
  scrollbar-width: thin;
}

.find-facet__chips--open {
  flex-wrap: wrap;
  overflow-x: visible;
}

.find-chip {
  flex: 0 0 auto;
}

.find-chip__count {
  margin-left: 6px;
  font-size: 11px;
  opacity: 0.7;
}

.find-chip--empty {
  opacity: 0.45;
}

.find-chip--more {
  font-weight: 600;
}

.find-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 16px;
  transition: opacity 0.15s ease;
}

.find-grid--stale {
  opacity: 0.55;
}

.find-card {
  position: relative;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  background: rgb(var(--v-theme-surface));
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.find-card:hover,
.find-card:focus-within {
  border-color: rgba(var(--v-theme-on-surface), 0.28);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);
}

.find-card__image {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 4 / 3;
  overflow: hidden;
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.find-card__image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.25s ease;
}

.find-card:hover .find-card__image img {
  transform: scale(1.03);
}

.find-card__passed {
  position: absolute;
  top: 8px;
  left: 8px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  background: rgba(0, 0, 0, 0.6);
}

.find-card__heart {
  position: absolute;
  top: 6px;
  right: 6px;
  border-radius: 50%;
  background: rgba(var(--v-theme-surface), 0.85);
}

.find-card__body {
  flex: 1;
  padding: 10px 12px 4px;
}

.find-card__name {
  display: -webkit-box;
  overflow: hidden;
  font-size: 15px;
  font-weight: 650;
  line-height: 1.3;
  color: inherit;
  text-decoration: none;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.find-card__meta {
  margin: 4px 0 0;
  overflow: hidden;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.62);
  white-space: nowrap;
  text-overflow: ellipsis;
}

.find-card__plan {
  display: flex;
  gap: 4px;
  padding: 6px 12px 12px;
}

.find-card__add {
  flex: 1;
}

.find-card__pick {
  min-width: 32px;
}

.find-days {
  max-height: 420px;
  overflow-y: auto;
}

.find-days__taken {
  opacity: 0.65;
}

@media (max-width: 600px) {
  .find-bar {
    margin: 0 -12px;
    padding: 8px 12px 4px;
  }

  .find-bar__title {
    display: none;
  }

  .find-bar__search {
    max-width: none;
  }

  .find-bar__flags {
    flex-wrap: nowrap;
    width: 100%;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .find-bar__flags > * {
    flex: 0 0 auto;
  }

  .find-facet {
    grid-template-columns: minmax(0, 1fr);
    gap: 2px;
  }

  .find-facet__label {
    padding-top: 0;
  }

  .find-grid {
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 10px;
  }

  .find-card__body {
    padding: 8px 10px 2px;
  }

  .find-card__name {
    font-size: 14px;
  }

  .find-card__plan {
    padding: 4px 10px 10px;
  }
}
</style>
