<template>
  <div class="formula">
    <div class="formula__scroll">
      <table class="formula__table">
        <thead>
          <tr>
            <th scope="col" class="formula__name-col">
              {{ $t("baking.ingredient") }}
            </th>
            <th scope="col">
              {{ $t("baking.bakers-percent") }}
            </th>
            <th scope="col">
              {{ $t("baking.grams") }}
            </th>
            <th v-if="showBuild" scope="col">
              {{ $t("baking.build") }}
            </th>
            <th v-if="showBuild || showFinal" scope="col">
              {{ $t("baking.final-mix") }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.key" :class="{ 'formula__row--edited': row.edited }">
            <th scope="row" class="formula__name">
              {{ row.name }}
              <span v-if="row.isEstimated" class="formula__estimated">{{ $t("baking.estimated") }}</span>
              <span v-if="isLocked(row)" class="formula__calculated">{{ $t("baking.yeast-calculated") }}</span>
            </th>
            <td>
              <div class="formula__pct">
                <input
                  v-if="editable(row)"
                  type="text"
                  inputmode="decimal"
                  :value="show(round(row.pct, row.role === 'yeast' ? 3 : 2))"
                  :aria-label="$t('baking.percent-of', { name: row.name })"
                  @change="onPct(row, ($event.target as HTMLInputElement).value)"
                >
                <span v-else>{{ round(row.pct, row.role === 'yeast' ? 3 : 2) }}</span>
                <button
                  v-if="row.edited"
                  type="button"
                  class="formula__reset"
                  :aria-label="$t('baking.reset-row', { name: row.name })"
                  @click="emit('reset', row.key)"
                >
                  <v-icon :icon="$globals.icons.refresh" size="14" />
                </button>
              </div>
            </td>
            <td class="formula__grams">
              {{ displayRowGrams(row.role, row.grams) }}
            </td>
            <td v-if="showBuild" class="formula__grams formula__muted">
              {{ row.buildG > minShown(row) ? displayRowGrams(row.role, row.buildG) : "—" }}
            </td>
            <td v-if="showBuild || showFinal" class="formula__grams" :class="{ formula__changed: showFinal && Math.abs(row.finalG - row.grams) > 0.05 }">
              {{ row.finalG > minShown(row) ? displayRowGrams(row.role, row.finalG) : "—" }}
            </td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">
              {{ $t("baking.total-dough") }}
            </th>
            <td>
              {{ round(totalPct, 1) }}%
            </td>
            <td class="formula__grams">
              {{ displayGrams(shownTotal) }}
            </td>
            <td v-if="showBuild" class="formula__grams formula__muted">
              {{ displayGrams(buildTotal) }}
            </td>
            <td v-if="showBuild || showFinal" class="formula__grams">
              {{ displayGrams(finalTotal) }}
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
    <p v-if="note !== ''" class="formula__note">
      {{ note ?? (showFinal ? $t("baking.on-hand-note") : $t("baking.flour-fixed")) }}
    </p>
    <p v-if="Math.abs(shownTotal - doughG) > 0.5" class="formula__note">
      {{ $t("baking.rounding-note", { shown: displayGrams(shownTotal), target: displayGrams(doughG) }) }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { displayGrams, displayRowGrams } from "~/lib/baking/math";
import type { WorkRow } from "~/lib/baking/workbench";
import { useNumberText } from "~/composables/use-number-text";

const props = defineProps<{
  rows: WorkRow[];
  totalPct: number;
  doughG: number;
  showBuild: boolean;
  /** With a preferment on hand: grams are the formula, the final mix is what goes in the bowl. Percentages are locked. */
  showFinal?: boolean;
  /** Rows the yeast clock sets. They show their amount but cannot be edited. */
  lockedKeys?: string[];
  /** No percentage can be edited here, as in the Dough Calculator, which edits its formula elsewhere. */
  readonly?: boolean;
  /** A note under the table instead of the usual one. An empty string shows none. */
  note?: string;
}>();

const emit = defineEmits<{
  (e: "pct", key: string, pct: number): void;
  (e: "reset", key: string): void;
}>();

const { read, show } = useNumberText();

function round(n: number, places: number) {
  return Number(n.toFixed(places));
}

function isLocked(row: WorkRow) {
  return !!props.lockedKeys?.includes(row.key);
}

// flour is the 100% that everything else hangs on; change it with the flour mix instead
function editable(row: WorkRow) {
  return !props.readonly && !props.showFinal && !isLocked(row) && row.role !== "flour" && row.role !== "starter" && !row.lines.some(l => l.synthetic);
}

/** Yeast shows down to 0.01 g; other rows hide crumbs under 0.05 g. */
function minShown(row: WorkRow) {
  return row.role === "yeast" ? 0.005 : 0.05;
}

function onPct(row: WorkRow, raw: string) {
  const value = read(raw);
  if (value !== null && value >= 0) {
    emit("pct", row.key, value);
  }
}

const shownTotal = computed(() => props.rows.reduce((s, r) => s + Number(displayRowGrams(r.role, r.grams)), 0));
const buildTotal = computed(() => props.rows.reduce((s, r) => s + r.buildG, 0));
const finalTotal = computed(() => props.rows.reduce((s, r) => s + r.finalG, 0));
</script>

<style scoped>
.formula__scroll {
  overflow-x: auto;
}

.formula__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.formula__table th,
.formula__table td {
  padding: 8px 10px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  text-align: right;
  white-space: nowrap;
}

.formula__table thead th {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.formula__name-col,
.formula__name {
  text-align: left !important;
}

.formula__name {
  font-weight: 500;
  white-space: normal !important;
  min-width: 120px;
}

.formula__estimated {
  margin-left: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: rgb(var(--v-theme-warning));
}

.formula__calculated {
  margin-left: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
}

.formula__pct {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
}

.formula__pct input {
  width: 72px;
  height: 30px;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 8px;
  text-align: right;
  font: inherit;
  color: inherit;
  background: transparent;
}

.formula__pct input:focus {
  outline: 2px solid rgba(var(--v-theme-primary), 0.6);
  outline-offset: 1px;
}

.formula__row--edited .formula__pct input {
  border-color: rgb(var(--v-theme-primary));
}

.formula__reset {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border: 0;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: inherit;
  cursor: pointer;
}

.formula__grams {
  font-weight: 600;
}

.formula__changed {
  color: rgb(var(--v-theme-primary));
}

@media (max-width: 480px) {
  .formula__table {
    font-size: 13px;
  }

  .formula__table th,
  .formula__table td {
    padding: 8px 3px;
  }

  .formula__table thead th {
    white-space: normal;
    font-size: 10.5px;
    letter-spacing: 0.02em;
    vertical-align: bottom;
  }

  .formula__name {
    min-width: 72px;
  }

  .formula__pct input {
    width: 60px;
    padding: 0 4px;
  }
}

.formula__muted {
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.formula__table tfoot th,
.formula__table tfoot td {
  border-bottom: 0;
  font-weight: 650;
  text-align: right;
}

.formula__table tfoot th {
  text-align: left;
}

.formula__note {
  margin: 6px 0 0;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
</style>
