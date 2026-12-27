<template>
  <div class="pz-explorer">
    <div class="pz-explorer__head">
      <v-btn
        v-if="history.length > 1"
        icon
        variant="text"
        size="small"
        :aria-label="$t('general.back')"
        @click="back"
      >
        <v-icon :icon="$globals.icons.arrowLeftBold" />
      </v-btn>
      <div class="pz-explorer__title">
        <div class="pz-explorer__name">
          {{ data?.foodName ?? "" }}
        </div>
        <div v-if="data" class="pz-explorer__chips">
          <v-chip v-for="c in data.components" :key="c.id" size="x-small" variant="tonal" label>
            {{ $t(`pizza.slot.${c.slot}`) }}
          </v-chip>
          <v-chip
            v-for="job in data.jobs"
            :key="job"
            size="x-small"
            color="primary"
            variant="tonal"
            label
          >
            {{ $t(`pizza.job.${job}`) }}
          </v-chip>
        </div>
      </div>
    </div>

    <v-progress-linear v-if="loading" indeterminate height="2" class="my-2" />

    <template v-if="data">
      <p v-if="!data.components.length" class="pz-explorer__note">
        {{ $t("pizza.explorer.not-a-component") }}
      </p>

      <div class="pz-explorer__layout">
        <div class="pz-explorer__graph">
          <PizzaAffinityGraph v-if="data.links.length" :center-name="data.foodName" :links="data.links" @select="open" />
          <p v-else class="pz-explorer__note">
            {{ $t("pizza.explorer.no-links") }}
          </p>
        </div>

        <div class="pz-explorer__lists">
          <form v-if="canEdit" class="pz-explorer__add" @submit.prevent="add">
            <v-autocomplete
              v-model="addFoodId"
              :items="foodOptions"
              item-title="name"
              item-value="id"
              :label="$t('pizza.explorer.food')"
              density="compact"
              variant="outlined"
              hide-details
              class="pz-explorer__add-food"
            />
            <v-select
              v-model="addLevel"
              :items="levelOptions"
              :label="$t('pizza.explorer.level')"
              density="compact"
              variant="outlined"
              hide-details
              class="pz-explorer__add-level"
            />
            <v-btn
              type="submit"
              color="primary"
              variant="flat"
              rounded="lg"
              :disabled="!addFoodId"
              :loading="saving"
            >
              {{ $t("pizza.explorer.add") }}
            </v-btn>
          </form>

          <section v-for="group in groups" :key="group.key" class="pz-explorer__section">
            <h3 class="pz-explorer__heading">
              {{ group.title }} <span class="pz-explorer__count">{{ group.items.length }}</span>
            </h3>
            <ul class="pz-explorer__list">
              <li v-for="link in group.items" :key="link.foodId" class="pz-explorer__row">
                <button type="button" class="pz-explorer__food" @click="open(link.foodId)">
                  {{ link.foodName }}
                </button>
                <span v-if="link.source === 'user'" class="pz-explorer__tag">{{ $t("pizza.explorer.your-pairing") }}</span>
                <span v-if="link.reference || link.cooccurrence" class="pz-explorer__tag pz-explorer__tag--muted">
                  {{ $t("pizza.explorer.in-recipes") }}
                </span>
                <v-spacer />
                <template v-if="canEdit">
                  <v-select
                    :model-value="levelValue(link)"
                    :items="levelOptions"
                    density="compact"
                    variant="plain"
                    hide-details
                    class="pz-explorer__level"
                    :aria-label="$t('pizza.explorer.level')"
                    @update:model-value="(v: string) => set(link.foodId, v)"
                  />
                  <v-btn
                    v-if="link.source === 'user'"
                    icon
                    size="x-small"
                    variant="text"
                    :aria-label="$t('pizza.explorer.remove')"
                    :title="$t('pizza.explorer.remove')"
                    @click="remove(link.foodId)"
                  >
                    <v-icon :icon="$globals.icons.close" size="16" />
                  </v-btn>
                </template>
              </li>
            </ul>
          </section>

          <section v-if="data.groups.length" class="pz-explorer__section">
            <h3 class="pz-explorer__heading">
              {{ $t("pizza.explorer.groups") }}
            </h3>
            <ul class="pz-explorer__list">
              <li v-for="g in data.groups" :key="g.id" class="pz-explorer__row pz-explorer__row--wrap">
                <strong>{{ g.name }}</strong>
                <span class="pz-explorer__members">{{ g.members.map(m => m.foodName).join(", ") }}</span>
              </li>
            </ul>
          </section>

          <section v-if="data.gapFillers.length" class="pz-explorer__section">
            <h3 class="pz-explorer__heading">
              {{ $t("pizza.explorer.gaps") }}
            </h3>
            <p class="pz-explorer__hint">
              {{ $t("pizza.explorer.gaps-description") }}
            </p>
            <ul class="pz-explorer__list">
              <li v-for="g in data.gapFillers" :key="g.foodId" class="pz-explorer__row">
                <button type="button" class="pz-explorer__food" @click="open(g.foodId)">
                  {{ g.foodName }}
                </button>
                <span class="pz-explorer__jobs">
                  <v-chip v-for="job in g.jobs" :key="job" size="x-small" variant="tonal" label>
                    {{ $t(`pizza.job.${job}`) }}
                  </v-chip>
                </span>
                <v-spacer />
                <v-btn v-if="canEdit" size="small" variant="text" rounded="lg" @click="set(g.foodId, '1')">
                  {{ $t("pizza.explorer.add") }}
                </v-btn>
              </li>
            </ul>
          </section>

          <section v-if="data.references.length" class="pz-explorer__section">
            <h3 class="pz-explorer__heading">
              {{ $t("pizza.explorer.references") }}
            </h3>
            <ul class="pz-explorer__list">
              <li v-for="r in data.references" :key="r.recipeId" class="pz-explorer__row">
                <NuxtLink :to="`/g/${groupSlug}/r/${r.slug}`" class="pz-explorer__food">
                  {{ r.name }}
                </NuxtLink>
              </li>
            </ul>
          </section>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { useFoodStore } from "~/composables/store";
import PizzaAffinityGraph from "~/components/Domain/Pizza/PizzaAffinityGraph.vue";
import type { PizzaExploreLink, PizzaExploreOut } from "~/lib/api/types/pizza";

const props = defineProps<{ foodId: string }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const i18n = useI18n();
const api = useUserApi();
const auth = useMealieAuth();
const route = useRoute();
const groupSlug = computed(() => (route.params.groupSlug as string) || auth.user.value?.groupSlug || "");
const canEdit = computed(() => !!auth.user.value?.canOrganize);
const { store: foods } = useFoodStore();

const history = ref<string[]>([props.foodId]);
const data = ref<PizzaExploreOut | null>(null);
const loading = ref(false);
const saving = ref(false);
const addFoodId = ref<string | null>(null);
const addLevel = ref("2");

const levelOptions = computed(() => [
  { value: "3", title: i18n.t("pizza.explorer.level-3") },
  { value: "2", title: i18n.t("pizza.explorer.level-2") },
  { value: "1", title: i18n.t("pizza.explorer.level-1") },
  { value: "clash", title: i18n.t("pizza.explorer.clash") },
]);

const current = computed(() => history.value[history.value.length - 1]!);

const foodOptions = computed(() =>
  foods.value
    .filter(f => f.id !== current.value)
    .map(f => ({ id: f.id, name: f.name }))
    .sort((a, b) => a.name.localeCompare(b.name)),
);

const groups = computed(() => {
  const links = data.value?.links ?? [];
  const pick = (test: (l: PizzaExploreLink) => boolean) => links.filter(test);
  return [
    { key: "classic", title: i18n.t("pizza.explorer.classic"), items: pick(l => !l.isClash && l.level === 3) },
    { key: "good", title: i18n.t("pizza.explorer.good"), items: pick(l => !l.isClash && l.level === 2) },
    { key: "works", title: i18n.t("pizza.explorer.works"), items: pick(l => !l.isClash && l.level === 1) },
    {
      key: "seen",
      title: i18n.t("pizza.explorer.seen"),
      items: pick(l => !l.isClash && !l.level && (l.cooccurrence || l.reference)),
    },
    { key: "clash", title: i18n.t("pizza.explorer.clashes"), items: pick(l => l.isClash) },
  ].filter(g => g.items.length);
});

function levelValue(link: PizzaExploreLink) {
  return link.isClash ? "clash" : link.level ? String(link.level) : null;
}

async function load() {
  loading.value = true;
  const { data: out } = await api.pizza.explore(current.value);
  data.value = out ?? null;
  loading.value = false;
}

function open(foodId: string) {
  if (foodId !== current.value) {
    history.value = [...history.value, foodId];
  }
}

function back() {
  history.value = history.value.slice(0, -1);
}

async function set(otherId: string, value: string) {
  saving.value = true;
  const body = value === "clash" ? { isClash: true, level: null, note: "" } : { isClash: false, level: Number(value), note: "" };
  const { data: out } = await api.pizza.setAffinity(current.value, otherId, body);
  saving.value = false;
  if (out) {
    alert.success(i18n.t("pizza.explorer.saved"));
    emit("changed");
    await load();
  }
}

async function remove(otherId: string) {
  const { data: out } = await api.pizza.deleteAffinity(current.value, otherId);
  if (out) {
    alert.success(i18n.t("pizza.explorer.removed"));
    emit("changed");
    await load();
  }
}

async function add() {
  if (!addFoodId.value) {
    return;
  }
  await set(addFoodId.value, addLevel.value);
  addFoodId.value = null;
}

watch(current, load, { immediate: true });
watch(
  () => props.foodId,
  (id) => {
    history.value = [id];
  },
);
</script>

<style scoped>
.pz-explorer__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.pz-explorer__name {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.pz-explorer__chips,
.pz-explorer__jobs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
}

.pz-explorer__layout {
  display: grid;
  grid-template-columns: minmax(260px, 420px) minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.pz-explorer__graph {
  position: sticky;
  top: 0;
}

.pz-explorer__add {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}

.pz-explorer__add-food {
  flex: 1 1 200px;
}

.pz-explorer__add-level {
  flex: 0 0 120px;
}

.pz-explorer__section + .pz-explorer__section {
  margin-top: 14px;
}

.pz-explorer__heading {
  margin: 0 0 4px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-explorer__count {
  margin-left: 4px;
  font-weight: 500;
  opacity: 0.7;
}

.pz-explorer__hint,
.pz-explorer__note {
  margin: 0 0 6px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-explorer__list {
  margin: 0;
  padding: 0;
  list-style: none;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 10px;
}

.pz-explorer__row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 40px;
  padding: 2px 8px 2px 12px;
  font-size: 14px;
}

.pz-explorer__row + .pz-explorer__row {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.pz-explorer__row--wrap {
  flex-wrap: wrap;
  padding-block: 8px;
}

.pz-explorer__members {
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pz-explorer__food {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  font-weight: 500;
  color: inherit;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}

.pz-explorer__food:hover,
.pz-explorer__food:focus-visible {
  color: rgb(var(--v-theme-primary));
}

.pz-explorer__tag {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 1px 6px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
}

.pz-explorer__tag--muted {
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pz-explorer__level {
  flex: 0 0 104px;
  font-size: 13px;
}

@media (max-width: 860px) {
  .pz-explorer__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .pz-explorer__graph {
    position: static;
  }
}

@media (max-width: 600px) {
  /* the name and its tags take the first line, the level the second */
  .pz-explorer__row:not(.pz-explorer__row--wrap) {
    flex-wrap: wrap;
    row-gap: 0;
    padding-block: 6px;
  }

  .pz-explorer__row .v-spacer {
    display: none;
  }

  .pz-explorer__level {
    margin-left: auto;
  }
}
</style>
