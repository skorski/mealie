<template>
  <v-container class="bread" fluid>
    <header class="bread__header">
      <div>
        <div class="bread__overline">
          {{ $t("baking.bread-overline") }}
        </div>
        <h1 class="bread__title">
          {{ $t("baking.bread") }}
        </h1>
        <p class="bread__subtitle">
          {{ $t("baking.bread-description") }}
        </p>
      </div>
      <div class="bread__actions">
        <v-btn
          variant="tonal"
          rounded="lg"
          :prepend-icon="$globals.icons.import"
          :aria-expanded="showSources"
          @click="showSources = !showSources"
        >
          {{ $t("baking.find-breads") }}
        </v-btn>
        <v-btn
          variant="tonal"
          rounded="lg"
          :prepend-icon="$globals.icons.clipboardCheck"
          :aria-expanded="showReview"
          @click="showReview = !showReview"
        >
          {{ $t("baking.review") }}
          <v-badge v-if="reviewCount" :content="reviewCount" color="warning" inline />
        </v-btn>
        <v-menu v-if="canOrganize || isAdmin">
          <template #activator="{ props: menu }">
            <v-btn v-bind="menu" variant="text" rounded="lg" icon :aria-label="$t('baking.more-actions')">
              <v-icon :icon="$globals.icons.dotsVertical" />
            </v-btn>
          </template>
          <v-list density="compact">
            <v-list-item v-if="canOrganize" :prepend-icon="$globals.icons.breadSlice" :title="$t('baking.seed-baker')" @click="seed" />
            <v-list-item v-if="isAdmin" :prepend-icon="$globals.icons.refresh" :title="$t('baking.rescan-library')" @click="rescan" />
          </v-list>
        </v-menu>
      </div>
    </header>

    <v-expand-transition>
      <InsightPanel v-if="showSources" :title="$t('baking.find-breads')" :subtitle="$t('baking.find-breads-description')" :icon="$globals.icons.import" class="mb-5">
        <BakingSources :group-slug="groupSlug" @imported="load" />
      </InsightPanel>
    </v-expand-transition>
    <v-expand-transition>
      <InsightPanel v-if="showReview" :title="$t('baking.review')" :subtitle="$t('baking.review-description')" :icon="$globals.icons.clipboardCheck" class="mb-5">
        <BakingReviewQueue :group-slug="groupSlug" @changed="onReviewChanged" />
      </InsightPanel>
    </v-expand-transition>

    <v-alert v-if="pending" type="info" variant="tonal" density="compact" class="mb-4">
      {{ $t("baking.pending", { count: pending }) }}
      <template #append>
        <v-btn variant="text" size="small" @click="load">
          {{ $t("general.refresh") }}
        </v-btn>
      </template>
    </v-alert>

    <div class="bread__layout">
      <aside v-if="!mobile" class="bread__filters">
        <BakingFilters v-model="filters" :tag-options="tagOptions" :category-options="categoryOptions" />
      </aside>

      <main class="bread__main">
        <div class="bread__toolbar">
          <v-text-field
            v-model="filters.search"
            :prepend-inner-icon="$globals.icons.search"
            :placeholder="$t('baking.search-breads')"
            density="compact"
            variant="outlined"
            hide-details
            clearable
            rounded="lg"
            class="bread__search"
            @click:clear="filters.search = ''"
          />
          <v-btn
            v-if="mobile"
            variant="tonal"
            rounded="lg"
            :prepend-icon="$globals.icons.tune"
            @click="sheet = true"
          >
            {{ $t("baking.filters") }}
            <v-badge v-if="filterCount" :content="filterCount" color="primary" inline />
          </v-btn>
          <v-select
            v-model="sort"
            :items="sortOptions"
            :label="$t('baking.sort')"
            density="compact"
            variant="outlined"
            hide-details
            rounded="lg"
            class="bread__sort"
          />
          <InsightSegmented v-if="!mobile" v-model="view" :options="viewOptions" :label="$t('baking.view')" />
        </div>

        <div class="bread__count">
          {{ $t("baking.bread-count", { shown: filtered.length, total: items.length }) }}
          <span v-if="selected.length" class="bread__selected">
            · {{ $t("baking.compare-count", { count: selected.length }) }}
            <v-btn variant="text" size="x-small" @click="selected = []">{{ $t("baking.clear") }}</v-btn>
          </span>
        </div>

        <v-progress-linear v-if="loading" indeterminate height="2" class="mb-4" />

        <div v-else-if="!items.length" class="bread__empty">
          <v-icon :icon="$globals.icons.breadSlice" size="40" />
          <h2>{{ $t("baking.no-breads") }}</h2>
          <p>{{ $t("baking.no-breads-description") }}</p>
          <div class="bread__empty-actions">
            <v-btn
              v-if="canOrganize"
              color="primary"
              variant="flat"
              rounded="lg"
              :loading="seeding"
              @click="seed"
            >
              {{ $t("baking.seed-baker") }}
            </v-btn>
            <v-btn variant="tonal" rounded="lg" @click="showSources = true">
              {{ $t("baking.find-breads") }}
            </v-btn>
          </div>
        </div>

        <div v-else-if="!filtered.length" class="bread__empty">
          <h2>{{ $t("baking.no-matches") }}</h2>
          <v-btn variant="tonal" rounded="lg" @click="filters = emptyFilters()">
            {{ $t("baking.clear-filters") }}
          </v-btn>
        </div>

        <template v-else-if="view === 'map' && !mobile">
          <InsightPanel :title="$t('baking.map')" :subtitle="$t('baking.map-description')" :icon="$globals.icons.scatterPlot">
            <BakingMap :items="filtered" :group-slug="groupSlug" />
          </InsightPanel>
        </template>

        <div v-else class="bread__shelves">
          <BakingShelf
            v-for="shelf in shelves"
            :key="shelf.shelf"
            :shelf="shelf.shelf"
            :items="shelf.items"
            :group-slug="groupSlug"
            selectable
            :selected-ids="selected.map(s => s.recipe.id)"
            @toggle-compare="toggleCompare"
          />
        </div>
      </main>
    </div>

    <div v-if="selected.length >= 2" class="bread__compare-bar">
      <span>{{ $t("baking.compare-count", { count: selected.length }) }}</span>
      <v-btn color="primary" variant="flat" rounded="lg" :prepend-icon="$globals.icons.compare" @click="compareOpen = true">
        {{ $t("baking.compare") }}
      </v-btn>
    </div>

    <v-dialog v-model="compareOpen" max-width="960" scrollable :fullscreen="mobile">
      <v-card rounded="lg">
        <v-card-title class="d-flex align-center">
          {{ $t("baking.compare") }}
          <v-spacer />
          <v-btn icon variant="text" :aria-label="$t('general.close')" @click="compareOpen = false">
            <v-icon :icon="$globals.icons.close" />
          </v-btn>
        </v-card-title>
        <v-card-text>
          <BakingCompare v-if="compareOpen" :items="selected" :group-slug="groupSlug" />
        </v-card-text>
      </v-card>
    </v-dialog>

    <v-bottom-sheet v-model="sheet" scrollable>
      <v-card rounded="t-xl">
        <v-card-text class="pt-4">
          <BakingFilters v-model="filters" :tag-options="tagOptions" :category-options="categoryOptions" />
        </v-card-text>
        <v-card-actions>
          <v-btn block color="primary" variant="flat" rounded="lg" @click="sheet = false">
            {{ $t("baking.show-breads", { count: filtered.length }) }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-bottom-sheet>
  </v-container>
</template>

<script setup lang="ts">
import { useDisplay } from "vuetify";
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakingCompare from "~/components/Domain/Baking/BakingCompare.vue";
import BakingFilters from "~/components/Domain/Baking/BakingFilters.vue";
import BakingMap from "~/components/Domain/Baking/BakingMap.vue";
import BakingReviewQueue from "~/components/Domain/Baking/BakingReviewQueue.vue";
import BakingShelf from "~/components/Domain/Baking/BakingShelf.vue";
import BakingSources from "~/components/Domain/Baking/BakingSources.vue";
import type { BakingRecipeOut } from "~/lib/api/types/baking";
import {
  activeFilterCount,
  emptyFilters,
  filtersFromQuery,
  filtersToQuery,
  groupByShelf,
  matches,
  sortItems,
  SORTS,
  type BreadFilters,
  type SortKey,
} from "~/lib/baking/filters";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const auth = useMealieAuth();
const route = useRoute();
const router = useRouter();
const display = useDisplay();
const groupSlug = computed(() => route.params.groupSlug as string);
const mobile = computed(() => display.smAndDown.value);
const canOrganize = computed(() => !!auth.user.value?.canOrganize);
const isAdmin = computed(() => !!auth.user.value?.admin);

useSeoMeta({ title: i18n.t("baking.bread") });

const items = ref<BakingRecipeOut[]>([]);
const loading = ref(true);
const pending = ref(0);
const reviewCount = ref(0);
const showSources = ref(false);
const showReview = ref(route.query.review === "1");
const sheet = ref(false);
const compareOpen = ref(false);
const seeding = ref(false);
const selected = ref<BakingRecipeOut[]>([]);

const query = route.query as Record<string, string>;
const filters = ref<BreadFilters>(filtersFromQuery(query));
const sort = ref<SortKey>((SORTS as readonly string[]).includes(query.sort ?? "") ? (query.sort as SortKey) : "name");
type View = "shelves" | "map";
const view = ref<View>(query.view === "map" ? "map" : "shelves");

const { $globals } = useNuxtApp();
const viewOptions = computed<SegmentedOption<View>[]>(() => [
  { value: "shelves", label: i18n.t("baking.shelves"), icon: $globals.icons.bookshelf },
  { value: "map", label: i18n.t("baking.map"), icon: $globals.icons.scatterPlot },
]);

const sortOptions = computed(() => SORTS.map(value => ({ value, title: i18n.t(`baking.sort-${value}`) })));

watch(
  [filters, sort, view],
  () => {
    const next: Record<string, string> = { ...filtersToQuery(filters.value) };
    if (sort.value !== "name") next.sort = sort.value;
    if (view.value !== "shelves") next.view = view.value;
    router.replace({ query: next });
  },
  { deep: true },
);

const filterCount = computed(() => activeFilterCount(filters.value));
const filtered = computed(() => sortItems(items.value.filter(i => matches(i, filters.value)), sort.value));
const shelves = computed(() => groupByShelf(filtered.value));
const tagOptions = computed(() => [...new Set(items.value.flatMap(i => i.recipe.tags))].sort());
const categoryOptions = computed(() => [...new Set(items.value.flatMap(i => i.recipe.categories))].sort());

function toggleCompare(item: BakingRecipeOut) {
  if (selected.value.some(s => s.recipe.id === item.recipe.id)) {
    selected.value = selected.value.filter(s => s.recipe.id !== item.recipe.id);
  }
  else if (selected.value.length < 3) {
    selected.value = [...selected.value, item];
  }
  else {
    alert.info(i18n.t("baking.compare-limit"));
  }
}

async function load() {
  loading.value = true;
  const { data } = await api.baking.getRecipes({ kind: "bread", status: "listed" });
  items.value = data?.items ?? [];
  pending.value = data?.pending ?? 0;
  loading.value = false;
  if (items.value.length < 5) {
    showSources.value = true;
  }
}

async function loadReviewCount() {
  const { data } = await api.baking.getRecipes({ kind: "dough", status: "needs_review", perPage: 1 });
  reviewCount.value = data?.total ?? 0;
}

function onReviewChanged(count: number) {
  reviewCount.value = count;
  load();
}

async function seed() {
  seeding.value = true;
  const { data } = await api.seeders.baking();
  seeding.value = false;
  if (data) {
    alert.success(data.message || i18n.t("baking.seed-done"));
    await load();
  }
}

async function rescan() {
  const { data } = await api.baking.rescan();
  if (data?.started) {
    alert.info(i18n.t("baking.rescan-started"));
  }
}

onMounted(() => {
  load();
  loadReviewCount();
});
</script>

<style scoped>
.bread {
  max-width: 1480px;
  padding-top: 24px;
}

.bread__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.bread__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.bread__title {
  margin: 2px 0 4px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.15;
}

.bread__subtitle {
  max-width: 640px;
  margin: 0;
  font-size: 14.5px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.bread__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.bread__layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}

.bread__filters {
  position: sticky;
  top: 80px;
  max-height: calc(100vh - 100px);
  overflow-y: auto;
  padding-right: 4px;
}

.bread__main {
  min-width: 0;
}

.bread__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.bread__search {
  flex: 1 1 220px;
}

.bread__sort {
  flex: 0 0 180px;
}

.bread__count {
  margin-bottom: 14px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bread__shelves {
  display: grid;
  gap: 28px;
}

.bread__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 56px 16px;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.bread__empty h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.bread__empty p {
  max-width: 420px;
  margin: 0 0 8px;
}

.bread__empty-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.bread__compare-bar {
  position: sticky;
  bottom: 16px;
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  max-width: 420px;
  margin: 16px auto 0;
  padding: 8px 8px 8px 18px;
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.12);
  font-weight: 600;
}

@media (max-width: 960px) {
  .bread__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .bread__title {
    font-size: 26px;
  }

  .bread__sort {
    flex: 1 1 140px;
  }
}
</style>
