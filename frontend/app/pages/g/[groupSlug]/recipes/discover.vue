<template>
  <v-container>
    <BasePageTitle divider>
      <template #title>
        {{ $t("recipe-insights.discover") }}
      </template>
      {{ $t("recipe-insights.discover-description") }}
    </BasePageTitle>

    <BaseDialog
      v-model="resetDialog"
      :title="$t('recipe-insights.start-over')"
      :icon="$globals.icons.refresh"
      color="warning"
      can-confirm
      @confirm="reset"
    >
      <v-card-text>{{ $t("recipe-insights.start-over-confirm") }}</v-card-text>
    </BaseDialog>

    <v-row>
      <v-col cols="12" md="6" lg="5">
        <div class="d-flex align-center mb-2">
          <div class="text-body-2 flex-grow-1">
            {{ $t("recipe-insights.progress", { percent: Math.round((state?.progress ?? 0) * 100) }) }}
          </div>
          <div class="text-caption text-medium-emphasis">
            {{ $t("recipe-insights.swipe-counts", { likes: state?.likes ?? 0, dislikes: state?.dislikes ?? 0, skips: state?.skips ?? 0 }) }}
          </div>
        </div>
        <v-progress-linear
          :model-value="(state?.progress ?? 0) * 100"
          :color="state?.determined ? 'success' : 'primary'"
          height="8"
          rounded
          class="mb-4"
        />

        <div class="card-stack" :class="{ 'card-stack--empty': !card }">
          <v-card
            v-if="nextCard"
            :key="`next-${nextCard.recipeId}`"
            class="swipe-card swipe-card--next"
            elevation="2"
          >
            <v-img :src="imageFor(nextCard)" height="260" cover class="bg-grey-lighten-2" />
          </v-card>
          <v-card
            v-if="card"
            :key="card.recipeId"
            class="swipe-card"
            :class="{ 'swipe-card--dragging': drag.active }"
            :style="cardStyle"
            elevation="8"
            @pointerdown="startDrag"
            @pointermove="moveDrag"
            @pointerup="endDrag"
            @pointercancel="cancelDrag"
          >
            <div class="swipe-stamp swipe-stamp--like" :style="{ opacity: likeOpacity }">
              {{ $t("recipe-insights.like") }}
            </div>
            <div class="swipe-stamp swipe-stamp--dislike" :style="{ opacity: dislikeOpacity }">
              {{ $t("recipe-insights.dislike") }}
            </div>
            <v-img :src="imageFor(card)" height="260" cover class="bg-grey-lighten-2" draggable="false">
              <template #error>
                <div class="d-flex fill-height align-center justify-center">
                  <v-icon size="64" :icon="$globals.icons.primary" />
                </div>
              </template>
            </v-img>
            <v-card-title class="text-wrap">
              {{ card.name }}
            </v-card-title>
            <v-card-subtitle class="text-capitalize">
              {{ card.dish }}
            </v-card-subtitle>
            <v-card-text>
              <div class="d-flex flex-wrap ga-1 mb-3">
                <v-chip size="small" variant="tonal" class="text-capitalize">
                  {{ humanize(card.family) }} › {{ humanize(card.kind) }}
                </v-chip>
                <v-chip v-if="card.cuisine !== 'other'" size="small" variant="tonal" class="text-capitalize">
                  {{ humanize(card.cuisine) }}
                </v-chip>
                <v-chip v-if="card.mainIngredient !== 'other'" size="small" variant="tonal" class="text-capitalize">
                  {{ humanize(card.mainIngredient) }}
                </v-chip>
              </div>
              <div class="text-body-2">
                {{ $t("recipe-insights.predicted-like", { percent: Math.round(card.predictedLike * 100) }) }}
              </div>
              <div v-if="card.learning" class="text-caption text-medium-emphasis">
                {{ $t("recipe-insights.learning", { trait: traitName(card.learning) }) }}
              </div>
            </v-card-text>
          </v-card>
          <v-alert v-if="!card && !loading" type="success" variant="tonal">
            {{ $t("recipe-insights.no-cards") }}
          </v-alert>
        </div>

        <div class="d-flex justify-center align-center ga-4 mt-4">
          <v-btn
            icon
            size="large"
            color="error"
            variant="tonal"
            :disabled="!card || busy"
            :aria-label="$t('recipe-insights.dislike')"
            @click="swipe('dislike')"
          >
            <v-icon :icon="$globals.icons.thumbDown" />
          </v-btn>
          <v-btn
            variant="text"
            :disabled="!card || busy"
            @click="swipe('skip')"
          >
            {{ $t("recipe-insights.skip") }}
          </v-btn>
          <v-btn
            icon
            size="large"
            color="success"
            variant="tonal"
            :disabled="!card || busy"
            :aria-label="$t('recipe-insights.like')"
            @click="swipe('like')"
          >
            <v-icon :icon="$globals.icons.thumbUp" />
          </v-btn>
        </div>
        <div class="d-flex justify-center ga-2 mt-2">
          <v-btn
            variant="text"
            size="small"
            :prepend-icon="$globals.icons.undo"
            :disabled="!state?.swipes || busy"
            @click="undo"
          >
            {{ $t("recipe-insights.undo") }}
          </v-btn>
          <v-btn
            variant="text"
            size="small"
            :prepend-icon="$globals.icons.refresh"
            :disabled="!state?.swipes || busy"
            @click="resetDialog = true"
          >
            {{ $t("recipe-insights.start-over") }}
          </v-btn>
        </div>
        <p class="text-caption text-center text-medium-emphasis mt-2">
          {{ $t("recipe-insights.swipe-help") }}
        </p>
      </v-col>

      <v-col cols="12" md="6" lg="7">
        <v-alert v-if="state?.determined" type="success" variant="tonal" class="mb-4">
          {{ $t("recipe-insights.determined") }}
        </v-alert>

        <v-card variant="outlined" class="mb-4">
          <v-card-title>{{ $t("recipe-insights.your-profile") }}</v-card-title>
          <v-card-text>
            <p v-if="!state?.traits.length" class="text-medium-emphasis">
              {{ $t("recipe-insights.profile-empty") }}
            </p>
            <div v-for="group in traitGroups" :key="group.facet" class="mb-3">
              <div class="text-overline">
                {{ $t(`recipe-insights.facet-${group.facet}`) }}
              </div>
              <div v-for="trait in group.visible" :key="`${trait.parent}-${trait.value}`" class="trait-row">
                <div class="text-capitalize text-body-2 trait-name">
                  <span v-if="trait.parent" class="text-medium-emphasis">{{ humanize(trait.parent) }} › </span>{{ humanize(trait.value) }}
                </div>
                <v-progress-linear
                  :model-value="trait.likeProbability * 100"
                  :color="statusColor(trait.status)"
                  height="10"
                  rounded
                  class="trait-bar"
                />
                <div class="text-caption text-right trait-percent">
                  {{ Math.round(trait.likeProbability * 100) }}%
                </div>
                <v-chip :color="statusColor(trait.status)" size="x-small" variant="tonal" class="trait-status">
                  {{ $t(`recipe-insights.status-${trait.status}`) }}
                </v-chip>
              </div>
              <v-btn
                v-if="group.traits.length > TRAITS_SHOWN"
                variant="text"
                size="small"
                class="px-0"
                @click="toggleFacet(group.facet)"
              >
                {{ expanded.includes(group.facet) ? $t("recipe-insights.show-fewer") : $t("recipe-insights.show-all", { count: group.traits.length }) }}
              </v-btn>
            </div>
          </v-card-text>
        </v-card>

        <v-card v-if="state?.recommendations.length" variant="outlined">
          <v-card-title>{{ $t("recipe-insights.recommendations") }}</v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col v-for="item in state.recommendations" :key="item.recipeId" cols="6" sm="4">
                <v-card :to="`/g/${groupSlug}/r/${item.slug}`" variant="flat" class="h-100">
                  <v-img :src="smallImageFor(item)" height="110" cover class="bg-grey-lighten-2" />
                  <div class="pa-2">
                    <div class="text-body-2 font-weight-medium recommendation-name">
                      {{ item.name }}
                    </div>
                    <div class="text-caption text-medium-emphasis">
                      {{ Math.round(item.predictedLike * 100) }}% · <span class="text-capitalize">{{ humanize(item.kind) }}</span>
                    </div>
                  </div>
                </v-card>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup lang="ts">
import { useStaticRoutes, useUserApi } from "~/composables/api";
import type { DiscoverChoice, DiscoverStateOut, DiscoverTraitOut } from "~/lib/api/types/insights";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const SWIPE_DISTANCE = 120;
const FACETS = ["family", "kind", "cuisine", "main"];
const TRAITS_SHOWN = 6;
const STATUS_ORDER: Record<string, number> = { likes: 0, dislikes: 1, learning: 2 };

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const { recipeImage, recipeSmallImage } = useStaticRoutes();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("recipe-insights.discover") });

const state = ref<DiscoverStateOut | null>(null);
const loading = ref(true);
const busy = ref(false);
const resetDialog = ref(false);
const leaving = ref<DiscoverChoice | null>(null);
const drag = reactive({ active: false, pointerId: -1, startX: 0, startY: 0, x: 0, y: 0 });

const card = computed(() => state.value?.nextCards[0] ?? null);
const nextCard = computed(() => state.value?.nextCards[1] ?? null);

const cardStyle = computed(() => {
  if (leaving.value === "like") {
    return { transform: "translateX(140%) rotate(24deg)", opacity: 0 };
  }
  if (leaving.value === "dislike") {
    return { transform: "translateX(-140%) rotate(-24deg)", opacity: 0 };
  }
  if (leaving.value === "skip") {
    return { transform: "translateY(60%)", opacity: 0 };
  }
  return { transform: `translate(${drag.x}px, ${drag.y * 0.3}px) rotate(${drag.x / 18}deg)` };
});
const likeOpacity = computed(() => (leaving.value === "like" ? 1 : Math.max(0, Math.min(1, drag.x / SWIPE_DISTANCE))));
const dislikeOpacity = computed(() => (leaving.value === "dislike" ? 1 : Math.max(0, Math.min(1, -drag.x / SWIPE_DISTANCE))));

const expanded = ref<string[]>([]);

function compareTraits(a: DiscoverTraitOut, b: DiscoverTraitOut) {
  const order = (STATUS_ORDER[a.status] ?? 3) - (STATUS_ORDER[b.status] ?? 3);
  if (order) {
    return order;
  }
  if (a.status === "learning") {
    return b.swipes - a.swipes || b.likeProbability - a.likeProbability;
  }
  return a.status === "dislikes" ? a.likeProbability - b.likeProbability : b.likeProbability - a.likeProbability;
}

const traitGroups = computed(() => {
  const traits = state.value?.traits ?? [];
  return FACETS.map((facet) => {
    const sorted = traits.filter(trait => trait.facet === facet).sort(compareTraits);
    return {
      facet,
      traits: sorted,
      visible: expanded.value.includes(facet) ? sorted : sorted.slice(0, TRAITS_SHOWN),
    };
  }).filter(group => group.traits.length);
});

function toggleFacet(facet: string) {
  expanded.value = expanded.value.includes(facet)
    ? expanded.value.filter(item => item !== facet)
    : [...expanded.value, facet];
}

function imageFor(item: { recipeId: string; image?: string | null }) {
  return recipeImage(item.recipeId, item.image ?? "");
}

function smallImageFor(item: { recipeId: string; image?: string | null }) {
  return recipeSmallImage(item.recipeId, item.image ?? "");
}

function humanize(value: string) {
  return value.replace(/-/g, " ");
}

function traitName(trait: string) {
  const value = trait.split(":", 2)[1] ?? trait;
  return humanize(value.replace("/", " › "));
}

function statusColor(status: string) {
  return status === "likes" ? "success" : status === "dislikes" ? "error" : "grey";
}

function sleep(ms: number) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function apply(request: Promise<{ data: DiscoverStateOut | null }>) {
  const { data } = await request;
  if (data) {
    state.value = data;
  }
}

async function swipe(choice: DiscoverChoice) {
  const current = card.value;
  if (!current || busy.value) {
    return;
  }
  busy.value = true;
  leaving.value = choice;
  try {
    await Promise.all([apply(api.insights.swipe(current.recipeId, choice)), sleep(220)]);
  }
  finally {
    leaving.value = null;
    drag.x = 0;
    drag.y = 0;
    busy.value = false;
  }
}

async function undo() {
  if (busy.value) {
    return;
  }
  busy.value = true;
  try {
    await apply(api.insights.undo());
  }
  finally {
    busy.value = false;
  }
}

async function reset() {
  busy.value = true;
  try {
    await apply(api.insights.reset());
  }
  finally {
    busy.value = false;
  }
}

function startDrag(event: PointerEvent) {
  if (busy.value || event.button !== 0) {
    return;
  }
  drag.active = true;
  drag.pointerId = event.pointerId;
  drag.startX = event.clientX;
  drag.startY = event.clientY;
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
}

function moveDrag(event: PointerEvent) {
  if (!drag.active || event.pointerId !== drag.pointerId) {
    return;
  }
  drag.x = event.clientX - drag.startX;
  drag.y = event.clientY - drag.startY;
}

function endDrag(event: PointerEvent) {
  if (!drag.active || event.pointerId !== drag.pointerId) {
    return;
  }
  drag.active = false;
  if (drag.x > SWIPE_DISTANCE) {
    swipe("like");
  }
  else if (drag.x < -SWIPE_DISTANCE) {
    swipe("dislike");
  }
  else {
    drag.x = 0;
    drag.y = 0;
  }
}

function cancelDrag() {
  drag.active = false;
  drag.x = 0;
  drag.y = 0;
}

function onKeydown(event: KeyboardEvent) {
  const target = event.target as HTMLElement | null;
  if (resetDialog.value || target?.closest("input, textarea, [contenteditable='true']")) {
    return;
  }
  const actions: Record<string, () => void> = {
    ArrowLeft: () => swipe("dislike"),
    ArrowRight: () => swipe("like"),
    ArrowDown: () => swipe("skip"),
    Backspace: () => undo(),
  };
  const action = actions[event.key];
  if (action) {
    event.preventDefault();
    action();
  }
}

onMounted(async () => {
  window.addEventListener("keydown", onKeydown);
  await apply(api.insights.getDiscover());
  loading.value = false;
});

onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown));
</script>

<style scoped>
.card-stack {
  position: relative;
  min-height: 470px;
}

.card-stack--empty {
  min-height: 0;
}

.swipe-card {
  position: absolute;
  inset: 0 0 auto 0;
  touch-action: pan-y;
  user-select: none;
  cursor: grab;
  transition:
    transform 0.22s ease,
    opacity 0.22s ease;
}

.swipe-card--dragging {
  cursor: grabbing;
  transition: none;
}

.swipe-card--next {
  transform: scale(0.95) translateY(12px);
  opacity: 0.6;
  pointer-events: none;
}

.swipe-stamp {
  position: absolute;
  top: 24px;
  z-index: 2;
  padding: 4px 14px;
  border: 4px solid currentColor;
  border-radius: 8px;
  font-size: 1.6rem;
  font-weight: 800;
  text-transform: uppercase;
  pointer-events: none;
  background: rgba(255, 255, 255, 0.85);
}

.swipe-stamp--like {
  left: 20px;
  color: rgb(var(--v-theme-success));
  transform: rotate(-14deg);
}

.swipe-stamp--dislike {
  right: 20px;
  color: rgb(var(--v-theme-error));
  transform: rotate(14deg);
}

.trait-row {
  display: grid;
  grid-template-columns: minmax(120px, 34%) 1fr 44px 96px;
  gap: 10px;
  align-items: center;
  padding: 3px 0;
}

.trait-status {
  justify-self: start;
}

.recommendation-name {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
