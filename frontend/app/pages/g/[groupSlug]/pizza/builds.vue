<template>
  <v-container class="builds" fluid>
    <header class="builds__header">
      <div>
        <div class="builds__overline">
          {{ $t("pizza.overline") }}
        </div>
        <h1 class="builds__title">
          {{ $t("pizza.builds") }}
        </h1>
        <p class="builds__subtitle">
          {{ $t("pizza.builds-description") }}
        </p>
      </div>
      <div class="builds__actions">
        <v-btn variant="tonal" rounded="lg" :prepend-icon="$globals.icons.scaleBalance" :to="`/g/${groupSlug}/pizza/dough`">
          {{ $t("pizza.dough-calc.title") }}
        </v-btn>
        <v-btn color="primary" variant="flat" rounded="lg" :prepend-icon="$globals.icons.pizza" :to="`/g/${groupSlug}/pizza`">
          {{ $t("pizza.open-builder") }}
        </v-btn>
      </div>
    </header>

    <v-progress-linear v-if="loading" indeterminate height="2" class="mb-4" />

    <div v-else-if="!builds.length" class="builds__empty">
      <v-icon :icon="$globals.icons.pizza" size="40" />
      <h2>{{ $t("pizza.no-builds") }}</h2>
      <p>{{ $t("pizza.no-builds-description") }}</p>
    </div>

    <div v-else class="builds__grid">
      <article v-for="build in builds" :key="build.id" class="builds__card">
        <header class="builds__card-head">
          <div class="builds__style">
            {{ build.style?.name ?? "" }}
          </div>
          <div v-if="build.score !== null" class="builds__score">
            {{ build.score.toFixed(1) }}
          </div>
        </header>
        <h2 class="builds__name">
          {{ build.name }}
        </h2>
        <ul class="builds__parts">
          <li v-for="part in build.parts" :key="part.component.id">
            <span class="builds__slot">{{ $t(`pizza.slot.${part.component.slot}`) }}</span>
            {{ part.component.name }}
          </li>
        </ul>
        <div class="builds__size">
          {{ sizeText(build) }}
        </div>

        <div class="builds__rate">
          <span class="builds__label">{{ $t("pizza.rate") }}</span>
          <v-rating
            :model-value="build.rating ?? 0"
            density="compact"
            color="warning"
            active-color="warning"
            size="small"
            :aria-label="$t('pizza.rating')"
            @update:model-value="(v: number | string) => update(build, { rating: Number(v) || null })"
          />
        </div>
        <v-textarea
          :model-value="build.notes ?? ''"
          :label="$t('pizza.notes')"
          variant="outlined"
          density="compact"
          rows="2"
          auto-grow
          hide-details
          @change="(e: Event) => update(build, { notes: (e.target as HTMLTextAreaElement).value || null })"
        />

        <div class="builds__actions">
          <v-btn variant="tonal" rounded="lg" size="small" :to="builderLink(build)">
            {{ $t("pizza.open-in-builder") }}
          </v-btn>
          <v-btn
            v-if="build.recipeSlug"
            variant="tonal"
            color="primary"
            rounded="lg"
            size="small"
            :to="`/g/${groupSlug}/r/${build.recipeSlug}`"
          >
            {{ $t("pizza.open-recipe") }}
          </v-btn>
          <v-btn
            v-else
            variant="flat"
            color="primary"
            rounded="lg"
            size="small"
            :loading="busy === build.id"
            @click="toRecipe(build)"
          >
            {{ $t("pizza.save-as-recipe") }}
          </v-btn>
          <v-spacer />
          <v-btn icon variant="text" size="small" :aria-label="$t('pizza.delete-build')" @click="confirmDelete = build">
            <v-icon :icon="$globals.icons.delete" />
          </v-btn>
        </div>
      </article>
    </div>

    <v-dialog :model-value="!!confirmDelete" max-width="420" @update:model-value="v => !v && (confirmDelete = null)">
      <v-card rounded="xl">
        <v-card-title>{{ $t("pizza.delete-build") }}</v-card-title>
        <v-card-text>{{ $t("pizza.delete-build-confirm") }}</v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="confirmDelete = null">
            {{ $t("general.cancel") }}
          </v-btn>
          <v-btn color="error" variant="flat" rounded="lg" @click="remove">
            {{ $t("general.delete") }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import type { PizzaBuildIn, PizzaBuildOut } from "~/lib/api/types/pizza";
import { emptyControls, emptyLocks, toQuery, type Locks } from "~/lib/pizza/locks";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const groupSlug = computed(() => route.params.groupSlug as string);

useSeoMeta({ title: i18n.t("pizza.builds") });

const builds = ref<PizzaBuildOut[]>([]);
const loading = ref(true);
const busy = ref<string | null>(null);
const confirmDelete = ref<PizzaBuildOut | null>(null);

async function load() {
  loading.value = true;
  const { data } = await api.pizza.getBuilds();
  builds.value = data ?? [];
  loading.value = false;
}

function sizeText(build: PizzaBuildOut) {
  const size = build.lengthIn && build.widthIn
    ? `${Math.min(build.lengthIn, build.widthIn)} × ${Math.max(build.lengthIn, build.widthIn)} in`
    : build.diameterIn
      ? `${build.diameterIn} in`
      : "";
  const count = `${build.pizzaCount} × `;
  return size ? `${count}${size}` : "";
}

function builderLink(build: PizzaBuildOut) {
  const locks: Locks = { ...emptyLocks(), styleId: build.style?.id ?? null };
  for (const part of build.parts) {
    const id = part.component.id;
    switch (part.component.slot) {
      case "sauce":
        locks.sauceId ??= id;
        break;
      case "cheese":
        if (part.role === "accent") {
          locks.accentId = id;
          locks.accentPlacement = part.placement;
        }
        else {
          locks.cheeseId ??= id;
        }
        break;
      case "topping":
        locks.toppingIds.push(id);
        break;
      case "finish":
        locks.finishId ??= id;
        break;
    }
  }
  return { path: `/g/${groupSlug.value}/pizza`, query: toQuery(locks, emptyControls()) };
}

function body(build: PizzaBuildOut, patch: Partial<PizzaBuildIn>): PizzaBuildIn {
  return {
    name: build.name,
    styleId: build.style!.id,
    pizzaCount: build.pizzaCount,
    diameterIn: build.diameterIn,
    lengthIn: build.lengthIn,
    widthIn: build.widthIn,
    doughGPerSqin: build.doughGPerSqin,
    rating: build.rating,
    notes: build.notes,
    parts: build.parts.map(p => ({
      componentId: p.component.id,
      wasLocked: p.wasLocked,
      amountG: p.amountG,
      role: p.role,
      placement: p.placement,
    })) as PizzaBuildIn["parts"],
    ...patch,
  };
}

async function update(build: PizzaBuildOut, patch: Partial<PizzaBuildIn>) {
  if (!build.style) {
    return;
  }
  const { data } = await api.pizza.updateBuild(build.id, body(build, patch));
  if (data) {
    builds.value = builds.value.map(x => (x.id === data.id ? data : x));
  }
}

async function toRecipe(build: PizzaBuildOut) {
  busy.value = build.id;
  const { data } = await api.pizza.saveBuildAsRecipe(build.id);
  busy.value = null;
  if (data?.slug) {
    alert.success(i18n.t("pizza.recipe-saved"));
    await router.push(`/g/${groupSlug.value}/r/${data.slug}`);
  }
}

async function remove() {
  const build = confirmDelete.value;
  confirmDelete.value = null;
  if (!build) {
    return;
  }
  const { data } = await api.pizza.deleteBuild(build.id);
  if (data) {
    builds.value = builds.value.filter(x => x.id !== build.id);
  }
}

onMounted(load);
</script>

<style scoped>
.builds {
  max-width: 1280px;
  padding-top: 24px;
}

.builds__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.builds__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.builds__overline {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.builds__title {
  margin: 2px 0 4px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.025em;
}

.builds__subtitle {
  margin: 0;
  font-size: 14.5px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.builds__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.builds__card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
}

.builds__card-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}

.builds__style {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.builds__score {
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.builds__name {
  margin: 0;
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.builds__parts {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 14px;
}

.builds__slot {
  display: inline-block;
  width: 70px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.builds__size,
.builds__label {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.builds__rate {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.builds__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: auto;
}

.builds__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 56px 16px;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.builds__empty h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}
</style>
