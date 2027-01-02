<template>
  <svg
    ref="svg"
    :viewBox="`0 0 ${W} ${H}`"
    class="balance-chart"
    role="group"
    :aria-label="$t('baking.balance.chart-label')"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="dragging = false"
    @pointercancel="dragging = false"
  >
    <defs>
      <clipPath :id="clipId">
        <rect :x="PAD.left" :y="PAD.top" :width="W - PAD.left - PAD.right" :height="H - PAD.top - PAD.bottom" />
      </clipPath>
    </defs>
    <g class="balance-chart__ticks">
      <text v-for="t in X_TICKS" :key="`x${t}`" :x="sx(t)" :y="H - PAD.bottom + 16" text-anchor="middle">{{ t }}%</text>
      <text v-for="t in Y_TICKS" :key="`y${t}`" :x="PAD.left - 8" :y="sy(t) + 4" text-anchor="end">{{ t }}%</text>
    </g>
    <line class="balance-chart__axis" :x1="PAD.left" :y1="H - PAD.bottom" :x2="W - PAD.right" :y2="H - PAD.bottom" />
    <line class="balance-chart__axis" :x1="PAD.left" :y1="H - PAD.bottom" :x2="PAD.left" :y2="PAD.top" />
    <text class="balance-chart__title" :x="W - PAD.right" :y="H - 4" text-anchor="end">{{ $t("baking.balance.axis-water") }} →</text>
    <text class="balance-chart__title" :x="PAD.left + 6" :y="PAD.top - 6">↑ {{ $t("baking.balance.axis-fat") }}</text>

    <g :clip-path="`url(#${clipId})`">
      <rect
        v-for="a in areas"
        :key="a.key"
        class="balance-chart__area"
        :x="a.x"
        :y="a.y"
        :width="a.w"
        :height="a.h"
        rx="8"
      />
      <text v-for="a in areas" :key="`l${a.key}`" class="balance-chart__area-label" :x="a.x + 7" :y="a.labelY">{{ a.label }}</text>
      <polygon v-if="outline.length > 2" class="balance-chart__reach" :points="outlinePoints" />
      <line
        v-if="hold === 'water'"
        class="balance-chart__hold"
        :x1="sx(spot.water)"
        :x2="sx(spot.water)"
        :y1="PAD.top"
        :y2="H - PAD.bottom"
      />
      <line
        v-if="hold === 'fat'"
        class="balance-chart__hold"
        :x1="PAD.left"
        :x2="W - PAD.right"
        :y1="sy(spot.fat)"
        :y2="sy(spot.fat)"
      />
      <circle
        v-for="p in shownPeers"
        :key="p.slug"
        class="balance-chart__peer"
        :cx="sx(p.water)"
        :cy="sy(p.fat)"
        r="4"
        @pointerdown.stop="emit('goal', { water: p.water, fat: p.fat })"
      >
        <title>{{ p.name }}</title>
      </circle>
    </g>

    <line class="balance-chart__path" :x1="sx(start.water)" :y1="sy(start.fat)" :x2="sx(spot.water)" :y2="sy(spot.fat)" />
    <circle class="balance-chart__start" :cx="sx(start.water)" :cy="sy(start.fat)" r="6">
      <title>{{ $t("baking.balance.as-written") }}</title>
    </circle>
    <circle class="balance-chart__halo" :cx="sx(spot.water)" :cy="sy(spot.fat)" r="15" />
    <circle
      class="balance-chart__dot"
      :cx="sx(spot.water)"
      :cy="sy(spot.fat)"
      r="7"
      tabindex="0"
      role="slider"
      :aria-label="$t('baking.balance.dot-label')"
      :aria-valuetext="$t('baking.balance.dot-value', { water: spot.water.toFixed(1), fat: spot.fat.toFixed(1) })"
      @keydown="onKey"
    />
  </svg>
</template>

<script setup lang="ts">
import { DOUGH_AREAS, SPOT_RANGE, type BalanceHold, type Spot } from "~/lib/baking/balance";
import type { BalancePeer } from "~/composables/use-dough-balance";

const props = defineProps<{
  start: Spot;
  spot: Spot;
  outline: Spot[];
  peers: BalancePeer[];
  hold: BalanceHold;
}>();

const emit = defineEmits<{
  (e: "goal", goal: Spot): void;
}>();

const i18n = useI18n();
const W = 460;
const H = 360;
const PAD = { left: 44, right: 12, top: 22, bottom: 40 };
const X_TICKS = [40, 50, 60, 70, 80, 90];
const Y_TICKS = [0, 10, 20, 30, 40, 50, 60];
const [X0, X1] = SPOT_RANGE.water;
const [Y0, Y1] = SPOT_RANGE.fat;
const clipId = `balance-clip-${useId()}`;

const sx = (water: number) => PAD.left + ((water - X0) / (X1 - X0)) * (W - PAD.left - PAD.right);
const sy = (fat: number) => H - PAD.bottom - ((fat - Y0) / (Y1 - Y0)) * (H - PAD.top - PAD.bottom);
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

const areas = computed(() =>
  DOUGH_AREAS.map(a => ({
    key: a.key,
    label: i18n.t(`baking.balance.area-${a.key}`),
    x: sx(a.water[0]),
    y: sy(a.fat[1]),
    w: sx(a.water[1]) - sx(a.water[0]),
    h: sy(a.fat[0]) - sy(a.fat[1]),
    // a thin area gets its label just above it
    labelY: sy(a.fat[0]) - sy(a.fat[1]) < 20 ? sy(a.fat[1]) - 4 : sy(a.fat[1]) + 14,
  })),
);

const outlinePoints = computed(() =>
  props.outline.map(p => `${sx(clamp(p.water, X0 - 30, X1 + 30))},${sy(clamp(p.fat, Y0 - 20, Y1 + 30))}`).join(" "),
);

const shownPeers = computed(() => props.peers.filter(p => p.water >= X0 && p.water <= X1 && p.fat >= Y0 && p.fat <= Y1));

const svg = ref<SVGSVGElement | null>(null);
const dragging = ref(false);

function pointerSpot(e: PointerEvent): Spot | null {
  const el = svg.value;
  const ctm = el?.getScreenCTM();
  if (!el || !ctm) return null;
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
  const water = X0 + ((p.x - PAD.left) / (W - PAD.left - PAD.right)) * (X1 - X0);
  const fat = Y0 + ((H - PAD.bottom - p.y) / (H - PAD.top - PAD.bottom)) * (Y1 - Y0);
  return { water: clamp(water, X0, X1), fat: clamp(fat, Y0, Y1) };
}

function onDown(e: PointerEvent) {
  dragging.value = true;
  svg.value?.setPointerCapture?.(e.pointerId);
  const goal = pointerSpot(e);
  if (goal) emit("goal", goal);
}

function onMove(e: PointerEvent) {
  if (!dragging.value) return;
  const goal = pointerSpot(e);
  if (goal) emit("goal", goal);
}

const KEY_STEPS: Record<string, [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, 1],
  ArrowDown: [0, -1],
};

function onKey(e: KeyboardEvent) {
  const dir = KEY_STEPS[e.key];
  if (!dir) return;
  e.preventDefault();
  const size = e.shiftKey ? 5 : 1;
  emit("goal", { water: props.spot.water + dir[0] * size, fat: props.spot.fat + dir[1] * size });
}
</script>

<style scoped>
.balance-chart {
  display: block;
  width: 100%;
  height: auto;
  touch-action: none;
  user-select: none;
  cursor: crosshair;
}

.balance-chart__ticks text {
  font-size: 11px;
  fill: rgba(var(--v-theme-on-surface), 0.4);
}

.balance-chart__axis {
  stroke: rgba(var(--v-theme-on-surface), 0.12);
}

.balance-chart__title {
  font-size: 12px;
  fill: rgba(var(--v-theme-on-surface), 0.6);
}

.balance-chart__area {
  fill: rgba(var(--v-theme-on-surface), 0.05);
}

.balance-chart__area-label {
  font-size: 11px;
  fill: rgba(var(--v-theme-on-surface), 0.55);
  pointer-events: none;
}

.balance-chart__reach,
.balance-chart__hold {
  fill: none;
  stroke: rgba(var(--v-theme-on-surface), 0.3);
  stroke-dasharray: 3 4;
}

.balance-chart__peer {
  fill: rgba(var(--v-theme-on-surface), 0.28);
  cursor: pointer;
}

.balance-chart__peer:hover {
  fill: rgba(var(--v-theme-on-surface), 0.6);
}

.balance-chart__path {
  stroke: rgba(var(--v-theme-on-surface), 0.3);
  stroke-width: 1.2;
}

.balance-chart__start {
  fill: rgb(var(--v-theme-surface));
  stroke: rgb(var(--v-theme-on-surface));
  stroke-width: 1.5;
}

.balance-chart__halo {
  fill: rgb(var(--v-theme-primary));
  opacity: 0.14;
  pointer-events: none;
}

.balance-chart__dot {
  fill: rgb(var(--v-theme-primary));
  cursor: grab;
}

.balance-chart__dot:focus {
  outline: none;
}

.balance-chart__dot:focus-visible {
  outline: none;
  stroke: rgb(var(--v-theme-on-surface));
  stroke-width: 2;
}
</style>
