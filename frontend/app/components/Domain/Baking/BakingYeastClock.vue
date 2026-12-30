<template>
  <div class="clock">
    <div class="clock__head">
      <span class="clock__muted">{{ $t("baking.yeast-clock.air-note") }}</span>
      <InsightSegmented
        v-model="tempUnit"
        :options="unitOptions"
        :label="$t('baking.yeast-clock.unit')"
        small
      />
    </div>

    <div class="clock__grid">
      <v-text-field
        :model-value="plan.roomHours"
        type="number"
        min="0"
        step="0.5"
        :label="$t('baking.yeast-clock.room-hours')"
        density="compact"
        variant="outlined"
        hide-details
        @update:model-value="setPlan('roomHours', $event)"
      />
      <v-text-field
        :model-value="showTemp(plan.roomTempF)"
        type="number"
        step="1"
        :suffix="unitSuffix"
        :label="$t('baking.yeast-clock.room-temp')"
        density="compact"
        variant="outlined"
        hide-details
        @update:model-value="setTemp('roomTempF', $event)"
      />
      <v-text-field
        :model-value="plan.coldHours"
        type="number"
        min="0"
        step="1"
        :label="$t('baking.yeast-clock.cold-hours')"
        density="compact"
        variant="outlined"
        hide-details
        @update:model-value="setPlan('coldHours', $event)"
      />
      <v-text-field
        :model-value="showTemp(plan.coldTempF)"
        type="number"
        step="1"
        :suffix="unitSuffix"
        :label="$t('baking.yeast-clock.cold-temp')"
        :disabled="!(plan.coldHours > 0)"
        density="compact"
        variant="outlined"
        hide-details
        @update:model-value="setTemp('coldTempF', $event)"
      />
      <v-text-field
        :model-value="plan.mixTempF === null ? '' : showTemp(plan.mixTempF)"
        type="number"
        step="1"
        :suffix="unitSuffix"
        :label="$t('baking.yeast-clock.mix-temp')"
        density="compact"
        variant="outlined"
        hide-details
        @update:model-value="setTemp('mixTempF', $event)"
      />
      <v-text-field
        v-model.number="adjustmentPct"
        type="number"
        step="5"
        suffix="%"
        :label="$t('baking.yeast-clock.adjustment')"
        density="compact"
        variant="outlined"
        hide-details
      />
    </div>

    <template v-if="preferment">
      <p class="clock__sub">
        {{ $t("baking.yeast-clock.preferment-build", { name: prefermentName }) }}
      </p>
      <div class="clock__grid">
        <v-text-field
          :model-value="preferment.hours"
          type="number"
          min="0"
          step="1"
          :label="$t('baking.yeast-clock.preferment-hours')"
          density="compact"
          variant="outlined"
          hide-details
          @update:model-value="setPreferment('hours', $event)"
        />
        <v-text-field
          :model-value="showTemp(preferment.tempF)"
          type="number"
          step="1"
          :suffix="unitSuffix"
          :label="$t('baking.yeast-clock.preferment-temp')"
          density="compact"
          variant="outlined"
          hide-details
          @update:model-value="setPreferment('tempF', $event)"
        />
      </div>
    </template>

    <p v-if="plan.mixTempF !== null" class="clock__muted clock__water">
      {{ waterText }}
    </p>

    <template v-if="result">
      <div class="clock__results" aria-live="polite">
        <div class="clock__result">
          <span>{{ $t("baking.yeast-clock.final-mix", { name: yeastName }) }}</span>
          <strong>{{ grams(finalG) }} g · {{ pctText(result.finalPct) }}</strong>
        </div>
        <div v-if="preferment && prefermentFlourG > 0" class="clock__result">
          <span>{{ $t("baking.yeast-clock.in-preferment", { name: prefermentName }) }}</span>
          <strong>
            {{ grams(prefermentYeastG) }} g · {{ $t("baking.yeast-clock.of-its-flour", { pct: pctText(result.prefermentPct) }) }}
          </strong>
        </div>
      </div>
      <v-alert
        v-if="statusText"
        type="warning"
        variant="tonal"
        density="compact"
        class="text-body-2 mt-2"
        role="status"
      >
        {{ statusText }}
      </v-alert>
      <v-alert v-if="result.outsideChart" type="info" variant="tonal" density="compact" class="text-body-2 mt-2">
        {{ $t("baking.yeast-clock.outside-chart") }}
      </v-alert>
      <p v-if="result.prefermentIsEnough" class="clock__muted mt-2">
        {{ $t("baking.yeast-clock.preferment-enough", { name: prefermentName }) }}
      </p>
    </template>

    <v-expansion-panels variant="accordion" class="clock__help">
      <v-expansion-panel>
        <v-expansion-panel-title>
          <v-icon :icon="$globals.icons.informationOutline" size="18" class="mr-2" />
          {{ $t("baking.yeast-clock.how-title") }}
        </v-expansion-panel-title>
        <v-expansion-panel-text>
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
  </div>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import { useYeastSettings, type TempUnit } from "~/composables/use-yeast-settings";
import { cToF, fToC, roundYeastGrams, type FermentationPlan, type YeastResult } from "~/lib/baking/yeast";

export interface PrefermentBuild {
  hours: number;
  tempF: number;
}

const props = defineProps<{
  plan: FermentationPlan;
  /** The preferment build, or null when the dough has no commercial-yeast preferment. */
  preferment?: PrefermentBuild | null;
  /** Null when the clock does not apply, such as with a sourdough starter. */
  result: YeastResult | null;
  yeastName: string;
  prefermentName?: string;
  /** All flour in the dough, for grams. */
  flourG: number;
  /** Flour in the preferment the recipe builds, for the preferment's yeast. */
  prefermentFlourG?: number;
}>();

const emit = defineEmits<{
  "update:plan": [value: FermentationPlan];
  "update:preferment": [value: PrefermentBuild];
}>();

const i18n = useI18n();
const { tempUnit, adjustmentPct } = useYeastSettings();

const unitOptions: SegmentedOption<TempUnit>[] = [
  { value: "F", label: "°F" },
  { value: "C", label: "°C" },
];
const unitSuffix = computed(() => (tempUnit.value === "C" ? "°C" : "°F"));
const prefermentFlourG = computed(() => props.prefermentFlourG ?? 0);

function parse(value: string | number | null): number | null {
  const n = typeof value === "string" ? Number.parseFloat(value) : value;
  return typeof n === "number" && Number.isFinite(n) ? n : null;
}

function showTemp(tempF: number) {
  const v = tempUnit.value === "C" ? fToC(tempF) : tempF;
  return Math.round(v * 10) / 10;
}

function toF(value: number) {
  return tempUnit.value === "C" ? cToF(value) : value;
}

function setPlan(key: "roomHours" | "coldHours", value: string | number | null) {
  emit("update:plan", { ...props.plan, [key]: Math.max(0, parse(value) ?? 0) });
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

function setPreferment(key: keyof PrefermentBuild, value: string | number | null) {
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
  return i18n.t("baking.yeast-clock.water-temp", { hand: water(7), mixer: water(22) });
});
</script>

<style scoped>
.clock {
  display: grid;
  gap: 10px;
}

.clock__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 12px;
}

.clock__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
}

.clock__sub {
  margin: 4px 0 0;
  font-size: 13px;
  font-weight: 600;
}

.clock__muted {
  margin: 0;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.clock__results {
  display: grid;
  gap: 4px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(var(--v-theme-primary), 0.07);
}

.clock__result {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 4px 12px;
  font-size: 13.5px;
  font-variant-numeric: tabular-nums;
}

.clock__help {
  margin-top: 4px;
}
</style>
