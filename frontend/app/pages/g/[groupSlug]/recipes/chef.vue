<template>
  <v-container class="chef-page">
    <BasePageTitle divider>
      <template #header>
        <v-icon size="72" :icon="$globals.icons.chefHat" class="chef-page__icon" />
      </template>
      <template #title>
        {{ $t("recipe-insights.chef-title") }}
      </template>
      {{ $t("recipe-insights.chef-page-description") }}
    </BasePageTitle>

    <div class="d-flex flex-wrap align-center ga-3 mb-4">
      <v-text-field
        v-model="search"
        :label="$t('recipe-insights.chef-search')"
        :prepend-inner-icon="$globals.icons.search"
        variant="outlined"
        density="comfortable"
        clearable
        hide-details
        class="chef-page__search"
      />
      <InsightSegmented v-model="category" :options="categoryOptions" :label="$t('recipe-insights.chef-title')" small />
      <span v-if="!loading" class="chef-page__count">{{ $t("recipe-insights.chef-count", { count: filtered.length }) }}</span>
    </div>

    <v-progress-linear v-if="loading" indeterminate color="primary" />
    <v-alert v-else-if="!items.length" type="info" variant="tonal">
      {{ $t("recipe-insights.chef-none") }}
    </v-alert>
    <v-alert v-else-if="!filtered.length" type="info" variant="tonal">
      {{ $t("recipe-insights.chef-no-match") }}
    </v-alert>

    <div class="chef-grid">
      <NuxtLink
        v-for="item in shown"
        :key="item.recipeId"
        :to="`/g/${groupSlug}/r/${item.slug}#chef-elevations`"
        class="chef-tile"
      >
        <div class="chef-tile__image">
          <img v-if="item.image" :src="recipeSmallImage(item.recipeId, item.image)" :alt="item.name" loading="lazy">
          <v-icon v-else size="36" :icon="$globals.icons.chefHat" />
        </div>
        <div class="chef-tile__body">
          <h3 class="chef-tile__name">
            {{ item.name }}
          </h3>
          <p class="chef-tile__summary">
            {{ item.summary }}
          </p>
          <ul class="chef-tile__list">
            <li
              v-for="elevation in item.elevations"
              :key="elevation.category"
              :class="[`chef-tile__item--${elevation.category}`, { 'chef-tile__item--active': category === elevation.category }]"
            >
              <span class="chef-tile__category">{{ $t(`recipe-insights.chef-category-${elevation.category}`) }}</span>
              {{ elevation.title }}
            </li>
          </ul>
        </div>
      </NuxtLink>
    </div>

    <div v-if="shown.length < filtered.length" class="d-flex justify-center my-6">
      <v-btn variant="tonal" @click="limit += PAGE">
        {{ $t("recipe-insights.chef-show-more") }}
      </v-btn>
    </div>
  </v-container>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import { useStaticRoutes, useUserApi } from "~/composables/api";
import type { ChefNotesListItem } from "~/lib/api/types/insights";

definePageMeta({
  middleware: ["auth", "group-only"],
});

type Category = "all" | "texture" | "sauce" | "flavor";
const PAGE = 48;

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const { recipeSmallImage } = useStaticRoutes();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("recipe-insights.chef-title") });

const items = ref<ChefNotesListItem[]>([]);
const loading = ref(true);
const search = ref("");
const category = ref<Category>("all");
const limit = ref(PAGE);

const categoryOptions = computed<SegmentedOption<Category>[]>(() => [
  { value: "all", label: i18n.t("recipe-insights.chef-all") },
  { value: "texture", label: i18n.t("recipe-insights.chef-category-texture") },
  { value: "sauce", label: i18n.t("recipe-insights.chef-category-sauce") },
  { value: "flavor", label: i18n.t("recipe-insights.chef-category-flavor") },
]);

// Search matches the recipe name, the summary and the elevations of the chosen category.
const filtered = computed(() => {
  const words = (search.value || "").toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) {
    return items.value;
  }
  return items.value.filter((item) => {
    const elevations = item.elevations.filter(e => category.value === "all" || e.category === category.value);
    const text = [item.name, item.summary, ...elevations.flatMap(e => [e.title, e.why, ...e.ingredients.map(i => i.name)])]
      .join(" ")
      .toLowerCase();
    return words.every(word => text.includes(word));
  });
});

const shown = computed(() => filtered.value.slice(0, limit.value));

watch([search, category], () => {
  limit.value = PAGE;
});

onMounted(async () => {
  const { data } = await api.insights.getChefNotes();
  items.value = data ?? [];
  loading.value = false;
});
</script>

<style scoped>
.chef-page {
  max-width: 1200px;
  --texture: #a85a00;
  --sauce: #0b62b0;
  --flavor: #2b7a34;
}

.v-theme--dark .chef-page {
  --texture: #ffb45c;
  --sauce: #7cc0ff;
  --flavor: #86d88f;
}

.chef-page__icon {
  opacity: 0.8;
}

.chef-page__search {
  flex: 1 1 260px;
}

.chef-page__count {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.chef-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px;
}

.chef-tile {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: 14px;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  background: rgb(var(--v-theme-surface));
  color: inherit;
  text-decoration: none;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.chef-tile:hover,
.chef-tile:focus-visible {
  border-color: rgba(var(--v-theme-on-surface), 0.28);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06);
}

.chef-tile__image {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 96px;
  height: 96px;
  overflow: hidden;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.chef-tile__image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chef-tile__name {
  font-size: 15px;
  font-weight: 650;
  line-height: 1.3;
}

.chef-tile__summary {
  margin: 4px 0 8px;
  font-size: 13px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.68);
}

.chef-tile__list {
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 13px;
}

.chef-tile__list li {
  padding: 2px 0;
}

.chef-tile__category {
  display: inline-block;
  min-width: 66px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.chef-tile__item--texture .chef-tile__category {
  color: var(--texture);
}

.chef-tile__item--sauce .chef-tile__category {
  color: var(--sauce);
}

.chef-tile__item--flavor .chef-tile__category {
  color: var(--flavor);
}

.chef-tile__item--active {
  font-weight: 600;
}
</style>
