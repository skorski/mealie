<template>
  <figure class="pz-graph">
    <svg
      :viewBox="`0 0 ${SIZE} ${SIZE}`"
      role="img"
      :aria-label="$t('pizza.explorer.graph')"
      class="pz-graph__svg"
    >
      <circle
        v-for="ring in rings"
        :key="ring.r"
        :cx="C"
        :cy="C"
        :r="ring.r"
        class="pz-graph__ring"
        :class="{ 'pz-graph__ring--clash': ring.clash }"
      />
      <line
        v-for="node in nodes"
        :key="`l-${node.id}`"
        :x1="C"
        :y1="C"
        :x2="node.x"
        :y2="node.y"
        class="pz-graph__edge"
        :class="`pz-graph__edge--${node.kind}`"
        :stroke-width="node.width"
      />
      <g
        v-for="node in nodes"
        :key="node.id"
        class="pz-graph__node"
        :class="`pz-graph__node--${node.kind}`"
        role="button"
        tabindex="0"
        :aria-label="node.label"
        @click="$emit('select', node.id)"
        @keydown.enter.prevent="$emit('select', node.id)"
        @keydown.space.prevent="$emit('select', node.id)"
      >
        <circle :cx="node.x" :cy="node.y" :r="node.r" />
        <text
          :x="node.tx"
          :y="node.ty"
          :text-anchor="node.anchor"
          dominant-baseline="middle"
          class="pz-graph__label"
        >
          <tspan
            v-for="(line, i) in node.lines"
            :key="i"
            :x="node.tx"
            :dy="i === 0 ? `${node.firstDy}em` : '1.15em'"
          >{{ line }}</tspan>
        </text>
      </g>
      <g class="pz-graph__center">
        <circle :cx="C" :cy="C" r="30" />
        <text :x="C" :y="C" text-anchor="middle" dominant-baseline="middle" class="pz-graph__center-label">
          {{ shortName(centerName, 12) }}
        </text>
      </g>
    </svg>
    <figcaption class="pz-graph__legend">
      <span v-for="item in legend" :key="item.kind" class="pz-graph__key">
        <span class="pz-graph__swatch" :class="`pz-graph__swatch--${item.kind}`" />
        {{ item.label }}
      </span>
    </figcaption>
  </figure>
</template>

<script setup lang="ts">
import { labelLines, shortName } from "~/lib/pizza/graph";
import type { PizzaExploreLink } from "~/lib/api/types/pizza";

type Kind = "classic" | "good" | "works" | "seen" | "clash";

interface GraphNode {
  id: string;
  kind: Kind;
  x: number;
  y: number;
  tx: number;
  ty: number;
  anchor: "start" | "middle" | "end";
  r: number;
  width: number;
  lines: string[];
  firstDy: number;
  label: string;
}

const props = defineProps<{
  centerName: string;
  links: PizzaExploreLink[];
  /** Most nodes to draw; the lists beside the graph show all of them. */
  limit?: number;
}>();

defineEmits<{ (e: "select", foodId: string): void }>();

const i18n = useI18n();

const SIZE = 420;
const C = SIZE / 2;
const RADIUS: Record<Kind, number> = { classic: 84, good: 122, works: 156, seen: 156, clash: 186 };
const WIDTH: Record<Kind, number> = { classic: 3, good: 2, works: 1.4, seen: 1, clash: 1.4 };

function kindOf(link: PizzaExploreLink): Kind | null {
  if (link.isClash) return "clash";
  if (link.level === 3) return "classic";
  if (link.level === 2) return "good";
  if (link.level === 1) return "works";
  if (link.cooccurrence || link.reference) return "seen";
  return null;
}

const nodes = computed(() => {
  const order: Kind[] = ["classic", "good", "works", "seen", "clash"];
  const typed = props.links
    .map(link => ({ link, kind: kindOf(link) }))
    .filter((x): x is { link: PizzaExploreLink; kind: Kind } => x.kind !== null)
    .sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || a.link.foodName.localeCompare(b.link.foodName))
    .slice(0, props.limit ?? 30);

  // works and seen share a ring, so place them together
  const rings = new Map<number, typeof typed>();
  for (const item of typed) {
    const r = RADIUS[item.kind];
    rings.set(r, [...(rings.get(r) ?? []), item]);
  }
  const out: GraphNode[] = [];
  let ringIndex = 0;
  for (const [r, items] of [...rings.entries()].sort((a, b) => a[0] - b[0])) {
    const offset = (ringIndex++ * Math.PI) / 7;
    items.forEach((item, i) => {
      const angle = offset - Math.PI / 2 + (2 * Math.PI * i) / items.length;
      const x = C + r * Math.cos(angle);
      const y = C + r * Math.sin(angle);
      const cos = Math.cos(angle);
      const anchor = Math.abs(cos) < 0.25 ? "middle" : cos > 0 ? "start" : "end";
      const pad = 10;
      const tx = anchor === "middle" ? x : x + (cos > 0 ? pad : -pad);
      const lines = labelLines(item.link.foodName);
      const below = Math.sin(angle) > 0;
      // a label above the node grows upward, one beside it stays centered on the node
      const firstDy = anchor === "middle" ? (below ? 0 : -1.15 * (lines.length - 1)) : -0.575 * (lines.length - 1);
      const ty = anchor === "middle" ? y + (below ? 15 : -15) : y;
      out.push({
        id: item.link.foodId,
        kind: item.kind,
        x,
        y,
        tx,
        ty,
        anchor,
        r: item.kind === "classic" ? 7 : 5.5,
        width: WIDTH[item.kind],
        lines,
        firstDy,
        label: `${item.link.foodName}: ${i18n.t(`pizza.explorer.${item.kind === "clash" ? "clash" : item.kind}`)}`,
      });
    });
  }
  return out;
});

const rings = computed(() => {
  const used = new Set(nodes.value.map(n => RADIUS[n.kind]));
  return [...used].sort((a, b) => a - b).map(r => ({ r, clash: r === RADIUS.clash }));
});

const legend = computed(() =>
  (["classic", "good", "works", "seen", "clash"] as Kind[])
    .filter(kind => nodes.value.some(n => n.kind === kind))
    .map(kind => ({ kind, label: i18n.t(`pizza.explorer.${kind === "clash" ? "clashes" : kind}`) })),
);
</script>

<style scoped>
.pz-graph {
  margin: 0;
}

.pz-graph__svg {
  display: block;
  width: 100%;
  max-width: 420px;
  height: auto;
  margin: 0 auto;
  overflow: visible;
}

.pz-graph__ring {
  fill: none;
  stroke: rgba(var(--v-theme-on-surface), 0.07);
  stroke-dasharray: 2 4;
}

.pz-graph__ring--clash {
  stroke: rgba(var(--v-theme-error), 0.25);
}

.pz-graph__edge {
  stroke: rgba(var(--v-theme-primary), 0.45);
}

.pz-graph__edge--good {
  stroke: rgba(var(--v-theme-primary), 0.32);
}

.pz-graph__edge--works,
.pz-graph__edge--seen {
  stroke: rgba(var(--v-theme-on-surface), 0.16);
}

.pz-graph__edge--seen {
  stroke-dasharray: 3 3;
}

.pz-graph__edge--clash {
  stroke: rgba(var(--v-theme-error), 0.55);
  stroke-dasharray: 5 4;
}

.pz-graph__node {
  cursor: pointer;
  outline: none;
}

.pz-graph__node circle {
  fill: rgb(var(--v-theme-surface));
  stroke: rgb(var(--v-theme-primary));
  stroke-width: 2;
  transition: r 0.15s ease;
}

.pz-graph__node--classic circle {
  fill: rgb(var(--v-theme-primary));
}

.pz-graph__node--works circle,
.pz-graph__node--seen circle {
  stroke: rgba(var(--v-theme-on-surface), 0.45);
}

.pz-graph__node--clash circle {
  stroke: rgb(var(--v-theme-error));
}

.pz-graph__node:focus-visible circle {
  stroke-width: 4;
}

.pz-graph__label {
  font-size: 11.5px;
  fill: rgba(var(--v-theme-on-surface), 0.82);
  paint-order: stroke;
  stroke: rgb(var(--v-theme-surface));
  stroke-width: 3px;
}

.pz-graph__node--clash .pz-graph__label {
  fill: rgb(var(--v-theme-error));
}

.pz-graph__center circle {
  fill: rgba(var(--v-theme-primary), 0.12);
  stroke: rgb(var(--v-theme-primary));
  stroke-width: 2;
}

.pz-graph__center-label {
  font-size: 11px;
  font-weight: 700;
  fill: rgb(var(--v-theme-on-surface));
}

.pz-graph__legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px 14px;
  margin-top: 6px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.pz-graph__key {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.pz-graph__swatch {
  display: inline-block;
  width: 18px;
  height: 0;
  border-top: 3px solid rgb(var(--v-theme-primary));
}

.pz-graph__swatch--good {
  border-top-width: 2px;
  opacity: 0.75;
}

.pz-graph__swatch--works {
  border-top: 1.5px solid rgba(var(--v-theme-on-surface), 0.35);
}

.pz-graph__swatch--seen {
  border-top: 1.5px dashed rgba(var(--v-theme-on-surface), 0.35);
}

.pz-graph__swatch--clash {
  border-top: 2px dashed rgb(var(--v-theme-error));
}
</style>
