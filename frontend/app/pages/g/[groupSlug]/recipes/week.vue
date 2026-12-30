<template>
  <v-container class="planner">
    <header class="planner__header">
      <div>
        <div class="planner__overline">
          {{ $t("recipe-insights.week-overline") }}
        </div>
        <h1 class="planner__title">
          {{ $t("recipe-insights.week-title") }}
        </h1>
        <p class="planner__subtitle">
          {{ $t("recipe-insights.week-description") }}
        </p>
      </div>
      <div class="planner__actions">
        <v-btn
          variant="tonal"
          rounded="lg"
          :prepend-icon="$globals.icons.shuffle"
          :loading="loading"
          @click="plan(true)"
        >
          {{ $t("recipe-insights.week-shuffle") }}
        </v-btn>
        <v-btn
          color="primary"
          variant="flat"
          rounded="lg"
          :prepend-icon="$globals.icons.calendarMultiselect"
          :disabled="!result?.nights.length || saving"
          :loading="saving"
          @click="addToMealPlan"
        >
          {{ $t("recipe-insights.week-add") }}
        </v-btn>
      </div>
    </header>

    <div class="planner__layout">
      <aside class="controls">
        <div class="control">
          <div class="control__label">
            {{ $t("recipe-insights.week-nights") }}
          </div>
          <InsightSegmented v-model="nightsText" :options="nightOptions" :label="$t('recipe-insights.week-nights')" />
        </div>
        <div class="control">
          <div class="control__label">
            {{ $t("recipe-insights.week-start") }}
          </div>
          <input v-model="startDate" type="date" class="date-input">
        </div>

        <div class="control">
          <div class="control__label">
            {{ $t("recipe-insights.week-craving") }}
          </div>
          <div class="chips">
            <button v-for="trait in cravings" :key="key(trait)" type="button" class="chip chip--want" @click="remove(cravings, trait)">
              {{ traitLabel(trait) }} <v-icon size="14" :icon="$globals.icons.close" />
            </button>
            <span v-for="trait in profileCravings" :key="`p-${key(trait)}`" class="chip chip--profile" :title="$t('recipe-insights.week-from-discover')">
              {{ traitLabel(trait) }}
            </span>
          </div>
          <v-combobox
            v-model="newCraving"
            :items="suggestions"
            item-title="label"
            :placeholder="$t('recipe-insights.week-add-craving')"
            density="compact"
            variant="outlined"
            rounded="lg"
            hide-details
            class="mt-2"
            @update:model-value="add(cravings, $event); newCraving = null"
          />
        </div>

        <div class="control">
          <div class="control__label">
            {{ $t("recipe-insights.not-this-week") }}
          </div>
          <div class="chips">
            <button v-for="trait in avoid" :key="key(trait)" type="button" class="chip chip--avoid" @click="remove(avoid, trait)">
              {{ traitLabel(trait) }} <v-icon size="14" :icon="$globals.icons.close" />
            </button>
            <span v-for="trait in profileAvoid" :key="`p-${key(trait)}`" class="chip chip--profile chip--profile-avoid" :title="$t('recipe-insights.week-from-discover')">
              {{ traitLabel(trait) }}
            </span>
          </div>
          <v-combobox
            v-model="newAvoid"
            :items="suggestions"
            item-title="label"
            :placeholder="$t('recipe-insights.week-add-avoid')"
            density="compact"
            variant="outlined"
            rounded="lg"
            hide-details
            class="mt-2"
            @update:model-value="add(avoid, $event); newAvoid = null"
          />
        </div>

        <v-switch
          v-model="useProfile"
          color="primary"
          density="compact"
          inset
          hide-details
          :label="$t('recipe-insights.week-use-profile')"
        />
        <NuxtLink :to="`/g/${groupSlug}/recipes/discover`" class="controls__link">
          {{ $t("recipe-insights.week-open-discover") }}
        </NuxtLink>
      </aside>

      <main class="nights">
        <div class="quick">
          <v-autocomplete
            v-model="quickPick"
            v-model:search="quickQuery"
            :items="quickResults"
            item-title="name"
            item-value="id"
            return-object
            no-filter
            hide-no-data
            :loading="quickLoading"
            :placeholder="$t('recipe-insights.week-quick-placeholder')"
            :prepend-inner-icon="$globals.icons.search"
            density="comfortable"
            variant="solo-filled"
            flat
            rounded="lg"
            hide-details
            clearable
            class="quick__search"
            @update:model-value="placeRecipe"
          >
            <template #append-inner>
              <v-btn
                icon
                size="small"
                variant="text"
                :color="quickLiked ? 'secondary' : undefined"
                :aria-pressed="quickLiked"
                :title="$t('recipe-insights.week-quick-liked')"
                :aria-label="$t('recipe-insights.week-quick-liked')"
                @click.stop="quickLiked = !quickLiked"
              >
                <v-icon :icon="quickLiked ? $globals.icons.heart : $globals.icons.heartOutline" />
              </v-btn>
            </template>
            <template #item="{ props: itemProps, item }">
              <v-list-item v-bind="itemProps" :title="item.name">
                <template #prepend>
                  <img :src="recipeSmallImage(item.id ?? '', item.image ?? '')" alt="" class="quick__thumb" loading="lazy">
                </template>
              </v-list-item>
            </template>
          </v-autocomplete>
          <div class="quick__target">
            <span class="quick__label">{{ $t("recipe-insights.week-quick-on") }}</span>
            <select v-model.number="quickNight" class="quick__select" :aria-label="$t('recipe-insights.week-quick-on')">
              <option v-for="option in nightChoices" :key="option.position" :value="option.position">
                {{ option.label }}
              </option>
            </select>
          </div>
        </div>
        <v-progress-linear v-if="loading" indeterminate color="primary" rounded class="mb-3" />
        <v-alert
          v-if="saved"
          type="success"
          variant="tonal"
          rounded="lg"
          class="mb-3"
          closable
          @click:close="saved = false"
        >
          {{ $t("recipe-insights.week-saved") }}
          <NuxtLink to="/household/mealplan/planner/view">{{ $t("recipe-insights.week-open-planner") }}</NuxtLink>
        </v-alert>
        <v-alert v-if="result && !result.nights.length && !loading" type="info" variant="tonal" rounded="lg">
          {{ $t("recipe-insights.week-empty") }}
        </v-alert>

        <article v-for="(night, i) in result?.nights ?? []" :key="night.recipeId" class="night" :class="{ 'night--locked': locked.has(night.recipeId) }">
          <div class="night__date">
            <div class="night__weekday">
              {{ weekday(night.date) }}
            </div>
            <div class="night__day">
              {{ dayOfMonth(night.date) }}
            </div>
          </div>
          <NuxtLink :to="`/g/${groupSlug}/r/${night.slug}`" class="night__image">
            <img :src="recipeSmallImage(night.recipeId, night.image ?? '')" :alt="night.name" loading="lazy">
          </NuxtLink>
          <div class="night__body">
            <NuxtLink :to="`/g/${groupSlug}/r/${night.slug}`" class="night__name">
              {{ night.name }}
            </NuxtLink>
            <div class="night__meta">
              {{ humanize(night.kind) }}<template v-if="night.cuisine !== 'other'">
                · {{ humanize(night.cuisine) }}
              </template>
            </div>
            <div class="reasons">
              <span v-for="(reason, r) in night.reasons" :key="r" class="reason" :class="`reason--${reason.kind}`">
                {{ reasonLabel(reason, i) }}
              </span>
            </div>
            <div class="terms">
              <button
                v-for="term in termsFor(positionOf(night))"
                :key="term"
                type="button"
                class="term"
                :class="{ 'term--miss': !matchedTerms(night).includes(term) }"
                :title="matchedTerms(night).includes(term) ? $t('recipe-insights.week-term-remove') : $t('recipe-insights.week-term-missed')"
                @click="removeTerm(positionOf(night), term)"
              >
                {{ term }} <v-icon size="12" :icon="$globals.icons.close" />
              </button>
              <input
                v-if="termEditing === positionOf(night)"
                v-model="termDraft"
                class="term-input"
                list="night-terms"
                :placeholder="$t('recipe-insights.week-term-placeholder')"
                autofocus
                @keydown.enter.prevent="addTerm(positionOf(night))"
                @keydown.esc="termEditing = null"
                @change="addTerm(positionOf(night))"
                @blur="addTerm(positionOf(night)); termEditing = null"
              >
              <button
                v-else-if="termsFor(positionOf(night)).length < MAX_TERMS"
                type="button"
                class="term term--add"
                @click="termEditing = positionOf(night); termDraft = ''"
              >
                <v-icon size="12" :icon="$globals.icons.createAlt" />
                {{ termsFor(positionOf(night)).length ? $t("recipe-insights.week-term-more") : $t("recipe-insights.week-term-add") }}
              </button>
            </div>
            <div v-if="night.twist" class="twist">
              <v-icon size="16" :icon="$globals.icons.sparkles" class="twist__icon" />
              <div>
                <div class="twist__title">
                  {{ $t("recipe-insights.week-twist", { ingredient: night.twist.ingredient }) }}
                  <span v-if="night.twist.amount" class="twist__amount">{{ night.twist.amount }}</span>
                </div>
                <div class="twist__tip">
                  {{ night.twist.tip }}
                </div>
              </div>
            </div>
          </div>
          <div class="night__actions">
            <v-btn
              icon
              size="small"
              variant="text"
              :color="locked.has(night.recipeId) ? 'primary' : undefined"
              :aria-label="locked.has(night.recipeId) ? $t('recipe-insights.week-unlock') : $t('recipe-insights.week-lock')"
              :title="locked.has(night.recipeId) ? $t('recipe-insights.week-unlock') : $t('recipe-insights.week-lock')"
              @click="toggleLock(night.recipeId)"
            >
              <v-icon :icon="locked.has(night.recipeId) ? $globals.icons.lockOutline : $globals.icons.lockOpen" />
            </v-btn>
            <v-btn
              icon
              size="small"
              variant="text"
              :aria-label="$t('recipe-insights.week-swap')"
              :title="$t('recipe-insights.week-swap')"
              :disabled="loading"
              @click="swap(positionOf(night))"
            >
              <v-icon :icon="$globals.icons.swapHorizontal" />
            </v-btn>
          </div>
        </article>

        <InsightPanel
          v-if="result?.nights.length"
          :title="$t('recipe-insights.week-groceries')"
          :subtitle="$t('recipe-insights.week-groceries-hint')"
          :icon="$globals.icons.cartCheck"
          class="mt-2"
        >
          <div v-if="result.shared.length" class="shared">
            <div v-for="item in result.shared" :key="item.ingredient" class="shared__row">
              <span class="shared__name">{{ item.ingredient }}</span>
              <span class="shared__days">
                <span v-for="n in result.nights.length" :key="n" class="shared__dot" :class="{ 'shared__dot--on': item.nights.includes(n - 1) }" :title="weekday(result.nights[n - 1]?.date ?? '')" />
              </span>
            </div>
          </div>
          <p v-else class="text-medium-emphasis text-body-2">
            {{ $t("recipe-insights.week-no-shared") }}
          </p>
          <div v-if="result.singleUse.length" class="single">
            <span class="single__label">{{ $t("recipe-insights.week-single-use") }}</span>
            {{ result.singleUse.join(", ") }}
          </div>
        </InsightPanel>
      </main>
    </div>
    <datalist id="night-terms">
      <option v-for="term in TERM_SUGGESTIONS" :key="term" :value="term" />
    </datalist>
  </v-container>
</template>

<script setup lang="ts">
import { watchDebounced } from "@vueuse/core";
import { useStaticRoutes, useUserApi } from "~/composables/api";
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import type { DiscoverTraitOut, PlanNightOut, PlanOut, PlanReasonOut, PlanRequest, PlanTraitIn } from "~/lib/api/types/insights";
import type { RecipeSummary } from "~/lib/api/types/recipe";

definePageMeta({
  middleware: ["auth", "group-only"],
});

interface Suggestion extends PlanTraitIn {
  label: string;
}

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const { recipeSmallImage } = useStaticRoutes();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("recipe-insights.week-title") });

function isoDay(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

const nightsText = ref("5");
const nightOptions: SegmentedOption<string>[] = ["3", "4", "5", "6", "7"].map(value => ({ value, label: value }));
const startDate = ref(isoDay(new Date()));
const cravings = ref<PlanTraitIn[]>([]);
const avoid = ref<PlanTraitIn[]>([]);
const useProfile = ref(true);
const traits = ref<DiscoverTraitOut[]>([]);
const newCraving = ref<Suggestion | string | null>(null);
const newAvoid = ref<Suggestion | string | null>(null);

const result = ref<PlanOut | null>(null);
const loading = ref(false);
const saving = ref(false);
const saved = ref(false);
const locked = ref(new Set<string>());
const excluded = ref<string[]>([]);

const MAX_TERMS = 5;
const TERM_SUGGESTIONS = [
  "vegetarian", "vegan", "pizza", "pasta", "salad", "soup", "tacos", "curry", "stir fry", "sandwich", "breakfast",
  "italian", "mexican", "indian", "thai", "chinese", "japanese", "korean", "french", "greek", "mediterranean",
  "chicken", "beef", "pork", "fish", "shrimp", "beans", "tofu", "eggs", "mushroom", "potato", "rice", "noodles",
];
// Search terms for each night, by position from the start date: "vegetarian", "pizza", "italian".
const nightTerms = ref<string[][]>([]);
const termEditing = ref<number | null>(null);
const termDraft = ref("");
// A recipe chosen by the quick search, fixed on its night for the next plan.
const placed = ref(new Map<number, string>());

const quickQuery = ref("");
const quickPick = ref<RecipeSummary | null>(null);
const quickResults = ref<RecipeSummary[]>([]);
const quickLoading = ref(false);
const quickNight = ref(0);
// With "liked" on, the quick search shows only the favorites of the user, also with no search text.
const quickLiked = ref(false);

function key(trait: PlanTraitIn) {
  return `${trait.facet}:${trait.value}`;
}

function humanize(value: string) {
  return value.replace(/-/g, " ");
}

function traitLabel(trait: PlanTraitIn) {
  return trait.facet === "ingredient" ? trait.value : `${humanize(trait.value)} · ${i18n.t(`recipe-insights.week-facet-${trait.facet}`)}`;
}

const suggestions = computed<Suggestion[]>(() => {
  const seen = new Set<string>();
  return traits.value
    .filter(trait => ["main", "kind", "cuisine"].includes(trait.facet))
    .filter(trait => !seen.has(`${trait.facet}:${trait.value}`) && seen.add(`${trait.facet}:${trait.value}`))
    .map(trait => ({ facet: trait.facet, value: trait.value, label: traitLabel({ facet: trait.facet, value: trait.value }) }));
});

const chosenKeys = computed(() => new Set([...cravings.value, ...avoid.value].map(key)));
const profileCravings = computed(() => (result.value?.cravings ?? []).filter(trait => !chosenKeys.value.has(key(trait))));
const profileAvoid = computed(() => (result.value?.avoid ?? []).filter(trait => !chosenKeys.value.has(key(trait))));

function add(list: PlanTraitIn[], value: Suggestion | string | null) {
  if (!value) {
    return;
  }
  const trait = typeof value === "string" ? { facet: "ingredient", value: value.trim().toLowerCase() } : { facet: value.facet, value: value.value };
  if (trait.value && !chosenKeys.value.has(key(trait))) {
    list.push(trait);
  }
}

function remove(list: PlanTraitIn[], trait: PlanTraitIn) {
  const index = list.findIndex(item => key(item) === key(trait));
  if (index >= 0) {
    list.splice(index, 1);
  }
}

function weekday(date: string) {
  return date ? new Date(`${date}T12:00:00`).toLocaleDateString(i18n.locale.value, { weekday: "short" }) : "";
}

function dayOfMonth(date: string) {
  return new Date(`${date}T12:00:00`).getDate();
}

function reasonLabel(reason: PlanReasonOut, index: number) {
  switch (reason.kind) {
    case "liked":
      return i18n.t("recipe-insights.reason-liked", { percent: Math.round((reason.number ?? 0) * 100) });
    case "craving":
      return i18n.t("recipe-insights.reason-craving", { values: reason.values.map(v => humanize(v.split(":", 2)[1] ?? v)).join(", ") });
    case "season":
      return i18n.t("recipe-insights.reason-season", { values: reason.values.join(", ") });
    case "reuse": {
      const others = reason.values.map((name) => {
        const days = result.value?.shared.find(s => s.ingredient === name)?.nights.filter(n => n !== index) ?? [];
        return days.length ? `${name} (${days.map(n => weekday(result.value?.nights[n]?.date ?? "")).join(", ")})` : name;
      });
      return i18n.t("recipe-insights.reason-reuse", { values: others.join(", ") });
    }
    case "night":
      return i18n.t("recipe-insights.reason-night", { values: reason.values.join(", ") });
    case "use-first":
      return i18n.t("recipe-insights.reason-use-first", { value: reason.values[0] ?? "", days: reason.number ?? 0 });
    default:
      return reason.kind;
  }
}

function positionOf(night: PlanNightOut) {
  const start = new Date(`${startDate.value || isoDay(new Date())}T12:00:00`);
  return Math.round((new Date(`${night.date}T12:00:00`).getTime() - start.getTime()) / 86_400_000);
}

const nightChoices = computed(() => {
  const start = new Date(`${startDate.value || isoDay(new Date())}T12:00:00`);
  return Array.from({ length: Number(nightsText.value) }, (_, position) => {
    const date = new Date(start.getTime() + position * 86_400_000);
    const night = result.value?.nights.find(n => positionOf(n) === position);
    const day = date.toLocaleDateString(i18n.locale.value, { weekday: "short", month: "short", day: "numeric" });
    return { position, label: night && locked.value.has(night.recipeId) ? `${day} · ${night.name}` : day };
  });
});

function termsFor(position: number) {
  return nightTerms.value[position] ?? [];
}

function matchedTerms(night: PlanNightOut) {
  return night.reasons.find(reason => reason.kind === "night")?.values ?? [];
}

function setTerms(position: number, terms: string[]) {
  const next = Array.from({ length: Math.max(nightTerms.value.length, position + 1) }, (_, i) => [...termsFor(i)]);
  next[position] = terms;
  nightTerms.value = next;
  // New directions re-pick only this night; every other night stays.
  replan(position, false);
}

function addTerm(position: number) {
  const term = termDraft.value.trim().toLowerCase();
  termDraft.value = "";
  const current = termsFor(position);
  if (term && !current.includes(term) && current.length < MAX_TERMS) {
    setTerms(position, [...current, term]);
  }
}

function removeTerm(position: number, term: string) {
  setTerms(position, termsFor(position).filter(item => item !== term));
}

function slots() {
  const nights = Number(nightsText.value);
  const out: (string | null)[] = Array.from({ length: nights }, () => null);
  for (const night of result.value?.nights ?? []) {
    const position = positionOf(night);
    if (position >= 0 && position < nights && locked.value.has(night.recipeId)) {
      out[position] = night.recipeId;
    }
  }
  for (const [position, recipeId] of placed.value) {
    if (position < nights) {
      out[position] = recipeId;
    }
  }
  return out;
}

let request = 0;
async function plan(reshuffle = false) {
  const id = ++request;
  loading.value = true;
  if (reshuffle) {
    excluded.value = [
      ...new Set([...excluded.value, ...(result.value?.nights ?? []).filter(n => !locked.value.has(n.recipeId)).map(n => n.recipeId)]),
    ];
  }
  const nights = Number(nightsText.value);
  const { data } = await api.insights.plan({
    nights,
    startDate: startDate.value || null,
    cravings: cravings.value,
    avoid: avoid.value,
    useProfile: useProfile.value,
    slots: slots() as PlanRequest["slots"],
    exclude: excluded.value.slice(-200),
    nightTerms: Array.from({ length: nights }, (_, i) => termsFor(i)) as PlanRequest["nightTerms"],
  });
  if (id === request) {
    result.value = data;
    loading.value = false;
  }
}

function toggleLock(recipeId: string) {
  const next = new Set(locked.value);
  if (next.has(recipeId)) {
    next.delete(recipeId);
  }
  else {
    next.add(recipeId);
  }
  locked.value = next;
}

// Re-pick one night and keep every other night where it is. A swap also excludes the current recipe;
// the night's search terms still apply, so the new dinner goes the same direction.
async function replan(position: number, exclude: boolean) {
  const night = result.value?.nights.find(n => positionOf(n) === position);
  const keep = new Set(locked.value);
  result.value?.nights.forEach(other => other !== night && keep.add(other.recipeId));
  const before = locked.value;
  if (night) {
    keep.delete(night.recipeId);
    if (exclude) {
      excluded.value = [...new Set([...excluded.value, night.recipeId])];
    }
  }
  locked.value = keep;
  await plan();
  locked.value = new Set([...before].filter(id => id !== night?.recipeId));
}

function swap(position: number) {
  return replan(position, true);
}

async function placeRecipe(recipe: RecipeSummary | null) {
  if (!recipe?.id) {
    return;
  }
  const position = quickNight.value;
  const current = result.value?.nights.find(n => positionOf(n) === position);
  const keep = new Set(locked.value);
  result.value?.nights.forEach(other => other !== current && keep.add(other.recipeId));
  if (current) {
    keep.delete(current.recipeId);
  }
  const before = new Set([...locked.value].filter(id => id !== current?.recipeId));
  locked.value = keep;
  placed.value = new Map([[position, recipe.id]]);
  try {
    await plan();
  }
  finally {
    placed.value = new Map();
    before.add(recipe.id);
    locked.value = before;
    quickPick.value = null;
    quickQuery.value = "";
    quickResults.value = [];
    // The next pick goes on the next night that is not fixed.
    const free = nightChoices.value.find(choice => choice.position > position && !slots()[choice.position]);
    quickNight.value = free?.position ?? position;
  }
}

let quickRequest = 0;
watchDebounced([quickQuery, quickLiked], async ([query, liked]) => {
  const id = ++quickRequest;
  const text = (query ?? "").trim();
  if ((!liked && text.length < 2) || (text && query === quickPick.value?.name)) {
    quickResults.value = [];
    return;
  }
  quickLoading.value = true;
  let items: RecipeSummary[] = [];
  if (liked) {
    const { data } = await api.insights.find({ liked: true, q: text, perPage: 8 });
    items = (data?.items ?? []).map(r => ({ id: r.recipeId, slug: r.slug, name: r.name, image: r.image }) as RecipeSummary);
  }
  else {
    const { data } = await api.recipes.search({ search: text, page: 1, perPage: 8 });
    items = data?.items ?? [];
  }
  if (id === quickRequest) {
    quickResults.value = items;
    quickLoading.value = false;
  }
}, { debounce: 250 });

async function addToMealPlan() {
  if (!result.value) {
    return;
  }
  saving.value = true;
  try {
    for (const night of result.value.nights) {
      await api.mealplans.createOne({ date: night.date, entryType: "dinner", recipeId: night.recipeId });
    }
    saved.value = true;
  }
  finally {
    saving.value = false;
  }
}

watchDebounced([nightsText, startDate, cravings, avoid, useProfile], () => plan(), { debounce: 350, deep: true });

onMounted(async () => {
  const { data } = await api.insights.getDiscover();
  traits.value = data?.traits ?? [];
  await plan();
});
</script>

<style scoped>
.planner {
  max-width: 1200px;
}

.planner__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.planner__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.planner__title {
  font-size: 32px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.planner__subtitle {
  max-width: 640px;
  margin: 4px 0 0;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.planner__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.quick {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.quick__search {
  flex: 1;
}

.quick__thumb {
  width: 36px;
  height: 36px;
  margin-right: 12px;
  border-radius: 8px;
  object-fit: cover;
}

.quick__target {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.quick__label {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.quick__select {
  height: 40px;
  max-width: 240px;
  padding: 0 10px;
  border-radius: 10px;
  font: inherit;
  font-size: 13px;
  color: inherit;
  background: rgba(var(--v-theme-on-surface), 0.06);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.terms {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
}

.term {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 9px;
  border: 0;
  border-radius: 999px;
  cursor: pointer;
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.12);
}

.term--miss {
  color: rgba(var(--v-theme-on-surface), 0.55);
  background: rgba(var(--v-theme-on-surface), 0.06);
  text-decoration: line-through;
}

.term--add {
  color: rgba(var(--v-theme-on-surface), 0.6);
  background: transparent;
  border: 1px dashed rgba(var(--v-theme-on-surface), 0.2);
}

.term--add:hover {
  color: rgb(var(--v-theme-on-surface));
  border-color: rgba(var(--v-theme-on-surface), 0.4);
}

.term-input {
  height: 24px;
  width: 160px;
  padding: 0 10px;
  border-radius: 999px;
  font: inherit;
  font-size: 12px;
  color: inherit;
  outline: none;
  border: 1px solid rgb(var(--v-theme-primary));
  background: rgb(var(--v-theme-surface));
}

.planner__layout {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.controls {
  position: sticky;
  top: 80px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 20px;
  border-radius: 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  background: rgb(var(--v-theme-surface));
}

.control__label {
  margin-bottom: 8px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.date-input {
  width: 100%;
  height: 36px;
  padding: 0 10px;
  border-radius: 9px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.2);
  color: inherit;
  font: inherit;
  color-scheme: light dark;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chip {
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 14px;
  font-size: 13px;
  text-transform: capitalize;
}

.chip--want {
  color: #1d7a3a;
  background: rgba(52, 199, 89, 0.15);
}

.chip--avoid {
  color: #c4251b;
  background: rgba(255, 59, 48, 0.12);
}

.chip--profile {
  border: 1px dashed rgba(52, 199, 89, 0.6);
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.chip--profile-avoid {
  border-color: rgba(255, 59, 48, 0.5);
}

.controls__link {
  font-size: 13px;
}

.nights {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.night {
  display: grid;
  grid-template-columns: 56px 112px minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
  padding: 14px;
  border-radius: 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background: rgb(var(--v-theme-surface));
  transition: border-color 0.15s ease;
}

.night--locked {
  border-color: rgba(var(--v-theme-primary), 0.55);
}

.night__date {
  padding-top: 6px;
  text-align: center;
}

.night__weekday {
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.night__day {
  font-size: 26px;
  font-weight: 600;
  line-height: 1.1;
  letter-spacing: -0.02em;
}

.night__image {
  display: block;
  width: 112px;
  height: 112px;
  overflow: hidden;
  border-radius: 12px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.night__image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.night__name {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: inherit;
  text-decoration: none;
}

.night__name:hover {
  text-decoration: underline;
}

.night__meta {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.55);
  text-transform: capitalize;
}

.reasons {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.reason {
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 12px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.reason--craving {
  color: #1d7a3a;
  background: rgba(52, 199, 89, 0.13);
}

.reason--reuse {
  color: #0062cc;
  background: rgba(0, 122, 255, 0.1);
}

.reason--use-first {
  color: #b35f00;
  background: rgba(255, 149, 0, 0.14);
}

.reason--season {
  color: #1d7a3a;
}

.twist {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(175, 82, 222, 0.08), rgba(255, 45, 85, 0.05));
}

.twist__icon {
  margin-top: 2px;
  color: #8a2fb5;
}

.twist__title {
  font-size: 13px;
  font-weight: 600;
  text-transform: capitalize;
}

.twist__amount {
  margin-left: 6px;
  font-weight: 400;
  text-transform: none;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.twist__tip {
  font-size: 13px;
  line-height: 1.4;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.night__actions {
  display: flex;
  flex-direction: column;
}

.shared {
  display: flex;
  flex-direction: column;
}

.shared__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.05);
}

.shared__name {
  font-size: 14px;
  text-transform: capitalize;
}

.shared__days {
  display: flex;
  gap: 6px;
}

.shared__dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: rgba(var(--v-theme-on-surface), 0.1);
}

.shared__dot--on {
  background: rgb(var(--v-theme-primary));
}

.single {
  margin-top: 12px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.single__label {
  margin-right: 6px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
}

@media (max-width: 960px) {
  .planner__layout {
    grid-template-columns: 1fr;
  }

  .controls {
    position: static;
  }

  .night {
    grid-template-columns: 44px 80px minmax(0, 1fr);
  }

  .night__image {
    width: 80px;
    height: 80px;
  }

  .night__actions {
    grid-column: 3;
    flex-direction: row;
  }
}
</style>
