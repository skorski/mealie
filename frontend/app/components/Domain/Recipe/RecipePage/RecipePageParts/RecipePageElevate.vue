<template>
  <div v-if="elevate?.available && elevate.suggestions.length" class="elevate-teaser mb-4 d-print-none">
    <button v-if="!open" type="button" class="teaser" @click="open = true">
      <v-icon size="18" :icon="$globals.icons.sparkles" class="teaser__icon" />
      <span class="teaser__title">{{ $t("recipe-insights.elevate-this") }}</span>
      <span class="teaser__chips">
        <span v-for="item in elevate.suggestions.slice(0, 3)" :key="item.ingredient" class="teaser__chip">{{ item.ingredient }}</span>
      </span>
      <span v-if="lowElements.length" class="teaser__low">{{ $t("recipe-insights.elevate-low", { elements: lowElements.join(", ") }) }}</span>
      <v-icon size="18" :icon="$globals.icons.chevronDown" class="teaser__chevron" />
    </button>
    <ElevatePanel v-else :elevate="elevate">
      <template #actions>
        <v-btn size="small" variant="text" :append-icon="$globals.icons.chevronUp" @click="open = false">
          {{ $t("recipe-insights.show-fewer") }}
        </v-btn>
      </template>
    </ElevatePanel>
  </div>
</template>

<script setup lang="ts">
import ElevatePanel from "~/components/Domain/Recipe/RecipeBlend/ElevatePanel.vue";
import { useUserApi } from "~/composables/api";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import type { ElevateOut } from "~/lib/api/types/insights";
import type { RecipeOut } from "~/lib/api/types/recipe";

const props = defineProps<{ recipe: RecipeOut }>();

const api = useUserApi();
const i18n = useI18n();
const { isOwnGroup } = useLoggedInState();
const elevate = ref<ElevateOut | null>(null);
const open = ref(false);

const lowElements = computed(() =>
  (elevate.value?.balance ?? []).filter(item => item.status === "low").map(item => i18n.t(`recipe-insights.element-${item.element}`).toLowerCase()),
);

async function load(slug: string | undefined) {
  elevate.value = null;
  open.value = false;
  if (!slug || !isOwnGroup.value) {
    return;
  }
  const { data } = await api.insights.getRecipeElevate(slug);
  elevate.value = data;
}

watch(() => props.recipe.slug, slug => load(slug), { immediate: true });
</script>

<style scoped>
.teaser {
  cursor: pointer;
  color: inherit;
  font: inherit;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  width: 100%;
  padding: 12px 16px;
  border-radius: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  background: linear-gradient(135deg, rgba(175, 82, 222, 0.06), rgba(255, 149, 0, 0.05));
  text-align: left;
  transition: border-color 0.15s ease;
}

.teaser:hover {
  border-color: rgba(175, 82, 222, 0.4);
}

.teaser__icon {
  color: #8a2fb5;
}

.teaser__title {
  font-size: 14px;
  font-weight: 600;
}

.teaser__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.teaser__chip {
  padding: 1px 10px;
  border-radius: 12px;
  font-size: 13px;
  text-transform: capitalize;
  background: rgba(var(--v-theme-surface), 0.85);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.teaser__low {
  font-size: 12px;
  color: #b35f00;
}

.teaser__chevron {
  margin-left: auto;
  opacity: 0.5;
}
</style>
