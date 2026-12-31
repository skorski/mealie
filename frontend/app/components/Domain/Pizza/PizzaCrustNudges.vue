<template>
  <div class="nudges">
    <span class="nudges__label">{{ $t("pizza.nudge.make-it") }}</span>
    <button
      v-for="g in GOALS"
      :key="g"
      type="button"
      class="nudges__goal"
      @click="open(g)"
    >
      {{ $t(`pizza.nudge.goal.${g}`) }}
    </button>

    <v-dialog v-model="dialog" max-width="460">
      <v-card rounded="xl" class="nudges__card">
        <v-card-title class="nudges__title">
          {{ $t("pizza.nudge.title", { goal: goal ? $t(`pizza.nudge.goal.${goal}`) : "" }) }}
        </v-card-title>
        <v-card-text class="pt-1">
          <p class="nudges__intro">
            {{ shown.length ? $t("pizza.nudge.intro") : $t("pizza.nudge.none") }}
          </p>
          <label
            v-for="lever in shown"
            :key="lever.param"
            class="nudges__row"
            :class="{ 'nudges__row--off': lever.blocked }"
          >
            <div class="nudges__check">
              <v-checkbox-btn
                v-model="chosen"
                :value="lever.param"
                :disabled="!!lever.blocked"
                density="compact"
                color="primary"
              />
            </div>
            <span class="nudges__text">
              <span class="nudges__change">
                {{ text.label(lever.param) }}
                <span v-if="lever.blocked" class="nudges__values">{{ text.value(lever.param, lever.from) }}</span>
                <span v-else class="nudges__values">{{ text.value(lever.param, lever.from) }} → {{ text.value(lever.param, lever.to) }}</span>
              </span>
              <span class="nudges__effect">{{ $t(lever.effectKey) }}</span>
              <span class="nudges__status" :class="`nudges__status--${lever.blocked ? 'limit' : lever.status}`">
                {{ statusText(lever) }}
              </span>
            </span>
          </label>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" rounded="lg" @click="dialog = false">
            {{ $t("general.cancel") }}
          </v-btn>
          <v-btn
            color="primary"
            variant="tonal"
            rounded="lg"
            :disabled="!chosen.length"
            @click="apply"
          >
            {{ $t("pizza.nudge.apply") }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup lang="ts">
import { useParamText } from "~/composables/use-crusts";
import { formatRange } from "~/lib/pizza/crusts";
import { GOALS, type Goal, type Lever } from "~/lib/pizza/nudges";

const props = defineProps<{
  /** The levers for a goal on the chosen crust. */
  levers: (goal: Goal) => Lever[];
}>();

const emit = defineEmits<{
  apply: [levers: Lever[]];
}>();

const i18n = useI18n();
const text = useParamText();

const dialog = ref(false);
const goal = ref<Goal | null>(null);
const chosen = ref<string[]>([]);

/** The levers this crust has, the ones already at the edge last. */
const shown = computed(() => (goal.value ? props.levers(goal.value).filter(l => l.blocked !== "missing") : []));

function open(g: Goal) {
  goal.value = g;
  const first = shown.value.find(l => !l.blocked);
  chosen.value = first ? [first.param] : [];
  dialog.value = true;
}

function statusText(lever: Lever) {
  if (lever.blocked) return i18n.t("pizza.nudge.at-limit");
  if (!lever.status || !lever.range) return "";
  const r = lever.range;
  const range = lever.status === "sweet" ? formatRange(lever.param, r.sweet[0], r.sweet[1]) : formatRange(lever.param, r.min, r.max);
  return `${i18n.t(`pizza.nudge.status.${lever.status}`)} (${range})`;
}

function apply() {
  emit("apply", shown.value.filter(l => chosen.value.includes(l.param)));
  dialog.value = false;
}
</script>

<style scoped>
.nudges {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 4px;
  margin-top: 12px;
  font-size: 13px;
}

.nudges__label {
  margin-right: 4px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.nudges__goal {
  padding: 2px 6px;
  border: 0;
  border-radius: 6px;
  font: inherit;
  color: rgb(var(--v-theme-primary));
  background: transparent;
  cursor: pointer;
}

.nudges__goal:hover,
.nudges__goal:focus-visible {
  background: rgba(var(--v-theme-primary), 0.08);
}

.nudges__title {
  padding-top: 20px;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.nudges__intro {
  margin: 0 0 8px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.nudges__row {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  padding: 8px 0;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  cursor: pointer;
}

.nudges__check {
  flex: none;
}

.nudges__row--off {
  cursor: default;
  opacity: 0.55;
}

.nudges__text {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 2px;
  padding-top: 6px;
}

.nudges__change {
  font-size: 14px;
  font-weight: 600;
}

.nudges__values {
  margin-left: 6px;
  font-weight: 400;
  font-variant-numeric: tabular-nums;
}

.nudges__effect {
  font-size: 13px;
  line-height: 1.4;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.nudges__status {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.nudges__status--sweet {
  color: rgb(var(--v-theme-success));
}

.nudges__status--out {
  color: rgb(var(--v-theme-warning));
}
</style>
