<template>
  <v-menu v-model="menu" :close-on-content-click="false" location="bottom end">
    <template #activator="{ props: activator }">
      <v-btn
        v-bind="activator"
        variant="tonal"
        rounded="lg"
        class="ready-by"
        :prepend-icon="$globals.icons.clockOutline"
        :aria-label="$t('baking.timeline.timing')"
      >
        {{ mode === "now" ? $t("baking.timeline.start-now") : $t("baking.timeline.ready-by-time", { time: label }) }}
      </v-btn>
    </template>
    <v-card rounded="lg" class="ready-by__card">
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
            variant="outlined"
            hide-details
            @update:model-value="setTime"
          />
          <span class="ready-by__have" :class="{ 'text-error': availableHours <= 0 }">
            {{ availableHours > 0 ? $t("baking.timeline.you-have", { hours: hoursText(availableHours) }) : $t("baking.timeline.in-past") }}
          </span>
        </div>

        <v-radio-group v-model="fit" hide-details class="ready-by__fit" :disabled="!fitApplies">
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
        <v-btn color="primary" variant="flat" rounded="lg" @click="menu = false">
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

const label = computed(() =>
  current.value.toLocaleString(i18n.locale.value, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }),
);
</script>

<style scoped>
.ready-by {
  text-transform: none;
  letter-spacing: 0;
  font-variant-numeric: tabular-nums;
}

.ready-by__card {
  width: 340px;
  max-width: calc(100vw - 24px);
}

.ready-by__mode {
  padding: 12px 12px 4px;
}

.ready-by__hint {
  margin: 4px 16px 8px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.ready-by__time {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 12px 4px;
}

.ready-by__time .v-select {
  flex: 0 0 130px;
}

.ready-by__have {
  font-size: 13px;
  font-weight: 600;
}

.ready-by__fit {
  padding: 4px 8px 0;
}

.ready-by__fit :deep(.v-label) {
  opacity: 1;
  padding: 4px 0;
}

.ready-by__sub {
  display: block;
  font-size: 12.5px;
  line-height: 1.35;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.ready-by__done {
  display: flex;
  justify-content: flex-end;
  padding: 4px 12px 12px;
}

.ready-by__card :deep(.v-date-picker) {
  width: 100%;
}
</style>
