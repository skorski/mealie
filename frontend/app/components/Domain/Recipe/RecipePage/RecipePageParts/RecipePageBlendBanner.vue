<template>
  <v-alert
    v-if="blend?.available"
    variant="tonal"
    color="primary"
    density="comfortable"
    class="mb-4 d-print-none"
    :icon="$globals.icons.scaleBalance"
  >
    <div class="d-flex flex-wrap align-center ga-3">
      <div class="flex-grow-1">
        <div class="font-weight-bold">
          {{ $t("recipe-insights.compare-versions", { count: blend.recipes.length, dish: blend.dish }) }}
        </div>
        <div class="text-body-2">
          <template v-if="summary.length">
            <span v-for="(item, i) in summary" :key="item.canonical">
              <span v-if="i">, </span>
              <span class="text-capitalize">{{ item.canonical }}</span>
              {{ formatRange(item.percentMin, item.percentMax) }}
            </span>
            <span v-if="blend.baseIngredient"> · {{ $t("recipe-insights.base-ingredient", { base: blendBaseLabel(blend, key => $t(key)) }) }}</span>
          </template>
          <template v-else>
            {{ $t("recipe-insights.compare-versions-description") }}
          </template>
        </div>
      </div>
      <BaseButton
        :to="`/g/${groupSlug}/recipes/blends/${encodeURIComponent(blend.dish)}`"
        :icon="$globals.icons.scaleBalance"
      >
        {{ $t("recipe-insights.open-blend") }}
      </BaseButton>
    </div>
  </v-alert>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import type { BlendOut } from "~/lib/api/types/insights";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { blendBaseLabel } from "~/lib/recipe/blend";

const props = defineProps<{ recipe: RecipeOut }>();

const api = useUserApi();
const route = useRoute();
const auth = useMealieAuth();
const { isOwnGroup } = useLoggedInState();
const groupSlug = computed(() => route.params.groupSlug as string || auth.user.value?.groupSlug || "");

const blend = ref<BlendOut | null>(null);

const summary = computed(() =>
  (blend.value?.ingredients ?? [])
    .filter(item => !item.isBase && item.tier === "core" && item.percentMin != null && item.percentMax != null)
    .slice(0, 4),
);

function formatRange(min: number | null, max: number | null) {
  const round = (value: number) => (value >= 10 ? Math.round(value) : Math.round(value * 10) / 10);
  if (min == null || max == null) {
    return "";
  }
  return round(min) === round(max) ? `${round(min)}%` : `${round(min)}–${round(max)}%`;
}

async function load(slug: string | undefined) {
  blend.value = null;
  if (!slug || !isOwnGroup.value) {
    return;
  }
  const { data } = await api.insights.getRecipeBlend(slug);
  blend.value = data;
}

watch(() => props.recipe.slug, slug => load(slug), { immediate: true });
</script>
