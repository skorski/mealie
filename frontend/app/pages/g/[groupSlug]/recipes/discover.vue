<template>
  <v-container class="discover">
    <header class="discover__header">
      <div>
        <h1 class="discover__title">
          {{ $t("recipe-insights.discover") }}
        </h1>
        <p class="discover__subtitle">
          {{ $t("recipe-insights.discover-description") }}
        </p>
      </div>
      <div class="discover__actions">
        <span v-if="sessionLabel" class="discover__since">{{ sessionLabel }}</span>
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.refresh" :disabled="busy" @click="resetDialog = true">
          {{ $t("recipe-insights.new-week") }}
        </v-btn>
        <v-btn color="primary" variant="flat" rounded="lg" :prepend-icon="$globals.icons.calendarWeek" :to="`/g/${groupSlug}/recipes/week`">
          {{ $t("recipe-insights.plan-my-week") }}
        </v-btn>
      </div>
    </header>

    <v-alert
      v-if="staleDays"
      type="info"
      variant="tonal"
      rounded="lg"
      class="mb-4"
      :icon="$globals.icons.calendarWeek"
    >
      <div class="d-flex flex-wrap align-center ga-3">
        <span class="flex-grow-1">{{ $t("recipe-insights.new-week-nudge", { days: staleDays }) }}</span>
        <v-btn size="small" color="primary" variant="flat" rounded="lg" @click="resetDialog = true">
          {{ $t("recipe-insights.new-week") }}
        </v-btn>
      </div>
    </v-alert>

    <BaseDialog
      v-model="resetDialog"
      :title="$t('recipe-insights.new-week')"
      :icon="$globals.icons.refresh"
      color="primary"
      can-confirm
      @confirm="reset"
    >
      <v-card-text>{{ $t("recipe-insights.new-week-confirm") }}</v-card-text>
    </BaseDialog>

    <section class="asks" :aria-label="$t('recipe-insights.asks-title')">
      <div v-for="column in askColumns" :key="column.key" class="ask" :class="`ask--${column.key}`">
        <label class="ask__label" :for="`ask-${column.key}`">
          <v-icon size="16" :icon="$globals.icons[column.icon]" />
          {{ column.title }}
        </label>
        <div class="ask__field">
          <button
            v-for="trait in column.items"
            :key="askKey(trait)"
            type="button"
            class="ask-chip"
            :class="`ask-chip--${column.key}`"
            :aria-label="$t('recipe-insights.asks-remove', { item: askLabel(trait) })"
            :disabled="asksSaving"
            @click="removeAsk(column.key, trait)"
          >
            {{ askLabel(trait) }}
            <v-icon size="13" :icon="$globals.icons.close" />
          </button>
          <v-combobox
            :id="`ask-${column.key}`"
            :model-value="column.items.map(asItem)"
            :items="askItems"
            item-title="label"
            item-value="label"
            return-object
            multiple
            :placeholder="column.items.length ? '' : column.placeholder"
            density="compact"
            variant="plain"
            hide-details
            hide-no-data
            hide-selected
            class="ask__input"
            :disabled="asksSaving"
            @update:model-value="onAskInput(column.key, $event)"
          >
            <template #selection />
          </v-combobox>
        </div>
      </div>
      <p class="asks__note">
        <template v-if="state?.excludedRecipes">
          {{ $t("recipe-insights.asks-excluded", { count: state.excludedRecipes }) }}
        </template>
        <template v-else>
          {{ $t("recipe-insights.asks-hint") }}
        </template>
      </p>
    </section>

    <section class="stage">
      <div class="stage__deck">
        <div class="deck-progress">
          <span>{{ $t("recipe-insights.progress", { percent: Math.round((state?.progress ?? 0) * 100) }) }}</span>
          <span class="deck-progress__counts">
            {{ $t("recipe-insights.swipe-counts", { likes: state?.likes ?? 0, dislikes: state?.dislikes ?? 0, skips: state?.skips ?? 0 }) }}
          </span>
        </div>
        <v-progress-linear
          :model-value="(state?.progress ?? 0) * 100"
          :color="state?.determined ? 'success' : 'primary'"
          height="6"
          rounded
          class="mb-4"
        />

        <div class="card-stack" :class="{ 'card-stack--empty': !card }">
          <div v-if="nextCard" :key="`next-${nextCard.recipeId}`" class="swipe-card swipe-card--next">
            <img :src="imageFor(nextCard)" alt="" class="swipe-card__image">
          </div>
          <div
            v-if="card"
            :key="card.recipeId"
            class="swipe-card"
            :class="{ 'swipe-card--dragging': drag.active }"
            :style="cardStyle"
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
            <img :src="imageFor(card)" :alt="card.name" class="swipe-card__image" draggable="false">
            <div class="swipe-card__shade" />
            <div class="swipe-card__info">
              <div class="swipe-card__tags">
                <span v-if="card.craved" class="swipe-card__craved">{{ $t("recipe-insights.craved") }}</span>
                <span>{{ humanize(card.kind) }}</span>
                <span v-if="card.cuisine !== 'other'">{{ humanize(card.cuisine) }}</span>
                <span v-if="card.mainIngredient !== 'other'">{{ humanize(card.mainIngredient) }}</span>
              </div>
              <div class="swipe-card__name">
                {{ card.name }}
              </div>
              <div class="swipe-card__meta">
                {{ $t("recipe-insights.predicted-like", { percent: Math.round(card.predictedLike * 100) }) }}
                <template v-if="card.learning">
                  · {{ $t("recipe-insights.learning", { trait: traitName(card.learning) }) }}
                </template>
              </div>
            </div>
          </div>
          <v-alert v-if="!card && !loading" type="success" variant="tonal" rounded="lg">
            {{ $t("recipe-insights.no-cards") }}
          </v-alert>
        </div>

        <div class="deck-actions">
          <button type="button" class="round round--no" :disabled="!card || busy" :aria-label="$t('recipe-insights.dislike')" @click="swipe('dislike')">
            <v-icon size="28" :icon="$globals.icons.close" />
          </button>
          <button type="button" class="round round--small" :disabled="!state?.swipes || busy" :aria-label="$t('recipe-insights.undo')" @click="undo">
            <v-icon size="20" :icon="$globals.icons.undo" />
          </button>
          <button type="button" class="round round--small" :disabled="!card || busy" :aria-label="$t('recipe-insights.skip')" @click="swipe('skip')">
            <v-icon size="20" :icon="$globals.icons.forward" />
          </button>
          <button type="button" class="round round--yes" :disabled="!card || busy" :aria-label="$t('recipe-insights.like')" @click="swipe('like')">
            <v-icon size="28" :icon="$globals.icons.heart" />
          </button>
        </div>
        <p class="deck-help">
          {{ $t("recipe-insights.swipe-help") }}
        </p>
      </div>

      <div v-if="matches.length" class="stage__matches">
        <div class="section-title">
          {{ state?.recommendations.length ? (state.determined ? $t("recipe-insights.determined-short") : $t("recipe-insights.recommendations")) : $t("recipe-insights.up-next") }}
        </div>
        <div class="matches">
          <NuxtLink v-for="item in matches" :key="item.recipeId" :to="`/g/${groupSlug}/r/${item.slug}`" class="match">
            <img :src="smallImageFor(item)" :alt="item.name" loading="lazy">
            <div class="match__shade" />
            <div class="match__heart">
              <v-defaults-provider :defaults="{ VBtn: { variant: 'text' } }">
                <RecipeFavoriteBadge :recipe-id="item.recipeId" show-always />
              </v-defaults-provider>
            </div>
            <div class="match__text">
              <div class="match__name">{{ item.name }}</div>
              <div class="match__meta">
                <span v-if="item.craved" class="match__craved">{{ $t("recipe-insights.craved") }}</span>
                {{ Math.round(item.predictedLike * 100) }}% · {{ humanize(item.kind) }}
              </div>
            </div>
          </NuxtLink>
        </div>
      </div>
    </section>

    <section class="week">
      <div class="week__head">
        <h2 class="week__title">
          {{ $t("recipe-insights.this-week") }}
        </h2>
        <span class="week__hint">{{ $t("recipe-insights.this-week-hint") }}</span>
      </div>
      <p v-if="!state?.traits.length && !hasAsks" class="week__empty">
        {{ $t("recipe-insights.profile-empty") }}
      </p>
      <div v-else class="cravings">
        <div v-for="column in cravingColumns" :key="column.key" class="craving-col">
          <div class="section-title">
            {{ column.title }}
          </div>
          <div v-for="trait in column.asked" :key="`asked-${askKey(trait)}`" class="craving craving--asked" :class="`craving--${column.key === 'avoid' ? 'dislikes' : 'likes'}`">
            <div class="craving__name">
              {{ askLabel(trait) }}
              <span class="craving__said">{{ $t("recipe-insights.you-said") }}</span>
            </div>
          </div>
          <div v-if="!column.traits.length && !column.asked.length" class="craving-col__empty">
            {{ $t("recipe-insights.nothing-yet") }}
          </div>
          <div
            v-for="trait in column.traits"
            :key="`${trait.facet}-${trait.parent}-${trait.value}`"
            class="craving"
            :class="[`craving--${column.key === 'avoid' ? 'dislikes' : 'likes'}`, { 'craving--leaning': trait.status === 'learning' }]"
          >
            <div class="craving__name">
              {{ humanize(trait.value) }}
              <span v-if="trait.parent" class="craving__parent">{{ humanize(trait.parent) }}</span>
              <span v-if="trait.status === 'learning'" class="craving__leaning">{{ $t("recipe-insights.leaning") }}</span>
            </div>
            <div class="craving__bar">
              <div class="craving__fill" :style="{ width: `${Math.round(trait.likeProbability * 100)}%` }" />
            </div>
            <div class="craving__percent">
              {{ Math.round(trait.likeProbability * 100) }}%
            </div>
          </div>
        </div>
      </div>
    </section>

    <section v-if="state?.traits.length || state?.rateable.length" class="profile">
      <button type="button" class="profile__toggle" @click="profileOpen = !profileOpen">
        <span>{{ $t("recipe-insights.your-profile") }}</span>
        <v-icon :icon="profileOpen ? $globals.icons.chevronUp : $globals.icons.chevronDown" size="18" />
      </button>
      <div v-if="profileOpen" class="rate-taste">
        <div class="rate-taste__copy">
          <div class="rate-taste__title">
            {{ $t("recipe-insights.rate-taste") }}
          </div>
          <div class="rate-taste__hint">
            {{ $t("recipe-insights.rate-taste-hint") }}
          </div>
        </div>
        <v-autocomplete
          v-model="rateTarget"
          :items="rateItems"
          item-title="label"
          return-object
          :placeholder="$t('recipe-insights.rate-taste-placeholder')"
          density="compact"
          variant="outlined"
          hide-details
          clearable
          class="rate-taste__pick"
        >
          <template #item="{ props: itemProps, item }">
            <v-list-item v-bind="itemProps" :subtitle="item.subtitle" />
          </template>
        </v-autocomplete>
        <TasteRating
          :model-value="rateTarget ? ratingOf(rateTarget) : null"
          :label="$t('recipe-insights.rate-taste')"
          :disabled="!rateTarget || rating"
          show-label
          @update:model-value="value => rateTarget && rate(rateTarget, value)"
        />
      </div>
      <div v-if="profileOpen" class="profile__grid">
        <div v-for="group in traitGroups" :key="group.facet" class="profile__group">
          <div class="section-title">
            {{ $t(`recipe-insights.facet-${group.facet}`) }}
          </div>
          <div v-for="trait in group.visible" :key="`${trait.parent}-${trait.value}`" class="trait-row">
            <div class="trait-name">
              <span v-if="trait.parent" class="text-medium-emphasis">{{ humanize(trait.parent) }} › </span>{{ humanize(trait.value) }}
            </div>
            <v-progress-linear :model-value="trait.likeProbability * 100" :color="statusColor(trait.status)" height="6" rounded />
            <div class="trait-percent">
              {{ Math.round(trait.likeProbability * 100) }}%
            </div>
            <span class="trait-status" :class="`trait-status--${trait.status}`">
              {{ $t(`recipe-insights.status-${trait.status}`) }}
            </span>
            <TasteRating
              small
              :model-value="trait.rating"
              :label="$t('recipe-insights.rate-trait', { name: humanize(trait.value) })"
              :disabled="rating"
              @update:model-value="value => rate(trait, value)"
            />
          </div>
          <v-btn
            v-if="group.traits.length > TRAITS_SHOWN"
            variant="text"
            size="small"
            color="primary"
            class="px-1"
            @click="toggleFacet(group.facet)"
          >
            {{ expanded.includes(group.facet) ? $t("recipe-insights.show-fewer") : $t("recipe-insights.show-all", { count: group.traits.length }) }}
          </v-btn>
        </div>
      </div>
    </section>
  </v-container>
</template>

<script setup lang="ts">
import { useStaticRoutes, useUserApi } from "~/composables/api";
import TasteRating from "~/components/Domain/Recipe/RecipeBlend/TasteRating.vue";
import RecipeFavoriteBadge from "~/components/Domain/Recipe/RecipeFavoriteBadge.vue";
import { useUserSelfRatings } from "~/composables/use-users";
import type { DiscoverAskOptionOut, DiscoverChoice, DiscoverRateableOut, DiscoverStateOut, DiscoverTraitOut, PlanTraitIn } from "~/lib/api/types/insights";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const SWIPE_DISTANCE = 120;
const FACETS = ["main", "kind", "cuisine", "family"];
const CRAVINGS_SHOWN = 6;
const STALE_DAYS = 7;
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
const matches = computed(() =>
  state.value?.recommendations.length ? state.value.recommendations : (state.value?.nextCards.slice(2) ?? []),
);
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
const profileOpen = ref(true);

// A rating is a strong, direct answer: it moves the profile at once, without swipes.
type RateItem = DiscoverRateableOut & { label: string; subtitle: string };
const rating = ref(false);
const rateTarget = ref<RateItem | null>(null);

function rateKey(trait: { facet: string; value: string; parent?: string | null }) {
  return `${trait.facet}:${trait.parent ?? ""}/${trait.value}`;
}

const ratings = computed(() => {
  const out = new Map<string, number>();
  for (const trait of state.value?.traits ?? []) {
    if (trait.rating !== null && trait.rating !== undefined) {
      out.set(rateKey(trait), trait.rating);
    }
  }
  return out;
});

const rateItems = computed<RateItem[]>(() =>
  (state.value?.rateable ?? []).filter(item => item.value !== "other").map(item => ({
    ...item,
    label: item.parent ? `${humanize(item.value)} (${humanize(item.parent)})` : humanize(item.value),
    subtitle: `${i18n.t(`recipe-insights.facet-${item.facet}`)} · ${i18n.t("recipe-insights.rateable-recipes", { count: item.recipes })}`,
  })),
);

function ratingOf(trait: { facet: string; value: string; parent?: string | null }) {
  return ratings.value.get(rateKey(trait)) ?? null;
}

async function rate(trait: { facet: string; value: string; parent?: string | null }, value: number | null) {
  if (rating.value) {
    return;
  }
  rating.value = true;
  try {
    await apply(api.insights.setRating({ facet: trait.facet, value: trait.value, parent: trait.parent ?? null, rating: value }));
  }
  finally {
    rating.value = false;
  }
}

const startedAt = computed(() => (state.value?.sessionStarted ? new Date(state.value.sessionStarted) : null));
const sessionLabel = computed(() =>
  startedAt.value
    ? i18n.t("recipe-insights.week-started", { date: startedAt.value.toLocaleDateString(i18n.locale.value, { weekday: "short", month: "short", day: "numeric" }) })
    : "",
);
const staleDays = computed(() => {
  if (!startedAt.value || !state.value?.swipes) {
    return 0;
  }
  const days = Math.floor((Date.now() - startedAt.value.getTime()) / 86_400_000);
  return days >= STALE_DAYS ? days : 0;
});

// Decided traits first, then the ones the swipes lean toward, so the week shows something early.
function strongest(facets: string[], status: "likes" | "dislikes") {
  const leaning = (trait: DiscoverTraitOut) =>
    trait.status === "learning"
    && trait.swipes >= 2
    && (status === "likes" ? trait.likeProbability >= 0.6 : trait.likeProbability <= 0.35);
  const score = (trait: DiscoverTraitOut) => (status === "likes" ? trait.likeProbability : 1 - trait.likeProbability);
  return (state.value?.traits ?? [])
    .filter(trait => facets.includes(trait.facet) && (trait.status === status || leaning(trait)))
    .sort((a, b) => Number(b.status === status) - Number(a.status === status) || score(b) - score(a))
    .slice(0, CRAVINGS_SHOWN);
}

const askedCravings = computed(() => state.value?.cravings ?? []);
const askedAvoid = computed(() => state.value?.avoid ?? []);
const hasAsks = computed(() => askedCravings.value.length + askedAvoid.value.length > 0);

const cravingColumns = computed(() => [
  {
    key: "ingredients",
    title: i18n.t("recipe-insights.craving-ingredients"),
    asked: askedCravings.value.filter(trait => ["main", "ingredient"].includes(trait.facet)),
    traits: strongest(["main"], "likes"),
  },
  {
    key: "dishes",
    title: i18n.t("recipe-insights.craving-dishes"),
    asked: askedCravings.value.filter(trait => ["kind", "cuisine", "family"].includes(trait.facet)),
    traits: strongest(["kind", "cuisine"], "likes"),
  },
  {
    key: "avoid",
    title: i18n.t("recipe-insights.not-this-week"),
    asked: askedAvoid.value,
    traits: strongest(["main", "kind", "cuisine"], "dislikes"),
  },
]);

// "Anything you're craving?" and "Anything to leave out?" for this week.
type AskKind = "crave" | "avoid";
interface AskItem extends PlanTraitIn {
  label: string;
}

const asksSaving = ref(false);

function askKey(trait: PlanTraitIn) {
  return `${trait.facet}:${trait.value}`;
}

function askLabel(trait: PlanTraitIn) {
  return trait.facet === "ingredient"
    ? trait.value
    : `${humanize(trait.value)} · ${i18n.t(`recipe-insights.week-facet-${trait.facet}`)}`;
}

const askItems = computed<AskItem[]>(() => {
  const chosen = new Set([...askedCravings.value, ...askedAvoid.value].map(askKey));
  return (state.value?.askOptions ?? [])
    .filter((option: DiscoverAskOptionOut) => !chosen.has(askKey(option)))
    .map(option => ({ facet: option.facet, value: option.value, label: askLabel(option) }));
});

const askColumns = computed(() => [
  {
    key: "crave" as AskKind,
    title: i18n.t("recipe-insights.asks-crave"),
    placeholder: i18n.t("recipe-insights.asks-crave-placeholder"),
    icon: "heart",
    items: askedCravings.value,
  },
  {
    key: "avoid" as AskKind,
    title: i18n.t("recipe-insights.asks-avoid"),
    placeholder: i18n.t("recipe-insights.asks-avoid-placeholder"),
    icon: "cancel",
    items: askedAvoid.value,
  },
]);

async function saveAsks(cravings: PlanTraitIn[], avoid: PlanTraitIn[]) {
  asksSaving.value = true;
  try {
    await apply(api.insights.setAsks({ cravings, avoid }));
  }
  finally {
    asksSaving.value = false;
  }
}

function asItem(trait: PlanTraitIn): AskItem {
  return { ...trait, label: askLabel(trait) };
}

// The combobox holds this list plus what was just picked or typed (Enter); only that new entry matters.
function onAskInput(kind: AskKind, values: (AskItem | string)[]) {
  const current = new Set((kind === "crave" ? askedCravings.value : askedAvoid.value).map(askLabel));
  const added = values.find(value => (typeof value === "string" ? value.trim() !== "" : !current.has(value.label)));
  if (added) {
    addAsk(kind, added);
  }
}

function addAsk(kind: AskKind, value: AskItem | string | null) {
  if (!value) {
    return;
  }
  const trait = typeof value === "string"
    ? { facet: "ingredient", value: value.trim().toLowerCase() }
    : { facet: value.facet, value: value.value };
  if (!trait.value) {
    return;
  }
  const others = (list: PlanTraitIn[]) => list.filter(item => askKey(item) !== askKey(trait));
  // Saying you want something removes it from "leave out", and the other way round.
  const cravings = kind === "crave" ? [...others(askedCravings.value), trait] : others(askedCravings.value);
  const avoid = kind === "avoid" ? [...others(askedAvoid.value), trait] : others(askedAvoid.value);
  saveAsks(cravings, avoid);
}

function removeAsk(kind: AskKind, trait: PlanTraitIn) {
  const without = (list: PlanTraitIn[]) => list.filter(item => askKey(item) !== askKey(trait));
  saveAsks(kind === "crave" ? without(askedCravings.value) : askedCravings.value, kind === "avoid" ? without(askedAvoid.value) : askedAvoid.value);
}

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

// A like sets the favorite of the recipe, so the hearts in the app must update after a swipe or an undo.
const { refreshUserRatings } = useUserSelfRatings();

async function swipe(choice: DiscoverChoice) {
  const current = card.value;
  if (!current || busy.value) {
    return;
  }
  busy.value = true;
  leaving.value = choice;
  try {
    await Promise.all([apply(api.insights.swipe(current.recipeId, choice)), sleep(220)]);
    if (choice === "like") {
      refreshUserRatings();
    }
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
    refreshUserRatings();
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
.discover {
  max-width: 1200px;
}

.discover__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.discover__title {
  font-size: 32px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.discover__subtitle {
  max-width: 620px;
  margin: 4px 0 0;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.discover__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.discover__since {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.asks {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}

.ask {
  padding: 10px 14px 6px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  border-radius: 14px;
  background: rgba(var(--v-theme-surface), 1);
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.ask:focus-within {
  border-color: rgba(var(--v-theme-primary), 0.55);
  box-shadow: 0 0 0 3px rgba(var(--v-theme-primary), 0.12);
}

.ask__label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.ask--crave .ask__label .v-icon {
  color: rgb(var(--v-theme-success));
}

.ask--avoid .ask__label .v-icon {
  color: rgb(var(--v-theme-error));
}

.ask__field {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 36px;
}

.ask__input {
  flex: 1 1 140px;
  min-width: 140px;
}

.ask-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px 3px 10px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.4;
  cursor: pointer;
  transition: opacity 0.15s ease;
}

.ask-chip:hover {
  opacity: 0.8;
}

.ask-chip--crave {
  background: rgba(var(--v-theme-success), 0.14);
  color: rgb(var(--v-theme-success));
}

.ask-chip--avoid {
  background: rgba(var(--v-theme-error), 0.12);
  color: rgb(var(--v-theme-error));
  text-decoration: line-through;
  text-decoration-thickness: 1px;
}

.asks__note {
  grid-column: 1 / -1;
  margin: -4px 2px 0;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.swipe-card__craved,
.match__craved {
  background: rgb(var(--v-theme-success)) !important;
  color: #fff;
}

.match__craved {
  display: inline-block;
  margin-right: 4px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 600;
}

.craving.craving--asked {
  grid-template-columns: 1fr;
}

.craving__said {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.65);
}

@media (max-width: 700px) {
  .asks {
    grid-template-columns: 1fr;
  }
}

.stage {
  display: grid;
  grid-template-columns: minmax(320px, 440px) minmax(0, 1fr);
  gap: 32px;
  align-items: start;
}

.deck-progress {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 13px;
  font-weight: 500;
}

.deck-progress__counts {
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.card-stack {
  position: relative;
  aspect-ratio: 4 / 5;
}

.card-stack--empty {
  aspect-ratio: auto;
}

.swipe-card {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: 22px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  box-shadow:
    0 18px 40px rgba(0, 0, 0, 0.18),
    0 2px 6px rgba(0, 0, 0, 0.08);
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
  transform: scale(0.94) translateY(16px);
  opacity: 0.7;
  pointer-events: none;
  box-shadow: none;
}

.swipe-card__image {
  width: 100%;
  height: 100%;
  object-fit: cover;
  pointer-events: none;
}

.swipe-card__shade {
  position: absolute;
  inset: 45% 0 0;
  background: linear-gradient(to bottom, transparent, rgba(0, 0, 0, 0.78));
  pointer-events: none;
}

.swipe-card__info {
  position: absolute;
  inset: auto 0 0;
  padding: 22px;
  color: #fff;
  pointer-events: none;
}

.swipe-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.swipe-card__tags span {
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
  text-transform: capitalize;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(8px);
}

.swipe-card__name {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.01em;
}

.swipe-card__meta {
  margin-top: 6px;
  font-size: 13px;
  opacity: 0.85;
}

.swipe-stamp {
  position: absolute;
  top: 24px;
  z-index: 2;
  padding: 4px 14px;
  border: 4px solid currentColor;
  border-radius: 10px;
  font-size: 1.6rem;
  font-weight: 800;
  text-transform: uppercase;
  pointer-events: none;
  background: rgba(255, 255, 255, 0.9);
}

.swipe-stamp--like {
  left: 20px;
  color: #34c759;
  transform: rotate(-14deg);
}

.swipe-stamp--dislike {
  right: 20px;
  color: #ff3b30;
  transform: rotate(14deg);
}

.deck-actions {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 18px;
  margin-top: 20px;
}

.round {
  border: 0;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: rgb(var(--v-theme-surface));
  box-shadow:
    0 6px 18px rgba(0, 0, 0, 0.12),
    0 0 0 1px rgba(var(--v-theme-on-surface), 0.06);
  transition:
    transform 0.15s ease,
    box-shadow 0.15s ease;
}

.round:not(:disabled):hover {
  transform: scale(1.07);
}

.round:disabled {
  opacity: 0.4;
}

.round--small {
  width: 44px;
  height: 44px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.round--no {
  color: #ff3b30;
}

.round--yes {
  color: #34c759;
}

.deck-help {
  margin: 12px 0 0;
  text-align: center;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.section-title {
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.matches {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  gap: 12px;
}

.match {
  position: relative;
  display: block;
  aspect-ratio: 1;
  overflow: hidden;
  border-radius: 16px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: #fff;
  text-decoration: none;
}

.match__heart {
  position: absolute;
  top: 6px;
  right: 6px;
  z-index: 1;
  border-radius: 50%;
  background: rgba(var(--v-theme-surface), 0.85);
}

.match img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.4s ease;
}

.match:hover img {
  transform: scale(1.05);
}

.match__shade {
  position: absolute;
  inset: 40% 0 0;
  background: linear-gradient(to bottom, transparent, rgba(0, 0, 0, 0.75));
}

.match__text {
  position: absolute;
  inset: auto 0 0;
  padding: 12px;
}

.match__name {
  display: -webkit-box;
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.25;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.match__meta {
  margin-top: 2px;
  font-size: 12px;
  opacity: 0.85;
  text-transform: capitalize;
}

.week {
  margin-top: 40px;
  padding: 24px;
  border-radius: 20px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background:
    radial-gradient(circle at 100% 0%, rgba(var(--v-theme-primary), 0.08), transparent 50%), rgb(var(--v-theme-surface));
}

.week__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 12px;
  margin-bottom: 18px;
}

.week__title {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.week__hint,
.week__empty {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.cravings {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.craving-col__empty {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.45);
}

.craving {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 70px 40px;
  gap: 10px;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.craving__name {
  font-size: 15px;
  font-weight: 500;
  text-transform: capitalize;
}

.craving__parent {
  margin-left: 4px;
  font-size: 12px;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.craving__bar {
  height: 5px;
  border-radius: 3px;
  background: rgba(var(--v-theme-on-surface), 0.08);
}

.craving__fill {
  height: 100%;
  border-radius: 3px;
  background: #34c759;
}

.craving--dislikes .craving__fill {
  background: #ff3b30;
}

.craving--leaning .craving__fill {
  opacity: 0.45;
}

.craving__leaning {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 400;
  text-transform: none;
  color: rgba(var(--v-theme-on-surface), 0.55);
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.craving__percent {
  text-align: right;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.profile {
  margin-top: 20px;
}

.profile__toggle {
  border: 0;
  background: transparent;
  cursor: pointer;
  color: inherit;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 2px;
  font-size: 15px;
  font-weight: 600;
}

.profile__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 24px;
  margin-top: 12px;
}

.rate-taste {
  display: grid;
  grid-template-columns: minmax(180px, 1fr) minmax(220px, 320px) auto;
  gap: 16px;
  align-items: center;
  margin-top: 12px;
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(var(--v-theme-on-surface), 0.035);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.rate-taste__title {
  font-weight: 600;
  font-size: 14px;
}

.rate-taste__hint {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.trait-row {
  display: grid;
  grid-template-columns: minmax(110px, 1fr) 70px 38px 72px auto;
  gap: 10px;
  align-items: center;
  padding: 4px 0;
  font-size: 13px;
}

.trait-name {
  text-transform: capitalize;
}

.trait-percent {
  text-align: right;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.trait-status {
  justify-self: start;
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.trait-status--likes {
  color: #1d7a3a;
  background: rgba(52, 199, 89, 0.14);
}

.trait-status--dislikes {
  color: #c4251b;
  background: rgba(255, 59, 48, 0.12);
}

@media (max-width: 900px) {
  .rate-taste {
    grid-template-columns: 1fr;
  }

  .stage {
    grid-template-columns: 1fr;
  }

  .stage__deck {
    max-width: 440px;
    width: 100%;
    margin: 0 auto;
  }

  .cravings {
    grid-template-columns: 1fr;
  }
}
</style>
