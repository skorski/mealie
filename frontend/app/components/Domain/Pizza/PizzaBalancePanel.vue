<template>
  <InsightPanel :title="$t('pizza.balance')" :subtitle="$t('pizza.balance-description')" :icon="$globals.icons.scaleBalance">
    <div v-if="!score || partCount < 2" class="pz-balance__empty">
      {{ $t("pizza.balance-empty") }}
    </div>
    <template v-else>
      <div class="pz-balance__bars">
        <div v-for="taste in TASTES" :key="taste" class="pz-balance__row">
          <span class="pz-balance__label">{{ $t(`pizza.taste.${taste}`) }}</span>
          <span class="pz-balance__track">
            <span
              class="pz-balance__fill"
              :class="`pz-balance__fill--${taste}`"
              :style="{ width: `${Math.min(100, (score.tastes[taste] / scale) * 100)}%` }"
            />
          </span>
          <span class="pz-balance__value">{{ score.tastes[taste] }}</span>
        </div>
      </div>

      <div v-if="score.rejected" class="pz-balance__callout pz-balance__callout--error">
        <v-icon :icon="$globals.icons.alertCircle" size="18" />
        {{ reasonText(score.rejected) }}
      </div>
      <div v-else-if="score.tip" class="pz-balance__callout">
        <v-icon :icon="$globals.icons.sparkles" size="18" />
        {{ reasonText(score.tip) }}
      </div>
      <div v-else class="pz-balance__callout pz-balance__callout--good">
        <v-icon :icon="$globals.icons.check" size="18" />
        {{ $t("pizza.balance-good") }}
      </div>

      <dl v-if="score.score !== null" class="pz-balance__detail">
        <div class="pz-balance__total">
          <dt>{{ $t("pizza.score") }}</dt>
          <dd>{{ score.score.toFixed(1) }}</dd>
        </div>
        <div v-for="d in details" :key="d.key">
          <dt>{{ d.label }}</dt>
          <dd>{{ d.value }}</dd>
        </div>
      </dl>

      <p v-for="(r, i) in score.reasons" :key="i" class="pz-balance__reason">
        {{ reasonText(r) }}
      </p>
    </template>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import type { PizzaReasonOut, PizzaScoreOut } from "~/lib/api/types/pizza";
import { TASTES } from "~/lib/pizza/reasons";

const props = defineProps<{
  score: PizzaScoreOut | null;
  partCount: number;
  reasonText: (r: PizzaReasonOut | null | undefined) => string;
}>();

const i18n = useI18n();

const scale = computed(() => Math.max(9, ...TASTES.map(t => props.score?.tastes[t] ?? 0)));

const details = computed(() => {
  const d = props.score?.detail;
  if (!d) {
    return [];
  }
  const pct = (v: number | null) => (v === null ? "–" : `${Math.round(v * 100)}%`);
  return [
    { key: "affinity", label: i18n.t("pizza.detail.affinity"), value: pct(d.affinity) },
    { key: "balance", label: i18n.t("pizza.detail.balance"), value: pct(d.balance) },
    { key: "texture", label: i18n.t("pizza.detail.texture"), value: pct(d.texture) },
    { key: "style-fit", label: i18n.t("pizza.detail.style-fit"), value: pct(d.styleFit) },
  ];
});
</script>

<style scoped>
.pz-balance__empty {
  font-size: 13.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-balance__bars {
  display: grid;
  gap: 6px;
}

.pz-balance__row {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) 22px;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.pz-balance__label {
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pz-balance__track {
  height: 8px;
  border-radius: 4px;
  background: rgba(var(--v-theme-on-surface), 0.07);
  overflow: hidden;
}

.pz-balance__fill {
  display: block;
  height: 100%;
  border-radius: 4px;
  transition: width 0.25s ease;
}

.pz-balance__fill--salt {
  background: #6b8fb3;
}
.pz-balance__fill--sweet {
  background: #d9a441;
}
.pz-balance__fill--acid {
  background: #9bbf3a;
}
.pz-balance__fill--bitter {
  background: #5f8a6b;
}
.pz-balance__fill--umami {
  background: #a8673f;
}
.pz-balance__fill--fat {
  background: #e0c068;
}
.pz-balance__fill--heat {
  background: #d6553b;
}

.pz-balance__value {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.pz-balance__callout {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 13.5px;
  line-height: 1.45;
  background: rgba(var(--v-theme-warning), 0.12);
}

.pz-balance__callout--error {
  background: rgba(var(--v-theme-error), 0.12);
}

.pz-balance__callout--good {
  background: rgba(var(--v-theme-success), 0.12);
}

.pz-balance__detail {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
  margin: 12px 0 0;
}

.pz-balance__detail dt {
  font-size: 11px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-balance__detail dd {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.pz-balance__total dd {
  font-size: 18px;
}

.pz-balance__reason {
  margin: 8px 0 0;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.75);
}
</style>
