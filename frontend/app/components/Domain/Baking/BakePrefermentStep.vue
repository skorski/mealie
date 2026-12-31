<template>
  <div class="pre">
    <slot name="kind" />
    <template v-if="active">
      <InsightSegmented
        :model-value="ready ? 'ready' : 'build'"
        :options="modeOptions"
        :label="$t('baking.preferment')"
        small
        @update:model-value="setMode"
      />
      <p v-if="!ready && buildText" class="pre__text">
        {{ buildText }}
      </p>
      <template v-else>
        <div class="pre__fields">
          <BaseNumberInput
            :model-value="onHandG"
            :min="0"
            hide-controls
            suffix="g"
            :label="$t('baking.preferment-on-hand')"
            density="compact"
            variant="underlined"
            color="primary"
            hide-details
            class="pre__field"
            @update:model-value="emit('update:onHandG', $event === null ? null : Math.max(0, $event))"
          />
          <BaseNumberInput
            v-if="hydration !== null && hydration !== undefined"
            :model-value="hydration"
            :min="0"
            hide-controls
            suffix="%"
            :label="$t('baking.preferment-hydration')"
            density="compact"
            variant="underlined"
            color="primary"
            hide-details
            class="pre__field"
            @update:model-value="$event !== null && $event >= 0 && emit('update:hydration', $event)"
          />
        </div>
        <div v-if="targetG > 0" class="pre__muted">
          {{ $t("baking.preferment-needs", { grams: displayGrams(targetG) }) }}
          <v-btn
            v-if="onHandG === null || Math.round(onHandG) !== Math.round(targetG)"
            variant="text"
            size="x-small"
            rounded="lg"
            color="primary"
            @click="emit('useTarget')"
          >
            {{ $t("baking.preferment-use-target") }}
          </v-btn>
        </div>
        <p v-if="split" class="pre__muted mb-0">
          {{ $t("baking.starter-split", { flour: displayGrams(split.flourG), water: displayGrams(split.waterG) }) }}
          <template v-if="change">
            · {{ change }}
          </template>
        </p>
      </template>
      <slot />
      <v-alert v-if="warning" type="warning" variant="tonal" density="compact" class="text-body-2">
        {{ warning }}
      </v-alert>
    </template>
    <p v-else-if="emptyText" class="pre__muted mb-0">
      {{ emptyText }}
    </p>
  </div>
</template>

<script setup lang="ts">
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import { displayGrams } from "~/lib/baking/math";

const props = defineProps<{
  /** False when there is no preferment to build or use. */
  active: boolean;
  /** A preferment is on hand, so it is not built. */
  ready: boolean;
  /** What the recipe builds, such as "Sponge with 35% of the flour mixed early." */
  summary?: string;
  targetG: number;
  onHandG: number | null;
  /** Hydration of the preferment on hand. Null to hide it. */
  hydration?: number | null;
  split?: { flourG: number; waterG: number } | null;
  /** How the bowl changes, such as "bowl: −20 g flour, +5 g water". */
  change?: string;
  warning?: string;
  emptyText?: string;
}>();

const emit = defineEmits<{
  "update:onHandG": [value: number | null];
  "update:hydration": [value: number];
  "useTarget": [];
  "clear": [];
}>();

const i18n = useI18n();
const modeOptions = computed<SegmentedOption<string>[]>(() => [
  { value: "build", label: i18n.t("baking.timeline.build-it") },
  { value: "ready", label: i18n.t("baking.timeline.have-some") },
]);

const buildText = computed(() =>
  [props.summary, props.targetG > 0 ? i18n.t("baking.timeline.build-amount", { grams: displayGrams(props.targetG) }) : ""]
    .filter(Boolean)
    .join(" "),
);

function setMode(mode: string) {
  if (mode === "ready") {
    emit("useTarget");
  }
  else {
    emit("clear");
  }
}
</script>

<style scoped>
.pre {
  display: grid;
  gap: 8px;
  justify-items: start;
}

.pre > * {
  max-width: 100%;
}

.pre__text {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.pre__fields {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 4px 20px;
}

.pre__field {
  flex: 0 0 132px;
}

.pre__muted {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}
</style>
