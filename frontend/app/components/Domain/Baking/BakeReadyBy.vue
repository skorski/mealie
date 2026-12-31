<template>
  <v-menu v-model="menu" :close-on-content-click="false" location="bottom start">
    <template #activator="{ props: activator }">
      <v-btn
        v-bind="activator"
        variant="tonal"
        rounded="lg"
        size="small"
        class="ready-by"
        :prepend-icon="$globals.icons.calendar"
        :aria-label="$t('baking.ready-by')"
      >
        {{ label }}
      </v-btn>
    </template>
    <v-card rounded="lg" class="ready-by__card">
      <v-date-picker
        :model-value="date"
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
        <v-btn color="primary" variant="flat" rounded="lg" @click="menu = false">
          {{ $t("general.done") }}
        </v-btn>
      </div>
    </v-card>
  </v-menu>
</template>

<script setup lang="ts">
/** A ready-by date and time as a local "YYYY-MM-DDTHH:mm" string. */
const model = defineModel<string>({ required: true });

const i18n = useI18n();
const menu = ref(false);

const pad = (n: number) => String(n).padStart(2, "0");

const current = computed(() => {
  const d = new Date(model.value);
  return Number.isNaN(d.getTime()) ? new Date() : d;
});

const date = computed(() => current.value);
const time = computed(() => `${pad(current.value.getHours())}:${pad(current.value.getMinutes())}`);

/** Every 15 minutes, plus the current time when it falls between them. */
const times = computed(() => {
  const list: { title: string; value: string }[] = [];
  const values = new Set<string>();
  for (let m = 0; m < 24 * 60; m += 15) {
    values.add(`${pad(Math.floor(m / 60))}:${pad(m % 60)}`);
  }
  values.add(time.value);
  for (const v of [...values].sort()) {
    const [h, min] = v.split(":").map(Number);
    const d = new Date(2000, 0, 1, h, min);
    list.push({ value: v, title: d.toLocaleTimeString(i18n.locale.value, { hour: "numeric", minute: "2-digit" }) });
  }
  return list;
});

function write(d: Date) {
  model.value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function setDate(value: unknown) {
  const picked = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(picked.getTime())) return;
  const d = new Date(current.value);
  d.setFullYear(picked.getFullYear(), picked.getMonth(), picked.getDate());
  write(d);
}

function setTime(value: string | null) {
  if (!value) return;
  const [h, m] = value.split(":").map(Number);
  const d = new Date(current.value);
  d.setHours(h ?? 0, m ?? 0, 0, 0);
  write(d);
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

.ready-by__time {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px 12px;
}
</style>
