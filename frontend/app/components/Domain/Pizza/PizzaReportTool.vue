<template>
  <div class="tool">
    <div class="tool__controls">
      <div class="tool__presets">
        <button v-for="key in presetKeys" :key="key" type="button" class="tool__preset" @click="dough = { ...PRESETS[key]! }">
          {{ $t(`pizza.report.preset.${key}`) }}
        </button>
      </div>
      <div v-for="ctl in MATCH_LEVERS" :key="ctl.lever" class="tool__ctl">
        <div class="tool__ctl-top">
          <span>{{ $t(`pizza.report.lever.${ctl.lever}.label`) }}</span>
          <b>{{ round(leverValue(ctl.lever, dough[ctl.lever], tempUnit)) }}{{ leverUnit(ctl.lever, tempUnit) }}</b>
        </div>
        <v-slider
          v-model="dough[ctl.lever]"
          :min="ctl.min"
          :max="ctl.max"
          :step="ctl.step"
          :aria-label="$t(`pizza.report.lever.${ctl.lever}.label`)"
          color="on-surface"
          track-color="on-surface"
          density="compact"
          hide-details
          thumb-size="14"
        />
      </div>
      <div class="tool__ctl">
        <div class="tool__ctl-top">
          {{ $t("pizza.report.shaped") }}
        </div>
        <InsightSegmented v-model="dough.pan" :options="panOptions" :label="$t('pizza.report.shaped')" small />
      </div>
      <div class="tool__ctl">
        <div class="tool__ctl-top">
          {{ $t("pizza.report.leavened-with") }}
        </div>
        <InsightSegmented v-model="dough.leavening" :options="leaveningOptions" :label="$t('pizza.report.leavened-with')" small />
      </div>
    </div>

    <ol class="tool__matches" aria-live="polite">
      <li v-for="(match, i) in matches" :key="match.key" class="tool__match">
        <div class="tool__match-head">
          <span class="tool__name"><span v-if="i" class="tool__or">{{ $t("pizza.report.or") }} </span>{{ nameOf(match.key) }}</span>
          <span class="tool__score">{{ $t("pizza.report.match", { percent: match.percent }) }}</span>
        </div>
        <div class="tool__meter">
          <i :style="{ width: `${match.percent}%`, background: FAMILY_COLOR[match.key] }" />
        </div>
        <ul v-if="match.fixes.length" class="tool__fixes">
          <li v-for="(fix, j) in match.fixes" :key="j">
            {{ fixText(fix) }}
          </li>
        </ul>
        <div v-else class="tool__ok">
          {{ $t("pizza.report.fix.none") }}
        </div>
      </li>
    </ol>
  </div>
</template>

<script setup lang="ts">
import InsightSegmented from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import type { CrustFamilyOut } from "~/lib/api/types/pizza";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import { FAMILY_COLOR, leverSweetText, leverUnit, leverValue } from "~/lib/pizza/report";
import { closestFamilies, MATCH_LEVERS, PRESETS, type Dough, type Fix } from "~/lib/pizza/report-match";

const props = defineProps<{
  families: CrustFamilyOut[];
  nameOf: (key: string) => string;
}>();

const i18n = useI18n();
const { tempUnit } = useYeastSettings();
const dough = ref<Dough>({ ...PRESETS["ny-slice"]! });
const presetKeys = Object.keys(PRESETS);

const panOptions = computed(() => [
  { value: "round" as const, label: i18n.t("pizza.report.round") },
  { value: "pan" as const, label: i18n.t("pizza.report.pan") },
]);
const leaveningOptions = computed(() => [
  { value: "yeast" as const, label: i18n.t("pizza.report.yeast") },
  { value: "powder" as const, label: i18n.t("pizza.report.powder") },
]);

const matches = computed(() => closestFamilies(props.families, dough.value));

function round(value: number) {
  return Math.round(value * 10) / 10;
}

function fixText(fix: Fix) {
  if (fix.kind !== "raise" && fix.kind !== "lower") return i18n.t(`pizza.report.fix.${fix.kind}`);
  const text = i18n.t(`pizza.report.fix.${fix.kind}`, {
    lever: i18n.t(`pizza.report.lever.${fix.lever}.name`),
    target: leverSweetText(fix.lever, fix.target, tempUnit.value),
  });
  return fix.inRange ? `${text} ${i18n.t("pizza.report.fix.in-range")}` : text;
}
</script>

<style scoped>
.tool {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 28px;
  margin-top: 14px;
  padding: 20px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
}

.tool__presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 16px;
}

.tool__preset {
  padding: 3px 10px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 999px;
  background: none;
  color: inherit;
  font: inherit;
  font-size: 12.5px;
  cursor: pointer;
}

.tool__preset:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.6);
}

.tool__ctl {
  margin-bottom: 12px;
}

.tool__ctl-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 2px;
  font-size: 13.5px;
}

.tool__ctl-top b {
  font-variant-numeric: tabular-nums;
}

.tool__matches {
  margin: 0;
  padding: 0;
  list-style: none;
}

.tool__match {
  padding: 12px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.tool__match:first-child {
  padding-top: 0;
}

.tool__match:last-child {
  border-bottom: 0;
}

.tool__match-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.tool__name {
  font-family: var(--report-serif);
  font-size: 20px;
  font-weight: 600;
}

.tool__or {
  margin-right: 4px;
}

.tool__or,
.tool__score {
  font-family: inherit;
  font-size: 13px;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-variant-numeric: tabular-nums;
}

.tool__meter {
  height: 4px;
  margin: 6px 0;
  border-radius: 2px;
  background: rgba(var(--v-theme-on-surface), 0.08);
}

.tool__meter i {
  display: block;
  height: 4px;
  border-radius: 2px;
  transition: width 0.25s;
}

.tool__fixes {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 14px;
}

.tool__ok {
  font-size: 14px;
  color: rgb(var(--v-theme-success));
}

@media (max-width: 820px) {
  .tool {
    grid-template-columns: 1fr;
  }
}
</style>
