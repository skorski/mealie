<template>
  <InsightPanel
    :title="$t('recipe-insights.network-title')"
    :subtitle="$t('recipe-insights.network-description')"
    :icon="$globals.icons.graph"
  >
    <template #actions>
      <InsightSegmented v-model="density" :options="densityOptions" :label="$t('recipe-insights.network-links')" />
    </template>

    <div v-if="!nodes.length" class="empty">
      {{ $t("recipe-insights.network-empty") }}
    </div>
    <div v-else ref="frame" class="frame" @pointerleave="hovered = null">
      <svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" class="graph" role="img" :aria-label="$t('recipe-insights.network-title')">
        <g class="edges">
          <line
            v-for="edge in shownEdges"
            :key="`${edge.source}|${edge.target}`"
            :x1="layout[edge.source]?.x"
            :y1="layout[edge.source]?.y"
            :x2="layout[edge.target]?.x"
            :y2="layout[edge.target]?.y"
            :stroke-width="1 + edge.strength * 3"
            :class="{ 'edge--lit': isLitEdge(edge), 'edge--dim': focus.size && !isLitEdge(edge) }"
            class="edge"
          />
        </g>
        <g
          v-for="node in nodes"
          :key="node.canonical"
          class="node"
          :class="[`node--${choiceOf(choices, node.canonical)}`, { 'node--dim': focus.size && !focus.has(node.canonical) }]"
          :transform="`translate(${layout[node.canonical]?.x ?? 0}, ${layout[node.canonical]?.y ?? 0})`"
          tabindex="0"
          role="button"
          :aria-label="`${node.canonical}: ${$t(`recipe-insights.choice-${choiceOf(choices, node.canonical)}`)}`"
          @pointerenter="hovered = node.canonical"
          @focus="hovered = node.canonical"
          @blur="hovered = null"
          @click="cycle(node.canonical)"
          @keydown.enter.prevent="cycle(node.canonical)"
          @keydown.space.prevent="cycle(node.canonical)"
        >
          <circle :r="radius(node)" :fill="clusterColor(node.cluster)" class="node__fill" />
          <circle :r="radius(node) + 3.5" class="node__ring" />
          <text v-if="showLabel(node)" :y="radius(node) + 13" text-anchor="middle" class="node__label">
            {{ node.canonical }}
          </text>
        </g>
      </svg>

      <div v-if="hoverNode" class="tip" :style="tipStyle">
        <div class="tip__name">
          {{ hoverNode.canonical }}
        </div>
        <div class="tip__meta">
          {{ $t("recipe-insights.used-in", { count: hoverNode.recipeCount, total: versionCount }) }}
          · {{ $t("recipe-insights.in-corpus", { count: hoverNode.corpusCount }) }}
        </div>
        <div v-for="partner in partners(hoverNode.canonical)" :key="partner.name" class="tip__partner">
          <span>{{ partner.name }}</span>
          <span class="tip__strength" :style="{ width: `${Math.round(partner.strength * 48)}px` }" />
        </div>
        <div class="tip__hint">
          {{ $t("recipe-insights.network-click") }}
        </div>
      </div>
    </div>

    <div v-if="clusterLegend.length > 1" class="clusters">
      <span v-for="cluster in clusterLegend" :key="cluster.id" class="cluster">
        <span class="cluster__swatch" :style="{ backgroundColor: clusterColor(cluster.id) }" />
        <span class="cluster__names">{{ cluster.names.join(", ") }}</span>
      </span>
    </div>

    <div v-if="groups.length" class="groups">
      <div class="groups__title">
        {{ $t("recipe-insights.groups-title") }}
      </div>
      <div class="groups__grid">
        <div
          v-for="group in groups"
          :key="group.name"
          class="group"
          :class="{ 'group--named': group.named, 'group--active': activeGroup === group.name }"
          @pointerenter="activeGroup = group.name"
          @pointerleave="activeGroup = null"
        >
          <div class="group__head">
            <v-icon v-if="group.named" size="14" :icon="$globals.icons.sparkles" class="group__icon" />
            <span class="group__name">{{ groupName(group) }}</span>
          </div>
          <div class="group__members">
            <span v-for="member in group.members" :key="member" class="group__member">{{ member }}</span>
            <span v-for="member in group.missing" :key="member" class="group__member group__member--missing" :title="$t('recipe-insights.group-missing')">+ {{ member }}</span>
          </div>
          <div class="group__actions">
            <v-btn
              size="small"
              variant="text"
              color="primary"
              class="px-1"
              :prepend-icon="allRequired(group.members) ? $globals.icons.close : $globals.icons.check"
              @click="toggleGroup(group.members)"
            >
              {{ allRequired(group.members) ? $t("recipe-insights.group-release") : $t("recipe-insights.group-use") }}
            </v-btn>
          </div>
        </div>
      </div>
    </div>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "./InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "./InsightSegmented.vue";
import type { IngredientGroupOut, NetworkEdgeOut, NetworkNodeOut, NetworkOut } from "~/lib/api/types/insights";
import { type Choices, choiceOf, forceLayout, nextChoice, strongestEdges, withChoice } from "~/lib/recipe/blend-chart";

const props = defineProps<{
  network: NetworkOut;
  choices: Choices;
  versionCount: number;
}>();

const emit = defineEmits<{
  (e: "update:choices", value: Choices): void;
}>();

const WIDTH = 880;
const HEIGHT = 520;
const CLUSTER_COLORS = ["#007AFF", "#FF9500", "#34C759", "#AF52DE", "#FF2D55", "#00C7BE", "#5856D6", "#FFCC00", "#A2845E", "#32ADE6"];

const i18n = useI18n();
const density = ref<"strong" | "all">("strong");
const densityOptions = computed<SegmentedOption<"strong" | "all">[]>(() => [
  { value: "strong", label: i18n.t("recipe-insights.network-strongest") },
  { value: "all", label: i18n.t("recipe-insights.network-all") },
]);

const hovered = ref<string | null>(null);
const activeGroup = ref<string | null>(null);

// Ingredients that only one version uses make the network noisy; chosen ones always stay.
const nodes = computed(() => {
  const real = props.network.nodes.filter(node => !node.staple);
  const shared = real.filter(
    node => node.recipeCount >= 2 || choiceOf(props.choices, node.canonical) !== "auto",
  );
  return shared.length >= 8 ? shared : real;
});
const nodeNames = computed(() => new Set(nodes.value.map(node => node.canonical)));
const edges = computed(() =>
  props.network.edges.filter(edge => nodeNames.value.has(edge.source) && nodeNames.value.has(edge.target)),
);
const layoutEdges = computed(() => strongestEdges(edges.value, 4, 0.12));
const linked = computed(() => new Set(layoutEdges.value.flatMap(edge => [edge.source, edge.target])));
const shownEdges = computed(() => (density.value === "all" ? edges.value : layoutEdges.value));

const layout = computed(() =>
  forceLayout(
    nodes.value.map(node => ({ id: node.canonical, cluster: linked.value.has(node.canonical) ? node.cluster : -1, size: node.presence })),
    layoutEdges.value,
    { width: WIDTH, height: HEIGHT },
  ),
);

const hoverNode = computed(() => nodes.value.find(node => node.canonical === hovered.value) ?? null);

const focus = computed(() => {
  if (activeGroup.value) {
    return new Set(props.network.groups.find(group => group.name === activeGroup.value)?.members ?? []);
  }
  if (hovered.value) {
    return new Set([hovered.value, ...partners(hovered.value, 99).map(p => p.name)]);
  }
  return new Set<string>();
});

function isLitEdge(edge: NetworkEdgeOut) {
  if (activeGroup.value) {
    return focus.value.has(edge.source) && focus.value.has(edge.target);
  }
  return hovered.value != null && (edge.source === hovered.value || edge.target === hovered.value);
}

function partners(name: string, limit = 5) {
  return shownEdges.value
    .filter(edge => edge.source === name || edge.target === name)
    .map(edge => ({ name: edge.source === name ? edge.target : edge.source, strength: edge.strength }))
    .sort((a, b) => b.strength - a.strength)
    .slice(0, limit);
}

const tipStyle = computed(() => {
  const point = hovered.value ? layout.value[hovered.value] : null;
  if (!point) {
    return {};
  }
  const left = (point.x / WIDTH) * 100;
  const top = (point.y / HEIGHT) * 100;
  return {
    left: left > 60 ? "auto" : `calc(${left}% + 18px)`,
    right: left > 60 ? `calc(${100 - left}% + 18px)` : "auto",
    top: `clamp(0px, calc(${top}% - 30px), calc(100% - 160px))`,
  };
});

function radius(node: NetworkNodeOut) {
  return 5 + node.presence * 13;
}

function showLabel(node: NetworkNodeOut) {
  return nodes.value.length <= 36 || node.presence >= 0.25 || focus.value.has(node.canonical) || choiceOf(props.choices, node.canonical) !== "auto";
}

function clusterColor(cluster: number) {
  return CLUSTER_COLORS[cluster % CLUSTER_COLORS.length];
}

const clusterLegend = computed(() =>
  props.network.clusters
    .map((members, id) => ({ id, names: members.filter(name => nodeNames.value.has(name)) }))
    .filter(cluster => cluster.names.length >= 3)
    .slice(0, CLUSTER_COLORS.length)
    .map(cluster => ({ id: cluster.id, names: cluster.names.slice(0, 4) })),
);

const groups = computed(() => {
  const named = props.network.groups.filter(group => group.named);
  const found = props.network.groups.filter(group => !group.named).slice(0, Math.max(2, 6 - named.length));
  return [...named, ...found];
});

function cycle(name: string) {
  emit("update:choices", withChoice(props.choices, name, nextChoice(choiceOf(props.choices, name))));
}

function allRequired(members: string[]) {
  return members.every(member => props.choices.require.includes(member));
}

function toggleGroup(members: string[]) {
  const release = allRequired(members);
  let next = props.choices;
  for (const member of members) {
    next = withChoice(next, member, release ? "auto" : "must");
  }
  emit("update:choices", next);
}

const NAMED = new Set([
  "mirepoix", "holy-trinity", "aromatics", "warm-spices", "leaveners", "woody-herbs", "pico-de-gallo",
  "curry-base", "gremolata", "japanese-seasoning", "chinese-seasoning", "chili-spices",
]);

function groupName(group: IngredientGroupOut) {
  if (!group.named) {
    return i18n.t("recipe-insights.group-found");
  }
  const key = group.name.toLowerCase().replace(/[^a-z]+/g, "-");
  return NAMED.has(key) ? i18n.t(`recipe-insights.group-name-${key}`) : group.name;
}
</script>

<style scoped>
.frame {
  position: relative;
  border-radius: 12px;
  background:
    radial-gradient(circle at 50% 50%, rgba(var(--v-theme-on-surface), 0.025), transparent 70%),
    rgba(var(--v-theme-on-surface), 0.02);
}

.graph {
  display: block;
  width: 100%;
  height: auto;
}

.edge {
  stroke: rgba(var(--v-theme-on-surface), 0.14);
  stroke-linecap: round;
  transition:
    stroke 0.15s ease,
    opacity 0.15s ease;
}

.edge--lit {
  stroke: rgba(var(--v-theme-primary), 0.75);
}

.edge--dim {
  opacity: 0.25;
}

.node {
  cursor: pointer;
  outline: none;
  transition: opacity 0.15s ease;
}

.node--dim {
  opacity: 0.22;
}

.node__fill {
  fill-opacity: 0.85;
  stroke: rgb(var(--v-theme-surface));
  stroke-width: 1.5;
}

.node__ring {
  fill: none;
  stroke: transparent;
  stroke-width: 2.5;
}

.node:focus-visible .node__ring,
.node:hover .node__ring {
  stroke: rgba(var(--v-theme-on-surface), 0.35);
}

.node--must .node__ring {
  stroke: rgb(var(--v-theme-primary));
}

.node--skip .node__fill {
  fill-opacity: 0.18;
}

.node--skip .node__ring {
  stroke: rgba(var(--v-theme-error), 0.8);
  stroke-dasharray: 3 3;
}

.node__label {
  font-size: 11.5px;
  font-weight: 500;
  fill: rgba(var(--v-theme-on-surface), 0.82);
  paint-order: stroke;
  stroke: rgb(var(--v-theme-surface));
  stroke-width: 3px;
  text-transform: capitalize;
  pointer-events: none;
}

.node--skip .node__label {
  text-decoration: line-through;
}

.tip {
  position: absolute;
  z-index: 2;
  min-width: 190px;
  max-width: 240px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(var(--v-theme-surface), 0.96);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.16);
  backdrop-filter: blur(12px);
  pointer-events: none;
  font-size: 12px;
}

.tip__name {
  font-size: 14px;
  font-weight: 600;
  text-transform: capitalize;
}

.tip__meta,
.tip__hint {
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.tip__meta {
  margin-bottom: 6px;
}

.tip__hint {
  margin-top: 6px;
  font-size: 11px;
}

.tip__partner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 1px 0;
  text-transform: capitalize;
}

.tip__strength {
  height: 4px;
  border-radius: 2px;
  background: rgb(var(--v-theme-primary));
}

.clusters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  margin-top: 12px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.cluster {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  text-transform: capitalize;
}

.cluster__swatch {
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.groups {
  margin-top: 18px;
}

.groups__title {
  margin-bottom: 8px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.groups__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 10px;
}

.group {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease;
}

.group--named {
  background: rgba(var(--v-theme-primary), 0.04);
}

.group--active {
  border-color: rgba(var(--v-theme-primary), 0.5);
}

.group__head {
  display: flex;
  align-items: center;
  gap: 6px;
}

.group__icon {
  color: rgb(var(--v-theme-primary));
}

.group__name {
  font-size: 13px;
  font-weight: 600;
  text-transform: capitalize;
}

.group__members {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.group__member {
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 12px;
  text-transform: capitalize;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.group__member--missing {
  background: transparent;
  border: 1px dashed rgba(var(--v-theme-on-surface), 0.25);
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.group__actions {
  margin-top: auto;
}

.empty {
  padding: 24px 0;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
</style>
