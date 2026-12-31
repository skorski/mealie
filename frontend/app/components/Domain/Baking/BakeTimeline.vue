<template>
  <section class="tl" :aria-label="$t('baking.timeline.title')">
    <!-- A time with a small AM/PM, and the weekday only when asked. -->
    <DefineTime v-slot="{ date, day }">
      <time :datetime="date.toISOString()" :title="formatTime(date)">
        <span v-if="day" class="tl__day">{{ timeParts(date).day }}</span>{{ timeParts(date).time }}<small v-if="timeParts(date).period">{{ timeParts(date).period }}</small>
      </time>
    </DefineTime>

    <!-- The preferment: what it is, how it's set, and the controls to change it, open only on request. -->
    <DefinePreferment v-slot="{ title }">
      <div class="pre-head">
        <span class="pre-head__title">{{ title }}</span>
        <span v-if="prefermentSummary" class="pre-head__summary">{{ prefermentSummary }}</span>
        <button
          v-if="$slots.preferment"
          type="button"
          class="pre-head__toggle"
          :aria-expanded="preOpen"
          :aria-controls="preRegionId"
          @click="togglePreferment"
        >
          {{ preOpen ? $t("general.done") : prefermentState === "none" ? $t("baking.timeline.add-one") : $t("baking.timeline.change") }}
        </button>
      </div>
      <div v-if="preOpen && $slots.preferment" :id="preRegionId" class="pre-head__region">
        <slot name="preferment" />
      </div>
    </DefinePreferment>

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
          <span class="tl__eyebrow">{{ endsInOven ? $t("baking.timeline.into-oven") : $t("baking.timeline.ready") }}</span>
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

    <div v-if="!hasPrefermentSection && prefermentState !== 'unavailable'" class="tlm__pre-alone">
      <ReusePreferment :title="$t('baking.preferment')" />
    </div>

    <!-- A block around the table: a grid track under-measures a table with row spans. -->
    <div class="tlm-wrap">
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
        <template v-for="section in sections" :key="section.key">
          <tbody class="tlm__section" :class="`tlm__section--${section.kind}`">
            <tr>
              <td colspan="3">
                <ReusePreferment v-if="section === firstBuildSection" :title="prefermentName || $t('baking.preferment')" />
                <div v-else class="tlm__section-title">
                  {{ sectionTitle(section) }}
                </div>
              </td>
            </tr>
          </tbody>
          <tbody
            v-for="{ step, index } in shownSteps(section)"
            :key="step.key"
            class="tlm__block"
            :class="[`tlm__block--${step.phase}`, { 'tlm__block--rest': rests(step) }]"
          >
            <tr v-for="(item, r) in rowsOf(step)" :key="item?.key ?? `empty-${step.key}`">
              <template v-if="item">
                <td
                  class="tlm__ingredient"
                  :class="{ 'tlm__ingredient--yeast': isCalculatedYeast(item), 'tlm__ingredient--carry': item.part === 'preferment' }"
                >
                  {{ itemName(item) }}
                  <span v-if="isCalculatedYeast(item)" class="tlm__note">{{ yeastPctText(item) }}</span>
                  <span v-else-if="item.part === 'preferment'" class="tlm__note">{{ carryNote }}</span>
                </td>
                <td class="tlm__num tlm__grams" :class="{ 'tlm__grams--yeast': isCalculatedYeast(item) }">
                  <template v-if="item.grams !== null">
                    {{ gramsNumber(item.grams) }}<span class="tlm__unit">g</span>
                  </template>
                </td>
              </template>
              <template v-else>
                <td />
                <td />
              </template>
              <td v-if="r === 0" :rowspan="rowsOf(step).length" class="tlm__procedure">
                <div class="tlm__step">
                  <span class="tlm__number">{{ numbers[index] }}</span>
                  <div class="tlm__step-body">
                    <div class="tlm__step-head">
                      <span class="tlm__title">{{ stepTitle(step) }}</span>
                      <span class="tlm__time"><ReuseTime :date="starts[index]!" :day="dayMarks[index] ?? false" /></span>
                    </div>
                    <div v-if="settings[step.key]" class="tlm__settings">
                      <BakeStepEditor
                        :editable="settings[step.key]!.editable"
                        :label="$t('baking.timeline.adjust', { step: stepTitle(step) })"
                        :title="stepTitle(step)"
                        :fields="settings[step.key]!.fields"
                        :notes="settings[step.key]!.notes"
                        @apply="settings[step.key]!.apply($event)"
                      >
                        {{ settings[step.key]!.text }}
                      </BakeStepEditor>
                      <span v-if="settings[step.key]!.fitted" class="tlm__tag">{{ $t("baking.timeline.fitted-tag") }}</span>
                      <span v-if="settings[step.key]!.aside" class="tlm__aside">{{ settings[step.key]!.aside }}</span>
                    </div>
                    <div v-if="step.oven" class="tl__oven" role="note">
                      <span class="tl__oven-temp">{{ ovenText(step.oven) }}</span>
                      <span class="tl__oven-alt">{{ ovenAltText(step.oven) }}</span>
                      <span v-if="step.oven.note || starts[index]" class="tl__oven-note">
                        <template v-if="step.oven.note">{{ step.oven.note }}</template>
                        <template v-if="step.oven.note && starts[index]"> · </template>
                        <template v-if="starts[index]">{{ $t("baking.timeline.preheat-at", { time: formatTime(preheatAt(starts[index]!, step.oven)) }) }}</template>
                      </span>
                    </div>
                    <div v-if="yeastLine(step)" class="tlm__yeast" aria-live="polite">
                      {{ yeastLine(step)!.label }} <strong>{{ yeastLine(step)!.grams }} g</strong>
                      <span class="tlm__note-inline">{{ yeastLine(step)!.pct }}</span>
                    </div>
                    <SafeMarkdown v-if="step.text" class="tlm__text tlm__text--wide" :source="step.text" />
                    <slot v-if="step.phase === 'mix' && step.lead" name="mix" />
                  </div>
                </div>
              </td>
            </tr>
            <!-- On a phone, the step's text follows what goes in, so the bowl comes first. -->
            <tr v-if="step.text" class="tlm__text-row">
              <td colspan="3">
                <SafeMarkdown class="tlm__text" :source="step.text" />
              </td>
            </tr>
          </tbody>
          <tbody v-if="section.kind === 'preferment' && makesG && section === lastBuildSection" class="tlm__makes">
            <tr>
              <td class="tlm__ingredient tlm__ingredient--made">
                {{ $t("baking.timeline.makes", { name: prefermentName || $t("baking.preferment") }) }}
              </td>
              <td class="tlm__num tlm__grams">
                {{ gramsNumber(makesG) }}<span class="tlm__unit">g</span>
              </td>
              <td class="tlm__procedure tlm__made-when">
                <template v-if="buildDoneAt">
                  {{ $t("baking.timeline.ready-at", { time: formatTime(buildDoneAt) }) }}
                </template>
              </td>
            </tr>
          </tbody>
        </template>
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
import { createReusableTemplate, useLocalStorage, useNow } from "@vueuse/core";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakeReadyBy from "~/components/Domain/Baking/BakeReadyBy.vue";
import BakeStepEditor, { type EditorField } from "~/components/Domain/Baking/BakeStepEditor.vue";
import type { TimingMode } from "~/composables/use-bake-timing";
import { useYeastSettings, type TempUnit } from "~/composables/use-yeast-settings";
import {
  bakeSections,
  isShownStep,
  phaseHours,
  setPhaseHours,
  timelineFrom,
  timelineStarts,
  type BakeSection,
  type FitResult,
  type MixItem,
  type OvenTemp,
  type PrefermentBuild,
  type TimelineStep,
} from "~/lib/baking/timeline";
import { cToF, fToC, roundYeastGrams, type FermentationPlan, type YeastResult } from "~/lib/baking/yeast";

/** Where the preferment stands: built with the recipe, on hand, on hand with no amount yet, none, or not offered. */
export type PrefermentState = "built" | "on-hand" | "needs-amount" | "none" | "unavailable";

const props = defineProps<{
  steps: TimelineStep[];
  /** The baker's plan. Changes are made to this one. */
  plan: FermentationPlan;
  /** The plan the steps follow, fitted to the time when asked. Defaults to `plan`. */
  effectivePlan?: FermentationPlan;
  /** The preferment build the steps follow, or null without one to build. */
  preferment?: PrefermentBuild | null;
  /** The baker's preferment build. Changes are made to this one. Defaults to `preferment`. */
  basePreferment?: PrefermentBuild | null;
  /** The preferment is on hand, so its build is skipped. */
  prefermentReady?: boolean;
  prefermentState?: PrefermentState;
  /** One line about the preferment, such as "Build 507 g, 35% of the flour". */
  prefermentSummary?: string;
  /** Grams of preferment the build makes, to hand on to the mix. */
  prefermentMakesG?: number;
  /** Opens the preferment's controls, such as for an amount to enter or a warning. */
  prefermentAttention?: boolean;
  /** The plan times the fermentation, so its settings can change. */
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
  /** A line about how the times are set, such as for yeast kept as written. */
  note?: string;
}>();

const emit = defineEmits<{
  "update:plan": [value: FermentationPlan];
  "update:preferment": [value: PrefermentBuild];
  "add-preferment": [];
}>();

const readyBy = defineModel<string>("readyBy", { required: true });
const mode = defineModel<TimingMode>("mode", { required: true });
const fit = defineModel<boolean>("fit", { required: true });

const [DefineTime, ReuseTime] = createReusableTemplate<{ date: Date; day: boolean }>();
const [DefinePreferment, ReusePreferment] = createReusableTemplate<{ title: string }>();

const i18n = useI18n();
const { tempUnit, adjustmentPct } = useYeastSettings();
const now = useNow({ interval: 30_000 });
/** The hint about adjusting settings shows until the baker has adjusted one. */
const adjustedOnce = useLocalStorage("bake-timeline-adjusted", false);

const unitOptions: SegmentedOption<TempUnit>[] = [
  { value: "F", label: "°F" },
  { value: "C", label: "°C" },
];
const unitSuffix = computed(() => (tempUnit.value === "C" ? "°C" : "°F"));

const effective = computed(() => props.effectivePlan ?? props.plan);
const basePreferment = computed(() => props.basePreferment ?? props.preferment ?? null);
const prefermentState = computed<PrefermentState>(() => props.prefermentState ?? "unavailable");
const prefermentFlourG = computed(() => props.prefermentFlourG ?? 0);
const makesG = computed(() => (prefermentState.value === "built" ? props.prefermentMakesG ?? 0 : 0));

// ------------------------------------------------------------------ times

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
/** The bake has no time of its own, so the end is when it goes in the oven. */
const endsInOven = computed(() => {
  const last = props.steps[props.steps.length - 1];
  return last?.phase === "bake" && last.hours <= 0;
});
/** Keeping the recipe's times would mean starting before now. */
const startPassed = computed(() => mode.value === "ready-by" && !!starts.value[0] && starts.value[0].getTime() < now.value.getTime() - 5 * 60_000);
/** The rise is fitted to the time, so its hours follow the clock. */
const locked = computed(() => !!props.fitResult?.possible);

// ------------------------------------------------------------------ sections and numbers

const sections = computed(() => bakeSections(props.steps));
const hasPrefermentSection = computed(() => sections.value.some(s => s.kind === "preferment"));
// The preferment's controls live in its first section; a later build section only gets its name.
const firstBuildSection = computed(() => sections.value.find(s => s.kind === "preferment") ?? null);
const lastBuildSection = computed(() => [...sections.value].reverse().find(s => s.kind === "preferment") ?? null);

function shownSteps(section: BakeSection) {
  return section.steps.filter(s => isShownStep(s.step));
}

/** Step numbers for the shown steps, by their place in the timeline. */
const numbers = computed(() => {
  const out: Record<number, number> = {};
  let n = 0;
  props.steps.forEach((s, i) => {
    if (isShownStep(s)) out[i] = ++n;
  });
  return out;
});

/** The weekday shows at the first time and wherever the day changes. */
const dayMarks = computed(() => {
  const out: Record<number, boolean> = {};
  let prev: Date | null = null;
  props.steps.forEach((s, i) => {
    const at = starts.value[i];
    if (!isShownStep(s) || !at) return;
    out[i] = !prev || prev.toDateString() !== at.toDateString();
    prev = at;
  });
  return out;
});

/** When the preferment is ready: the start of the step after its build. */
const buildDoneAt = computed(() => {
  const section = lastBuildSection.value;
  const last = section?.steps[section.steps.length - 1];
  if (!last) return null;
  const at = starts.value[last.index];
  return at ? new Date(at.getTime() + Math.max(0, last.step.hours) * 3_600_000) : null;
});

/** Where the preferment in the mix came from: the build step's number, or on hand. */
const carryNote = computed(() => {
  if (prefermentState.value === "on-hand") return i18n.t("baking.timeline.on-hand").toLowerCase();
  const section = lastBuildSection.value;
  const shown = section ? shownSteps(section) : [];
  const last = shown[shown.length - 1];
  return last ? i18n.t("baking.timeline.from-step", { n: numbers.value[last.index] }) : "";
});

function sectionTitle(section: BakeSection) {
  if (section.kind === "bake") return i18n.t("baking.timeline.section-bake");
  if (section.kind === "preferment") return props.prefermentName || i18n.t("baking.preferment");
  const rises = section.steps.some(s => ["mix", "bulk", "cold", "proof"].includes(s.step.phase));
  return rises ? i18n.t("baking.timeline.section-dough") : i18n.t("baking.timeline.section-method");
}

// ------------------------------------------------------------------ preferment controls

const preOpen = ref(false);
const preRegionId = `bake-pre-${Math.random().toString(36).slice(2, 8)}`;
// Opens when the preferment needs something; it never closes on its own, so focus stays put.
watch(() => props.prefermentAttention || prefermentState.value === "needs-amount", (needs) => {
  if (needs) preOpen.value = true;
}, { immediate: true });

function togglePreferment() {
  if (!preOpen.value && prefermentState.value === "none") emit("add-preferment");
  preOpen.value = !preOpen.value;
}

// ------------------------------------------------------------------ ingredients

/** Ingredient rows for a step, the preferment first, with one empty row when it adds nothing. */
function rowsOf(step: TimelineStep): (MixItem | null)[] {
  const items = [...(props.ingredients?.[step.key] ?? [])].sort((a, b) => Number(b.part === "preferment") - Number(a.part === "preferment"));
  return items.length ? items : [null];
}

/** Yeast the timeline calculates, marked in the step's list with its percentage. */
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

/** The calculated yeast for a step when its list does not name it. */
function yeastLine(step: TimelineStep) {
  const r = props.result;
  if (!r || !step.lead) return null;
  if (step.phase === "mix" && !listsYeast("final")) {
    return { label: i18n.t("baking.yeast-clock.final-mix", { name: props.yeastName }), grams: grams((r.finalPct * props.flourG) / 100), pct: pctText(r.finalPct) };
  }
  if (step.phase === "preferment" && prefermentState.value === "built" && prefermentFlourG.value > 0 && !listsYeast("build")) {
    return {
      label: i18n.t("baking.yeast-clock.in-preferment", { name: props.prefermentName ?? "" }),
      grams: grams((r.prefermentPct * prefermentFlourG.value) / 100),
      pct: i18n.t("baking.yeast-clock.of-its-flour", { pct: pctText(r.prefermentPct) }),
    };
  }
  return null;
}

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

// ------------------------------------------------------------------ settings per step

interface StepSettings {
  text: string;
  editable: boolean;
  fitted: boolean;
  fields: EditorField[];
  notes: string[];
  aside?: string;
  apply: (values: Record<string, number | null>) => void;
}

function hoursField(key: string, label: string, value: number): EditorField {
  return { key, label, value: round(value), suffix: "h", min: 0, disabled: locked.value };
}

function tempField(key: string, label: string, tempF: number | null): EditorField {
  return { key, label, value: tempF === null ? null : showTemp(tempF), suffix: unitSuffix.value };
}

const lockedNote = computed(() => (locked.value ? [i18n.t("baking.timeline.locked-note")] : []));

function plainSettings(step: TimelineStep): StepSettings | null {
  const parts: string[] = [];
  if (step.hours > 0) parts.push(hoursText(step.hours));
  if (step.tempF && !step.oven) parts.push(tempText(step.tempF));
  if (!parts.length) return null;
  return { text: parts.join(" · "), editable: false, fitted: false, fields: [], notes: [], apply: () => {} };
}

function applied(next: FermentationPlan) {
  adjustedOnce.value = true;
  emit("update:plan", next);
}

/** What each step is set to, as one phrase, and how to change it. Only the first step of a phase can change it. */
const settings = computed<Record<string, StepSettings | null>>(() => {
  const out: Record<string, StepSettings | null> = {};
  const p = effective.value;
  const h = phaseHours(p);
  const baseH = phaseHours(props.plan);
  const moved = (a: number, b: number) => locked.value && Math.abs(a - b) > 0.01;
  const count = (phase: string) => props.steps.filter(s => s.phase === phase).length;
  const allSteps = (phase: string) => (count(phase) > 1 ? [i18n.t("baking.timeline.all-steps")] : []);
  for (const step of props.steps) {
    if (!props.timed || !step.lead) {
      out[step.key] = plainSettings(step);
      continue;
    }
    switch (step.phase) {
      case "preferment": {
        const pre = props.preferment;
        if (!pre || prefermentState.value !== "built") {
          out[step.key] = plainSettings(step);
          break;
        }
        out[step.key] = {
          text: pre.coldHours > 0
            ? i18n.t("baking.timeline.phrase-preferment-cold", { warm: hoursText(pre.hours), temp: tempText(pre.tempF), cold: hoursText(pre.coldHours) })
            : i18n.t("baking.timeline.phrase-at", { hours: hoursText(pre.hours), temp: tempText(pre.tempF) }),
          editable: true,
          fitted: !!basePreferment.value && (moved(pre.hours, basePreferment.value.hours) || moved(pre.coldHours, basePreferment.value.coldHours)),
          fields: [
            hoursField("hours", i18n.t("baking.timeline.warm"), pre.hours),
            tempField("tempF", i18n.t("baking.timeline.temp"), pre.tempF),
            hoursField("coldHours", i18n.t("baking.timeline.then-fridge"), pre.coldHours),
          ],
          notes: lockedNote.value,
          apply: (v) => {
            const base = basePreferment.value;
            if (!base) return;
            adjustedOnce.value = true;
            emit("update:preferment", {
              ...base,
              ...("hours" in v ? { hours: Math.max(0, v.hours ?? 0) } : {}),
              ...(v.tempF !== null && v.tempF !== undefined ? { tempF: toF(v.tempF) } : {}),
              ...("coldHours" in v ? { coldHours: Math.max(0, v.coldHours ?? 0) } : {}),
            });
          },
        };
        break;
      }
      case "mix":
        out[step.key] = {
          text: p.mixTempF === null
            ? i18n.t("baking.timeline.phrase-mix-unset")
            : i18n.t("baking.timeline.phrase-mix", { temp: tempText(p.mixTempF) }),
          editable: true,
          fitted: false,
          fields: [tempField("mixTempF", i18n.t("baking.yeast-clock.mix-temp"), p.mixTempF)],
          notes: [i18n.t("baking.timeline.mix-note")],
          aside: p.mixTempF === null ? undefined : waterText.value,
          apply: v => applied({ ...props.plan, mixTempF: v.mixTempF === null || v.mixTempF === undefined ? null : toF(v.mixTempF) }),
        };
        break;
      case "bulk": {
        const fridgeAfter = !props.steps.some(s => s.phase === "cold");
        out[step.key] = {
          text: i18n.t("baking.timeline.phrase-at", { hours: hoursText(step.hours), temp: tempText(p.roomTempF) }),
          editable: true,
          fitted: moved(h.bulk, baseH.bulk),
          fields: [
            hoursField("bulk", i18n.t("baking.timeline.hours"), h.bulk),
            tempField("roomTempF", i18n.t("baking.yeast-clock.room-temp"), p.roomTempF),
            ...(fridgeAfter ? [hoursField("cold", i18n.t("baking.timeline.then-fridge"), 0)] : []),
          ],
          notes: [...allSteps("bulk"), ...(fridgeAfter && !locked.value ? [i18n.t("baking.timeline.fridge-note")] : []), ...lockedNote.value],
          apply: (v) => {
            let next = props.plan;
            if ("bulk" in v) next = setPhaseHours(next, "bulk", v.bulk ?? 0);
            if (v.roomTempF !== null && v.roomTempF !== undefined) next = { ...next, roomTempF: toF(v.roomTempF) };
            if ("cold" in v && (v.cold ?? 0) > 0) next = setPhaseHours(next, "cold", v.cold ?? 0);
            applied(next);
          },
        };
        break;
      }
      case "cold":
        out[step.key] = {
          text: i18n.t("baking.timeline.phrase-cold", { hours: hoursText(step.hours), temp: tempText(p.coldTempF) }),
          editable: true,
          fitted: moved(h.cold, baseH.cold),
          fields: [hoursField("cold", i18n.t("baking.timeline.hours"), h.cold), tempField("coldTempF", i18n.t("baking.yeast-clock.cold-temp"), p.coldTempF)],
          notes: [...allSteps("cold"), ...lockedNote.value],
          apply: (v) => {
            let next = props.plan;
            if ("cold" in v) next = setPhaseHours(next, "cold", v.cold ?? 0);
            if (v.coldTempF !== null && v.coldTempF !== undefined) next = { ...next, coldTempF: toF(v.coldTempF) };
            applied(next);
          },
        };
        break;
      case "proof":
        out[step.key] = {
          text: i18n.t("baking.timeline.phrase-at", { hours: hoursText(step.hours), temp: tempText(p.roomTempF) }),
          editable: true,
          fitted: moved(h.proof, baseH.proof),
          fields: [hoursField("proof", i18n.t("baking.timeline.hours"), h.proof), tempField("roomTempF", i18n.t("baking.yeast-clock.room-temp"), p.roomTempF)],
          notes: [...allSteps("proof"), i18n.t("baking.timeline.room-shared"), ...lockedNote.value],
          apply: (v) => {
            let next = props.plan;
            if ("proof" in v) next = setPhaseHours(next, "proof", v.proof ?? 0);
            if (v.roomTempF !== null && v.roomTempF !== undefined) next = { ...next, roomTempF: toF(v.roomTempF) };
            applied(next);
          },
        };
        break;
      default:
        out[step.key] = plainSettings(step);
    }
  }
  return out;
});

// ------------------------------------------------------------------ header

/** The oven for the bake, for the header. */
const bakeOven = computed(() => {
  const i = props.steps.findIndex(s => s.oven);
  return i < 0 ? null : { oven: props.steps[i]!.oven!, start: starts.value[i] ?? null };
});

/** The steps that take time, for the ribbon of the whole bake. */
const ribbonSteps = computed(() => props.steps.filter(s => s.hours >= 0.25 && !s.skipped));

const statusText = computed(() => {
  switch (props.result?.status) {
    case "no-time": return i18n.t("baking.yeast-clock.no-time");
    case "too-short": return i18n.t("baking.yeast-clock.too-short");
    case "too-long": return i18n.t("baking.yeast-clock.too-long");
    default: return "";
  }
});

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
  if (props.note) lines.push({ key: "note", kind: "note", text: props.note });
  else if (props.timed && !adjustedOnce.value && !lines.length) lines.push({ key: "hint", kind: "note", text: i18n.t("baking.timeline.adjust-hint") });
  return lines;
});

// ------------------------------------------------------------------ formatting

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

/** When to turn the oven on: an hour ahead for a very hot oven, else 45 minutes. */
function preheatAt(start: Date, oven: OvenTemp) {
  return new Date(start.getTime() - (oven.highF >= 500 ? 60 : 45) * 60_000);
}

/** Dough resting on its own: a warm or cold rise, or the preferment's build. */
function rests(step: TimelineStep) {
  return ["preferment", "bulk", "cold", "proof"].includes(step.phase) && step.hours > 0 && !step.skipped;
}

function stepTitle(step: TimelineStep) {
  return step.title || i18n.t(step.titleKey ?? "");
}

/** The weekday, the time and the AM/PM of a date, apart. 24-hour locales have no AM/PM. */
function timeParts(date: Date) {
  const parts = new Intl.DateTimeFormat(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" }).formatToParts(date);
  const pick = (type: string) => parts.find(p => p.type === type)?.value ?? "";
  const time = parts.filter(p => ["hour", "minute"].includes(p.type) || (p.type === "literal" && p.value.trim() === ":")).map(p => p.value).join("");
  return { day: pick("weekday"), time, period: pick("dayPeriod") };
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

/** Water for the target dough temperature: 3 × target − room − flour − friction, with the flour at room temperature. */
const waterText = computed(() => {
  const target = effective.value.mixTempF ?? 0;
  const room = effective.value.roomTempF;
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

/* ---------------------------------------------------------------- preferment header */
.pre-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 12px;
}

.pre-head__title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-2);
}

.pre-head__summary {
  font-size: 13.5px;
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
}

.pre-head__toggle {
  appearance: none;
  border: 0;
  background: transparent;
  margin-left: auto;
  padding: 2px 6px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--accent-ink);
}

.pre-head__toggle:hover {
  background: rgba(var(--v-theme-primary), 0.06);
}

.pre-head__toggle:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.pre-head__region {
  margin-top: 12px;
  padding: 14px 16px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.pre-head__region :deep(.v-field) {
  --v-field-padding-start: 0;
  --v-field-padding-end: 0;
}

.tlm__pre-alone {
  padding: 0 0 18px;
}

/* ---------------------------------------------------------------- the card */
.tlm {
  width: 100%;
  border-collapse: collapse;
  border-top: 1.5px solid var(--ink);
  font-size: 14px;
  line-height: 1.5;
}

.tlm__col-ingredient {
  width: 27%;
}

.tlm__col-quantity {
  width: 11%;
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

.tlm__section td {
  padding: 22px 0 8px;
}

.tlm__section:first-of-type td {
  padding-top: 14px;
}

.tlm__section-title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ink-2);
}

.tlm__block {
  border-top: 1px solid var(--rule);
}

.tlm__block tr + tr td:not(.tlm__procedure) {
  border-top: 1px solid var(--hair);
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

/* The preferment carried into the dough, with a warm tick for where it came from. */
.tlm__ingredient--carry {
  padding-left: 10px !important;
  font-weight: 500;
  color: var(--ink);
  box-shadow: inset 2px 0 0 color-mix(in srgb, var(--warm) 70%, transparent);
}

.tlm__grams {
  font-weight: 500;
  color: var(--ink);
}

.tlm__grams--yeast {
  font-weight: 600;
  color: var(--accent-ink);
}

.tlm__grams--yeast::before {
  content: "";
  display: inline-block;
  width: 5px;
  height: 5px;
  margin-right: 6px;
  border-radius: 50%;
  background: var(--accent);
  vertical-align: middle;
  transform: translateY(-2px);
}

.tlm__unit {
  margin-left: 2px;
  font-size: 12px;
  font-weight: 400;
  color: var(--ink-3);
}

.tlm__note {
  display: block;
  font-size: 11.5px;
  font-weight: 400;
  color: var(--ink-3);
}

/* What the build makes: the product, handed on to the dough. */
.tlm__makes td {
  padding-top: 8px;
  padding-bottom: 10px;
  border-top: 1px solid var(--hair);
}

.tlm__ingredient--made {
  padding-left: 10px !important;
  font-weight: 600;
  color: var(--ink);
  box-shadow: inset 2px 0 0 color-mix(in srgb, var(--warm) 70%, transparent);
}

.tlm__made-when {
  font-size: 13px;
  color: var(--ink-3);
}

.tlm__procedure {
  padding-left: 18px !important;
  border-left: 1px solid var(--rule);
}

.tlm__block--rest.tlm__block--preferment .tlm__procedure,
.tlm__block--rest.tlm__block--bulk .tlm__procedure,
.tlm__block--rest.tlm__block--proof .tlm__procedure {
  border-left-color: color-mix(in srgb, var(--warm) 65%, transparent);
}

.tlm__block--rest.tlm__block--cold .tlm__procedure {
  border-left-color: color-mix(in srgb, var(--cool) 65%, transparent);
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
  gap: 6px;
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
  color: var(--ink);
}

.tlm__time {
  font-size: 12.5px;
  font-weight: 400;
  font-variant-numeric: tabular-nums;
  color: var(--ink-3);
}

.tlm__time small {
  margin-left: 2px;
  font-size: 10px;
  letter-spacing: 0.04em;
}

.tlm__time .tl__day {
  margin-right: 5px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.tlm__settings {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 10px;
  font-size: 14.5px;
  font-weight: 500;
  color: var(--ink);
}

.tlm__tag {
  padding: 0 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.02em;
  color: var(--accent-ink);
  background: rgba(var(--v-theme-primary), 0.08);
}

.tlm__aside {
  font-size: 12.5px;
  font-weight: 400;
  color: var(--ink-3);
}

.tlm__yeast {
  font-size: 13.5px;
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
}

.tlm__yeast strong {
  font-weight: 600;
  color: var(--accent-ink);
}

.tlm__note-inline {
  margin-left: 4px;
  font-size: 12px;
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

.tlm__text-row {
  display: none;
}

.tl__oven {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 8px;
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

  .tlm__block tr,
  .tlm__makes tr {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 0 12px;
  }

  .tlm td {
    display: block;
    padding-right: 0;
  }

  .tlm__block .tlm__procedure {
    grid-column: 1 / -1;
    grid-row: 1;
    padding: 14px 0 8px !important;
    border-left: 0;
  }

  .tlm__makes .tlm__procedure {
    grid-column: 1 / -1;
    padding: 0 0 0 10px !important;
    border-left: 0;
  }

  .tlm__block tr + tr td:not(.tlm__procedure) {
    border-top: 0;
  }

  .tlm__text--wide,
  .tlm__block td:empty {
    display: none;
  }

  .tlm .tlm__text-row {
    display: block;
  }

  .tlm__text-row td {
    padding: 8px 0 12px 34px;
  }

  .tlm__makes td {
    border-top: 0;
  }

  .tlm__makes tr {
    border-top: 1px solid var(--hair);
  }

  .tlm__block .tlm__ingredient,
  .tlm__block .tlm__num {
    padding-top: 3px;
    padding-bottom: 3px;
  }

  /* Ingredients line up under the step's title. */
  .tlm__block .tlm__ingredient {
    margin-left: 34px;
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
}
</style>
