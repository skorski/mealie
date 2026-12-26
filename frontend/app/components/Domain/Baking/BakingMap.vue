<template>
  <div class="bread-map">
    <div class="bread-map__controls">
      <label class="bread-map__axis">
        <span>{{ $t("baking.map-x") }}</span>
        <InsightSegmented v-model="xKey" :options="axisOptions" :label="$t('baking.map-x')" small />
      </label>
      <label class="bread-map__axis">
        <span>{{ $t("baking.map-y") }}</span>
        <InsightSegmented v-model="yKey" :options="axisOptions" :label="$t('baking.map-y')" small />
      </label>
    </div>

    <div class="bread-map__layout">
      <svg :viewBox="`0 0 ${W} ${H}`" class="bread-map__svg" role="img" :aria-label="$t('baking.map-label', { x: axisLabel(xKey), y: axisLabel(yKey) })">
        <g class="bread-map__grid">
          <line
            v-for="t in xTicks"
            :key="`x${t}`"
            :x1="sx(t)"
            :x2="sx(t)"
            :y1="PAD.top"
            :y2="H - PAD.bottom"
          />
          <line
            v-for="t in yTicks"
            :key="`y${t}`"
            :x1="PAD.left"
            :x2="W - PAD.right"
            :y1="sy(t)"
            :y2="sy(t)"
          />
        </g>
        <g class="bread-map__ticks">
          <text v-for="t in xTicks" :key="`xt${t}`" :x="sx(t)" :y="H - PAD.bottom + 18" text-anchor="middle">{{ t }}%</text>
          <text v-for="t in yTicks" :key="`yt${t}`" :x="PAD.left - 8" :y="sy(t) + 4" text-anchor="end">{{ t }}%</text>
        </g>
        <text class="bread-map__axis-title" :x="(PAD.left + W - PAD.right) / 2" :y="H - 6" text-anchor="middle">{{ axisLabel(xKey) }}</text>
        <text class="bread-map__axis-title" :transform="`translate(16 ${(PAD.top + H - PAD.bottom) / 2}) rotate(-90)`" text-anchor="middle">{{ axisLabel(yKey) }}</text>
        <g
          v-for="dot in dots"
          :key="dot.id"
          class="bread-map__dot"
          :class="{ 'bread-map__dot--active': activeGroup.includes(dot.id) }"
          role="button"
          tabindex="0"
          :aria-label="dot.name"
          @click="select(dot.id)"
          @keydown.enter.prevent="select(dot.id)"
          @keydown.space.prevent="select(dot.id)"
        >
          <line
            v-if="dot.moved"
            :x1="dot.ox"
            :y1="dot.oy"
            :x2="dot.x"
            :y2="dot.y"
            class="bread-map__tether"
          />
          <circle :cx="dot.x" :cy="dot.y" :r="R" :fill="SHELF_COLORS[dot.shelf] ?? '#888'" />
          <text v-if="dot.showLabel" :x="dot.x + R + 4" :y="dot.y + 4" class="bread-map__name">{{ dot.short }}</text>
        </g>
      </svg>

      <aside class="bread-map__side">
        <ul class="bread-map__legend">
          <li v-for="shelf in SHELF_ORDER" :key="shelf">
            <span class="bread-map__swatch" :style="{ background: SHELF_COLORS[shelf] }" />
            {{ $t(`baking.shelf-${shelf}`) }}
          </li>
        </ul>
        <div v-if="activeGroup.length" class="bread-map__picked">
          <div class="bread-map__picked-title">
            {{ $t("baking.map-here", activeGroup.length) }}
          </div>
          <NuxtLink
            v-for="id in activeGroup"
            :key="id"
            :to="`/g/${groupSlug}/bread/${byId[id]!.recipe.slug}`"
            class="bread-map__picked-link"
          >
            <span class="bread-map__swatch" :style="{ background: SHELF_COLORS[byId[id]!.profile.shelf ?? ''] }" />
            {{ byId[id]!.recipe.name }}
            <span class="bread-map__picked-values">{{ fmt(value(byId[id]!, xKey)) }} · {{ fmt(value(byId[id]!, yKey)) }}</span>
          </NuxtLink>
        </div>
        <p v-else class="bread-map__hint">
          {{ $t("baking.map-hint") }}
        </p>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import type { BakingRecipeOut } from "~/lib/api/types/baking";
import { SHELF_ORDER } from "~/lib/baking/filters";

type Axis = "hydration" | "enrichment" | "fat" | "sugar" | "wholeGrain";

const props = defineProps<{
  items: BakingRecipeOut[];
  groupSlug: string;
}>();

const i18n = useI18n();
const W = 760;
const H = 460;
const PAD = { left: 56, right: 20, top: 16, bottom: 48 };
const R = 7;

const SHELF_COLORS: Record<string, string> = {
  crusty_lean: "#c2853d",
  wet_open: "#3b82f6",
  stiff_chewy: "#64748b",
  soft_everyday: "#22c55e",
  sweet_rich: "#ec4899",
  whole_grain: "#8b5e34",
};

const xKey = ref<Axis>("hydration");
const yKey = ref<Axis>("enrichment");
const axisOptions = computed<SegmentedOption<Axis>[]>(() =>
  (["hydration", "enrichment", "fat", "sugar", "wholeGrain"] as Axis[]).map(value => ({ value, label: axisLabel(value) })),
);

function axisLabel(axis: Axis) {
  return i18n.t(`baking.axis-${axis}`);
}

function value(item: BakingRecipeOut, axis: Axis): number {
  const p = item.profile;
  switch (axis) {
    case "hydration": return p.hydrationEffective ?? 0;
    case "fat": return p.fatPct ?? 0;
    case "sugar": return p.sugarPct ?? 0;
    case "wholeGrain": return p.wholeGrainPct ?? 0;
    default: return (p.fatPct ?? 0) + (p.sugarPct ?? 0);
  }
}

function fmt(n: number) {
  return `${n.toFixed(1)}%`;
}

function niceRange(values: number[], axis: Axis): [number, number] {
  if (axis === "wholeGrain") {
    return [0, 100];
  }
  const lo = values.length ? Math.min(...values) : 0;
  const hi = values.length ? Math.max(...values) : 100;
  const step = 10;
  const low = axis === "hydration" ? Math.max(0, Math.floor((lo - 2) / step) * step) : 0;
  return [low, Math.max(low + step, Math.ceil((hi + 2) / step) * step)];
}

const xRange = computed(() => niceRange(props.items.map(i => value(i, xKey.value)), xKey.value));
const yRange = computed(() => niceRange(props.items.map(i => value(i, yKey.value)), yKey.value));

function ticks([lo, hi]: [number, number]) {
  const span = hi - lo;
  const step = span > 80 ? 20 : span > 40 ? 10 : 5;
  const out: number[] = [];
  for (let t = lo; t <= hi + 1e-9; t += step) out.push(t);
  return out;
}
const xTicks = computed(() => ticks(xRange.value));
const yTicks = computed(() => ticks(yRange.value));

function sx(v: number) {
  const [lo, hi] = xRange.value;
  return PAD.left + ((v - lo) / (hi - lo)) * (W - PAD.left - PAD.right);
}
function sy(v: number) {
  const [lo, hi] = yRange.value;
  return H - PAD.bottom - ((v - lo) / (hi - lo)) * (H - PAD.top - PAD.bottom);
}

const byId = computed(() => Object.fromEntries(props.items.map(i => [i.recipe.id, i])));

interface Dot { id: string; name: string; short: string; shelf: string; ox: number; oy: number; x: number; y: number; moved: boolean; showLabel: boolean }

/** Spread dots that sit on top of each other, so every bread can be tapped. */
const dots = computed<Dot[]>(() => {
  const out: Dot[] = props.items.map((i) => {
    const ox = sx(value(i, xKey.value));
    const oy = sy(value(i, yKey.value));
    const name = i.recipe.name;
    return { id: i.recipe.id, name, short: name.length > 22 ? `${name.slice(0, 20)}…` : name, shelf: i.profile.shelf ?? "", ox, oy, x: ox, y: oy, moved: false, showLabel: true };
  });
  const min = R * 2 + 2;
  for (let pass = 0; pass < 60; pass++) {
    let moved = false;
    for (let a = 0; a < out.length; a++) {
      for (let b = a + 1; b < out.length; b++) {
        const p = out[a]!;
        const q = out[b]!;
        let dx = q.x - p.x;
        let dy = q.y - p.y;
        let d = Math.hypot(dx, dy);
        if (d >= min) continue;
        if (d < 0.01) {
          const angle = (b * 2.399) % (Math.PI * 2);
          dx = Math.cos(angle);
          dy = Math.sin(angle);
          d = 1;
        }
        const push = (min - d) / 2;
        p.x -= (dx / d) * push;
        p.y -= (dy / d) * push;
        q.x += (dx / d) * push;
        q.y += (dy / d) * push;
        moved = true;
      }
    }
    if (!moved) break;
  }
  for (const dot of out) {
    dot.x = Math.min(W - PAD.right - R, Math.max(PAD.left + R, dot.x));
    dot.y = Math.min(H - PAD.bottom - R, Math.max(PAD.top + R, dot.y));
    dot.moved = Math.hypot(dot.x - dot.ox, dot.y - dot.oy) > 1;
  }
  // label only dots with room to the right
  const sorted = [...out].sort((a, b) => a.x - b.x);
  for (const dot of sorted) {
    dot.showLabel = !out.some(o => o !== dot && o.x > dot.x && o.x - dot.x < 110 && Math.abs(o.y - dot.y) < 12);
  }
  return out;
});

const active = ref<string | null>(null);
const activeGroup = computed(() => {
  if (!active.value) return [];
  const center = dots.value.find(d => d.id === active.value);
  if (!center) return [];
  return dots.value.filter(d => Math.hypot(d.ox - center.ox, d.oy - center.oy) <= R * 3).map(d => d.id);
});

function select(id: string) {
  active.value = active.value === id ? null : id;
}
</script>

<style scoped>
.bread-map__controls {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 24px;
  margin-bottom: 12px;
}

.bread-map__axis {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bread-map__layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 240px;
  gap: 20px;
}

.bread-map__svg {
  width: 100%;
  height: auto;
}

.bread-map__grid line {
  stroke: rgba(var(--v-theme-on-surface), 0.08);
}

.bread-map__ticks text {
  font-size: 11px;
  fill: rgba(var(--v-theme-on-surface), 0.55);
  font-variant-numeric: tabular-nums;
}

.bread-map__axis-title {
  font-size: 12px;
  font-weight: 600;
  fill: rgba(var(--v-theme-on-surface), 0.75);
}

.bread-map__dot {
  cursor: pointer;
  outline: none;
}

.bread-map__dot circle {
  stroke: rgb(var(--v-theme-surface));
  stroke-width: 2;
  transition: r 0.15s ease;
}

.bread-map__dot:focus-visible circle,
.bread-map__dot--active circle {
  stroke: rgb(var(--v-theme-on-surface));
}

.bread-map__tether {
  stroke: rgba(var(--v-theme-on-surface), 0.25);
  stroke-dasharray: 2 2;
}

.bread-map__name {
  font-size: 10.5px;
  fill: rgba(var(--v-theme-on-surface), 0.75);
  pointer-events: none;
}

.bread-map__legend {
  list-style: none;
  padding: 0;
  margin: 0 0 16px;
  display: grid;
  gap: 6px;
  font-size: 12.5px;
}

.bread-map__legend li {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bread-map__swatch {
  display: inline-block;
  flex: none;
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.bread-map__picked {
  display: grid;
  gap: 2px;
}

.bread-map__picked-title {
  font-size: 12px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
  margin-bottom: 4px;
}

.bread-map__picked-link {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 6px 8px;
  border-radius: 8px;
  font-size: 13px;
  color: inherit;
  text-decoration: none;
}

.bread-map__picked-link:hover,
.bread-map__picked-link:focus-visible {
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.bread-map__picked-values {
  width: 100%;
  padding-left: 18px;
  font-size: 11.5px;
  color: rgba(var(--v-theme-on-surface), 0.55);
  font-variant-numeric: tabular-nums;
}

.bread-map__hint {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
</style>
