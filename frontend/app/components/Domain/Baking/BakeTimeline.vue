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
            class="tl__field--cold"
            @update:model-value="setPreferment('coldHours', $event)"
          />
        </div>
        <div v-if="result && preferment && !prefermentReady && prefermentFlourG > 0 && !listsYeast('build')" class="tl__yeast tl__yeast--small">
          <span>{{ $t("baking.yeast-clock.in-preferment", { name: prefermentName }) }}</span>
          <strong>{{ grams(prefermentYeastG) }} g</strong>
          <span class="tl__muted">{{ $t("baking.yeast-clock.of-its-flour", { pct: pctText(result.prefermentPct) }) }}</span>
        </div>
      </template>

      <!-- Mix: dough temperature, water, and the yeast for the final mix. -->
      <template v-else-if="step.phase === 'mix' && step.lead">
        <div v-if="result && !listsYeast('final')" class="tl__yeast" aria-live="polite">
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

    <!-- How long a step takes and its temperature, as quiet text after the title. -->
    <DefineStepMeta v-slot="{ step }">
      <span v-if="metaOf(step).length" class="tl__meta">
        <span v-for="part in metaOf(step)" :key="part.text" :class="part.cls">
          <v-icon v-if="part.cls === 'tl__meta--cold'" :icon="$globals.icons.snowflake" size="12" class="tl__meta-icon" />{{ part.text }}
        </span>
      </span>
    </DefineStepMeta>

    <!-- The oven at the bake step: one ember line. -->
    <DefineStepOven v-slot="{ step, index }">
      <div v-if="step.oven" class="tl__oven" role="note">
        <span class="tl__oven-temp">{{ ovenText(step.oven) }}</span>
        <span class="tl__oven-alt">{{ ovenAltText(step.oven) }}</span>
        <span v-if="step.oven.note || starts[index]" class="tl__oven-note">
          <template v-if="step.oven.note">{{ step.oven.note }}</template>
          <template v-if="step.oven.note && starts[index]"> · </template>
          <template v-if="starts[index]">{{ $t("baking.timeline.preheat-at", { time: formatTime(preheatAt(starts[index]!, step.oven)) }) }}</template>
        </span>
      </div>
    </DefineStepOven>

    <!-- A time with a small AM/PM, and the weekday only when asked. -->
    <DefineTime v-slot="{ date, day }">
      <time :datetime="date.toISOString()" :title="formatTime(date)">
        <span v-if="day" class="tl__day">{{ timeParts(date).day }}</span>{{ timeParts(date).time }}<small v-if="timeParts(date).period">{{ timeParts(date).period }}</small>
      </time>
    </DefineTime>

    <header class="tl__head">
      <div class="tl__toolbar">
        <BakeReadyBy
          v-model:mode="mode"
          v-model:fit="fit"
          v-model:ready-by="readyBy"
          :available-hours="availableHours"
          :fit-applies="timed"
        />
        <div class="tl__toolbar-end">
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
      </div>

      <div v-if="starts.length" class="tl__facts">
        <div class="tl__fact">
          <span class="tl__eyebrow">{{ $t("baking.timeline.ready") }}</span>
          <span class="tl__display">
            <span class="tl__display-day">{{ timeParts(readyAt).day }}</span>
            {{ timeParts(readyAt).time }}<small v-if="timeParts(readyAt).period">{{ timeParts(readyAt).period }}</small>
          </span>
          <span class="tl__sub">
            {{ $t("baking.timeline.start-at", { time: mode === "now" ? $t("baking.timeline.now") : formatTime(starts[0]!), total: hoursText(totalHours) }) }}
          </span>
        </div>
        <div v-if="bakeOven" class="tl__fact tl__fact--oven" role="note">
          <span class="tl__eyebrow">
            <v-icon :icon="$globals.icons.stove" size="14" />{{ $t("baking.timeline.oven") }}
          </span>
          <span class="tl__display">{{ ovenText(bakeOven.oven) }}<small>{{ ovenAltText(bakeOven.oven) }}</small></span>
          <span v-if="bakeOven.oven.note || bakeOven.start" class="tl__sub">
            <template v-if="bakeOven.oven.note">{{ bakeOven.oven.note }}</template>
            <template v-if="bakeOven.oven.note && bakeOven.start"> · </template>
            <template v-if="bakeOven.start">{{ $t("baking.timeline.preheat-at", { time: formatTime(preheatAt(bakeOven.start, bakeOven.oven)) }) }}</template>
          </span>
        </div>
      </div>

      <div class="tl__ribbon" aria-hidden="true">
        <span
          v-for="step in ribbonSteps"
          :key="step.key"
          :class="`tl__ribbon--${step.phase}`"
          :style="{ flexGrow: Math.max(step.hours, 0.08) }"
        />
      </div>

      <p v-for="line in statusLines" :key="line.key" class="tl__status" :class="`tl__status--${line.kind}`" role="status">
        {{ line.text }}
      </p>
    </header>

    <ol v-if="layout === 'classic'" class="tl__list">
      <li
        v-for="(step, i) in steps"
        :key="step.key"
        class="tl__step"
        :class="[`tl__step--${step.phase}`, {
          'tl__step--skipped': step.skipped,
          'tl__step--rest': rests(step),
          'tl__step--chills': step.phase === 'preferment' && (preferment?.coldHours ?? 0) > 0 && !step.skipped,
          'tl__step--untimed': !showsTime(step),
        }]"
        :style="step.phase === 'preferment' && preferment ? { '--split': `${(100 * preferment.hours) / Math.max(preferment.hours + preferment.coldHours, 0.01)}%` } : undefined"
      >
        <span class="tl__when">
          <ReuseTime v-if="showsTime(step)" :date="starts[i]!" :day="dayChanged(i)" />
        </span>
        <span class="tl__dot" aria-hidden="true" />
        <div class="tl__body">
          <div class="tl__title-row">
            <span class="tl__title">{{ stepTitle(step) }}</span>
            <ReuseStepMeta :step="step" />
          </div>
          <ReuseStepOven :step="step" :index="i" />
          <ul v-if="itemsOf(step).length" class="tl__mix" :aria-label="$t('baking.timeline.add')">
            <li v-for="item in itemsOf(step)" :key="item.key" :class="{ 'tl__mix--yeast': isCalculatedYeast(item), 'tl__mix--plain': item.grams === null }">
              <span class="tl__mix-g">
                <template v-if="item.grams !== null">{{ gramsNumber(item.grams) }}<span class="tl__mix-unit">g</span></template>
              </span>
              <span class="tl__mix-name">
                {{ itemName(item) }}<span v-if="isCalculatedYeast(item)" class="tl__mix-pct">{{ yeastPctText(item) }}</span>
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
        <tbody
          v-for="(step, i) in steps"
          :key="step.key"
          class="tlm__block"
          :class="[`tlm__block--${step.phase}`, { 'tlm__block--skipped': step.skipped, 'tlm__block--rest': rests(step) }]"
        >
          <tr v-for="(item, r) in rowsOf(step)" :key="item?.key ?? `empty-${step.key}`">
            <template v-if="item">
              <td class="tlm__ingredient" :class="{ 'tlm__ingredient--yeast': isCalculatedYeast(item) }">
                {{ itemName(item) }}
                <span v-if="isCalculatedYeast(item)" class="tlm__note">{{ yeastPctText(item) }}</span>
              </td>
              <td class="tlm__num tlm__grams" :class="{ 'tlm__grams--yeast': isCalculatedYeast(item) }">
                <template v-if="item.grams !== null">
                  {{ gramsNumber(item.grams) }}<span class="tl__mix-unit">g</span>
                </template>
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
                    <span class="tlm__title">{{ stepTitle(step) }}<ReuseStepMeta :step="step" /></span>
                    <span v-if="showsTime(step)" class="tlm__time"><ReuseTime :date="starts[i]!" :day="dayChanged(i)" /></span>
                  </div>
                  <ReuseStepOven :step="step" :index="i" />
                  <SafeMarkdown v-if="step.text" class="tlm__text" :source="step.text" />
                  <ReuseStepBody :step="step" />
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <slot name="footer" />

    <v-expansion-panels v-if="result" variant="accordion" class="tl__help">
      <v-expansion-panel elevation="0">
        <v-expansion-panel-title>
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
            variant="underlined"
            color="primary"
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
const [DefineStepMeta, ReuseStepMeta] = createReusableTemplate<{ step: TimelineStep }>();
const [DefineStepOven, ReuseStepOven] = createReusableTemplate<{ step: TimelineStep; index: number }>();
const [DefineTime, ReuseTime] = createReusableTemplate<{ date: Date; day: boolean }>();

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
const fieldProps = { density: "compact", variant: "underlined", color: "primary", hideDetails: true, class: "tl__field" } as const;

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
  return ovenRange(oven, tempUnit.value === "C" ? "F" : "C");
}

/** Dough resting on its own: a warm or cold rise, or the preferment's build. */
function rests(step: TimelineStep) {
  return ["preferment", "bulk", "cold", "proof"].includes(step.phase) && step.hours > 0 && !step.skipped;
}

/** Duration and temperature after a step's title, when the step has no fields for them. */
function metaOf(step: TimelineStep): { text: string; cls: string }[] {
  if (showsFields(step) || (step.phase === "preferment" && step.lead && props.timed && props.preferment && !props.prefermentReady)) return [];
  if (step.skipped) return [{ text: i18n.t("baking.timeline.on-hand"), cls: "" }];
  const out: { text: string; cls: string }[] = [];
  if (step.hours > 0) out.push({ text: hoursText(step.hours), cls: "" });
  if (step.tempF && !step.oven) out.push({ text: tempText(step.tempF), cls: step.phase === "cold" ? "tl__meta--cold" : "" });
  return out;
}

/** The weekday, the time and the AM/PM of a date, apart. 24-hour locales have no AM/PM. */
function timeParts(date: Date) {
  const parts = new Intl.DateTimeFormat(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" }).formatToParts(date);
  const pick = (type: string) => parts.find(p => p.type === type)?.value ?? "";
  const time = parts.filter(p => ["hour", "minute"].includes(p.type) || (p.type === "literal" && p.value.trim() === ":")).map(p => p.value).join("");
  return { day: pick("weekday"), time, period: pick("dayPeriod") };
}

/** Show the weekday at the first time and wherever the day changes. */
function dayChanged(i: number) {
  const shown = props.steps.map((s, k) => (showsTime(s) ? k : -1)).filter(k => k >= 0 && k <= i);
  if (shown[0] === i) return true;
  const prev = shown[shown.length - 2];
  const a = starts.value[i];
  const b = prev === undefined ? undefined : starts.value[prev];
  return !!a && !!b && a.toDateString() !== b.toDateString();
}

/** The steps that take time, for the ribbon of the whole bake. */
const ribbonSteps = computed(() => props.steps.filter(s => s.hours >= 0.25 && !s.skipped));

/** One quiet line each, in place of banners. */
const statusLines = computed(() => {
  const lines: { key: string; kind: "fitted" | "warn" | "note"; text: string }[] = [];
  const fitted = props.fitResult;
  if (fitted?.possible) lines.push({ key: "fitted", kind: "fitted", text: i18n.t("baking.timeline.fitted", { hours: hoursText(fitted.availableHours) }) });
  else if (fitted) lines.push({ key: "impossible", kind: "warn", text: i18n.t("baking.timeline.fit-impossible", { hours: hoursText(fitted.minHours) }) });
  else if (startPassed.value) lines.push({ key: "passed", kind: "warn", text: i18n.t("baking.timeline.start-passed") });
  if (statusText.value) lines.push({ key: "status", kind: "warn", text: statusText.value });
  if (props.result?.outsideChart) lines.push({ key: "chart", kind: "note", text: i18n.t("baking.yeast-clock.outside-chart") });
  if (props.result?.prefermentIsEnough) lines.push({ key: "enough", kind: "note", text: i18n.t("baking.yeast-clock.preferment-enough", { name: props.prefermentName ?? "" }) });
  return lines;
});

function gramsNumber(g: number) {
  const digits = g < 1 ? 2 : g < 10 ? 1 : 0;
  return g.toLocaleString(i18n.locale.value, { maximumFractionDigits: digits, minimumFractionDigits: digits ? 1 : 0 });
}

/** An item's name, saying "as needed" when it has no grams and its name does not. */
function itemName(item: MixItem) {
  if (item.grams !== null) return item.name;
  const asNeeded = i18n.t("baking.timeline.as-needed");
  return item.name.toLowerCase().includes(asNeeded.toLowerCase()) ? item.name : `${item.name}, ${asNeeded}`;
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
/* A set cookbook page: ink type, hairlines and space. Color is kept for meaning:
   phase tints on the rail (warm rise, fridge, oven), ember for the oven, and
   primary only for what the app calculates or what you can change. */
.tl {
  --ink: rgba(var(--v-theme-on-surface), 0.87);
  --ink-2: rgba(var(--v-theme-on-surface), 0.66);
  --ink-3: rgba(var(--v-theme-on-surface), 0.48);
  --hair: rgba(var(--v-theme-on-surface), 0.08);
  --rule: rgba(var(--v-theme-on-surface), 0.14);
  --neutral: rgba(var(--v-theme-on-surface), 0.3);
  --accent: rgb(var(--v-theme-primary));
  --accent-ink: color-mix(in srgb, rgb(var(--v-theme-primary)) 76%, #000);
  --ember: #b4461c;
  --warm: #b07a2e;
  --cool: #5e7488;
  --warn: #b7700f;
  display: grid;
  font-size: 14px;
  line-height: 1.5;
  color: var(--ink);
}

.v-theme--dark .tl {
  --accent-ink: rgb(var(--v-theme-primary));
  --ember: #f29a64;
  --warm: #dcb072;
  --cool: #97adc1;
  --warn: #e6b04c;
}

/* ---------------------------------------------------------------- header */
.tl__head {
  display: grid;
  gap: 16px;
  padding-bottom: 24px;
  margin-bottom: 28px;
  border-bottom: 1px solid var(--hair);
}

.tl__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-left: -8px;
}

.tl__toolbar-end {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.tl :deep(.segmented) {
  background: transparent;
  box-shadow: inset 0 0 0 1px var(--hair);
  border-radius: 8px;
}

.tl :deep(.segmented__option) {
  color: var(--ink-3);
  font-weight: 500;
}

.tl :deep(.segmented__option--active) {
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: var(--ink);
  box-shadow: none;
}

.tl__facts {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 20px 0;
}

.tl__fact {
  display: grid;
  min-width: 0;
  padding-right: 32px;
}

.tl__fact + .tl__fact {
  padding-left: 32px;
  border-left: 1px solid var(--hair);
}

.tl__eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
  font-size: 12.5px;
  font-weight: 500;
  letter-spacing: 0.01em;
  color: var(--ink-3);
}

.tl__display {
  font-size: 36px;
  line-height: 1.1;
  font-weight: 300;
  letter-spacing: -0.015em;
  font-variant-numeric: tabular-nums lining-nums;
  color: var(--ink);
  white-space: nowrap;
}

.tl__display small {
  margin-left: 5px;
  font-size: 15px;
  font-weight: 400;
  letter-spacing: 0.02em;
  color: var(--ink-3);
}

.tl__display-day {
  margin-right: 0.1em;
  color: var(--ink-2);
}

.tl__sub {
  margin-top: 6px;
  font-size: 13.5px;
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
}

.tl__fact--oven {
  position: relative;
}

.tl__fact--oven .tl__eyebrow .v-icon {
  color: var(--ember);
  opacity: 0.85;
}

.tl__fact--oven .tl__display {
  color: var(--ember);
  font-weight: 400;
}

/* A short ember rule under the oven: warmth without a glow. */
.tl__fact--oven .tl__display::after {
  content: "";
  display: block;
  width: 24px;
  height: 1.5px;
  margin-top: 6px;
  background: color-mix(in srgb, var(--ember) 60%, transparent);
}

/* The shape of the whole bake: warm rises, the fridge, the oven. */
.tl__ribbon {
  display: flex;
  gap: 3px;
  height: 2px;
  max-width: 420px;
}

.tl__ribbon > span {
  --c: var(--neutral);
  border-radius: 2px;
  background: var(--c);
  opacity: 0.45;
}

.tl__ribbon--preferment,
.tl__ribbon--bulk,
.tl__ribbon--proof {
  --c: var(--warm) !important;
  opacity: 0.6 !important;
}

.tl__ribbon--cold {
  --c: var(--cool) !important;
  opacity: 0.6 !important;
}

.tl__ribbon--bake {
  --c: var(--ember) !important;
  opacity: 0.85 !important;
}

.tl__status {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin: -8px 0 0;
  max-width: 72ch;
  font-size: 13.5px;
  line-height: 1.5;
  color: var(--ink-2);
}

.tl__status + .tl__status {
  margin-top: -14px;
}

.tl__status::before {
  content: "";
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--status, var(--ink-3));
  transform: translateY(-1px);
}

.tl__status--fitted {
  --status: var(--accent);
}

.tl__status--warn {
  --status: var(--warn);
  color: var(--ink);
}

/* ---------------------------------------------------------------- classic steps */
.tl__list {
  list-style: none;
  margin: 0;
  padding: 18px 0 0;
}

.tl__step {
  --phase: var(--neutral);
  position: relative;
  display: grid;
  grid-template-columns: 76px 20px minmax(0, 1fr);
  column-gap: 14px;
  padding-bottom: 28px;
}

.tl__step--preferment,
.tl__step--bulk,
.tl__step--proof {
  --phase: var(--warm);
}

.tl__step--cold {
  --phase: var(--cool);
}

.tl__step--bake {
  --phase: var(--ember);
}

/* The rail after a dot is the time in that step. */
.tl__step::before {
  content: "";
  position: absolute;
  top: 20px;
  bottom: 2px;
  left: calc(76px + 14px + 9.5px);
  width: 1px;
  background: var(--rule);
}

.tl__step--rest::before {
  left: calc(76px + 14px + 9px);
  width: 2px;
  border-radius: 2px;
  background: color-mix(in srgb, var(--phase) 55%, transparent);
  box-shadow: 0 0 12px 1px color-mix(in srgb, var(--phase) 16%, transparent);
}

/* Warm for the build's warm hours, then cool for its fridge hours. */
.tl__step--chills::before {
  box-shadow: none;
  background: linear-gradient(
    to bottom,
    color-mix(in srgb, var(--warm) 55%, transparent) calc(var(--split, 30%) - 8px),
    color-mix(in srgb, var(--cool) 60%, transparent) calc(var(--split, 30%) + 8px)
  );
}

.tl__step:last-child::before {
  display: none;
}

.tl__dot {
  position: relative;
  z-index: 1;
  width: 9px;
  height: 9px;
  margin: 6px auto 0;
  border: 1.5px solid var(--neutral);
  border-radius: 50%;
  background: rgb(var(--v-theme-surface));
}

.tl__step--rest .tl__dot {
  border-color: var(--phase);
  background: var(--phase);
}

.tl__step--bake .tl__dot {
  width: 11px;
  height: 11px;
  margin-top: 5px;
  border-color: var(--ember);
  background: var(--ember);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ember) 14%, transparent);
}

.tl__step--untimed .tl__dot,
.tl__step--skipped .tl__dot {
  border-style: dashed;
  background: transparent;
}

.tl__step--skipped .tl__body {
  opacity: 0.6;
}

.tl__when {
  padding-top: 1px;
  text-align: right;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--ink-2);
}

.tl__when small,
.tlm__time small {
  margin-left: 2px;
  font-size: 10.5px;
  letter-spacing: 0.04em;
  color: var(--ink-3);
}

/* The weekday sits just above the time, like a chapter mark, only when the day changes. */
.tl__when .tl__day {
  display: block;
  margin-top: -17px;
  margin-bottom: 1px;
  line-height: 16px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-3);
}

.tl__body {
  position: relative;
  display: grid;
  gap: 10px;
  min-width: 0;
}

.tl__title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 12px;
}

.tl__title {
  font-size: 15px;
  line-height: 1.35;
  font-weight: 600;
  letter-spacing: -0.005em;
  color: var(--ink);
}

.tl__meta {
  font-size: 13px;
  font-weight: 400;
  color: var(--ink-3);
  font-variant-numeric: tabular-nums;
}

.tl__meta > span + span::before {
  content: "·";
  margin: 0 6px;
}

.tl__meta--cold {
  color: var(--cool);
}

.tl__meta-icon {
  margin-right: 3px;
  opacity: 0.7;
  vertical-align: -1px;
}

/* ---------------------------------------------------------------- oven at the bake step */
.tl__oven {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 8px;
  padding: 1px 0 1px 12px;
  border-left: 2px solid var(--ember);
  color: var(--ink);
}

.tl__oven-temp {
  font-size: 17px;
  font-weight: 500;
  letter-spacing: -0.01em;
  color: var(--ember);
  font-variant-numeric: tabular-nums;
}

.tl__oven-alt {
  font-size: 13px;
  color: var(--ink-3);
}

.tl__oven-note {
  flex-basis: 100%;
  font-size: 13px;
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
}

/* ---------------------------------------------------------------- what goes in */
.tl__mix {
  margin: 2px 0 0;
  padding: 4px 0;
  list-style: none;
  max-width: 380px;
  border-top: 1px solid var(--hair);
  border-bottom: 1px solid var(--hair);
  font-size: 14px;
  line-height: 1.45;
}

.tl__mix li {
  display: grid;
  grid-template-columns: 4.25rem minmax(0, 1fr);
  column-gap: 14px;
  padding: 3px 0;
}

/* The calculated line sets itself apart. */
.tl__mix li.tl__mix--yeast {
  margin-top: 4px;
  padding-top: 7px;
  border-top: 1px dashed var(--hair);
}

.tl__mix-g {
  text-align: right;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}

.tl__mix-unit {
  margin-left: 2px;
  font-size: 12px;
  font-weight: 400;
  color: var(--ink-3);
}

.tl__mix-name {
  color: var(--ink-2);
}

.tl__mix--yeast .tl__mix-g {
  color: var(--accent-ink);
  font-weight: 600;
}

.tl__mix--yeast .tl__mix-g::before {
  content: "";
  display: inline-block;
  width: 5px;
  height: 5px;
  margin-right: 7px;
  border-radius: 50%;
  background: var(--accent);
  vertical-align: middle;
  transform: translateY(-2px);
}

.tl__mix--yeast .tl__mix-name {
  color: var(--ink);
}

.tl__mix-pct {
  margin-left: 6px;
  font-size: 12px;
  color: var(--ink-3);
  white-space: nowrap;
}

.tl__yeast {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 8px;
  font-size: 13.5px;
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
}

.tl__yeast strong {
  font-size: 15px;
  font-weight: 600;
  color: var(--accent-ink);
}

/* ---------------------------------------------------------------- fields */
.tl__fields {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 4px 20px;
}

.tl__fields :deep(.tl__field) {
  flex: 0 0 88px;
  max-width: 88px;
}

.tl__fields :deep(.tl__field--wide) {
  flex: 0 0 132px;
  max-width: 132px;
}

.tl__fields :deep(.tl__field--cold) {
  margin-left: 8px;
}

.tl__fields :deep(.tl__field--cold .v-field-label) {
  color: var(--cool);
}

.tl__fields :deep(.tl__field--cold .v-field__outline) {
  color: var(--cool);
  --v-field-border-opacity: 0.45;
}

.tl :deep(.v-field) {
  --v-field-padding-start: 0;
  --v-field-padding-end: 0;
  --v-field-input-padding-top: 14px;
  --v-field-input-padding-bottom: 3px;
}

.tl :deep(.v-field__input) {
  min-height: 36px;
  font-size: 15px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}

.tl :deep(.v-field__outline) {
  --v-field-border-opacity: 0.16;
  --v-field-border-width: 1px;
}

.v-theme--dark .tl :deep(.v-field__outline) {
  --v-field-border-opacity: 0.24;
}

.tl :deep(.v-field:hover .v-field__outline) {
  --v-field-border-opacity: 0.4;
}

.tl :deep(.v-field-label) {
  font-size: 12.5px;
  color: var(--ink-3);
  opacity: 1;
}

.tl :deep(.v-field-label--floating) {
  font-size: 11.5px;
  letter-spacing: 0.01em;
}

.tl :deep(.v-field__suffix) {
  align-self: flex-end;
  padding-left: 3px;
  padding-bottom: 5px;
  line-height: 1;
  font-size: 13px;
  color: var(--ink-3);
  opacity: 1;
}

/* Fitted hours read as calculated text, not as greyed-out boxes. */
.tl :deep(.v-field--disabled) {
  opacity: 1;
}

.tl :deep(.v-field--disabled .v-field__input) {
  color: var(--ink-2);
}

.tl :deep(.v-field--disabled .v-field__outline::before) {
  border-style: dotted;
  opacity: 0.5;
}

.tl__note {
  flex: 1 1 200px;
  padding-bottom: 5px;
  font-size: 13px;
  color: var(--ink-3);
}

.tl__muted {
  font-size: 12.5px;
  color: var(--ink-3);
}

.tl__body :deep(.pre__text),
.tl__body :deep(.pre__muted) {
  max-width: 60ch;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--ink-2);
}

.tl__add {
  margin: -2px 0 0 -8px;
}

.tl__add :deep(.v-btn) {
  color: var(--ink-2);
  font-weight: 500;
  letter-spacing: 0;
  text-transform: none;
}

.tl__add :deep(.v-btn:hover) {
  color: var(--accent-ink);
}

/* ---------------------------------------------------------------- Modernist */
.tl--modernist .tl__head {
  border-bottom: 0;
  margin-bottom: 8px;
}

.tlm .tl__oven {
  border-left: 0;
  padding-left: 0;
}
.tlm {
  --rule: rgba(var(--v-theme-on-surface), 0.14);
  width: 100%;
  border-collapse: collapse;
  border-top: 1.5px solid var(--ink);
  font-size: 14px;
  line-height: 1.5;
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
  color: var(--ink-3);
  border-bottom: 1px solid var(--rule);
}

.tlm td {
  padding: 6px 12px 6px 0;
  vertical-align: top;
}

.tlm__block {
  border-bottom: 1px solid var(--rule);
}

.tlm__block tr + tr td:not(.tlm__procedure) {
  border-top: 1px solid var(--hair);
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
  color: var(--ink-2);
}

.tlm__ingredient--yeast {
  color: var(--ink);
}

.tlm__grams {
  font-weight: 500;
  color: var(--ink);
}

.tlm__grams--yeast {
  font-weight: 600;
  color: var(--accent-ink);
}

.tlm__note {
  display: block;
  font-size: 11.5px;
  color: var(--ink-3);
}

.tlm__procedure {
  padding-left: 18px !important;
  border-left: 1px solid var(--rule);
}

.tlm__block--rest.tlm__block--preferment .tlm__procedure,
.tlm__block--rest.tlm__block--bulk .tlm__procedure,
.tlm__block--rest.tlm__block--proof .tlm__procedure {
  border-left: 1px solid color-mix(in srgb, var(--warm) 60%, transparent);
}

.tlm__block--rest.tlm__block--cold .tlm__procedure {
  border-left: 1px solid color-mix(in srgb, var(--cool) 60%, transparent);
}

.tlm__block--bake .tlm__procedure {
  border-left: 2px solid var(--ember);
}

.tlm__step {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr);
  gap: 10px;
}

.tlm__number {
  padding-top: 1px;
  font-size: 13px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--ink-3);
}

.tlm__step-body {
  display: grid;
  gap: 10px;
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
  font-size: 15px;
  font-weight: 600;
}

.tlm__title .tl__meta {
  margin-left: 10px;
}

.tlm__time {
  font-size: 13px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  color: var(--ink-2);
}

.tlm__time .tl__day {
  margin-right: 5px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--ink-3);
}

.tlm__text {
  max-width: 62ch;
  font-size: 14px;
  line-height: 1.6;
  color: var(--ink-2);
}

.tlm__text :deep(p) {
  margin: 0 0 6px;
}

/* ---------------------------------------------------------------- how this works */
.tl__help {
  margin-top: 12px;
}

.tl__help :deep(.v-expansion-panel) {
  border: 0;
  border-top: 1px solid var(--hair);
  border-radius: 0 !important;
  background: transparent;
}

.tl__help :deep(.v-expansion-panel-title) {
  min-height: 44px !important;
  padding: 12px 0;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--ink-2);
}

.tl__help :deep(.v-expansion-panel-title__overlay) {
  display: none;
}

.tl__help :deep(.v-expansion-panel-text__wrapper) {
  padding: 4px 0 16px;
}

.tl__help p {
  max-width: 64ch;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-2);
}

.tl__adjust {
  max-width: 260px;
}

/* ---------------------------------------------------------------- narrow */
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

  .tlm .tlm__procedure {
    grid-column: 1 / -1;
    grid-row: 1;
    padding: 12px 0 6px 12px !important;
  }
}

@media (max-width: 600px) {
  .tl__facts {
    display: grid;
    grid-template-columns: 1fr;
    row-gap: 16px;
  }

  .tl__fact {
    padding-right: 0;
  }

  .tl__fact + .tl__fact {
    padding: 14px 0 0;
    border-left: 0;
    border-top: 1px solid var(--hair);
  }

  .tl__display {
    font-size: 30px;
  }

  .tl__ribbon {
    max-width: none;
  }

  .tl__step {
    grid-template-columns: 54px 16px minmax(0, 1fr);
    column-gap: 10px;
    padding-bottom: 24px;
  }

  .tl__step::before {
    left: calc(54px + 10px + 7.5px);
  }

  .tl__step--rest::before {
    left: calc(54px + 10px + 7px);
  }

  .tl__when {
    font-size: 12.5px;
  }

  .tl__when small {
    display: block;
    margin: 0;
    font-size: 10px;
    line-height: 1.2;
  }

  .tl__mix {
    max-width: none;
  }

  .tl__mix li {
    grid-template-columns: 4rem minmax(0, 1fr);
    column-gap: 10px;
  }

  .tl__mix li.tl__mix--plain {
    grid-template-columns: 1fr;
  }

  .tl__mix-pct {
    display: block;
    margin: 0;
  }

  .tl__fields {
    gap: 4px 12px;
  }

  .tl__fields :deep(.tl__field) {
    flex-basis: 64px;
    max-width: 64px;
  }

  .tl__fields :deep(.tl__field--cold) {
    margin-left: 0;
  }

  .tl__fields :deep(.tl__field--wide) {
    flex-basis: 96px;
    max-width: 96px;
  }

  .tl__note {
    flex-basis: 100%;
    padding-bottom: 0;
  }
}
</style>
