<template>
  <section class="tl" :aria-label="$t('baking.timeline.title')">
    <header class="tl__head">
      <div class="tl__ready">
        <span class="tl__ready-label">{{ $t("baking.ready-by") }}</span>
        <BakeReadyBy v-model="readyBy" />
      </div>
      <div class="tl__head-actions">
        <InsightSegmented
          v-model="tempUnit"
          :options="unitOptions"
          :label="$t('baking.yeast-clock.unit')"
          small
        />
        <slot name="actions" />
      </div>
    </header>

    <p v-if="starts.length" class="tl__start">
      {{ $t("baking.timeline.start-at", { time: formatTime(starts[0]!), total: hoursText(totalHours) }) }}
    </p>

    <ol class="tl__list">
      <li
        v-for="(step, i) in steps"
        :key="step.key"
        class="tl__step"
        :class="[`tl__step--${step.phase}`, { 'tl__step--skipped': step.skipped, 'tl__step--lead': step.lead }]"
      >
        <span class="tl__when">{{ showsTime(step) ? formatTime(starts[i]!) : "" }}</span>
        <span class="tl__dot" aria-hidden="true" />
        <div class="tl__body">
          <div class="tl__title-row">
            <span class="tl__title">{{ step.title || $t(step.titleKey ?? "") }}</span>
            <span v-if="!showsFields(step)" class="tl__dur">
              <template v-if="step.skipped">{{ $t("baking.timeline.on-hand") }}</template>
              <template v-else>
                {{ step.hours > 0 ? hoursText(step.hours) : "" }}<template v-if="step.tempF && step.hours > 0"> · {{ tempText(step.tempF) }}</template>
              </template>
            </span>
          </div>

          <!-- Preferment: how much, on hand or built, and its build time. -->
          <template v-if="step.phase === 'preferment' && step.lead">
            <slot name="preferment" />
            <div v-if="timed && preferment && !prefermentReady" class="tl__fields">
              <BaseNumberInput
                :model-value="round(preferment.hours)"
                :min="0"
                hide-controls
                suffix="h"
                :label="$t('baking.timeline.warm')"
                v-bind="fieldProps"
                @update:model-value="setPreferment('hours', $event)"
              />
              <BaseNumberInput
                :model-value="showTemp(preferment.tempF)"
                hide-controls
                :suffix="unitSuffix"
                :label="$t('baking.timeline.temp')"
                v-bind="fieldProps"
                @update:model-value="setPreferment('tempF', $event)"
              />
              <BaseNumberInput
                :model-value="round(preferment.coldHours)"
                :min="0"
                hide-controls
                suffix="h"
                :label="$t('baking.timeline.then-fridge')"
                v-bind="fieldProps"
                @update:model-value="setPreferment('coldHours', $event)"
              />
            </div>
            <div v-if="result && preferment && !prefermentReady && prefermentFlourG > 0" class="tl__yeast tl__yeast--small">
              <v-icon :icon="$globals.icons.breadSlice" size="16" />
              <span>{{ $t("baking.yeast-clock.in-preferment", { name: prefermentName }) }}</span>
              <strong>{{ grams(prefermentYeastG) }} g</strong>
              <span class="tl__muted">{{ $t("baking.yeast-clock.of-its-flour", { pct: pctText(result.prefermentPct) }) }}</span>
            </div>
          </template>

          <!-- Mix: dough temperature, water, and the yeast for the final mix. -->
          <template v-else-if="step.phase === 'mix' && step.lead">
            <div v-if="result" class="tl__yeast" aria-live="polite">
              <v-icon :icon="$globals.icons.breadSlice" size="18" />
              <span>{{ $t("baking.yeast-clock.final-mix", { name: yeastName }) }}</span>
              <strong>{{ grams(finalG) }} g</strong>
              <span class="tl__muted">{{ pctText(result.finalPct) }}</span>
            </div>
            <div v-if="timed" class="tl__fields">
              <BaseNumberInput
                :model-value="plan.mixTempF === null ? null : showTemp(plan.mixTempF)"
                hide-controls
                :suffix="unitSuffix"
                :label="$t('baking.yeast-clock.mix-temp')"
                v-bind="fieldProps"
                class="tl__field--wide"
                @update:model-value="setTemp('mixTempF', $event)"
              />
              <span v-if="plan.mixTempF !== null" class="tl__muted tl__note">{{ waterText }}</span>
            </div>
            <slot name="mix" />
          </template>

          <div v-else-if="step.phase === 'bulk' && showsFields(step)" class="tl__fields">
            <BaseNumberInput
              :model-value="round(phases.bulk)"
              :min="0"
              hide-controls
              suffix="h"
              :label="$t('baking.timeline.hours')"
              v-bind="fieldProps"
              @update:model-value="setPhase('bulk', $event)"
            />
            <BaseNumberInput
              :model-value="showTemp(plan.roomTempF)"
              hide-controls
              :suffix="unitSuffix"
              :label="$t('baking.yeast-clock.room-temp')"
              v-bind="fieldProps"
              @update:model-value="setTemp('roomTempF', $event)"
            />
          </div>

          <div v-else-if="step.phase === 'cold' && showsFields(step)" class="tl__fields">
            <BaseNumberInput
              :model-value="round(phases.cold)"
              :min="0"
              hide-controls
              suffix="h"
              :label="$t('baking.timeline.hours')"
              v-bind="fieldProps"
              @update:model-value="setPhase('cold', $event)"
            />
            <BaseNumberInput
              :model-value="showTemp(plan.coldTempF)"
              hide-controls
              :suffix="unitSuffix"
              :label="$t('baking.yeast-clock.cold-temp')"
              v-bind="fieldProps"
              @update:model-value="setTemp('coldTempF', $event)"
            />
          </div>

          <div v-else-if="step.phase === 'proof' && showsFields(step)" class="tl__fields">
            <BaseNumberInput
              :model-value="round(phases.proof)"
              :min="0"
              hide-controls
              suffix="h"
              :label="$t('baking.timeline.hours')"
              v-bind="fieldProps"
              @update:model-value="setPhase('proof', $event)"
            />
            <span class="tl__muted tl__note">{{ $t("baking.timeline.at-room", { temp: tempText(plan.roomTempF) }) }}</span>
          </div>

          <div v-if="timed && step.phase === 'bulk' && step.lead && !hasColdStep" class="tl__add">
            <v-btn variant="text" size="small" rounded="lg" :prepend-icon="$globals.icons.snowflake" @click="setPhase('cold', 12)">
              {{ $t("baking.timeline.add-fridge") }}
            </v-btn>
          </div>
        </div>
      </li>
    </ol>

    <template v-if="result">
      <v-alert
        v-if="statusText"
        type="warning"
        variant="tonal"
        density="compact"
        class="text-body-2"
        role="status"
      >
        {{ statusText }}
      </v-alert>
      <v-alert v-if="result.outsideChart" type="info" variant="tonal" density="compact" class="text-body-2">
        {{ $t("baking.yeast-clock.outside-chart") }}
      </v-alert>
      <p v-if="result.prefermentIsEnough" class="tl__muted mb-0">
        {{ $t("baking.yeast-clock.preferment-enough", { name: prefermentName }) }}
      </p>
    </template>

    <slot name="footer" />

    <v-expansion-panels v-if="result" variant="accordion" class="tl__help">
      <v-expansion-panel elevation="0">
        <v-expansion-panel-title>
          <v-icon :icon="$globals.icons.informationOutline" size="18" class="mr-2" />
          {{ $t("baking.yeast-clock.how-title") }}
        </v-expansion-panel-title>
        <v-expansion-panel-text>
          <BaseNumberInput
            :model-value="adjustmentPct"
            hide-controls
            suffix="%"
            :label="$t('baking.yeast-clock.adjustment')"
            :hint="$t('baking.timeline.adjustment-hint')"
            persistent-hint
            density="compact"
            variant="outlined"
            class="tl__adjust mb-3"
            @update:model-value="adjustmentPct = $event ?? 0"
          />
          <p>{{ $t("baking.yeast-clock.air-note") }}</p>
          <p>{{ $t("baking.yeast-clock.how-chart") }}</p>
          <p>{{ $t("baking.yeast-clock.how-temperature") }}</p>
          <p>{{ $t("baking.yeast-clock.how-mix") }}</p>
          <p>{{ $t("baking.yeast-clock.how-short") }}</p>
          <p>{{ $t("baking.yeast-clock.how-preferment") }}</p>
          <p>{{ $t("baking.yeast-clock.how-types") }}</p>
          <p class="mb-0">
            {{ $t("baking.yeast-clock.how-limits") }}
          </p>
        </v-expansion-panel-text>
      </v-expansion-panel>
    </v-expansion-panels>
  </section>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakeReadyBy from "~/components/Domain/Baking/BakeReadyBy.vue";
import { useYeastSettings, type TempUnit } from "~/composables/use-yeast-settings";
import { phaseHours, setPhaseHours, timelineStarts, type PrefermentBuild, type TimelineStep } from "~/lib/baking/timeline";
import { cToF, fToC, roundYeastGrams, type FermentationPlan, type YeastResult } from "~/lib/baking/yeast";

const props = defineProps<{
  steps: TimelineStep[];
  plan: FermentationPlan;
  /** The preferment build, or null without a commercial-yeast preferment to build. */
  preferment?: PrefermentBuild | null;
  /** The preferment is on hand, so its build is skipped. */
  prefermentReady?: boolean;
  /** The plan times the fermentation, so its fields can change. */
  timed: boolean;
  /** Null when the yeast is as written or the clock does not apply. */
  result: YeastResult | null;
  yeastName: string;
  prefermentName?: string;
  /** All flour in the dough, for grams. */
  flourG: number;
  /** Flour in the preferment that is built, for its yeast. */
  prefermentFlourG?: number;
}>();

const emit = defineEmits<{
  "update:plan": [value: FermentationPlan];
  "update:preferment": [value: PrefermentBuild];
}>();

const readyBy = defineModel<string>("readyBy", { required: true });

const i18n = useI18n();
const { tempUnit, adjustmentPct } = useYeastSettings();

const unitOptions: SegmentedOption<TempUnit>[] = [
  { value: "F", label: "°F" },
  { value: "C", label: "°C" },
];
const unitSuffix = computed(() => (tempUnit.value === "C" ? "°C" : "°F"));
const fieldProps = { density: "compact", variant: "outlined", hideDetails: true, class: "tl__field" } as const;

const prefermentFlourG = computed(() => props.prefermentFlourG ?? 0);
const phases = computed(() => phaseHours(props.plan));
const hasColdStep = computed(() => props.steps.some(s => s.phase === "cold"));

const starts = computed(() => {
  const target = new Date(readyBy.value);
  return Number.isNaN(target.getTime()) ? [] : timelineStarts(props.steps, target);
});
const totalHours = computed(() => props.steps.reduce((t, s) => t + Math.max(0, s.hours), 0));

/** A preferment with nothing to build has no start time of its own. */
function showsTime(step: TimelineStep) {
  return !step.skipped && !(step.phase === "preferment" && step.hours <= 0);
}

function showsFields(step: TimelineStep) {
  return props.timed && step.lead && ["bulk", "cold", "proof"].includes(step.phase);
}

function parse(value: string | number | null): number | null {
  const n = typeof value === "string" ? Number.parseFloat(value) : value;
  return typeof n === "number" && Number.isFinite(n) ? n : null;
}

function round(n: number) {
  return Math.round(n * 100) / 100;
}

function showTemp(tempF: number) {
  const v = tempUnit.value === "C" ? fToC(tempF) : tempF;
  return Math.round(v * 10) / 10;
}

function tempText(tempF: number) {
  return `${Math.round(showTemp(tempF))}${unitSuffix.value}`;
}

function toF(value: number) {
  return tempUnit.value === "C" ? cToF(value) : value;
}

function setPhase(phase: "bulk" | "cold" | "proof", value: string | number | null) {
  emit("update:plan", setPhaseHours(props.plan, phase, parse(value) ?? 0));
}

function setTemp(key: "roomTempF" | "coldTempF" | "mixTempF", value: string | number | null) {
  const n = parse(value);
  if (key === "mixTempF") {
    emit("update:plan", { ...props.plan, mixTempF: n === null ? null : toF(n) });
  }
  else if (n !== null) {
    emit("update:plan", { ...props.plan, [key]: toF(n) });
  }
}

function setPreferment(key: "hours" | "tempF" | "coldHours", value: string | number | null) {
  const n = parse(value);
  if (n === null || !props.preferment) return;
  emit("update:preferment", { ...props.preferment, [key]: key === "tempF" ? toF(n) : Math.max(0, n) });
}

const finalG = computed(() => ((props.result?.finalPct ?? 0) * props.flourG) / 100);
const prefermentYeastG = computed(() => ((props.result?.prefermentPct ?? 0) * prefermentFlourG.value) / 100);

function grams(g: number) {
  return roundYeastGrams(g).toLocaleString(i18n.locale.value, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function pctText(pct: number) {
  return `${pct.toLocaleString(i18n.locale.value, { maximumFractionDigits: 3 })}%`;
}

function hoursText(h: number) {
  const total = Math.round(h * 60);
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  if (!hours) {
    return i18n.t("pizza.dough-calc.minutes", { m: minutes });
  }
  return minutes ? i18n.t("pizza.dough-calc.hours-minutes", { h: hours, m: minutes }) : i18n.t("pizza.dough-calc.hours", { h: hours });
}

function formatTime(date: Date) {
  return date.toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}

const statusText = computed(() => {
  switch (props.result?.status) {
    case "no-time": return i18n.t("baking.yeast-clock.no-time");
    case "too-short": return i18n.t("baking.yeast-clock.too-short");
    case "too-long": return i18n.t("baking.yeast-clock.too-long");
    default: return "";
  }
});

/** Water for the target dough temperature: 3 × target − room − flour − friction, with the flour at room temperature. */
const waterText = computed(() => {
  const target = props.plan.mixTempF ?? 0;
  const room = props.plan.roomTempF;
  const water = (friction: number) => `${Math.round(showTemp(3 * target - 2 * room - friction))}${unitSuffix.value}`;
  return i18n.t("baking.timeline.water", { hand: water(7), mixer: water(22) });
});
</script>

<style scoped>
.tl {
  display: grid;
  gap: 12px;
}

.tl__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
}

.tl__ready,
.tl__head-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.tl__ready-label {
  font-size: 14px;
  font-weight: 600;
}

.tl__start {
  margin: -4px 0 0;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.tl__list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.tl__step {
  position: relative;
  display: grid;
  grid-template-columns: 112px 18px minmax(0, 1fr);
  gap: 0 10px;
  padding-bottom: 14px;
}

/* The line between the dots. */
.tl__step::before {
  content: "";
  position: absolute;
  left: calc(112px + 10px + 8px);
  top: 14px;
  bottom: -2px;
  width: 2px;
  background: rgba(var(--v-theme-on-surface), 0.1);
}

.tl__step:last-child::before {
  display: none;
}

.tl__when {
  padding-top: 1px;
  font-size: 13px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  text-align: right;
  color: rgb(var(--v-theme-primary));
  white-space: nowrap;
}

.tl__dot {
  position: relative;
  z-index: 1;
  width: 12px;
  height: 12px;
  margin: 4px 3px 0;
  border: 2px solid rgba(var(--v-theme-on-surface), 0.3);
  border-radius: 50%;
  background: rgb(var(--v-theme-surface));
}

.tl__step--lead:not(.tl__step--other) .tl__dot {
  border-color: rgb(var(--v-theme-primary));
  background: rgb(var(--v-theme-primary));
}

.tl__step--skipped .tl__dot {
  border-style: dashed;
  background: rgb(var(--v-theme-surface));
}

.tl__body {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.tl__title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 2px 12px;
  font-size: 14px;
}

.tl__title {
  font-weight: 500;
}

.tl__step--lead:not(.tl__step--other) .tl__title {
  font-weight: 650;
}

.tl__dur {
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.tl__fields {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.tl__fields :deep(.tl__field) {
  flex: 1 1 104px;
  max-width: 132px;
}

.tl__fields :deep(.tl__field--wide) {
  flex-basis: 150px;
  max-width: 180px;
}

.tl__note {
  flex: 1 1 200px;
}

.tl__muted {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.tl__yeast {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  background: rgba(var(--v-theme-primary), 0.1);
}

.tl__yeast strong {
  font-size: 16px;
  color: rgb(var(--v-theme-primary));
}

.tl__yeast--small {
  padding: 6px 10px;
  font-size: 13px;
  background: rgba(var(--v-theme-primary), 0.06);
}

.tl__yeast--small strong {
  font-size: 14px;
}

.tl__add {
  margin: -4px 0 0 -8px;
}

.tl__help :deep(.v-expansion-panel) {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 10px;
}

.tl__help p {
  font-size: 13.5px;
  line-height: 1.55;
}

.tl__adjust {
  max-width: 260px;
}

@media (max-width: 600px) {
  .tl__step {
    grid-template-columns: 78px 18px minmax(0, 1fr);
  }

  .tl__step::before {
    left: calc(78px + 10px + 8px);
  }

  .tl__when {
    font-size: 12px;
    white-space: normal;
  }
}
</style>
