<template>
  <v-container class="blend-page">
    <div class="mb-4">
      <v-btn :to="`/g/${groupSlug}/recipes/blends`" variant="text" rounded="lg" :prepend-icon="$globals.icons.back" class="px-2">
        {{ $t("recipe-insights.blends") }}
      </v-btn>
    </div>

    <v-progress-linear v-if="loading" indeterminate color="primary" rounded class="mb-4" />
    <RecipeBlendView
      v-if="blend?.available"
      :blend="blend"
      :network="network"
      :elevate="elevate"
      :elevate-loading="elevateLoading"
      :group-slug="groupSlug"
      :choices="choices"
      :scale="scale"
      @update:base-grams="baseGrams = $event"
      @update:excluded="excluded = $event"
      @update:choices="setChoices"
      @update:scale="scale = $event"
      @cook="cooking = true"
    />
    <v-alert v-else-if="!loading" type="info" variant="tonal" rounded="lg">
      {{ $t("recipe-insights.no-dishes") }}
    </v-alert>

    <BlendCookMode
      v-if="blend?.available"
      v-model="cooking"
      :dish="dish"
      :group-slug="groupSlug"
      :choices="choices"
      :excluded="excluded"
      :base-grams="baseGrams ?? blend.standardBaseGrams"
    />
  </v-container>
</template>

<script setup lang="ts">
import { watchDebounced } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import BlendCookMode from "~/components/Domain/Recipe/RecipeBlend/BlendCookMode.vue";
import RecipeBlendView from "~/components/Domain/Recipe/RecipeBlend/RecipeBlendView.vue";
import type { BlendOut, ElevateOut, NetworkOut } from "~/lib/api/types/insights";
import type { Choices, RangeScale } from "~/lib/recipe/blend-chart";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const api = useUserApi();
const route = useRoute();
const router = useRouter();
const groupSlug = computed(() => route.params.groupSlug as string);
const dish = computed(() => decodeURIComponent(route.params.dish as string));

function listFrom(value: unknown): string[] {
  const raw = Array.isArray(value) ? value.join(",") : typeof value === "string" ? value : "";
  return raw.split(",").map(item => item.trim()).filter(Boolean);
}

const blend = ref<BlendOut | null>(null);
const network = ref<NetworkOut | null>(null);
const elevate = ref<ElevateOut | null>(null);
const loading = ref(true);
const elevateLoading = ref(false);
const cooking = ref(false);
const baseGrams = ref<number | null>(null);
const excluded = ref<string[]>([]);
const scale = ref<RangeScale>(route.query.scale === "relative" ? "relative" : "log");
const choices = ref<Choices>({ require: listFrom(route.query.must), avoid: listFrom(route.query.skip) });

useSeoMeta({ title: () => dish.value });

function query() {
  return { baseGrams: baseGrams.value, exclude: excluded.value, require: choices.value.require, avoid: choices.value.avoid };
}

let blendRequest = 0;
async function loadBlend() {
  const request = ++blendRequest;
  loading.value = true;
  const { data } = await api.insights.getDishBlend(dish.value, query());
  if (request === blendRequest) {
    blend.value = data;
    loading.value = false;
  }
}

let elevateRequest = 0;
async function loadElevate() {
  const request = ++elevateRequest;
  elevateLoading.value = true;
  const { data } = await api.insights.getDishElevate(dish.value, query());
  if (request === elevateRequest) {
    elevate.value = data;
    elevateLoading.value = false;
  }
}

async function loadNetwork() {
  const { data } = await api.insights.getDishNetwork(dish.value);
  network.value = data;
}

function setChoices(next: Choices) {
  choices.value = next;
}

function syncUrl() {
  const next = { ...route.query } as Record<string, string | undefined>;
  next.must = choices.value.require.length ? choices.value.require.join(",") : undefined;
  next.skip = choices.value.avoid.length ? choices.value.avoid.join(",") : undefined;
  next.scale = scale.value === "relative" ? "relative" : undefined;
  router.replace({ query: Object.fromEntries(Object.entries(next).filter(([, value]) => value !== undefined)) });
}

watch(dish, () => {
  baseGrams.value = null;
  excluded.value = [];
  choices.value = { require: [], avoid: [] };
  network.value = null;
  elevate.value = null;
  loadBlend();
  loadNetwork();
  loadElevate();
});
watch(excluded, () => {
  loadBlend();
  loadElevate();
});
watch(choices, () => {
  syncUrl();
  loadBlend();
}, { deep: true });
watchDebounced(choices, loadElevate, { debounce: 500, deep: true });
watch(scale, syncUrl);
watchDebounced(baseGrams, loadBlend, { debounce: 400 });

onMounted(() => {
  loadBlend();
  loadNetwork();
  loadElevate();
});
</script>

<style scoped>
.blend-page {
  max-width: 1400px;
}
</style>
