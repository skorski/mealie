<template>
  <v-container class="narrow-container">
    <BasePageTitle divider>
      <template #header>
        <v-img width="100%" max-height="150" max-width="150" src="/svgs/data-reports.svg" />
      </template>
      <template #title>
        {{ $t("recipe-insights.blends") }}
      </template>
      {{ $t("recipe-insights.blends-description") }}
    </BasePageTitle>

    <v-text-field
      v-model="search"
      :label="$t('recipe-insights.search-dishes')"
      :prepend-inner-icon="$globals.icons.search"
      variant="outlined"
      density="comfortable"
      clearable
      hide-details
      class="mb-4"
    />

    <v-progress-linear v-if="loading" indeterminate color="primary" />
    <v-alert v-else-if="!dishes.length" type="info" variant="tonal">
      {{ $t("recipe-insights.no-dishes") }}
    </v-alert>

    <section v-for="family in families" :key="family.name" class="mb-6">
      <h3 class="text-h6 text-capitalize mb-2">
        {{ humanize(family.name) }}
      </h3>
      <v-row dense>
        <v-col v-for="dish in family.dishes" :key="dish.dish" cols="12" sm="6" md="4">
          <v-card
            :to="`/g/${groupSlug}/recipes/blends/${encodeURIComponent(dish.dish)}`"
            variant="outlined"
            class="h-100"
          >
            <v-card-title class="text-capitalize text-wrap">
              {{ dish.dish }}
            </v-card-title>
            <v-card-subtitle class="text-capitalize">
              {{ humanize(dish.kind) }}
            </v-card-subtitle>
            <v-card-text class="d-flex flex-wrap ga-2">
              <v-chip size="small" color="primary" variant="tonal">
                {{ $t("recipe-insights.versions-count", { count: dish.recipeCount }) }}
              </v-chip>
              <v-chip v-if="dish.labeledCount" size="small" variant="tonal">
                {{ $t("recipe-insights.labeled-count", { count: dish.labeledCount }) }}
              </v-chip>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>
    </section>
  </v-container>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { BlendDishOut } from "~/lib/api/types/insights";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("recipe-insights.blends") });

const dishes = ref<BlendDishOut[]>([]);
const loading = ref(true);
const search = ref("");

const families = computed(() => {
  const query = (search.value || "").trim().toLowerCase();
  const groups = new Map<string, BlendDishOut[]>();
  for (const dish of dishes.value) {
    if (query && !dish.dish.toLowerCase().includes(query) && !dish.kind.toLowerCase().includes(query)) {
      continue;
    }
    groups.set(dish.family, [...(groups.get(dish.family) ?? []), dish]);
  }
  return [...groups.entries()]
    .map(([name, items]) => ({ name, dishes: items }))
    .sort((a, b) => b.dishes.length - a.dishes.length || a.name.localeCompare(b.name));
});

function humanize(value: string) {
  return value.replace(/-/g, " ");
}

onMounted(async () => {
  const { data } = await api.insights.getDishes();
  dishes.value = data ?? [];
  loading.value = false;
});
</script>
