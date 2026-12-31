<template>
  <v-menu v-model="menu" :close-on-content-click="false" location="bottom end">
    <template #activator="{ props: activator }">
      <v-btn
        v-bind="activator"
        variant="text"
        rounded="lg"
        size="small"
        class="ready-by"
        :prepend-icon="$globals.icons.clockOutline"
        :append-icon="$globals.icons.chevronDown"
        :aria-label="$t('baking.timeline.timing')"
      >
        {{ mode === "now" ? $t("baking.timeline.start-now") : $t("baking.timeline.ready-by-time", { time: label }) }}
      </v-btn>
    </template>
    <v-card rounded="xl" elevation="0" class="ready-by__card">
      <div class="ready-by__mode">
        <InsightSegmented v-model="mode" :options="modeOptions" :label="$t('baking.timeline.timing')" />
      </div>

      <p v-if="mode === 'now'" class="ready-by__hint">
        {{ $t("baking.timeline.start-now-hint") }}
      </p>

      <template v-else>
        <v-date-picker
          :model-value="date"
          :min="today"
          hide-header
          color="primary"
          show-adjacent-months
          density="compact"
          @update:model-value="setDate"
        />
        <div class="ready-by__time">
          <v-select
            :model-value="time"
            :items="times"
            :label="$t('baking.timeline.time')"
            density="compact"
            variant="underlined"
            color="primary"
            hide-details
            @update:model-value="setTime"
          />
          <span class="ready-by__have" :class="{ 'ready-by__have--past': availableHours <= 0 }">
            {{ availableHours > 0 ? $t("baking.timeline.you-have", { hours: hoursText(availableHours) }) : $t("baking.timeline.in-past") }}
          </span>
        </div>

        <v-radio-group
          v-model="fit"
          hide-details
          density="compact"
          color="primary"
          class="ready-by__fit"
          :disabled="!fitApplies"
        >
          <v-radio :value="true">
            <template #label>
              <span>
                <strong>{{ $t("baking.timeline.fit-title") }}</strong>
                <span class="ready-by__sub">{{ $t("baking.timeline.fit-hint") }}</span>
              </span>
            </template>
          </v-radio>
          <v-radio :value="false">
            <template #label>
              <span>
                <strong>{{ $t("baking.timeline.keep-title") }}</strong>
                <span class="ready-by__sub">{{ $t("baking.timeline.keep-hint") }}</span>
              </span>
            </template>
          </v-radio>
        </v-radio-group>
        <p v-if="!fitApplies" class="ready-by__hint">
          {{ $t("baking.timeline.fit-needs-calculate") }}
        </p>
      </template>

      <div class="ready-by__done">
        <v-btn color="primary" variant="text" size="small" rounded="lg" @click="menu = false">
          {{ $t("general.done") }}
        </v-btn>
      </div>
    </v-card>
  </v-menu>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import { localDateTime, type TimingMode } from "~/composables/use-bake-timing";

defineProps<{
  /** Hours from now until the ready-by time. */
  availableHours: number;
  /** The yeast is calculated, so the rise can fit the time. */
  fitApplies: boolean;
}>();

const mode = defineModel<TimingMode>("mode", { required: true });
const fit = defineModel<boolean>("fit", { required: true });
/** A ready-by date and time as a local "YYYY-MM-DDTHH:mm" string. */
const readyBy = defineModel<string>("readyBy", { required: true });

const i18n = useI18n();
const menu = ref(false);

const modeOptions = computed<SegmentedOption<TimingMode>[]>(() => [
  { value: "now", label: i18n.t("baking.timeline.start-now") },
  { value: "ready-by", label: i18n.t("baking.timeline.be-ready-by") },
]);

const pad = (n: number) => String(n).padStart(2, "0");

const current = computed(() => {
  const d = new Date(readyBy.value);
  return Number.isNaN(d.getTime()) ? new Date() : d;
});

const today = computed(() => {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
});
const date = computed(() => current.value);
const time = computed(() => `${pad(current.value.getHours())}:${pad(current.value.getMinutes())}`);

/** Every 15 minutes, plus the current time when it falls between them. */
const times = computed(() => {
  const values = new Set<string>();
  for (let m = 0; m < 24 * 60; m += 15) {
    values.add(`${pad(Math.floor(m / 60))}:${pad(m % 60)}`);
  }
  values.add(time.value);
  return [...values].sort().map((v) => {
    const [h, min] = v.split(":").map(Number);
    const d = new Date(2000, 0, 1, h, min);
    return { value: v, title: d.toLocaleTimeString(i18n.locale.value, { hour: "numeric", minute: "2-digit" }) };
  });
});

function setDate(value: unknown) {
  const picked = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(picked.getTime())) return;
  const d = new Date(current.value);
  d.setFullYear(picked.getFullYear(), picked.getMonth(), picked.getDate());
  readyBy.value = localDateTime(d);
}

function setTime(value: string | null) {
  if (!value) return;
  const [h, m] = value.split(":").map(Number);
  const d = new Date(current.value);
  d.setHours(h ?? 0, m ?? 0, 0, 0);
  readyBy.value = localDateTime(d);
}

function hoursText(h: number) {
  const total = Math.round(h * 60);
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  if (!hours) return i18n.t("pizza.dough-calc.minutes", { m: minutes });
  return minutes ? i18n.t("pizza.dough-calc.hours-minutes", { h: hours, m: minutes }) : i18n.t("pizza.dough-calc.hours", { h: hours });
}

/** "Fri 9:00 AM" within the week, with the date after that. */
const label = computed(() => {
  const soon = current.value.getTime() - Date.now() < 6 * 24 * 3_600_000;
  return current.value.toLocaleString(
    i18n.locale.value,
    soon ? { weekday: "short", hour: "numeric", minute: "2-digit" } : { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" },
  );
});
</script>

<style scoped>
.ready-by {
  height: 30px;
  padding: 0 8px;
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0;
  text-transform: none;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.ready-by:hover {
  color: rgb(var(--v-theme-on-surface));
}

.ready-by__card {
  width: 340px;
  max-width: calc(100vw - 24px);
  padding: 4px 4px 8px;
  box-shadow:
    0 16px 40px -12px rgba(0, 0, 0, 0.22),
    0 0 0 1px rgba(var(--v-theme-on-surface), 0.08) !important;
}

.ready-by__mode {
  padding: 10px 10px 4px;
}

.ready-by__mode :deep(.segmented) {
  display: flex;
  background: transparent;
  box-shadow: inset 0 0 0 1px rgba(var(--v-theme-on-surface), 0.08);
}

.ready-by__mode :deep(.segmented__option) {
  flex: 1;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.ready-by__mode :deep(.segmented__option--active) {
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.87);
  box-shadow: none;
}

.ready-by__hint {
  margin: 6px 14px 8px;
  font-size: 13px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.ready-by__card :deep(.v-date-picker) {
  width: 100%;
  background: transparent;
}

.ready-by__card :deep(.v-date-picker-month__day--today:not(.v-date-picker-month__day--selected) .v-btn) {
  border-color: rgba(var(--v-theme-on-surface), 0.18);
  color: inherit;
}

.ready-by__time {
  display: flex;
  align-items: flex-end;
  gap: 14px;
  padding: 0 14px 8px;
}

.ready-by__time .v-select {
  flex: 0 0 112px;
}

.ready-by__have {
  padding-bottom: 6px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.66);
  font-variant-numeric: tabular-nums;
}

.ready-by__have--past {
  color: #b7700f;
}

.v-theme--dark .ready-by__have--past {
  color: #e6b04c;
}

.ready-by__fit {
  padding: 2px 0 0;
}

.ready-by__fit :deep(.v-radio) {
  margin: 4px 10px;
  padding: 8px 10px 8px 4px;
  border-radius: 10px;
  align-items: flex-start;
  box-shadow: inset 0 0 0 1px rgba(var(--v-theme-on-surface), 0.08);
}

.ready-by__fit :deep(.v-selection-control--dirty) {
  background: rgba(var(--v-theme-primary), 0.04);
  box-shadow: inset 0 0 0 1px rgba(var(--v-theme-primary), 0.28);
}

.ready-by__fit :deep(.v-label) {
  opacity: 1;
  padding: 2px 0;
}

.ready-by__fit strong {
  font-size: 14px;
  font-weight: 600;
}

.ready-by__sub {
  display: block;
  font-size: 12.5px;
  line-height: 1.4;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.ready-by__done {
  display: flex;
  justify-content: flex-end;
  padding: 0 10px;
}
</style>
