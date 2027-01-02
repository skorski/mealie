<template>
  <section v-if="detail && isDough" class="baker mb-6 d-print-none" :aria-label="$t('baking.baker')">
    <header class="baker__head">
      <div class="baker__heading">
        <h2 class="baker__title">
          <v-icon :icon="$globals.icons.breadSlice" size="22" class="baker__icon" />
          {{ $t("baking.baker") }}
        </h2>
        <p class="baker__summary">
          <span v-for="part in summaryParts" :key="part">{{ part }}</span>
        </p>
      </div>
      <div class="baker__chips">
        <span v-if="detail.profile.status === 'needs_review'" class="baker__chip baker__chip--warn">{{ $t("baking.check") }}</span>
        <span v-else-if="detail.profile.isEstimated" class="baker__chip">{{ $t("baking.estimated") }}</span>
        <span v-if="detail.profile.shelf" class="baker__chip">{{ $t(`baking.shelf-${detail.profile.shelf}`) }}</span>
        <span v-if="detail.profile.leavening" class="baker__chip">{{ $t(`baking.leavening-${detail.profile.leavening}`) }}</span>
        <span v-if="detail.profile.enrichmentLevel" class="baker__chip">{{ $t(`baking.enrichment-${detail.profile.enrichmentLevel}`) }}</span>
      </div>
    </header>

    <v-alert v-if="detail.profile.status === 'needs_review'" type="warning" variant="tonal" density="compact" class="mb-4">
      {{ $t("baking.check-description") }}
      <NuxtLink :to="`/g/${groupSlug}/bread?review=1`">{{ $t("baking.review") }}</NuxtLink>
    </v-alert>

    <v-alert
      v-if="bench.result.value.error"
      type="error"
      variant="tonal"
      density="compact"
      class="mb-4"
      role="alert"
    >
      {{ bench.result.value.error }}
    </v-alert>

    <v-expand-transition>
      <div v-if="formulaChanged" class="baker__changes" role="status">
        <v-icon :icon="$globals.icons.informationOutline" size="18" />
        <span class="baker__changes-text">{{ $t("baking.timeline.unsaved") }}</span>
        <div class="baker__changes-actions">
          <v-btn variant="text" rounded="lg" size="small" @click="discard">
            {{ $t("baking.timeline.discard") }}
          </v-btn>
          <v-btn
            variant="tonal"
            rounded="lg"
            size="small"
            :loading="saving === 'new'"
            :disabled="!canSave"
            :prepend-icon="$globals.icons.contentCopy"
            @click="save('new')"
          >
            {{ $t("baking.save-as-new") }}
          </v-btn>
          <v-btn
            v-if="detail.canEdit"
            color="primary"
            variant="flat"
            rounded="lg"
            size="small"
            :loading="saving === 'update'"
            :disabled="!canSave"
            :prepend-icon="$globals.icons.save"
            @click="save('update')"
          >
            {{ $t("baking.save-changes") }}
          </v-btn>
        </div>
      </div>
    </v-expand-transition>

    <div class="baker__layout">
      <div class="baker__col">
        <InsightPanel :title="$t('baking.what-making')" :subtitle="$t('baking.timeline.scale-description')" :icon="$globals.icons.breadSlice">
          <BakingItemPicker
            :items="bench.items.value"
            :available-types="bench.availableTypes.value"
            :mode="bench.mode.value"
            :dough-g="bench.result.value.doughG"
            :flour-g="bench.result.value.flourG"
            :waste-pct="bench.wastePct.value"
            @count="bench.setCount"
            @weight="bench.setWeight"
            @remove="bench.removeItem"
            @add="bench.addType"
            @dough="bench.setDough"
            @flour="bench.setFlour"
            @waste="bench.wastePct.value = $event"
            @mode="bench.setMode"
          />
          <div v-if="bench.result.value.pieces.length" class="baker__pieces">
            <div class="baker__pieces-title">
              {{ $t("baking.divide-shape") }}
            </div>
            <div v-for="piece in bench.result.value.pieces" :key="piece.key" class="baker__piece">
              <div class="baker__piece-line">
                <span>{{ piece.count }} {{ piece.name }}</span>
                <strong>{{ displayGrams(piece.weightG) }} g {{ $t("baking.each") }}</strong>
              </div>
              <div v-if="pieceStrandOptions(piece.key).length" class="baker__strands">
                <span>{{ $t("baking.strands") }}</span>
                <InsightSegmented
                  :model-value="String(piece.strands ?? '')"
                  :options="pieceStrandOptions(piece.key)"
                  :label="$t('baking.strands')"
                  small
                  @update:model-value="bench.setStrands(piece.key, Number($event))"
                />
                <strong v-if="piece.strandG">{{ $t("baking.strand-weight", { grams: displayGrams(piece.strandG) }) }}</strong>
              </div>
            </div>
          </div>
        </InsightPanel>
      </div>

      <div class="baker__col">
        <InsightPanel :title="$t('baking.timeline.ingredients')" :subtitle="$t('baking.timeline.ingredients-description')" :icon="$globals.icons.scaleBalance">
          <template #actions>
            <v-btn
              v-if="canBalance"
              variant="text"
              size="small"
              rounded="lg"
              :prepend-icon="$globals.icons.tune"
              @click="balanceOpen = true"
            >
              {{ $t("baking.balance.open") }}
            </v-btn>
            <v-btn v-if="Object.keys(bench.rowEdits.value).length" variant="text" size="small" rounded="lg" @click="bench.rowEdits.value = {}">
              {{ $t("baking.reset-edits") }}
            </v-btn>
          </template>
          <BakingBalanceDialog
            v-if="canBalance"
            v-model="balanceOpen"
            :rows="bench.result.value.rows"
            :locked-keys="yeastRowKeys"
            :flour-g="bench.result.value.flourG"
            :slug="recipe.slug ?? ''"
            :recipe-name="recipe.name ?? ''"
            @apply="bench.rowEdits.value = { ...bench.rowEdits.value, ...$event }"
          />
          <div class="baker__stats">
            <div v-for="stat in shownStats" :key="stat.key" class="baker__stat">
              <span class="baker__stat-label">{{ stat.label }}</span>
              <span class="baker__stat-value">{{ stat.value }}</span>
            </div>
            <button type="button" class="baker__more" :aria-expanded="moreStats" @click="moreStats = !moreStats">
              {{ moreStats ? $t("baking.timeline.fewer") : $t("baking.timeline.more") }}
              <v-icon :icon="moreStats ? $globals.icons.chevronUp : $globals.icons.chevronDown" size="16" />
            </button>
          </div>
          <BakingFormulaTable
            :rows="bench.result.value.rows"
            :total-pct="bench.result.value.totalPct"
            :dough-g="bench.result.value.doughG"
            :show-build="bench.result.value.hasPreferment && !bench.result.value.onHand"
            :show-final="!!bench.result.value.onHand"
            :locked-keys="yeastRowKeys"
            @pct="bench.setRowPct"
            @reset="bench.resetRow"
          />
          <p v-if="yeast.missingFinalG.value > 0 && finalYeastG !== null" class="baker__hint mt-2 mb-0">
            {{ $t("baking.yeast-no-final-line", { grams: finalYeastG.toFixed(2), name: yeastName }) }}
          </p>
          <div v-if="extraGroups.length" class="baker__extras">
            <div class="baker__extras-title">
              {{ $t("baking.extras") }}
            </div>
            <div v-for="group in extraGroups" :key="group.kind" class="baker__extras-group">
              <span class="baker__extras-kind">{{ $t(`baking.extra-${group.kind}`) }}</span>
              <span class="baker__extras-names">{{ group.names.join(", ") }}</span>
            </div>
          </div>
          <div class="baker__flour">
            <button
              type="button"
              class="baker__flour-toggle"
              :aria-expanded="flourOpen"
              @click="flourOpen = !flourOpen"
            >
              <v-icon :icon="$globals.icons.tune" size="16" />
              {{ $t("baking.flour-mix") }}
              <span v-if="bench.flourMix.value" class="baker__chip">{{ $t("baking.timeline.changed") }}</span>
              <v-icon :icon="flourOpen ? $globals.icons.chevronUp : $globals.icons.chevronDown" size="16" class="ml-auto" />
            </button>
            <div v-if="flourOpen" class="baker__flour-body">
              <p class="baker__hint">
                {{ $t("baking.flour-mix-description") }}
              </p>
              <BakingFlourMix
                :mix="bench.result.value.flourMix"
                :active="!!bench.flourMix.value"
                @set="bench.setMix"
                @add="bench.addMixClass"
                @remove="bench.removeMixClass"
                @start="bench.startMix"
                @clear="bench.clearMix"
              />
            </div>
          </div>
        </InsightPanel>
      </div>
    </div>

    <InsightPanel
      :title="$t('baking.timeline.title')"
      :icon="$globals.icons.clockOutline"
      class="mt-4"
    >
      <template #actions>
        <v-btn
          v-if="yeast.available.value && yeast.active.value"
          variant="text"
          size="small"
          rounded="lg"
          @click="yeast.mode.value = 'manual'"
        >
          {{ $t("baking.timeline.keep-written") }}
        </v-btn>
        <v-btn
          v-else-if="yeast.available.value"
          variant="tonal"
          color="primary"
          size="small"
          rounded="lg"
          @click="yeast.mode.value = 'calculate'"
        >
          {{ $t("baking.timeline.calculate") }}
        </v-btn>
        <v-btn
          v-if="yeast.touched.value"
          variant="text"
          size="small"
          rounded="lg"
          :prepend-icon="$globals.icons.refresh"
          @click="yeast.reset()"
        >
          {{ $t("baking.timeline.reset") }}
        </v-btn>
      </template>
      <BakeTimeline
        v-model:ready-by="timing.readyBy.value"
        v-model:mode="timing.mode.value"
        v-model:fit="timing.fit.value"
        :fit-result="yeast.fit.value"
        :ingredients="ingredientsByStep"
        :steps="yeast.timeline.value"
        :plan="yeast.plan.value"
        :effective-plan="yeast.effectivePlan.value"
        :preferment="yeast.effectivePreferment.value"
        :base-preferment="yeast.prefermentBuild.value"
        :preferment-state="prefermentState"
        :preferment-summary="prefermentLine"
        :preferment-makes-g="prefermentState === 'built' ? bench.result.value.prefermentTarget.grams : 0"
        :preferment-attention="!!prefermentWarning"
        :note="timelineNote"
        :preferment-ready="!!bench.result.value.onHand"
        :timed="yeast.active.value"
        :result="yeast.active.value ? yeast.result.value : null"
        :yeast-name="yeastName"
        :preferment-name="prefermentName"
        :flour-g="bench.result.value.flourG"
        :preferment-flour-g="bench.result.value.onHand ? 0 : yeast.prefermentFlourG.value"
        @update:plan="yeast.setPlan"
        @update:preferment="yeast.setPrefermentBuild"
        @add-preferment="bench.onHandG.value = 0"
      >
        <template #preferment>
          <BakePrefermentStep
            active
            :ready="!!bench.result.value.onHand || bench.onHandG.value !== null"
            :summary="prefermentSummary"
            :target-g="bench.result.value.prefermentTarget.grams"
            :on-hand-g="bench.onHandG.value"
            :hydration="bench.onHandHydration.value"
            :split="bench.result.value.onHand ? { flourG: bench.result.value.onHand.prefermentFlourG, waterG: bench.result.value.onHand.prefermentWaterG } : null"
            :change="bowlChange"
            :warning="prefermentWarning"
            @update:on-hand-g="bench.onHandG.value = $event"
            @update:hydration="bench.onHandHydration.value = $event"
            @use-target="useTargetOrStart"
            @clear="bench.clearOnHand"
          />
        </template>
      </BakeTimeline>
    </InsightPanel>

    <div v-if="detail.similar.length" class="baker__similar">
      <span v-for="s in detail.similar" :key="s.direction">
        {{ $t(`baking.direction-${s.direction}`) }}:
        <NuxtLink :to="`/g/${groupSlug}/r/${s.recipe.slug}`">{{ s.recipe.name }}</NuxtLink>
      </span>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useLocalStorage } from "@vueuse/core";
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { RECIPE_ITEM_KEY, useDoughWorkbench } from "~/composables/use-dough-workbench";
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import InsightSegmented, { type SegmentedOption } from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import BakePrefermentStep from "~/components/Domain/Baking/BakePrefermentStep.vue";
import BakeTimeline, { type PrefermentState } from "~/components/Domain/Baking/BakeTimeline.vue";
import BakingBalanceDialog from "~/components/Domain/Baking/BakingBalanceDialog.vue";
import BakingFlourMix from "~/components/Domain/Baking/BakingFlourMix.vue";
import BakingFormulaTable from "~/components/Domain/Baking/BakingFormulaTable.vue";
import BakingItemPicker from "~/components/Domain/Baking/BakingItemPicker.vue";
import type { BakingRecipeDetailOut, BakingScaleMode, DoughItemTypeOut } from "~/lib/api/types/baking";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { displayGrams } from "~/lib/baking/math";
import { countForScale, recipeItemSize, sameScale } from "~/lib/baking/scale";
import { stepIngredients, type MixItem } from "~/lib/baking/timeline";
import { COUNTED_STAGES, ON_HAND_ROW_KEY } from "~/lib/baking/workbench";
import { roundYeastGrams } from "~/lib/baking/yeast";

const props = defineProps<{ recipe: RecipeOut }>();
const scale = defineModel<number>("scale", { default: 1 });
/** True while the panel shows a dough formula, so the page can hand it the scale and the ingredients. */
const showing = defineModel<boolean>("active", { default: false });
const emit = defineEmits<{
  (e: "saved"): void;
}>();

const i18n = useI18n();
const api = useUserApi();
const route = useRoute();
const router = useRouter();
const groupSlug = computed(() => route.params.groupSlug as string);
const moreStats = useLocalStorage("baker-more-stats", false);
const flourOpen = ref(false);

const detail = ref<BakingRecipeDetailOut | null>(null);
const itemTypes = ref<DoughItemTypeOut[]>([]);
const saving = ref<BakingScaleMode | null>(null);
const isDough = computed(() => !!detail.value && detail.value.profile.kind !== "none" && detail.value.profile.status !== "failed");
watch(isDough, (v) => {
  showing.value = v;
}, { immediate: true });
onBeforeUnmount(() => {
  showing.value = false;
});

const steps = computed(() => props.recipe.recipeInstructions ?? []);

const bench = useDoughWorkbench(
  detail,
  itemTypes,
  {
    recipeItem: i18n.t("baking.recipe-item"),
    recipeItemPlural: i18n.t("baking.recipe-item-plural"),
    batch: i18n.t("baking.batch"),
    preferment: () => {
      const kind = detail.value?.profile.prefermentKind;
      return kind ? i18n.t(`baking.preferment-${kind}`) : i18n.t("baking.preferment");
    },
    water: i18n.t("pizza.dough-calc.water"),
  },
  steps,
);

async function load() {
  if (!props.recipe.slug) {
    return;
  }
  const [d, types] = await Promise.all([api.baking.getRecipe(props.recipe.slug), api.baking.getItemTypes()]);
  itemTypes.value = types.data ?? [];
  detail.value = d.data ?? null;
  await nextTick();
  applyPageScale(scale.value);
}

watch(() => `${props.recipe.slug}:${props.recipe.dateUpdated ?? ""}`, load, { immediate: true });

/** Make the panel show the page scale. Whole piece counts stay as pieces; other scales become a dough weight. */
function applyPageScale(value: number) {
  const profile = detail.value?.profile;
  if (!profile?.doughG || !(value > 0) || sameScale(bench.scaleFactor.value, value)) {
    return;
  }
  const active = bench.items.value.filter(i => i.count > 0);
  if (bench.mode.value === "items" && active.length === 1 && active[0]!.key === RECIPE_ITEM_KEY) {
    const base = recipeItemSize(profile.doughG, detail.value?.recipe.recipeYieldQuantity, profile.pieceG).count;
    const count = countForScale(base, value);
    if (count !== null) {
      bench.setCount(RECIPE_ITEM_KEY, count);
      if (sameScale(bench.scaleFactor.value, value)) {
        return;
      }
    }
  }
  bench.setDough(Math.round(profile.doughG * value * 10) / 10);
}

watch(scale, applyPageScale);
watch(bench.scaleFactor, (factor) => {
  if (isDough.value && !sameScale(factor, scale.value)) {
    scale.value = factor;
  }
});

const yeast = bench.yeast;
const yeastName = computed(() => {
  const line = yeast.info.value.final[0] ?? yeast.info.value.preferment[0];
  return line?.name ?? i18n.t("pizza.dough-calc.yeast-type.instant");
});
const prefermentName = computed(() => {
  const kind = detail.value?.profile.prefermentKind;
  return kind ? i18n.t(`baking.preferment-${kind}`) : i18n.t("baking.preferment");
});
/** Rows the yeast clock sets, locked in the formula table. */
const yeastRowKeys = computed(() => {
  const edits = yeast.lineEdits.value;
  return bench.result.value.rows.filter(r => r.lines.some(l => l.ref in edits)).map(r => r.key);
});

const balanceOpen = ref(false);
/** The water and fat dialog edits percentages, which a preferment on hand locks. */
const canBalance = computed(() => !bench.result.value.error && !bench.result.value.onHand && bench.result.value.flourG > 0);

const canSave = computed(() => !bench.result.value.error && bench.result.value.doughG > 0);
/** Yeast from the timeline counts as a change only after the baker changes the timeline. */
const formulaChanged = computed(
  () =>
    Object.keys(bench.rowEdits.value).length > 0
    || !!bench.flourMix.value
    || (yeast.touched.value && Object.keys(yeast.lineEdits.value).length > 0),
);

function discard() {
  bench.rowEdits.value = {};
  bench.clearMix();
  yeast.reset();
}

function pct(n: number) {
  return `${n.toFixed(1)}%`;
}

/** Yeast for the final mix in grams, when the timeline calculates it. */
const finalYeastG = computed(() => {
  const r = yeast.result.value;
  if (!yeast.active.value || !r) return null;
  return roundYeastGrams((r.finalPct * bench.result.value.flourG) / 100);
});

/** All the yeast in the dough, including what the final mix needs when it has no yeast line. */
const yeastPct = computed(() => {
  const listed = bench.result.value.rows.filter(r => r.role === "yeast").reduce((t, r) => t + r.pct, 0);
  const flour = bench.result.value.flourG;
  const missing = yeast.missingFinalG.value > 0 && finalYeastG.value !== null && flour > 0 ? (finalYeastG.value * 100) / flour : 0;
  return listed + missing;
});

const stats = computed(() => {
  const s = bench.result.value.summary;
  return [
    { key: "dough", label: i18n.t("baking.total-dough"), value: `${displayGrams(bench.result.value.doughG)} g` },
    { key: "he", label: i18n.t("baking.timeline.hydration"), value: pct(s.hydrationEffective) },
    { key: "yeast", label: i18n.t("baking.timeline.yeast"), value: yeastPct.value > 0 ? `${yeastPct.value.toFixed(2)}%` : "—" },
    { key: "flour", label: i18n.t("baking.total-flour"), value: `${displayGrams(bench.result.value.flourG)} g` },
    { key: "hl", label: i18n.t("baking.metric-hydration-listed"), value: pct(s.hydrationListed) },
    { key: "fat", label: i18n.t("baking.metric-fat"), value: pct(s.fatPct) },
    { key: "sugar", label: i18n.t("baking.metric-sugar"), value: pct(s.sugarPct) },
    { key: "wg", label: i18n.t("baking.metric-whole-grain"), value: pct(s.wholeGrainPct) },
  ];
});
const shownStats = computed(() => (moreStats.value ? stats.value : stats.value.slice(0, 3)));

const EXTRA_ORDER = ["topping", "filling", "glaze", "wash", "boil", "greasing", "frying", "sauce", "serving", "other"];

/** Lines outside the dough, grouped by what they are for. Lines "as needed" in the dough go under "other". */
const extraGroups = computed(() => {
  const groups = new Map<string, string[]>();
  for (const line of detail.value?.lines ?? []) {
    const counted = (COUNTED_STAGES as readonly string[]).includes(line.stage);
    if (counted && line.percent !== null) {
      continue;
    }
    const kind = line.extraKind && EXTRA_ORDER.includes(line.extraKind) ? line.extraKind : "other";
    groups.set(kind, [...(groups.get(kind) ?? []), line.displayName]);
  }
  return EXTRA_ORDER.filter(k => groups.has(k)).map(kind => ({ kind, names: groups.get(kind)! }));
});

function pieceStrandOptions(key: string): SegmentedOption<string>[] {
  const item = bench.items.value.find(i => i.key === key);
  return (item?.strandOptions ?? []).map(n => ({ value: String(n), label: String(n) }));
}

/** Where the preferment stands, for the timeline. A preferment on hand needs grams to count. */
const prefermentState = computed<PrefermentState>(() => {
  if (bench.onHandG.value !== null) return bench.onHandG.value > 0 && bench.result.value.onHand ? "on-hand" : "needs-amount";
  return detail.value?.profile.prefermentKind ? "built" : "none";
});

const prefermentLine = computed(() => {
  switch (prefermentState.value) {
    case "built":
      return i18n.t("baking.timeline.pre-built", {
        grams: displayGrams(bench.result.value.prefermentTarget.grams),
        pct: (detail.value?.profile.prefermentedFlourPct ?? 0).toFixed(0),
      });
    case "on-hand": return i18n.t("baking.timeline.pre-on-hand", { grams: displayGrams(bench.onHandG.value ?? 0) });
    case "needs-amount": return i18n.t("baking.timeline.pre-needs");
    default: return i18n.t("baking.timeline.pre-none");
  }
});

/** How the timeline's times are set, when the yeast is not calculated. */
const timelineNote = computed(() => {
  const block = yeast.info.value.block;
  if (block) return i18n.t(block === "sourdough" ? "baking.timeline.sourdough" : "baking.yeast-no-yeast");
  return yeast.active.value ? "" : i18n.t("baking.timeline.written-status");
});

const prefermentSummary = computed(() => {
  const kind = detail.value?.profile.prefermentKind;
  if (!kind) return "";
  return i18n.t("baking.preferment-summary", {
    kind: i18n.t(`baking.preferment-${kind}`),
    pct: (detail.value?.profile.prefermentedFlourPct ?? 0).toFixed(1),
  });
});

function signed(g: number) {
  return `${g > 0 ? "+" : "−"}${displayGrams(Math.abs(g))} g`;
}

const bowlChange = computed(() => {
  const m = bench.result.value.onHand;
  if (!m || (Math.abs(m.flourChangeG) < 0.05 && Math.abs(m.waterChangeG) < 0.05)) return "";
  return i18n.t("baking.preferment-bowl-change", { flour: signed(m.flourChangeG), water: signed(m.waterChangeG) });
});

const prefermentWarning = computed(() => {
  const m = bench.result.value.onHand;
  if (!m) return "";
  if (m.excessFlourG > 0.05) return i18n.t("baking.preferment-too-much-flour", { grams: displayGrams(m.excessFlourG) });
  if (m.excessWaterG > 0.05) return i18n.t("baking.preferment-too-much-water", { grams: displayGrams(m.excessWaterG) });
  return "";
});

/** "I have some ready" starts at the recipe's amount, or empty when the recipe has none. */
function useTargetOrStart() {
  if (bench.result.value.prefermentTarget.grams > 0) {
    bench.useTarget();
  }
  else {
    bench.onHandG.value = 0;
  }
}

const timing = yeast.timing;

/** When the bread is ready: from now, or the ready-by time. */
const readyAt = computed(() => {
  if (timing.mode.value === "ready-by") return new Date(timing.readyBy.value);
  const hours = yeast.timeline.value.reduce((t, s) => t + Math.max(0, s.hours), 0);
  return new Date(timing.now.value.getTime() + hours * 3_600_000);
});

/** What goes in at each step: the preferment's build, the final mix, the preferment itself, and the extras. */
const ingredientsByStep = computed(() => {
  const r = bench.result.value;
  const items: MixItem[] = [];
  let buildTotal = 0;
  for (const row of r.rows) {
    const references = row.lines.map(l => l.ref);
    if (row.key === ON_HAND_ROW_KEY) {
      items.push({ key: row.key, name: row.name, grams: row.finalG, role: row.role, part: "preferment" });
      continue;
    }
    if (row.buildG > 0.005) {
      buildTotal += row.buildG;
      items.push({ key: `${row.key}:build`, name: row.name, grams: row.buildG, role: row.role, part: "build", references });
    }
    if (row.finalG > 0.005) {
      items.push({ key: `${row.key}:final`, name: row.name, grams: row.finalG, role: row.role, part: "final", references });
    }
  }
  if (buildTotal > 0 && !r.onHand) {
    items.push({ key: "preferment:built", name: prefermentName.value, grams: buildTotal, role: "preferment", part: "preferment" });
  }
  if (yeast.missingFinalG.value > 0 && finalYeastG.value) {
    items.push({ key: "yeast:final", name: yeastName.value, grams: finalYeastG.value, role: "yeast", part: "final" });
  }
  for (const line of detail.value?.lines ?? []) {
    const counted = (COUNTED_STAGES as readonly string[]).includes(line.stage);
    if (counted && line.percent !== null) continue;
    items.push({
      key: `extra:${line.referenceId ?? line.position}`,
      name: line.displayName,
      grams: line.grams ? line.grams * bench.scaleFactor.value : null,
      role: line.role,
      part: "extra",
      references: line.referenceId ? [line.referenceId] : [],
    });
  }
  return stepIngredients(items, yeast.timeline.value);
});

function formatTime(date: Date) {
  return date.toLocaleString(i18n.locale.value, { weekday: "short", hour: "numeric", minute: "2-digit" });
}

/** One line for the top of the panel: what, how much, how wet, when. */
const summaryParts = computed(() => {
  const r = bench.result.value;
  const parts: string[] = [];
  const pieces = r.pieces.map(p => `${p.count} ${p.name} × ${displayGrams(p.weightG)} g`);
  parts.push(pieces.length ? pieces.join(", ") : `${displayGrams(r.doughG)} g ${i18n.t("baking.dough").toLowerCase()}`);
  parts.push(`${pct(r.summary.hydrationEffective)} ${i18n.t("baking.timeline.hydration").toLowerCase()}`);
  if (finalYeastG.value !== null) {
    parts.push(i18n.t("baking.timeline.summary-yeast", { grams: finalYeastG.value.toFixed(2), name: yeastName.value.toLowerCase() }));
  }
  parts.push(i18n.t("baking.timeline.summary-ready", { time: formatTime(readyAt.value) }));
  return parts;
});

async function save(mode: BakingScaleMode) {
  if (!detail.value) {
    return;
  }
  saving.value = mode;
  const { data } = await api.baking.scale(detail.value.recipe.slug, bench.scaleBody(mode));
  saving.value = null;
  if (!data) {
    return;
  }
  scale.value = 1;
  if (mode === "new" && data.slug) {
    alert.success(i18n.t("baking.saved-new", { name: data.name }));
    await router.push(`/g/${groupSlug.value}/r/${data.slug}`);
  }
  else {
    alert.success(i18n.t("baking.saved-changes"));
    emit("saved");
  }
}
</script>

<style scoped>
.baker {
  display: grid;
  gap: 0;
}

.baker__head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 14px;
}

.baker__heading {
  min-width: 0;
}

.baker__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 1.5rem;
  font-weight: 500;
  opacity: 0.9;
}

.baker__icon {
  color: rgb(var(--v-theme-primary));
}

.baker__summary {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 0;
  margin: 2px 0 0;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__summary span + span::before {
  content: "·";
  margin: 0 8px;
  opacity: 0.6;
}

.baker__chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.baker__chip {
  padding: 2px 9px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.baker__chip--warn {
  background: rgba(var(--v-theme-warning), 0.15);
  color: rgb(var(--v-theme-warning));
}

.baker__changes {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 14px;
  padding: 8px 12px;
  border-radius: 12px;
  font-size: 14px;
  background: rgba(var(--v-theme-primary), 0.1);
}

.baker__changes-text {
  flex: 1 1 220px;
}

.baker__changes-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.baker__layout {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.baker__col {
  display: grid;
  gap: 16px;
  min-width: 0;
}

.baker__pieces {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.baker__pieces-title,
.baker__extras-title {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.baker__piece {
  display: grid;
  gap: 6px;
  padding: 6px 0;
}

.baker__piece-line {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.baker__strands {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__stats {
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: 8px;
  margin-bottom: 12px;
}

.baker__stat {
  display: flex;
  flex-direction: column;
  min-width: 112px;
  padding: 6px 12px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.baker__stat-label {
  font-size: 11.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__stat-value {
  font-size: 16px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.baker__more,
.baker__flour-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0 8px;
  border: 0;
  border-radius: 8px;
  background: none;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  cursor: pointer;
}

.baker__more:focus-visible,
.baker__flour-toggle:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
}

.baker__extras {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.baker__extras-group {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  gap: 12px;
  padding: 3px 0;
  font-size: 13.5px;
}

.baker__extras-kind {
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.baker__flour {
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.baker__flour-toggle {
  width: 100%;
  padding: 6px 0;
  color: inherit;
}

.baker__flour-body {
  padding-top: 4px;
}

.baker__hint {
  margin: 4px 0 8px;
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__similar {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  margin-top: 10px;
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.baker__similar a {
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
  text-decoration: none;
}

@media (max-width: 960px) {
  .baker__layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
