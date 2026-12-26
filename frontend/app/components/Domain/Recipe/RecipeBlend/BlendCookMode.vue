<template>
  <v-dialog
    :model-value="modelValue"
    fullscreen
    transition="dialog-bottom-transition"
    class="cook-dialog"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="cook">
      <header class="cook__bar">
        <v-btn icon variant="text" :aria-label="$t('general.close')" @click="emit('update:modelValue', false)">
          <v-icon :icon="$globals.icons.close" />
        </v-btn>
        <div class="cook__title">
          <div class="cook__overline">
            {{ $t("recipe-insights.cook-mode") }}
          </div>
          <div class="cook__dish">
            {{ cook?.dish || dish }}
          </div>
        </div>
        <v-spacer />
        <div v-if="cook?.aiAvailable" class="cook__ai">
          <v-switch
            v-model="useAi"
            color="primary"
            density="compact"
            hide-details
            inset
            :label="$t('recipe-insights.cook-ai')"
            :disabled="loading"
          />
        </div>
      </header>

      <v-progress-linear v-if="loading" indeterminate color="primary" />

      <div v-if="cook?.available" class="cook__body">
        <aside class="cook__side">
          <div class="side__title">
            {{ $t("recipe-insights.cook-ingredients") }}
          </div>
          <div class="side__hint">
            {{ $t("recipe-insights.cook-ingredients-hint", { base: baseLabel, grams: formatGrams(cook.baseGrams) }) }}
          </div>
          <label
            v-for="item in cook.ingredients"
            :key="item.canonical"
            class="check"
            :class="{ 'check--done': checked.has(item.canonical), 'check--now': stepNames.has(item.canonical) }"
          >
            <input type="checkbox" :checked="checked.has(item.canonical)" @change="toggleChecked(item.canonical)">
            <span class="check__box" />
            <span class="check__grams">{{ formatGrams(item.grams) }}</span>
            <span class="check__name">{{ item.canonical }}</span>
          </label>

          <div v-if="cook.leaveOut.length || cook.add.length" class="notes">
            <div class="side__title mt-5">
              {{ $t("recipe-insights.cook-adapted") }}
            </div>
            <p class="side__hint">
              {{ $t("recipe-insights.cook-adapted-hint", { name: cook.lead?.name ?? "" }) }}
            </p>
            <div v-if="cook.leaveOut.length" class="note">
              <span class="note__label">{{ $t("recipe-insights.cook-leave-out") }}</span>
              {{ cook.leaveOut.join(", ") }}
            </div>
            <div v-if="cook.add.length" class="note">
              <span class="note__label">{{ $t("recipe-insights.cook-add") }}</span>
              {{ cook.add.join(", ") }}
            </div>
          </div>

          <div class="side__title mt-5">
            {{ $t("recipe-insights.cook-source") }}
          </div>
          <p class="side__hint">
            <template v-if="cook.source === 'ai'">
              {{ $t("recipe-insights.cook-source-ai", { count: cook.references.length }) }}
            </template>
            <template v-else-if="cook.lead">
              {{ $t("recipe-insights.cook-source-version") }}
              <NuxtLink :to="`/g/${groupSlug}/r/${cook.lead.slug}`" target="_blank">
                {{ cook.lead.name }}
              </NuxtLink>
            </template>
          </p>
          <v-alert v-if="cook.aiError" type="warning" variant="tonal" density="compact" class="mt-2">
            {{ $t("recipe-insights.cook-ai-error") }}
          </v-alert>
        </aside>

        <main class="cook__main">
          <template v-if="step">
            <div class="progress" role="tablist">
              <button
                v-for="(_, i) in cook.steps"
                :key="i"
                type="button"
                role="tab"
                class="progress__seg"
                :class="{ 'progress__seg--done': i < index, 'progress__seg--now': i === index }"
                :aria-selected="i === index"
                :aria-label="$t('recipe-insights.cook-step', { n: i + 1, total: cook.steps.length })"
                @click="index = i"
              />
            </div>
            <div class="step__count">
              {{ $t("recipe-insights.cook-step", { n: index + 1, total: cook.steps.length }) }}
              <span v-if="step.title"> · {{ step.title }}</span>
            </div>
            <p class="step__text">
              {{ step.text }}
            </p>

            <div v-if="stepIngredients.length" class="step__chips">
              <span v-for="item in stepIngredients" :key="item.canonical" class="chip">
                <strong>{{ formatGrams(item.grams) }}</strong> {{ item.canonical }}
              </span>
            </div>
            <div v-if="step.temperatures.length || step.timers.length" class="step__chips">
              <span v-for="temp in step.temperatures" :key="temp" class="chip chip--temp">
                <v-icon size="16" :icon="$globals.icons.thermometer" /> {{ temp }}
              </span>
              <button
                v-for="timer in step.timers"
                :key="timer.label"
                type="button"
                class="chip chip--timer"
                @click="startTimer(timer.label, timer.seconds)"
              >
                <v-icon size="16" :icon="$globals.icons.timer" /> {{ $t("recipe-insights.cook-start-timer", { label: timer.label }) }}
              </button>
            </div>
          </template>
          <div v-else class="empty">
            {{ $t("recipe-insights.cook-no-steps") }}
          </div>

          <div class="step__nav">
            <v-btn size="large" variant="tonal" :disabled="index === 0" @click="index--">
              {{ $t("general.back") }}
            </v-btn>
            <v-btn
              v-if="index < cook.steps.length - 1"
              size="large"
              color="primary"
              variant="flat"
              @click="index++"
            >
              {{ $t("general.next") }}
            </v-btn>
            <v-btn v-else size="large" color="primary" variant="flat" @click="emit('update:modelValue', false)">
              {{ $t("recipe-insights.cook-done") }}
            </v-btn>
          </div>
          <p class="keys">
            {{ $t("recipe-insights.cook-keys") }}
          </p>
        </main>
      </div>

      <div v-if="timers.length" class="timers">
        <div v-for="timer in timers" :key="timer.id" class="timer" :class="{ 'timer--done': timer.remaining <= 0 }">
          <v-icon size="18" :icon="$globals.icons.timer" />
          <span class="timer__label">{{ timer.label }}</span>
          <span class="timer__clock">{{ timer.remaining > 0 ? formatClock(timer.remaining) : $t("recipe-insights.cook-timer-done") }}</span>
          <v-btn icon size="x-small" variant="text" :aria-label="$t('general.close')" @click="removeTimer(timer.id)">
            <v-icon size="16" :icon="$globals.icons.close" />
          </v-btn>
        </div>
      </div>
    </div>
  </v-dialog>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { CookOut } from "~/lib/api/types/insights";
import { blendBaseLabel } from "~/lib/recipe/blend";
import { type Choices, formatClock, formatGrams } from "~/lib/recipe/blend-chart";

const props = defineProps<{
  modelValue: boolean;
  dish: string;
  groupSlug: string;
  choices: Choices;
  excluded: string[];
  baseGrams: number | null;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
}>();

interface RunningTimer {
  id: number;
  label: string;
  remaining: number;
  endsAt: number;
}

const api = useUserApi();
const cook = ref<CookOut | null>(null);
const loading = ref(false);
const useAi = ref(false);
const index = ref(0);
const checked = ref(new Set<string>());
const timers = ref<RunningTimer[]>([]);
let ticker: ReturnType<typeof setInterval> | null = null;
let wakeLock: { release: () => Promise<void> } | null = null;
let nextTimerId = 1;

const i18n = useI18n();
const baseLabel = computed(() =>
  cook.value ? blendBaseLabel({ baseIngredient: cook.value.baseLabel, baseIsGroup: cook.value.baseIsGroup }, key => i18n.t(key)) : "",
);
const step = computed(() => cook.value?.steps[index.value] ?? null);
const stepNames = computed(() => new Set(step.value?.ingredients ?? []));
const stepIngredients = computed(() => (cook.value?.ingredients ?? []).filter(item => stepNames.value.has(item.canonical)));

async function load() {
  loading.value = true;
  try {
    const { data } = await api.insights.cook(props.dish, {
      exclude: props.excluded,
      require: props.choices.require,
      avoid: props.choices.avoid,
      baseGrams: props.baseGrams,
      useAi: useAi.value,
    });
    cook.value = data;
    index.value = Math.min(index.value, Math.max(0, (data?.steps.length ?? 1) - 1));
  }
  finally {
    loading.value = false;
  }
}

function toggleChecked(name: string) {
  const next = new Set(checked.value);
  if (next.has(name)) {
    next.delete(name);
  }
  else {
    next.add(name);
  }
  checked.value = next;
}

function chime() {
  try {
    const context = new AudioContext();
    [0, 0.35, 0.7].forEach((offset) => {
      const tone = context.createOscillator();
      const gain = context.createGain();
      tone.frequency.value = 880;
      gain.gain.setValueAtTime(0.18, context.currentTime + offset);
      gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + offset + 0.3);
      tone.connect(gain).connect(context.destination);
      tone.start(context.currentTime + offset);
      tone.stop(context.currentTime + offset + 0.3);
    });
    navigator.vibrate?.([200, 100, 200]);
  }
  catch {
    // Sound is optional; the timer still shows that it is done.
  }
}

function tick() {
  const now = Date.now();
  for (const timer of timers.value) {
    const remaining = Math.ceil((timer.endsAt - now) / 1000);
    if (timer.remaining > 0 && remaining <= 0) {
      chime();
    }
    timer.remaining = remaining;
  }
}

function startTimer(label: string, seconds: number) {
  timers.value.push({ id: nextTimerId++, label, remaining: seconds, endsAt: Date.now() + seconds * 1000 });
  ticker ??= setInterval(tick, 1000);
}

function removeTimer(id: number) {
  timers.value = timers.value.filter(timer => timer.id !== id);
  if (!timers.value.length && ticker) {
    clearInterval(ticker);
    ticker = null;
  }
}

async function holdScreen(on: boolean) {
  try {
    if (on && !wakeLock && "wakeLock" in navigator) {
      wakeLock = await (navigator as Navigator & { wakeLock: { request: (type: "screen") => Promise<{ release: () => Promise<void> }> } }).wakeLock.request("screen");
    }
    else if (!on && wakeLock) {
      await wakeLock.release();
      wakeLock = null;
    }
  }
  catch {
    wakeLock = null;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (!props.modelValue || !cook.value || (event.target as HTMLElement | null)?.closest("input, textarea")) {
    return;
  }
  if (event.key === "ArrowRight" && index.value < cook.value.steps.length - 1) {
    index.value++;
  }
  else if (event.key === "ArrowLeft" && index.value > 0) {
    index.value--;
  }
}

watch(
  () => props.modelValue,
  (open) => {
    holdScreen(open);
    if (open) {
      index.value = 0;
      checked.value = new Set();
      load();
    }
  },
);
watch(useAi, () => props.modelValue && load());

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  holdScreen(false);
  if (ticker) {
    clearInterval(ticker);
  }
});
</script>

<style scoped>
.cook {
  display: flex;
  flex-direction: column;
  min-height: 100%;
  background: rgb(var(--v-theme-background));
}

.cook__bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 16px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background: rgba(var(--v-theme-surface), 0.9);
  backdrop-filter: blur(16px);
  position: sticky;
  top: 0;
  z-index: 2;
}

.cook__overline {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.cook__dish {
  font-size: 18px;
  font-weight: 600;
  text-transform: capitalize;
}

.cook__body {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 0;
  flex: 1;
}

.cook__side {
  padding: 24px;
  border-right: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background: rgb(var(--v-theme-surface));
}

.side__title {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.side__hint {
  margin: 4px 0 12px;
  font-size: 12px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.check {
  display: grid;
  grid-template-columns: 20px 64px 1fr;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  margin: 0 -10px;
  border-radius: 10px;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.check input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.check__box {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1.5px solid rgba(var(--v-theme-on-surface), 0.35);
  transition: all 0.15s ease;
}

.check--done .check__box {
  border-color: rgb(var(--v-theme-primary));
  background: rgb(var(--v-theme-primary));
  box-shadow: inset 0 0 0 3px rgb(var(--v-theme-surface));
}

.check--done .check__name,
.check--done .check__grams {
  opacity: 0.4;
  text-decoration: line-through;
}

.check--now {
  background: rgba(var(--v-theme-primary), 0.08);
}

.check__grams {
  text-align: right;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.check__name {
  text-transform: capitalize;
}

.note {
  margin-top: 6px;
  font-size: 13px;
  text-transform: capitalize;
}

.note__label {
  display: inline-block;
  min-width: 72px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.cook__main {
  display: flex;
  flex-direction: column;
  max-width: 860px;
  width: 100%;
  margin: 0 auto;
  padding: 32px 40px;
}

.progress {
  display: flex;
  gap: 4px;
  margin-bottom: 20px;
}

.progress__seg {
  border: 0;
  padding: 0;
  cursor: pointer;
  flex: 1;
  height: 4px;
  border-radius: 2px;
  background: rgba(var(--v-theme-on-surface), 0.1);
  transition: background-color 0.2s ease;
}

.progress__seg--done {
  background: rgba(var(--v-theme-primary), 0.45);
}

.progress__seg--now {
  background: rgb(var(--v-theme-primary));
}

.step__count {
  font-size: 13px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.step__text {
  margin: 12px 0 20px;
  font-size: clamp(20px, 2.4vw, 28px);
  line-height: 1.45;
  letter-spacing: -0.01em;
}

.step__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 18px;
  font-size: 14px;
  text-transform: capitalize;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.chip strong {
  text-transform: none;
}

.chip--temp {
  color: #c2410c;
  background: rgba(255, 149, 0, 0.12);
}

.chip--timer {
  border: 0;
  font: inherit;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.1);
  text-transform: none;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.chip--timer:hover {
  background: rgba(var(--v-theme-primary), 0.18);
}

.step__nav {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: auto;
  padding-top: 32px;
}

.keys {
  margin-top: 10px;
  text-align: center;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.45);
}

.timers {
  position: fixed;
  right: 20px;
  bottom: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  z-index: 3;
}

.timer {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 8px 8px 14px;
  border-radius: 14px;
  background: rgba(var(--v-theme-surface), 0.92);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.18);
  backdrop-filter: blur(16px);
}

.timer__label {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.timer__clock {
  min-width: 64px;
  font-size: 20px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.timer--done {
  border-color: rgb(var(--v-theme-primary));
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  50% {
    box-shadow: 0 0 0 6px rgba(var(--v-theme-primary), 0.25);
  }
}

.empty {
  padding: 48px 0;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

@media (max-width: 860px) {
  .cook__body {
    grid-template-columns: 1fr;
  }

  .cook__side {
    border-right: 0;
    border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  }

  .cook__main {
    padding: 24px 20px;
  }
}
</style>
