<template>
  <article class="pz-card" :class="{ 'pz-card--wild': wildcard }">
    <header class="pz-card__head">
      <div class="pz-card__style">
        {{ suggestion.style.name }}
      </div>
      <div v-if="!wildcard" class="pz-card__score" :aria-label="`${$t('pizza.score')} ${suggestion.score.toFixed(1)}`">
        {{ suggestion.score.toFixed(1) }}
      </div>
      <span v-else class="pz-card__new">{{ $t("pizza.label.untested") }}</span>
    </header>

    <ul class="pz-card__parts">
      <li v-for="part in parts" :key="part.id" class="pz-card__part">
        <span class="pz-card__slot">{{ part.kind === "accent" ? $t("pizza.accent") : $t(`pizza.slot.${part.kind}`) }}</span>
        <span class="pz-card__name">
          <v-icon v-if="lockedIds.includes(part.id)" :icon="$globals.icons.lock" size="13" class="pz-card__lock" />
          {{ part.name }}
          <span v-if="part.kind === 'accent' && suggestion.accentPlacement" class="pz-card__place">
            {{ $t(`pizza.placement.${suggestion.accentPlacement}`) }}
          </span>
        </span>
        <span v-if="wildcard && jobsOf(part.id).length" class="pz-card__jobs">
          <span v-for="job in jobsOf(part.id)" :key="job" class="pz-card__job">{{ $t(`pizza.job.${job}`) }}</span>
        </span>
      </li>
    </ul>

    <PizzaTasteStrip :tastes="suggestion.tastes" class="pz-card__tastes" />

    <p v-for="(r, i) in suggestion.reasons" :key="i" class="pz-card__reason">
      {{ reasonText(r) }}
    </p>

    <template v-if="wildcard && wild">
      <div v-if="wild.newPairs.length" class="pz-card__pairs">
        <span class="pz-card__pairs-title">{{ $t("pizza.new-pairs") }}</span>
        <span v-for="(pair, i) in wild.newPairs.slice(0, 4)" :key="i" class="pz-card__pair">
          {{ pair.map(id => componentName(id)).join(" + ") }}
        </span>
      </div>
      <NuxtLink
        v-if="wild.closestReference"
        :to="`/g/${groupSlug}/r/${wild.closestReference.slug}`"
        class="pz-card__close"
      >
        {{ $t("pizza.close-to", { name: wild.closestReference.name }) }}
      </NuxtLink>
    </template>

    <v-btn
      class="pz-card__use"
      variant="tonal"
      color="primary"
      rounded="lg"
      block
      :prepend-icon="$globals.icons.lock"
      @click="$emit('use', suggestion)"
    >
      {{ $t("pizza.use-this") }}
    </v-btn>
  </article>
</template>

<script setup lang="ts">
import PizzaTasteStrip from "~/components/Domain/Pizza/PizzaTasteStrip.vue";
import type { PizzaComponentRef, PizzaReasonOut, PizzaSuggestionOut, PizzaWildcardOut } from "~/lib/api/types/pizza";
import { JOBS } from "~/lib/pizza/reasons";

const props = defineProps<{
  suggestion: PizzaSuggestionOut | PizzaWildcardOut;
  wildcard?: boolean;
  lockedIds: string[];
  groupSlug: string;
  reasonText: (r: PizzaReasonOut | null | undefined) => string;
  componentName: (id: string) => string;
}>();

defineEmits<{ (e: "use", s: PizzaSuggestionOut | PizzaWildcardOut): void }>();

const wild = computed(() => (props.wildcard ? (props.suggestion as PizzaWildcardOut) : null));

const parts = computed(() => {
  const s = props.suggestion;
  const accent = s.accentCheese ? [{ ...s.accentCheese, kind: "accent" }] : [];
  return [
    ...[s.sauce, s.cheese].filter((p): p is PizzaComponentRef => !!p).map(p => ({ ...p, kind: p.slot as string })),
    ...accent,
    ...[...s.toppings, s.finish].filter((p): p is PizzaComponentRef => !!p).map(p => ({ ...p, kind: p.slot as string })),
  ];
});

function jobsOf(id: string) {
  const jobs = wild.value?.jobs ?? {};
  return JOBS.filter(job => (jobs[job] ?? []).includes(id));
}
</script>

<style scoped>
.pz-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 14px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
}

.pz-card--wild {
  background: linear-gradient(160deg, rgba(var(--v-theme-info), 0.07), transparent 55%), rgb(var(--v-theme-surface));
}

.pz-card__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.pz-card__style {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-card__score {
  font-size: 22px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}

.pz-card__new {
  padding: 1px 7px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(var(--v-theme-info), 0.14);
  color: rgb(var(--v-theme-info));
}

.pz-card__parts {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.pz-card__part {
  display: grid;
  grid-template-columns: 70px minmax(0, 1fr);
  gap: 0 8px;
  font-size: 14px;
}

.pz-card__slot {
  font-size: 12px;
  line-height: 20px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.pz-card__name {
  font-weight: 600;
}

.pz-card__place {
  margin-left: 4px;
  padding: 0 6px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.07);
  font-size: 11.5px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.pz-card__lock {
  margin-right: 2px;
  color: rgb(var(--v-theme-primary));
}

.pz-card__jobs {
  display: flex;
  flex-wrap: wrap;
  grid-column: 2;
  gap: 4px;
  margin-top: 2px;
}

.pz-card__job {
  padding: 0 6px;
  border-radius: 5px;
  font-size: 11px;
  background: rgba(var(--v-theme-on-surface), 0.07);
}

.pz-card__reason {
  margin: 0;
  font-size: 13px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.pz-card__pairs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  font-size: 12.5px;
}

.pz-card__pairs-title {
  width: 100%;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-card__pair {
  padding: 1px 7px;
  border-radius: 6px;
  background: rgba(var(--v-theme-info), 0.1);
}

.pz-card__close {
  font-size: 13px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  text-decoration: none;
}

.pz-card__use {
  flex: 0 0 auto;
  margin-top: auto;
}
</style>
