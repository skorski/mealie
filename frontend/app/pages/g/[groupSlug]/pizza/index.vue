<template>
  <v-container class="pizza" fluid>
    <header class="pizza__header">
      <div>
        <div class="pizza__overline">
          {{ $t("pizza.overline") }}
        </div>
        <h1 class="pizza__title">
          {{ $t("pizza.builder") }}
        </h1>
        <p class="pizza__subtitle">
          {{ $t("pizza.builder-description") }}
        </p>
      </div>
      <div class="pizza__actions">
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.bookshelf" :to="`/g/${groupSlug}/pizza/builds`">
          {{ $t("pizza.builds") }}
        </v-btn>
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.scaleBalance" :to="`/g/${groupSlug}/pizza/dough`">
          {{ $t("pizza.dough-calc.title") }}
        </v-btn>
        <v-btn
          variant="text"
          rounded="lg"
          :prepend-icon="$globals.icons.lockOpen"
          :disabled="!b.lockedCount.value"
          @click="b.unlockAll()"
        >
          {{ $t("pizza.unlock-all") }}
        </v-btn>
        <v-menu v-if="canOrganize">
          <template #activator="{ props: menu }">
            <v-btn v-bind="menu" variant="text" rounded="lg" icon :aria-label="$t('baking.more-actions')">
              <v-icon :icon="$globals.icons.dotsVertical" />
            </v-btn>
          </template>
          <v-list density="compact">
            <v-list-item :prepend-icon="$globals.icons.pizza" :title="$t('pizza.seed')" @click="seed" />
          </v-list>
        </v-menu>
      </div>
    </header>

    <v-progress-linear v-if="!b.loaded.value" indeterminate height="2" class="mb-4" />

    <div v-else-if="!b.components.value.length" class="pizza__empty">
      <v-icon :icon="$globals.icons.pizza" size="40" />
      <h2>{{ $t("pizza.no-data") }}</h2>
      <p>{{ $t("pizza.no-data-description") }}</p>
      <v-btn
        v-if="canOrganize"
        color="primary"
        variant="flat"
        rounded="lg"
        :loading="seeding"
        @click="seed"
      >
        {{ $t("pizza.seed") }}
      </v-btn>
    </div>

    <template v-else>
      <div class="pizza__controls" role="group" :aria-label="$t('pizza.controls')">
        <v-switch
          v-model="b.controls.value.wildcards"
          :label="$t('pizza.show-wildcards')"
          color="primary"
          density="compact"
          hide-details
          inset
        />
        <v-chip-group v-model="chips" multiple column>
          <v-chip value="onHand" filter variant="outlined" rounded="lg">
            {{ $t("pizza.on-hand") }}
          </v-chip>
          <v-chip value="vegetarian" filter variant="outlined" rounded="lg">
            {{ $t("pizza.vegetarian") }}
          </v-chip>
        </v-chip-group>
        <v-autocomplete
          v-model="b.controls.value.excludeFoodIds"
          :items="foodOptions"
          item-title="name"
          item-value="id"
          :label="$t('pizza.exclude')"
          multiple
          chips
          closable-chips
          density="compact"
          variant="outlined"
          hide-details
          rounded="lg"
          class="pizza__exclude"
        />
        <v-progress-circular v-if="b.recommending.value" indeterminate size="18" width="2" class="ml-1" />
      </div>

      <div class="pizza__columns">
        <PizzaSlotCard
          kind="style"
          :title="$t('pizza.slot.style')"
          :icon="$globals.icons.pizza"
          :groups="b.optionGroups('style')"
          :locked="lockedStyle"
          :name-of="styleName"
          :food-of="() => undefined"
          :reason-text="b.reasonText"
          :complete="!!b.locks.value.styleId"
          :hint="styleHint"
          @toggle="id => b.toggle('style', id)"
        />
        <PizzaSlotCard
          kind="sauce"
          :title="$t('pizza.slot.sauce')"
          :icon="$globals.icons.potSteam"
          :groups="b.optionGroups('sauce')"
          :locked="lockedOf([b.locks.value.sauceId])"
          :name-of="componentOptionName"
          :food-of="componentFood"
          :reason-text="b.reasonText"
          :complete="!!b.locks.value.sauceId"
          @toggle="id => b.toggle('sauce', id)"
          @explore="explore"
        />
        <div class="pizza__baked">
          <div class="pizza__baked-title">
            {{ $t("pizza.baked-toppings") }}
          </div>
          <PizzaSlotCard
            kind="cheese"
            :title="$t('pizza.slot.cheese')"
            :icon="$globals.icons.cheese"
            :groups="b.optionGroups('cheese')"
            :locked="lockedOf([b.locks.value.cheeseId])"
            :name-of="componentOptionName"
            :food-of="componentFood"
            :reason-text="b.reasonText"
            :no-cheese="b.locks.value.noCheese"
            :complete="!!b.locks.value.cheeseId || b.locks.value.noCheese"
            @toggle="id => b.toggle('cheese', id)"
            @toggle-none="b.toggleNoCheese()"
            @explore="explore"
          />
          <PizzaSlotCard
            v-if="!b.locks.value.noCheese"
            kind="accent"
            :title="$t('pizza.slot.accent')"
            :icon="$globals.icons.cheese"
            :groups="b.optionGroups('accent')"
            :locked="lockedOf([b.locks.value.accentId])"
            :name-of="componentOptionName"
            :food-of="componentFood"
            :reason-text="b.reasonText"
            :no-accent="b.locks.value.noAccent"
            :placement="b.accentPlacement.value"
            :complete="!!b.locks.value.accentId || b.locks.value.noAccent"
            :hint="$t('pizza.accent-hint')"
            @toggle="id => b.toggle('accent', id)"
            @toggle-none="b.toggleNoAccent()"
            @placement="p => b.setPlacement(p)"
            @explore="explore"
          />
          <PizzaSlotCard
            kind="topping"
            :title="$t('pizza.slot.topping')"
            :icon="$globals.icons.foods"
            :groups="b.optionGroups('topping')"
            :locked="lockedOf(b.locks.value.toppingIds)"
            :name-of="componentOptionName"
            :food-of="componentFood"
            :reason-text="b.reasonText"
            :complete="b.locks.value.toppingIds.length >= b.maxToppings.value"
            :hint="$t('pizza.toppings-locked', { count: b.locks.value.toppingIds.length, max: b.maxToppings.value })"
            @toggle="id => b.toggle('topping', id)"
            @explore="explore"
          />
        </div>
        <PizzaSlotCard
          kind="finish"
          :title="$t('pizza.slot.finish')"
          :icon="$globals.icons.sparkles"
          :groups="b.optionGroups('finish')"
          :locked="lockedOf([b.locks.value.finishId])"
          :name-of="componentOptionName"
          :food-of="componentFood"
          :reason-text="b.reasonText"
          :complete="!!b.locks.value.finishId"
          @toggle="id => b.toggle('finish', id)"
          @explore="explore"
        />
      </div>

      <section class="pizza__section">
        <div class="pizza__section-head">
          <div>
            <h2 class="pizza__section-title">
              {{ b.lockedCount.value ? $t("pizza.complete-my-pizza") : $t("pizza.surprise-me") }}
            </h2>
            <p class="pizza__section-sub">
              {{ b.lockedCount.value ? $t("pizza.complete-description") : $t("pizza.surprise-description") }}
            </p>
          </div>
          <div v-if="rec" class="pizza__section-meta">
            {{ $t(rec.shortlisted ? "pizza.shortlisted" : "pizza.candidates", { count: rec.candidates.toLocaleString() }) }}
          </div>
        </div>
        <v-alert v-if="rec?.emptyReason" type="info" variant="tonal" class="mb-0">
          <strong>{{ $t("pizza.no-suggestions") }}.</strong> {{ b.reasonText(rec.emptyReason) }}
        </v-alert>
        <div v-else class="pizza__cards">
          <PizzaSuggestionCard
            v-for="(s, i) in rec?.builds ?? []"
            :key="`b${i}`"
            :suggestion="s"
            :locked-ids="b.parts.value"
            :group-slug="groupSlug"
            :reason-text="b.reasonText"
            :component-name="componentName"
            @use="b.useSuggestion"
          />
        </div>
      </section>

      <section v-if="b.controls.value.wildcards && rec?.wildcards.length" class="pizza__section">
        <div class="pizza__section-head">
          <div>
            <h2 class="pizza__section-title">
              {{ $t("pizza.wildcards") }}
            </h2>
            <p class="pizza__section-sub">
              {{ $t("pizza.wildcards-description") }}
            </p>
          </div>
        </div>
        <div class="pizza__cards">
          <PizzaSuggestionCard
            v-for="(s, i) in rec.wildcards"
            :key="`w${i}`"
            wildcard
            :suggestion="s"
            :locked-ids="b.parts.value"
            :group-slug="groupSlug"
            :reason-text="b.reasonText"
            :component-name="componentName"
            @use="b.useSuggestion"
          />
        </div>
      </section>

      <div class="pizza__bottom">
        <PizzaBalancePanel :score="b.current.value" :part-count="b.parts.value.length" :reason-text="b.reasonText" />
        <PizzaPlanPanel
          v-model:size="b.size.value"
          :pizza-style="b.style.value"
          :plan="b.plan.value"
          :error="b.planError.value"
          :group-slug="groupSlug"
          :batch-id="batchId"
          @reset-size="b.resetSize()"
        >
          <template #actions>
            <v-btn
              variant="tonal"
              rounded="lg"
              size="small"
              :prepend-icon="$globals.icons.save"
              :disabled="!canSave"
              @click="openSave(false)"
            >
              {{ $t("pizza.save-build") }}
            </v-btn>
            <v-btn
              color="primary"
              variant="flat"
              rounded="lg"
              size="small"
              :prepend-icon="$globals.icons.silverwareForkKnife"
              :disabled="!canSaveRecipe"
              @click="openSave(true)"
            >
              {{ $t("pizza.save-as-recipe") }}
            </v-btn>
          </template>
        </PizzaPlanPanel>
      </div>
    </template>

    <v-dialog v-model="saveOpen" max-width="440">
      <v-card rounded="xl">
        <v-card-title>{{ saveAsRecipe ? $t("pizza.save-as-recipe") : $t("pizza.save-build") }}</v-card-title>
        <v-card-text>
          <v-text-field
            v-model="saveName"
            :label="$t('pizza.build-name')"
            variant="outlined"
            density="comfortable"
            autofocus
            hide-details
            @keydown.enter="save"
          />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="saveOpen = false">
            {{ $t("general.cancel") }}
          </v-btn>
          <v-btn
            color="primary"
            variant="flat"
            rounded="lg"
            :loading="saving"
            :disabled="!saveName.trim()"
            @click="save"
          >
            {{ $t("general.save") }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="exploreOpen" max-width="1040" scrollable :fullscreen="$vuetify.display.xs">
      <v-card rounded="xl">
        <v-card-title class="d-flex align-center">
          {{ $t("pizza.pairings") }}
          <v-spacer />
          <v-btn icon variant="text" :aria-label="$t('general.close')" @click="exploreOpen = false">
            <v-icon :icon="$globals.icons.close" />
          </v-btn>
        </v-card-title>
        <v-card-text>
          <PizzaAffinityExplorer v-if="exploreFoodId" :food-id="exploreFoodId" @changed="b.refresh()" />
        </v-card-text>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { usePizzaBuilder } from "~/composables/use-pizza-builder";
import { useCrusts } from "~/composables/use-crusts";
import PizzaAffinityExplorer from "~/components/Domain/Pizza/PizzaAffinityExplorer.vue";
import PizzaBalancePanel from "~/components/Domain/Pizza/PizzaBalancePanel.vue";
import PizzaPlanPanel from "~/components/Domain/Pizza/PizzaPlanPanel.vue";
import PizzaSlotCard from "~/components/Domain/Pizza/PizzaSlotCard.vue";
import PizzaSuggestionCard from "~/components/Domain/Pizza/PizzaSuggestionCard.vue";
import type { PizzaBuildIn, PizzaOptionOut } from "~/lib/api/types/pizza";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const auth = useMealieAuth();
const route = useRoute();
const router = useRouter();
const groupSlug = computed(() => route.params.groupSlug as string);
const canOrganize = computed(() => !!auth.user.value?.canOrganize);

useSeoMeta({ title: i18n.t("pizza.builder") });

const b = usePizzaBuilder();
const rec = computed(() => b.recommendation.value);
const seeding = ref(false);

const chips = computed<string[]>({
  get: () => [b.controls.value.onHand ? "onHand" : "", b.controls.value.vegetarian ? "vegetarian" : ""].filter(Boolean),
  set: (values) => {
    b.controls.value = { ...b.controls.value, onHand: values.includes("onHand"), vegetarian: values.includes("vegetarian") };
  },
});

const foodOptions = computed(() => {
  const seen = new Map<string, string>();
  for (const c of b.components.value) {
    if (!seen.has(c.foodId)) {
      seen.set(c.foodId, c.foodName || c.name);
    }
  }
  return [...seen.entries()].map(([id, name]) => ({ id, name })).sort((x, y) => x.name.localeCompare(y.name));
});

function componentName(id: string) {
  return b.componentsById.value.get(id)?.name ?? "";
}

function componentOptionName(o: PizzaOptionOut) {
  return o.componentId ? componentName(o.componentId) : "";
}

function componentFood(o: PizzaOptionOut) {
  return o.componentId ? b.componentsById.value.get(o.componentId)?.foodId : undefined;
}

function styleName(o: PizzaOptionOut) {
  return o.styleId ? b.stylesById.value.get(o.styleId)?.name ?? "" : "";
}

function lockedOf(ids: (string | null)[]) {
  return ids
    .filter((id): id is string => !!id)
    .map(id => ({ id, name: componentName(id), foodId: b.componentsById.value.get(id)?.foodId }));
}

const lockedStyle = computed(() => {
  const s = b.style.value;
  return s ? [{ id: s.id, name: s.name }] : [];
});

const styleHint = computed(() => b.style.value?.description ?? "");

// ------------------------------------------------------------------ explorer

const exploreOpen = ref(false);
const exploreFoodId = ref<string | null>(null);

function explore(foodId: string) {
  exploreFoodId.value = foodId;
  exploreOpen.value = true;
}

// ---------------------------------------------------------------------- save

const saveOpen = ref(false);
const saveAsRecipe = ref(false);
const saveName = ref("");
const saving = ref(false);
const saved = ref<{ id: string; key: string; recipeSlug: string | null } | null>(null);

/** Parts and size of the pizza on screen, to tell whether it was saved already. */
function saveKey() {
  const l = b.locks.value;
  return JSON.stringify([
    l.styleId,
    l.sauceId,
    l.cheeseId,
    l.accentId,
    b.accentPlacement.value,
    [...l.toppingIds].sort(),
    l.finishId,
    b.size.value,
  ]);
}

const canSave = computed(() => !!b.locks.value.styleId && b.parts.value.length > 0);
const canSaveRecipe = computed(() => canSave.value && !!(b.locks.value.sauceId || b.locks.value.cheeseId));

function defaultName() {
  const names = b.parts.value.map(componentName);
  return `${b.style.value?.name ?? ""}: ${names.join(", ")}`.slice(0, 120);
}

function openSave(asRecipe: boolean) {
  saveAsRecipe.value = asRecipe;
  saveName.value = defaultName();
  saveOpen.value = true;
}

async function save() {
  if (!saveName.value.trim() || saving.value) {
    return;
  }
  saving.value = true;
  try {
    const build = await saveBuild();
    if (!build) {
      return;
    }
    if (saveAsRecipe.value) {
      const { data } = await api.pizza.saveBuildAsRecipe(build);
      if (data?.slug) {
        if (saved.value) {
          saved.value.recipeSlug = data.slug;
        }
        alert.success(i18n.t("pizza.recipe-saved"));
        saveOpen.value = false;
        await router.push(`/g/${groupSlug.value}/r/${data.slug}`);
      }
      return;
    }
    alert.success(i18n.t("pizza.build-saved"));
    saveOpen.value = false;
  }
  finally {
    saving.value = false;
  }
}

/** Saves a new build unless the same parts were saved already; returns its id. */
async function saveBuild(): Promise<string | null> {
  if (saved.value && saved.value.key === saveKey() && !saved.value.recipeSlug) {
    return saved.value.id;
  }
  const s = b.size.value;
  const pan = b.style.value?.form === "pan";
  const body: PizzaBuildIn = {
    name: saveName.value.trim(),
    styleId: b.locks.value.styleId!,
    pizzaCount: Math.max(1, Math.round(s.pizzaCount || 1)),
    diameterIn: pan ? null : s.diameterIn || null,
    lengthIn: pan ? s.lengthIn || null : null,
    widthIn: pan ? s.widthIn || null : null,
    doughGPerSqin: s.doughGPerSqin || null,
    parts: b.roledParts().map(p => ({ ...p, wasLocked: true })) as PizzaBuildIn["parts"],
  };
  const { data } = await api.pizza.createBuild(body);
  if (!data) {
    return null;
  }
  saved.value = { id: data.id, key: saveKey(), recipeSlug: null };
  return data.id;
}

// ---------------------------------------------------------------------- seed

async function seed() {
  seeding.value = true;
  const { data } = await api.seeders.pizza({ includeReferences: true });
  seeding.value = false;
  if (data) {
    if (!data.message) {
      alert.success(i18n.t("pizza.seed-done"));
    }
    await b.load();
  }
}

// ------------------------------------------------------------- dough batch

/** A saved dough batch to plan with, from "Use in Builder"; read before the locks rewrite the query. */
const batchId = typeof route.query.batch === "string" ? route.query.batch : null;
const crusts = useCrusts();

/** Picks a style that fits the batch's crust when none is chosen yet. */
async function styleForBatch() {
  if (!batchId || b.locks.value.styleId) return;
  const [{ data }] = await Promise.all([api.batches.get(batchId), crusts.load()]);
  const keys = crusts.crustByRecipe(data?.recipeId)?.styleKeys ?? [];
  const style = b.styles.value.find(s => keys.includes(s.key));
  if (style) b.toggle("style", style.id);
}

onMounted(async () => {
  await b.load();
  await styleForBatch();
});
</script>

<style scoped>
.pizza {
  max-width: 1480px;
  padding-top: 24px;
}

.pizza__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.pizza__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.pizza__title {
  margin: 2px 0 4px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.15;
}

.pizza__subtitle {
  max-width: 680px;
  margin: 0;
  font-size: 14.5px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.pizza__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.pizza__controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  margin-bottom: 16px;
}

.pizza__controls :deep(.v-switch) {
  flex: 0 0 auto;
}

.pizza__exclude {
  flex: 1 1 260px;
  max-width: 480px;
}

.pizza__columns {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}

.pizza__baked {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.pizza__baked-title {
  margin: -2px 0 -4px 4px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.pizza__section {
  margin-top: 28px;
}

.pizza__section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.pizza__section-title {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.pizza__section-sub {
  margin: 2px 0 0;
  font-size: 13.5px;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.pizza__section-meta {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pizza__cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 14px;
}

.pizza__bottom {
  display: grid;
  grid-template-columns: minmax(280px, 380px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
  margin-top: 28px;
}

.pizza__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 56px 16px;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pizza__empty h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.pizza__empty p {
  max-width: 420px;
  margin: 0 0 8px;
}

@media (min-width: 1280px) {
  .pizza__cards {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .pizza__columns {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 960px) {
  .pizza__bottom {
    grid-template-columns: minmax(0, 1fr);
  }

  .pizza__title {
    font-size: 26px;
  }
}

@media (max-width: 600px) {
  .pizza__columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
