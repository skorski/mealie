<template>
  <v-container>
    <div class="d-flex align-center flex-wrap ga-2 mb-4">
      <BaseButton :to="`/g/${groupSlug}/recipes/blends`" :icon="$globals.icons.back" secondary>
        {{ $t("recipe-insights.blends") }}
      </BaseButton>
    </div>
    <BasePageTitle divider>
      <template #title>
        <span class="text-capitalize">{{ blend?.dish || dish }}</span>
      </template>
      <span v-if="blend?.available">
        {{ $t("recipe-insights.versions-count", { count: blend.recipes.length }) }}
        <span v-if="blend.baseIngredient"> · {{ $t("recipe-insights.base-ingredient", { base: blendBaseLabel(blend, key => $t(key)) }) }}</span>
      </span>
    </BasePageTitle>

    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4" />
    <RecipeBlendView
      v-if="blend?.available"
      :blend="blend"
      :group-slug="groupSlug"
      @update:base-grams="baseGrams = $event"
      @update:excluded="excluded = $event"
    />
    <v-alert v-else-if="!loading" type="info" variant="tonal">
      {{ $t("recipe-insights.no-dishes") }}
    </v-alert>
  </v-container>
</template>

<script setup lang="ts">
import { watchDebounced } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import RecipeBlendView from "~/components/Domain/Recipe/RecipeBlend/RecipeBlendView.vue";
import type { BlendOut } from "~/lib/api/types/insights";
import { blendBaseLabel } from "~/lib/recipe/blend";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const api = useUserApi();
const route = useRoute();
const groupSlug = computed(() => route.params.groupSlug as string);
const dish = computed(() => decodeURIComponent(route.params.dish as string));

const blend = ref<BlendOut | null>(null);
const loading = ref(true);
const baseGrams = ref<number | null>(null);
const excluded = ref<string[]>([]);

useSeoMeta({ title: () => dish.value });

async function load() {
  loading.value = true;
  const { data } = await api.insights.getDishBlend(dish.value, { baseGrams: baseGrams.value, exclude: excluded.value });
  blend.value = data;
  loading.value = false;
}

watch(dish, () => {
  baseGrams.value = null;
  excluded.value = [];
  load();
});
watch(excluded, load);
watchDebounced(baseGrams, load, { debounce: 400 });
onMounted(load);
</script>
