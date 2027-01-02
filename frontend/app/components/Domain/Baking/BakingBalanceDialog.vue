<template>
  <v-dialog v-model="open" max-width="960" :fullscreen="xs" scrollable>
    <v-card class="balance" :rounded="xs ? 0 : 'xl'">
      <header class="balance__head">
        <div>
          <div class="balance__overline">
            {{ recipeName }}
          </div>
          <h2 class="balance__title">
            {{ $t("baking.balance.title") }}
          </h2>
        </div>
        <v-btn icon variant="text" size="small" :aria-label="$t('general.close')" @click="open = false">
          <v-icon :icon="$globals.icons.close" />
        </v-btn>
      </header>

      <v-card-text class="balance__body">
        <div class="balance__chart">
          <BakingBalanceChart
            :start="bal.start.value"
            :spot="bal.spot.value"
            :outline="bal.outline.value"
            :peers="peers"
            :hold="bal.hold.value"
            @goal="bal.moveTo"
          />
          <p class="balance__hint">
            {{ $t("baking.balance.hint") }}
          </p>
          <div class="balance__holds">
            <button
              v-for="h in HOLDS"
              :key="h"
              type="button"
              class="balance__hold"
              :class="{ 'balance__hold--on': bal.hold.value === h }"
              :aria-pressed="bal.hold.value === h"
              @click="bal.hold.value = bal.hold.value === h ? null : h"
            >
              <v-icon :icon="bal.hold.value === h ? $globals.icons.lock : $globals.icons.lockOpen" size="14" />
              {{ $t(`baking.balance.hold-${h}`) }}
            </button>
            <span v-if="peers.length" class="balance__legend">
              <i class="balance__legend-dot" />{{ $t("baking.balance.other-versions", { count: peers.length }) }}
            </span>
          </div>
        </div>

        <div>
          <table class="balance__rows">
            <tbody>
              <tr v-for="(row, i) in bal.model.value.rows" :key="row.key">
                <th scope="row" class="balance__name">
                  {{ row.name }}
                </th>
                <td class="balance__amt">
                  <span v-if="changed(i)" class="balance__was">{{ fmt(row.pct) }}</span>
                  <input
                    type="text"
                    inputmode="decimal"
                    :value="show(round(bal.state.value.amounts[i]!))"
                    :aria-label="$t('baking.percent-of', { name: row.name })"
                    @change="onAmount(i, ($event.target as HTMLInputElement).value)"
                  >%
                </td>
                <td class="balance__grams" :class="{ 'balance__grams--changed': changed(i) }">
                  {{ displayGrams(flourG * bal.state.value.amounts[i]! / 100) }} g
                </td>
                <td class="balance__lock">
                  <v-btn
                    icon
                    variant="text"
                    size="x-small"
                    :aria-pressed="!bal.state.value.free[i]"
                    :aria-label="$t(bal.state.value.free[i] ? 'baking.balance.keep-row' : 'baking.balance.free-row', { name: row.name })"
                    @click="bal.toggleFree(i)"
                  >
                    <v-icon :icon="bal.state.value.free[i] ? $globals.icons.lockOpen : $globals.icons.lock" :class="{ 'balance__lock--free': bal.state.value.free[i] }" size="16" />
                  </v-btn>
                </td>
              </tr>
            </tbody>
          </table>
          <p class="balance__small">
            {{ $t("baking.balance.rows-note") }}
          </p>

          <div class="balance__numbers">
            <div v-for="n in numbers" :key="n.key">
              <span class="balance__label">{{ n.label }}</span>
              <span class="balance__value">
                <span v-if="Math.abs(n.after - n.before) >= 0.05" class="balance__was">{{ fmt(n.before) }} →</span>
                {{ fmt(n.after) }}%
              </span>
            </div>
          </div>
          <p v-if="bal.notes.value.length" class="balance__notes" :class="{ 'balance__notes--stopped': bal.stopped.value }">
            {{ bal.notes.value.map(n => $t(`baking.balance.expect-${n}`)).join(" ") }}
          </p>
        </div>
      </v-card-text>

      <footer class="balance__foot">
        <v-btn variant="text" rounded="lg" @click="bal.reset">
          {{ $t("baking.balance.reset") }}
        </v-btn>
        <div class="balance__actions">
          <v-btn variant="text" rounded="lg" @click="open = false">
            {{ $t("general.cancel") }}
          </v-btn>
          <v-btn color="primary" variant="flat" rounded="lg" :disabled="!Object.keys(bal.edits.value).length" @click="apply">
            {{ $t("baking.balance.apply") }}
          </v-btn>
        </div>
      </footer>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { useDisplay } from "vuetify";
import BakingBalanceChart from "~/components/Domain/Baking/BakingBalanceChart.vue";
import { useBalancePeers, useDoughBalance } from "~/composables/use-dough-balance";
import { useNumberText } from "~/composables/use-number-text";
import { displayGrams } from "~/lib/baking/math";
import type { WorkRow } from "~/lib/baking/workbench";

const props = defineProps<{
  rows: WorkRow[];
  lockedKeys: string[];
  flourG: number;
  slug: string;
  recipeName: string;
}>();

const open = defineModel<boolean>({ default: false });
const emit = defineEmits<{
  (e: "apply", edits: Record<string, number>): void;
}>();

const HOLDS = ["water", "fat"] as const;
const i18n = useI18n();
const { xs } = useDisplay();
const { read, show } = useNumberText();
const bal = useDoughBalance(toRef(props, "rows"), toRef(props, "lockedKeys"));
const { peers, load } = useBalancePeers(toRef(props, "slug"));

watch(open, (v) => {
  if (!v) return;
  bal.reset();
  bal.hold.value = null;
  load().catch(() => undefined);
}, { immediate: true });

const round = (n: number) => Math.round(n * 10) / 10;
const fmt = (n: number) => round(n).toLocaleString();
const changed = (i: number) => Math.abs(bal.state.value.amounts[i]! - bal.model.value.rows[i]!.pct) >= 0.05;

const numbers = computed(() => [
  { key: "water", label: i18n.t("baking.balance.water-all"), before: bal.start.value.water, after: bal.spot.value.water },
  { key: "listed", label: i18n.t("baking.balance.liquids-written"), before: bal.listed.value.before, after: bal.listed.value.after },
  { key: "fat", label: i18n.t("baking.balance.axis-fat"), before: bal.start.value.fat, after: bal.spot.value.fat },
]);

function onAmount(index: number, raw: string) {
  const value = read(raw);
  if (value !== null && value >= 0) {
    bal.setAmount(index, value);
  }
}

function apply() {
  emit("apply", bal.edits.value);
  open.value = false;
}
</script>

<style scoped>
.balance__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 20px 24px 0;
}

.balance__overline {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.balance__title {
  margin: 2px 0 0;
  font-size: 20px;
  font-weight: 600;
}

.balance__body {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 28px;
  padding: 16px 24px 8px !important;
}

.balance__hint,
.balance__small {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.balance__holds {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
}

.balance__hold {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 11px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.15);
  border-radius: 999px;
  background: none;
  color: inherit;
  font-size: 13px;
  cursor: pointer;
}

.balance__hold--on {
  border-color: rgb(var(--v-theme-on-surface));
}

.balance__legend {
  margin-left: auto;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.balance__legend-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 6px;
  border-radius: 50%;
  background: rgba(var(--v-theme-on-surface), 0.28);
}

.balance__rows {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.balance__rows th,
.balance__rows td {
  padding: 6px 4px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.balance__name {
  text-align: left;
  font-weight: 500;
}

.balance__amt,
.balance__grams {
  text-align: right;
  white-space: nowrap;
}

.balance__amt input {
  width: 62px;
  height: 28px;
  padding: 0 6px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: right;
}

.balance__amt input:hover,
.balance__amt input:focus {
  border-color: rgba(var(--v-theme-on-surface), 0.15);
  outline: none;
}

.balance__was {
  margin-right: 6px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.4);
  text-decoration: line-through;
}

.balance__value .balance__was {
  text-decoration: none;
}

.balance__grams {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.balance__grams--changed {
  color: rgb(var(--v-theme-primary));
}

.balance__lock {
  width: 36px;
  text-align: right;
}

.balance__lock--free {
  opacity: 0.35;
}

.balance__numbers {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 16px;
}

.balance__label {
  display: block;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.balance__value {
  font-size: 15px;
  font-variant-numeric: tabular-nums;
}

.balance__notes {
  margin: 12px 0 0;
  font-size: 13.5px;
}

.balance__notes--stopped {
  color: rgb(var(--v-theme-primary));
}

.balance__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px 16px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.balance__actions {
  display: flex;
  gap: 6px;
}

@media (max-width: 760px) {
  .balance__body {
    grid-template-columns: 1fr;
  }
}
</style>
