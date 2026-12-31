<template>
  <figure class="mini">
    <figcaption>
      <b>{{ title }}</b>
      <span>{{ take }}</span>
    </figcaption>
    <svg :viewBox="`0 0 ${layout.width} ${layout.height}`" role="img" :aria-label="title">
      <g class="mini__grid">
        <template v-for="tick in layout.xTicks" :key="`x${tick.value}`">
          <line :x1="tick.at" :x2="tick.at" :y1="layout.plot.y" :y2="bottom" />
          <text :x="tick.at" :y="bottom + 14" text-anchor="middle">{{ tick.value }}</text>
        </template>
        <template v-for="tick in layout.yTicks" :key="`y${tick.value}`">
          <line :x1="layout.plot.x" :x2="right" :y1="tick.at" :y2="tick.at" />
          <text :x="layout.plot.x - 6" :y="tick.at + 3" text-anchor="end">{{ tick.value }}</text>
        </template>
      </g>
      <text class="mini__axis" :x="(layout.plot.x + right) / 2" :y="layout.height - 6" text-anchor="middle">{{ xLabel }}</text>
      <text class="mini__axis" x="11" :y="midY" text-anchor="middle" :transform="`rotate(-90 11 ${midY})`">{{ yLabel }}</text>
      <circle
        v-for="(dot, i) in layout.dots"
        :key="i"
        :cx="dot.cx"
        :cy="dot.cy"
        r="2.6"
        :fill="dot.color"
        :opacity="focus && focus !== dot.key ? 0.12 : 0.55"
      />
      <g
        v-for="(box, i) in layout.boxes"
        :key="box.family.key"
        class="mini__family"
        :opacity="focus && focus !== box.family.key ? 0.15 : 1"
        @click="emit('pick', box.family.key)"
      >
        <rect
          :x="box.x"
          :y="box.y"
          :width="box.w"
          :height="box.h"
          rx="3"
          :fill="box.family.color"
          fill-opacity="0.3"
          :stroke="box.family.color"
          stroke-width="1.2"
          :stroke-dasharray="box.family.reference ? '3 2' : undefined"
        />
        <text
          :x="layout.labels[i]!.x + 2"
          :y="layout.labels[i]!.y + 9"
          class="mini__label"
          :fill="box.family.color"
          :font-style="box.family.reference ? 'italic' : 'normal'"
        >{{ box.family.name }}</text>
      </g>
    </svg>
  </figure>
</template>

<script setup lang="ts">
import { layoutScatter, type ScatterDot, type ScatterFamily } from "~/lib/pizza/scatter";

const props = defineProps<{
  title: string;
  take: string;
  xLabel: string;
  yLabel: string;
  families: ScatterFamily[];
  dots: ScatterDot[];
  focus: string | null;
}>();

const emit = defineEmits<{ pick: [key: string] }>();

const layout = computed(() => layoutScatter(props.families, props.dots));
const bottom = computed(() => layout.value.plot.y + layout.value.plot.h);
const right = computed(() => layout.value.plot.x + layout.value.plot.w);
const midY = computed(() => (layout.value.plot.y + bottom.value) / 2);
</script>

<style scoped>
.mini {
  margin: 0;
  padding: 12px 14px 6px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
}

.mini figcaption {
  min-height: 58px;
  margin-bottom: 4px;
  font-size: 13.5px;
  line-height: 1.45;
}

.mini figcaption b {
  display: block;
  font-family: var(--report-serif);
  font-size: 17px;
  font-weight: 600;
}

.mini figcaption span {
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.mini svg {
  display: block;
  width: 100%;
  height: auto;
}

.mini__grid line {
  stroke: rgba(var(--v-theme-on-surface), 0.07);
}

.mini__grid text {
  font-size: 10px;
  fill: rgba(var(--v-theme-on-surface), 0.5);
}

.mini__axis {
  font-size: 11px;
  fill: rgba(var(--v-theme-on-surface), 0.75);
}

.mini__family {
  cursor: pointer;
  transition: opacity 0.2s;
}

.mini__label {
  font-size: 10px;
  font-weight: 600;
}
</style>
