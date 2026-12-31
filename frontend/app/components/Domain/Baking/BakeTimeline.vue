<template>
  <section class="tl" :class="`tl--${layout}`" :aria-label="$t('baking.timeline.title')">
    <!-- The controls a step carries, shared by both layouts. -->
    <DefineStepBody v-slot="{ step }">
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
            :disabled="locked"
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
            :disabled="locked"
            v-bind="fieldProps"
            @update:model-value="setPreferment('coldHours', $event)"
          />
        </div>
        <div v-if="result && preferment && !prefermentReady && prefermentFlourG > 0 && !listsYeast('build')" class="tl__yeast tl__yeast--small">
          <v-icon :icon="$globals.icons.breadSlice" size="16" />
          <span>{{ $t("baking.yeast-clock.in-preferment", { name: prefermentName }) }}</span>
          <strong>{{ grams(prefermentYeastG) }} g</strong>
          <span class="tl__muted">{{ $t("baking.yeast-clock.of-its-flour", { pct: pctText(result.prefermentPct) }) }}</span>
        </div>
      </template>

      <!-- Mix: dough temperature, water, and the yeast for the final mix. -->
      <template v-else-if="step.phase === 'mix' && step.lead">
        <div v-if="result && !listsYeast('final')" class="tl__yeast" aria-live="polite">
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
          :disabled="locked"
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
          :disabled="locked"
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
          :disabled="locked"
          v-bind="fieldProps"
          @update:model-value="setPhase('proof', $event)"
        />
        <span class="tl__muted tl__note">{{ $t("baking.timeline.at-room", { temp: tempText(plan.roomTempF) }) }}</span>
      </div>

      <div v-if="timed && !locked && step.phase === 'bulk' && step.lead && !hasColdStep" class="tl__add">
        <v-btn variant="text" size="small" rounded="lg" :prepend-icon="$globals.icons.snowflake" @click="setPhase('cold', 12)">
          {{ $t("baking.timeline.add-fridge") }}
        </v-btn>
      </div>
    </DefineStepBody>

    <!-- How long a step takes, its temperature, and the oven. -->
    <DefineStepMeta v-slot="{ step, index }">
      <div v-if="!showsFields(step) && (step.skipped || step.hours > 0 || step.tempF)" class="tl__chips">
        <span v-if="step.skipped" class="tl__chip">{{ $t("baking.timeline.on-hand") }}</span>
        <template v-else>
          <span v-if="step.hours > 0" class="tl__chip">
            <v-icon :icon="$globals.icons.timer" size="14" />{{ hoursText(step.hours) }}
          </span>
          <span v-if="step.tempF && !step.oven" class="tl__chip">
            <v-icon :icon="step.phase === 'cold' ? $globals.icons.snowflake : $globals.icons.thermometer" size="14" />{{ tempText(step.tempF) }}
          </span>
        </template>
      </div>
      <div v-if="step.oven" class="tl__oven" role="note">
        <v-icon :icon="$globals.icons.stove" size="22" />
        <div>
          <div class="tl__oven-temp">
            {{ ovenText(step.oven) }}
            <span class="tl__oven-alt">{{ ovenAltText(step.oven) }}</span>
          </div>
          <div class="tl__oven-note">
            <template v-if="step.oven.note">
              {{ step.oven.note }} ·
            </template>
            <template v-if="starts[index]">
              {{ $t("baking.timeline.preheat-at", { time: formatTime(preheatAt(starts[index]!, step.oven)) }) }}
            </template>
          </div>
        </div>
      </div>
    </DefineStepMeta>

    <header class="tl__head">
      <div v-if="starts.length" class="tl__when-card">
        <div class="tl__ready">
          <span class="tl__ready-label">{{ $t("baking.timeline.ready") }}</span>
          <strong class="tl__ready-time">{{ formatTime(readyAt) }}</strong>
        </div>
        <div class="tl__start">
          {{ $t("baking.timeline.start-at", { time: mode === "now" ? $t("baking.timeline.now") : formatTime(starts[0]!), total: hoursText(totalHours) }) }}
        </div>
      </div>
      <div class="tl__head-actions">
        <BakeReadyBy
          v-model:mode="mode"
          v-model:fit="fit"
          v-model:ready-by="readyBy"
          :available-hours="availableHours"
          :fit-applies="timed"
        />
        <InsightSegmented
          v-model="layout"
          :options="layoutOptions"
          :label="$t('recipe-layout.title')"
          small
        />
        <InsightSegmented
          v-model="tempUnit"
          :options="unitOptions"
          :label="$t('baking.yeast-clock.unit')"
          small
        />
        <slot name="actions" />
      </div>
    </header>

    <div v-if="bakeOven" class="tl__oven tl__oven--banner" role="note">
      <v-icon :icon="$globals.icons.stove" size="28" />
      <div>
        <div class="tl__oven-label">
          {{ $t("baking.timeline.oven") }}
        </div>
        <div class="tl__oven-temp">
          {{ ovenText(bakeOven.oven) }}
          <span class="tl__oven-alt">{{ ovenAltText(bakeOven.oven) }}</span>
        </div>
        <div v-if="bakeOven.oven.note || bakeOven.start" class="tl__oven-note">
          <template v-if="bakeOven.oven.note">
            {{ bakeOven.oven.note }} ·
          </template>
          <template v-if="bakeOven.start">
            {{ $t("baking.timeline.preheat-at", { time: formatTime(preheatAt(bakeOven.start, bakeOven.oven)) }) }}
          </template>
        </div>
      </div>
    </div>

    <v-alert
      v-if="fitResult?.possible"
      type="info"
      variant="tonal"
      density="compact"
      class="text-body-2"
      role="status"
    >
      {{ $t("baking.timeline.fitted", { hours: hoursText(fitResult.availableHours) }) }}
    </v-alert>
    <v-alert
      v-else-if="fitResult"
      type="warning"
      variant="tonal"
      density="compact"
      class="text-body-2"
      role="status"
    >
      {{ $t("baking.timeline.fit-impossible", { hours: hoursText(fitResult.minHours) }) }}
    </v-alert>
    <v-alert
      v-else-if="startPassed"
      type="warning"
      variant="tonal"
      density="compact"
      class="text-body-2"
      role="status"
    >
      {{ $t("baking.timeline.start-passed") }}
    </v-alert>

    <ol v-if="layout === 'classic'" class="tl__list">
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
            <span class="tl__title">{{ stepTitle(step) }}</span>
          </div>
          <ReuseStepMeta :step="step" :index="i" />
          <ul v-if="itemsOf(step).length" class="tl__mix" :aria-label="$t('baking.timeline.add')">
            <li v-for="item in itemsOf(step)" :key="item.key" :class="{ 'tl__mix--yeast': isCalculatedYeast(item) }">
              <span class="tl__mix-g">{{ gramsText(item.grams, item.name) }}</span>
              <span class="tl__mix-name">
                {{ item.name }}<span v-if="isCalculatedYeast(item)" class="tl__muted"> · {{ yeastPctText(item) }}</span>
              </span>
            </li>
          </ul>
          <ReuseStepBody :step="step" />
        </div>
      </li>
    </ol>

    <!-- A block around the table: a grid track under-measures a table with row spans. -->
    <div v-else class="tlm-wrap">
      <table class="tlm">
        <colgroup>
          <col class="tlm__col-ingredient">
          <col class="tlm__col-quantity">
          <col>
        </colgroup>
        <thead>
          <tr>
            <th>{{ $t("recipe-layout.ingredient") }}</th>
            <th class="tlm__num">
              {{ $t("recipe-layout.quantity") }}
            </th>
            <th>{{ $t("recipe-layout.procedure") }}</th>
          </tr>
        </thead>
        <tbody v-for="(step, i) in steps" :key="step.key" class="tlm__block" :class="{ 'tlm__block--skipped': step.skipped }">
          <tr v-for="(item, r) in rowsOf(step)" :key="item?.key ?? `empty-${step.key}`">
            <template v-if="item">
              <td class="tlm__ingredient" :class="{ 'tlm__ingredient--yeast': isCalculatedYeast(item) }">
                {{ item.name }}
                <span v-if="isCalculatedYeast(item)" class="tlm__note">{{ yeastPctText(item) }}</span>
              </td>
              <td class="tlm__num tlm__grams" :class="{ 'tlm__ingredient--yeast': isCalculatedYeast(item) }">
                {{ gramsText(item.grams, item.name) }}
              </td>
            </template>
            <template v-else>
              <td />
              <td />
            </template>
            <td v-if="r === 0" :rowspan="rowsOf(step).length" class="tlm__procedure">
              <div class="tlm__step">
                <span class="tlm__number">{{ i + 1 }}</span>
                <div class="tlm__step-body">
                  <div class="tlm__step-head">
                    <span class="tlm__title">{{ stepTitle(step) }}</span>
                    <span v-if="showsTime(step)" class="tlm__time">{{ formatTime(starts[i]!) }}</span>
                  </div>
                  <ReuseStepMeta :step="step" :index="i" />
                  <SafeMarkdown v-if="step.text" class="tlm__text" :source="step.text" />
                  <ReuseStepBody :step="step" />
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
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
import { createReusableTemplate, useNow } from "@vueuse/core";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakeReadyBy from "~/components/Domain/Baking/BakeReadyBy.vue";
import type { TimingMode } from "~/composables/use-bake-timing";
import { useRecipeLayoutPreferences, type RecipeLayout } from "~/composables/use-users/preferences";
import { useYeastSettings, type TempUnit } from "~/composables/use-yeast-settings";
import {
  phaseHours,
  setPhaseHours,
  timelineFrom,
  timelineStarts,
  type FitResult,
  type MixItem,
  type OvenTemp,
  type PrefermentBuild,
  type TimelineStep,
} from "~/lib/baking/timeline";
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
  /** The rise fitted to the time until ready-by, or null when it is not fitted. */
  fitResult?: FitResult | null;
  /** What to add at each step, by step key. */
  ingredients?: Record<string, MixItem[]>;
}>();

const emit = defineEmits<{
  "update:plan": [value: FermentationPlan];
  "update:preferment": [value: PrefermentBuild];
}>();

const readyBy = defineModel<string>("readyBy", { required: true });
const mode = defineModel<TimingMode>("mode", { required: true });
const fit = defineModel<boolean>("fit", { required: true });

const [DefineStepBody, ReuseStepBody] = createReusableTemplate<{ step: TimelineStep }>();
const [DefineStepMeta, ReuseStepMeta] = createReusableTemplate<{ step: TimelineStep; index: number }>();

const i18n = useI18n();
const { tempUnit, adjustmentPct } = useYeastSettings();
const layoutPrefs = useRecipeLayoutPreferences();
const layout = computed<RecipeLayout>({
  get: () => layoutPrefs.value.layout,
  set: (v) => { layoutPrefs.value.layout = v; },
});
const layoutOptions = computed<SegmentedOption<RecipeLayout>[]>(() => [
  { value: "classic", label: i18n.t("recipe-layout.classic") },
  { value: "modernist", label: i18n.t("recipe-layout.modernist") },
]);
const now = useNow({ interval: 30_000 });

const unitOptions: SegmentedOption<TempUnit>[] = [
  { value: "F", label: "°F" },
  { value: "C", label: "°C" },
];
const unitSuffix = computed(() => (tempUnit.value === "C" ? "°C" : "°F"));
const fieldProps = { density: "compact", variant: "outlined", hideDetails: true, class: "tl__field" } as const;

const prefermentFlourG = computed(() => props.prefermentFlourG ?? 0);
const phases = computed(() => phaseHours(props.plan));
const hasColdStep = computed(() => props.steps.some(s => s.phase === "cold"));

const totalHours = computed(() => props.steps.reduce((t, s) => t + Math.max(0, s.hours), 0));
const availableHours = computed(() => (new Date(readyBy.value).getTime() - now.value.getTime()) / 3_600_000);

/** Starting now, the next 5 minutes. */
function startNow() {
  const d = new Date(now.value);
  d.setSeconds(0, 0);
  d.setMinutes(Math.ceil(d.getMinutes() / 5) * 5);
  return d;
}

/** Each step's start: forward from now, or back from the ready-by time. */
const starts = computed(() => {
  if (mode.value === "now") return timelineFrom(props.steps, startNow());
  const target = new Date(readyBy.value);
  return Number.isNaN(target.getTime()) ? [] : timelineStarts(props.steps, target);
});
const readyAt = computed(() => {
  const first = starts.value[0];
  return first ? new Date(first.getTime() + totalHours.value * 3_600_000) : new Date();
});
/** Keeping the recipe's times would mean starting before now. */
const startPassed = computed(() => mode.value === "ready-by" && !!starts.value[0] && starts.value[0].getTime() < now.value.getTime() - 5 * 60_000);
/** The rise is fitted to the time, so its hours follow the clock. */
const locked = computed(() => !!props.fitResult?.possible);

/** The oven for the bake, for the banner above the steps. */
const bakeOven = computed(() => {
  const i = props.steps.findIndex(s => s.oven);
  return i < 0 ? null : { oven: props.steps[i]!.oven!, start: starts.value[i] ?? null };
});

function stepTitle(step: TimelineStep) {
  return step.title || i18n.t(step.titleKey ?? "");
}

function itemsOf(step: TimelineStep): MixItem[] {
  return props.ingredients?.[step.key] ?? [];
}

/** Ingredient rows for a step in the Modernist table, with one empty row when it adds nothing. */
function rowsOf(step: TimelineStep): (MixItem | null)[] {
  const items = itemsOf(step);
  return items.length ? items : [null];
}

/** Yeast the timeline calculates, highlighted in the step's list with its percentage. */
function isCalculatedYeast(item: MixItem) {
  return !!props.result && item.role === "yeast" && (item.part === "build" || item.part === "final");
}

/** Some step lists the calculated yeast for this part, so it needs no separate line. */
function listsYeast(part: "build" | "final") {
  return Object.values(props.ingredients ?? {}).some(items => items.some(i => i.part === part && isCalculatedYeast(i)));
}

function yeastPctText(item: MixItem) {
  const r = props.result;
  if (!r) return "";
  return item.part === "build"
    ? i18n.t("baking.yeast-clock.of-its-flour", { pct: pctText(r.prefermentPct) })
    : pctText(r.finalPct);
}

function gramsText(g: number | null, name = "") {
  if (g === null) {
    const asNeeded = i18n.t("baking.timeline.as-needed");
    return name.toLowerCase().includes(asNeeded.toLowerCase()) ? "" : asNeeded;
  }
  const digits = g < 1 ? 2 : g < 10 ? 1 : 0;
  return `${g.toLocaleString(i18n.locale.value, { maximumFractionDigits: digits, minimumFractionDigits: digits ? 1 : 0 })} g`;
}

const round5 = (n: number) => Math.round(n / 5) * 5;

function ovenRange(oven: OvenTemp, unit: TempUnit) {
  const v = (f: number) => round5(unit === "C" ? fToC(f) : f);
  const low = v(oven.lowF);
  const high = v(oven.highF);
  return `${low === high ? low : `${low}–${high}`}°${unit}`;
}

function ovenText(oven: OvenTemp) {
  return ovenRange(oven, tempUnit.value);
}

function ovenAltText(oven: OvenTemp) {
  return `(${ovenRange(oven, tempUnit.value === "C" ? "F" : "C")})`;
}

/** When to turn the oven on: an hour ahead for a very hot oven, else 45 minutes. */
function preheatAt(start: Date, oven: OvenTemp) {
  return new Date(start.getTime() - (oven.highF >= 500 ? 60 : 45) * 60_000);
}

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

.tl__head-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.tl__when-card {
  display: grid;
  gap: 2px;
}

.tl__ready {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
}

.tl__ready-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.tl__ready-time {
  font-size: 22px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.tl__start {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.tl__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tl__chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.tl__oven {
  --oven: #c2410c;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  border: 1px solid color-mix(in srgb, var(--oven) 40%, transparent);
  border-radius: 10px;
  color: var(--oven);
  background: color-mix(in srgb, var(--oven) 8%, transparent);
}

.v-theme--dark .tl__oven {
  --oven: #fdba74;
}

.tl__oven--banner {
  padding: 10px 16px;
}

.tl__oven-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.tl__oven-temp {
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}

.tl__oven--banner .tl__oven-temp {
  font-size: 24px;
}

.tl__oven-alt {
  font-size: 14px;
  font-weight: 500;
  opacity: 0.75;
}

.tl__oven-note {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.tl__mix {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 2px 12px;
  margin: 0;
  padding: 8px 12px;
  list-style: none;
  border-left: 3px solid rgba(var(--v-theme-primary), 0.5);
  border-radius: 0 8px 8px 0;
  font-size: 13.5px;
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.tl__mix li {
  display: contents;
}

.tl__mix--yeast {
  color: rgb(var(--v-theme-primary));
}

.tl__mix--yeast .tl__mix-name {
  font-weight: 600;
}

.tl__mix-g {
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  text-align: right;
}

/* Modernist: ingredients by step on the left, the procedure on the right. */
.tlm {
  --rule: rgba(var(--v-theme-on-surface), 0.14);
  --muted: rgba(var(--v-theme-on-surface), 0.55);
  width: 100%;
  border-collapse: collapse;
  border-top: 2px solid rgb(var(--v-theme-on-surface));
  font-size: 14px;
  line-height: 1.45;
}

.tlm__col-ingredient {
  width: 26%;
}

.tlm__col-quantity {
  width: 12%;
}

.tlm th {
  padding: 10px 12px 8px 0;
  text-align: left;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--muted);
  border-bottom: 1px solid var(--rule);
}

.tlm td {
  padding: 7px 12px 7px 0;
  vertical-align: top;
}

.tlm__block {
  border-bottom: 1px solid var(--rule);
}

.tlm__block--skipped {
  opacity: 0.6;
}

.tlm th.tlm__num,
.tlm__num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.tlm__ingredient {
  font-weight: 500;
}

.tlm__grams {
  font-weight: 650;
}

.tlm__ingredient--yeast {
  font-weight: 650;
  color: rgb(var(--v-theme-primary));
}

.tlm__note {
  display: block;
  font-size: 12px;
  font-weight: 400;
  color: var(--muted);
}

.tlm__procedure {
  padding-left: 16px !important;
  border-left: 1px solid var(--rule);
}

.tlm__step {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  gap: 8px;
}

.tlm__number {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.tlm__step-body {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.tlm__step-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 2px 12px;
}

.tlm__title {
  font-weight: 650;
}

.tlm__time {
  font-size: 13px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-primary));
}

.tlm__text :deep(p) {
  margin: 0 0 6px;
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

@media (max-width: 700px) {
  .tlm,
  .tlm tbody,
  .tlm tr {
    display: block;
  }

  .tlm thead,
  .tlm colgroup {
    display: none;
  }

  .tlm tr {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 0 12px;
  }

  .tlm td {
    display: block;
    padding-right: 0;
  }

  .tlm__procedure {
    grid-column: 1 / -1;
    grid-row: 1;
    padding: 12px 0 6px !important;
    border-left: 0;
  }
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
