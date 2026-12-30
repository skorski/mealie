<template>
  <article class="bread-card" :class="{ 'bread-card--selected': selected }">
    <NuxtLink :to="recipeLink(item.recipe.slug)" class="bread-card__media" :aria-label="item.recipe.name">
      <img
        v-if="item.recipe.image && !imageFailed"
        :src="recipeSmallImage(item.recipe.id, item.recipe.image)"
        alt=""
        loading="lazy"
        @error="imageFailed = true"
      >
      <div v-else class="bread-card__placeholder">
        <v-icon :icon="$globals.icons.breadSlice" size="34" />
      </div>
      <span v-if="item.profile.status === 'needs_review'" class="bread-card__badge bread-card__badge--check" :title="$t('baking.check-description')">
        {{ $t("baking.check") }}
      </span>
      <span v-else-if="item.profile.isEstimated" class="bread-card__badge">
        {{ $t("baking.estimated") }}
      </span>
    </NuxtLink>

    <div class="bread-card__body">
      <div class="bread-card__head">
        <NuxtLink :to="recipeLink(item.recipe.slug)" class="bread-card__name">
          {{ item.recipe.name }}
        </NuxtLink>
        <v-checkbox-btn
          v-if="selectable"
          :model-value="selected"
          density="compact"
          :aria-label="$t('baking.compare-select', { name: item.recipe.name })"
          class="bread-card__check"
          @update:model-value="emit('toggle-compare', item)"
        />
      </div>
      <p v-if="tagline" class="bread-card__tagline">
        {{ tagline }}
      </p>
      <div class="bread-card__meta">
        <span v-if="item.profile.leavening">{{ $t(`baking.leavening-${item.profile.leavening}`) }}</span>
        <span v-if="duration">{{ duration }}</span>
        <span v-if="yieldText">{{ yieldText }}</span>
      </div>
      <BakingFingerprint :profile="item.profile" compact />

      <div class="bread-card__like">
        <button type="button" class="bread-card__like-toggle" :aria-expanded="open" @click="toggleSimilar">
          {{ $t("baking.like-this-but") }}
          <v-icon :icon="open ? $globals.icons.chevronUp : $globals.icons.chevronDown" size="16" />
        </button>
        <div v-if="open" class="bread-card__like-list">
          <v-progress-linear v-if="loading" indeterminate height="2" />
          <template v-else-if="similar.length">
            <NuxtLink
              v-for="s in similar"
              :key="s.direction"
              :to="recipeLink(s.recipe.slug)"
              class="bread-card__like-link"
            >
              <span class="bread-card__direction">{{ $t(`baking.direction-${s.direction}`) }}</span>
              <span class="bread-card__target">{{ s.recipe.name }}</span>
            </NuxtLink>
          </template>
          <p v-else class="bread-card__none">
            {{ $t("baking.like-this-none") }}
          </p>
        </div>
      </div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { useStaticRoutes, useUserApi } from "~/composables/api";
import type { BakingRecipeOut, BakingSimilarOut } from "~/lib/api/types/baking";
import BakingFingerprint from "./BakingFingerprint.vue";

const props = defineProps<{
  item: BakingRecipeOut;
  groupSlug: string;
  selectable?: boolean;
  selected?: boolean;
}>();

const emit = defineEmits<{
  (e: "toggle-compare", item: BakingRecipeOut): void;
}>();

const i18n = useI18n();
const api = useUserApi();
const { recipeSmallImage } = useStaticRoutes();

const imageFailed = ref(false);
const open = ref(false);
const loading = ref(false);
const similar = ref<BakingSimilarOut[]>([]);
let loaded = false;

function recipeLink(slug: string) {
  return `/g/${props.groupSlug}/r/${slug}`;
}

const tagline = computed(() => {
  const text = (props.item.recipe.description ?? "").trim();
  if (!text) {
    return "";
  }
  const sentence = text.split(/(?<=[.!?])\s/)[0] ?? text;
  return sentence.length > 110 ? `${sentence.slice(0, 107).trimEnd()}…` : sentence;
});

const duration = computed(() => {
  const minutes = props.item.profile.totalMinutes;
  if (!minutes) {
    return "";
  }
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (!h) {
    return i18n.t("baking.minutes-short", { m });
  }
  return m ? i18n.t("baking.hours-minutes-short", { h, m }) : i18n.t("baking.hours-short", { h });
});

const yieldText = computed(() => {
  const r = props.item.recipe;
  return (r.recipeYield || "").trim() || (r.recipeYieldQuantity ? String(r.recipeYieldQuantity) : "");
});

async function toggleSimilar() {
  open.value = !open.value;
  if (!open.value || loaded) {
    return;
  }
  loading.value = true;
  const { data } = await api.baking.getSimilar(props.item.recipe.slug);
  similar.value = data ?? [];
  loaded = !!data;
  loading.value = false;
}
</script>

<style scoped>
.bread-card {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.bread-card--selected {
  border-color: rgb(var(--v-theme-primary));
  box-shadow: 0 0 0 1px rgb(var(--v-theme-primary));
}

.bread-card__media {
  position: relative;
  display: block;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.bread-card__media img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.bread-card__placeholder {
  display: grid;
  place-items: center;
  height: 100%;
  color: rgba(var(--v-theme-on-surface), 0.3);
}

.bread-card__badge {
  position: absolute;
  left: 10px;
  top: 10px;
  padding: 2px 8px;
  border-radius: 99px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
}

.bread-card__badge--check {
  background: rgb(var(--v-theme-warning));
  color: rgb(var(--v-theme-on-warning));
}

.bread-card__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px 12px;
}

.bread-card__head {
  display: flex;
  align-items: flex-start;
  gap: 4px;
}

.bread-card__name {
  flex: 1;
  min-width: 0;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: -0.01em;
  color: inherit;
  text-decoration: none;
}

.bread-card__name:hover,
.bread-card__name:focus-visible {
  text-decoration: underline;
}

.bread-card__check {
  flex: none;
  margin: -6px -6px 0 0;
}

.bread-card__tagline {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.66);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.bread-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bread-card__meta span + span::before {
  content: "·";
  margin-right: 10px;
  opacity: 0.6;
}

.bread-card__like {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  margin: 2px -14px -12px;
  padding: 2px 14px 8px;
}

.bread-card__like-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: 36px;
  border: 0;
  background: none;
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  cursor: pointer;
  padding: 0;
}

.bread-card__like-list {
  display: grid;
  gap: 2px;
}

.bread-card__like-link {
  display: grid;
  grid-template-columns: 62px 1fr;
  gap: 8px;
  min-height: 32px;
  align-items: center;
  padding: 2px 6px;
  margin: 0 -6px;
  border-radius: 8px;
  font-size: 12.5px;
  color: inherit;
  text-decoration: none;
}

.bread-card__like-link:hover,
.bread-card__like-link:focus-visible {
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.bread-card__direction {
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.bread-card__target {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.bread-card__none {
  margin: 0;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
</style>
