<template>
  <InsightPanel
    :title="$t('recipe-insights.elevate-title')"
    :subtitle="$t('recipe-insights.elevate-description')"
    :icon="$globals.icons.sparkles"
  >
    <template v-if="$slots.actions" #actions>
      <slot name="actions" />
    </template>

    <div v-if="loading && !elevate" class="py-6">
      <v-progress-linear indeterminate color="primary" rounded />
    </div>
    <div v-else-if="!elevate?.available" class="empty">
      {{ $t("recipe-insights.elevate-empty") }}
    </div>
    <template v-else>
      <div class="balance" :class="{ 'balance--busy': loading }">
        <div
          v-for="item in elevate.balance"
          :key="item.element"
          class="meter"
          :class="`meter--${item.status}`"
          :title="$t('recipe-insights.balance-aria', { element: elementName(item.element), percentile: Math.round(item.percentile * 100) })"
        >
          <div class="meter__label">
            {{ elementName(item.element) }}
          </div>
          <div class="meter__track">
            <div class="meter__fill" :style="{ width: `${Math.round(item.score * 100)}%` }" />
            <div class="meter__typical" :style="{ left: `${Math.round(item.typical * 100)}%` }" />
          </div>
          <div class="meter__status">
            {{ item.status === "low" ? $t("recipe-insights.balance-low") : "" }}
          </div>
        </div>
      </div>
      <div class="balance-legend">
        <span><span class="balance-legend__fill" />{{ $t("recipe-insights.balance-this") }}</span>
        <span><span class="balance-legend__typical" />{{ $t("recipe-insights.balance-typical", { kind: humanize(elevate.kind) }) }}</span>
      </div>

      <div v-if="!elevate.suggestions.length" class="empty">
        {{ $t("recipe-insights.elevate-none") }}
      </div>
      <div class="cards" :class="{ 'cards--busy': loading }">
        <article v-for="item in elevate.suggestions" :key="item.ingredient" class="card" :class="`card--${item.kind}`">
          <div class="card__top">
            <span class="badge" :class="`badge--${item.kind}`">
              {{ kindLabel(item.kind, item.element) }}
            </span>
            <span v-if="item.inSeason" class="season" :title="$t('recipe-insights.in-season')">
              {{ $t("recipe-insights.in-season") }}
            </span>
          </div>
          <div class="card__name">
            {{ item.ingredient }}
          </div>
          <div v-if="item.amount" class="card__amount">
            {{ item.amount }}
          </div>
          <p class="card__tip">
            {{ item.tip }}
          </p>
          <div class="card__why">
            <template v-if="item.partners.length">
              {{ $t("recipe-insights.pairs-with", { partners: item.partners.join(", ") }) }}
            </template>
            <template v-if="item.sharedCompounds && item.compoundPartner">
              · {{ $t("recipe-insights.shared-compounds", { count: item.sharedCompounds, partner: item.compoundPartner }) }}
            </template>
            <template v-if="item.kind === 'classic' && item.kindShare">
              · {{ $t("recipe-insights.kind-share", { percent: Math.round(item.kindShare * 100), kind: humanize(elevate.kind) }) }}
            </template>
          </div>
          <slot name="card-actions" :suggestion="item" />
        </article>
      </div>
      <p class="credit">
        {{ $t("recipe-insights.elevate-credit") }}
      </p>
    </template>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "./InsightPanel.vue";
import type { ElevateOut } from "~/lib/api/types/insights";

defineProps<{
  elevate: ElevateOut | null;
  loading?: boolean;
}>();

const i18n = useI18n();

function elementName(element: string) {
  return i18n.t(`recipe-insights.element-${element}`);
}

function kindLabel(kind: string, element: string | null) {
  if (kind === "balance" && element) {
    return i18n.t("recipe-insights.suggest-balance", { element: elementName(element).toLowerCase() });
  }
  return i18n.t(`recipe-insights.suggest-${kind}`);
}

function humanize(value: string) {
  return value.replace(/-/g, " ");
}
</script>

<style scoped>
.balance {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px 18px;
  transition: opacity 0.2s ease;
}

.balance--busy,
.cards--busy {
  opacity: 0.55;
}

.meter__label {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.meter__track {
  position: relative;
  height: 6px;
  margin-top: 5px;
  border-radius: 3px;
  background: rgba(var(--v-theme-on-surface), 0.07);
}

.meter__fill {
  height: 100%;
  border-radius: 3px;
  background: rgba(var(--v-theme-on-surface), 0.45);
  transition: width 0.3s ease;
}

.meter__typical {
  position: absolute;
  top: -3px;
  width: 2px;
  height: 12px;
  margin-left: -1px;
  border-radius: 1px;
  background: rgb(var(--v-theme-on-surface));
}

.meter--low .meter__fill {
  background: #ff9500;
}

.meter--low .meter__label {
  color: #c76a00;
}

.meter__status {
  min-height: 15px;
  margin-top: 2px;
  font-size: 11px;
  color: #c76a00;
}

.balance-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  margin: 2px 0 16px;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.balance-legend > span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.balance-legend__fill {
  width: 16px;
  height: 6px;
  border-radius: 3px;
  background: rgba(var(--v-theme-on-surface), 0.45);
}

.balance-legend__typical {
  width: 2px;
  height: 10px;
  background: rgb(var(--v-theme-on-surface));
}

.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 12px;
  transition: opacity 0.2s ease;
}

.card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background: rgba(var(--v-theme-on-surface), 0.015);
}

.card--wild-card {
  background: linear-gradient(135deg, rgba(175, 82, 222, 0.07), rgba(255, 45, 85, 0.05));
}

.card--balance {
  background: linear-gradient(135deg, rgba(255, 149, 0, 0.08), rgba(255, 204, 0, 0.04));
}

.card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.badge {
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.02em;
  background: rgba(var(--v-theme-on-surface), 0.07);
}

.badge--balance {
  color: #b35f00;
  background: rgba(255, 149, 0, 0.15);
}

.badge--texture {
  color: #1d7a3a;
  background: rgba(52, 199, 89, 0.15);
}

.badge--classic {
  color: #0062cc;
  background: rgba(0, 122, 255, 0.12);
}

.badge--wild-card {
  color: #8a2fb5;
  background: rgba(175, 82, 222, 0.14);
}

.season {
  font-size: 11px;
  color: #1d7a3a;
}

.card__name {
  margin-top: 4px;
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
  text-transform: capitalize;
}

.card__amount {
  font-size: 12px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.card__tip {
  margin: 4px 0 0;
  font-size: 13px;
  line-height: 1.45;
}

.card__why {
  margin-top: auto;
  padding-top: 6px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.credit {
  margin: 14px 0 0;
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.45);
}

.empty {
  padding: 16px 0;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
</style>
