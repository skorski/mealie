<template>
  <div class="bread-compare">
    <v-progress-linear v-if="loading" indeterminate height="2" class="mb-3" />
    <div class="bread-compare__scroll">
      <table class="bread-compare__table">
        <thead>
          <tr>
            <th scope="col" class="bread-compare__corner">
              {{ $t("baking.bakers-percent") }}
            </th>
            <th v-for="d in details" :key="d.recipe.id" scope="col">
              <NuxtLink :to="`/g/${groupSlug}/bread/${d.recipe.slug}`">{{ d.recipe.name }}</NuxtLink>
              <div class="bread-compare__shelf">
                {{ d.profile.shelf ? $t(`baking.shelf-${d.profile.shelf}`) : "" }}
              </div>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in summaryRows" :key="row.key" class="bread-compare__summary">
            <th scope="row">
              {{ row.label }}
            </th>
            <td v-for="(v, i) in row.values" :key="i" :class="{ 'bread-compare__max': row.max === v && v !== null && details.length > 1 }">
              {{ v === null ? "—" : `${v.toFixed(1)}%` }}
            </td>
          </tr>
          <tr class="bread-compare__divider">
            <th :colspan="details.length + 1">
              {{ $t("baking.ingredients") }}
            </th>
          </tr>
          <tr v-for="row in ingredientRows" :key="row.key">
            <th scope="row">
              {{ row.label }}
            </th>
            <td v-for="(v, i) in row.values" :key="i">
              {{ v === null ? "—" : `${v.toFixed(1)}%` }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { BakingRecipeDetailOut, BakingRecipeOut } from "~/lib/api/types/baking";
import { COUNTED_STAGES } from "~/lib/baking/workbench";

const props = defineProps<{
  items: BakingRecipeOut[];
  groupSlug: string;
}>();

const i18n = useI18n();
const api = useUserApi();
const details = ref<BakingRecipeDetailOut[]>([]);
const loading = ref(false);

watch(
  () => props.items.map(i => i.recipe.slug).join(","),
  async () => {
    loading.value = true;
    const results = await Promise.all(props.items.map(i => api.baking.getRecipe(i.recipe.slug)));
    details.value = results.map(r => r.data).filter((d): d is BakingRecipeDetailOut => !!d);
    loading.value = false;
  },
  { immediate: true },
);

const summaryRows = computed(() => {
  const metrics: [string, (d: BakingRecipeDetailOut) => number | null][] = [
    ["hydration-effective", d => d.profile.hydrationEffective],
    ["hydration-listed", d => d.profile.hydrationListed],
    ["fat", d => d.profile.fatPct],
    ["sugar", d => d.profile.sugarPct],
    ["egg", d => d.profile.eggPct],
    ["dairy", d => d.profile.dairyPct],
    ["salt", d => d.profile.saltPct],
    ["whole-grain", d => d.profile.wholeGrainPct],
    ["prefermented-flour", d => d.profile.prefermentedFlourPct],
    ["total", d => d.profile.totalPct],
  ];
  return metrics.map(([key, pick]) => {
    const values = details.value.map(pick);
    const numbers = values.filter((v): v is number => v !== null);
    const top = numbers.length ? Math.max(...numbers) : null;
    // mark the largest value only when the breads differ
    const differs = numbers.some(n => Math.abs(n - (top ?? 0)) > 0.05);
    return { key, label: i18n.t(`baking.metric-${key}`), values, max: top !== null && top > 0 && differs ? top : null };
  });
});

const ROLE_ORDER = ["flour", "starter", "liquid", "egg", "fat", "sugar", "salt", "yeast", "improver", "other", "inclusion"];

const ingredientRows = computed(() => {
  const rows = new Map<string, { key: string; label: string; role: string; values: (number | null)[] }>();
  details.value.forEach((d, col) => {
    for (const line of d.lines) {
      if (!(COUNTED_STAGES as readonly string[]).includes(line.stage) || line.percent === null) {
        continue;
      }
      const key = line.role === "flour" && line.flourClass ? `flour:${line.flourClass}` : `${line.role}:${line.displayName.toLowerCase()}`;
      const label = line.role === "flour" && line.flourClass ? i18n.t(`baking.flour-${line.flourClass}`) : line.displayName;
      const row = rows.get(key) ?? { key, label, role: line.role, values: details.value.map(() => null) };
      row.values[col] = (row.values[col] ?? 0) + line.percent;
      rows.set(key, row);
    }
  });
  return [...rows.values()].sort((a, b) => ROLE_ORDER.indexOf(a.role) - ROLE_ORDER.indexOf(b.role) || a.label.localeCompare(b.label));
});
</script>

<style scoped>
.bread-compare__scroll {
  overflow-x: auto;
}

.bread-compare__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.bread-compare__table th,
.bread-compare__table td {
  padding: 7px 10px;
  text-align: right;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  white-space: nowrap;
}

.bread-compare__table th[scope="row"],
.bread-compare__corner {
  text-align: left;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.bread-compare__table thead th {
  vertical-align: bottom;
  font-weight: 600;
  white-space: normal;
  min-width: 120px;
}

.bread-compare__table thead a {
  color: inherit;
  text-decoration: none;
}

.bread-compare__shelf {
  font-size: 11px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.bread-compare__summary td {
  font-weight: 500;
}

.bread-compare__max {
  color: rgb(var(--v-theme-primary));
  font-weight: 650 !important;
}

.bread-compare__divider th {
  padding-top: 16px;
  text-align: left;
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

@media (max-width: 600px) {
  .bread-compare__table {
    font-size: 12px;
  }

  .bread-compare__table th,
  .bread-compare__table td {
    padding: 6px 5px;
  }

  .bread-compare__table thead th {
    min-width: 0;
  }

  /* keep the row names in view when three breads do not fit */
  .bread-compare__table th[scope="row"],
  .bread-compare__corner {
    position: sticky;
    left: 0;
    z-index: 1;
    min-width: 96px;
    white-space: normal;
    background: rgb(var(--v-theme-surface));
  }
}
</style>
