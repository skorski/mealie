<template>
  <InsightPanel :title="$t('pizza.plan')" :icon="$globals.icons.formatListCheck">
    <template #actions>
      <slot name="actions" />
    </template>

    <div v-if="!pizzaStyle" class="pz-plan__empty">
      {{ $t("pizza.plan-empty") }}
    </div>
    <template v-else>
      <div class="pz-plan__size" role="group" :aria-label="$t('pizza.size')">
        <BaseNumberInput
          v-if="pizzaStyle.form !== 'pan'"
          v-model="size.diameterIn"
          :min="1"
          hide-controls
          :label="$t('pizza.diameter')"
          density="compact"
          variant="outlined"
          hide-details
        />
        <template v-else>
          <BaseNumberInput
            v-model="size.widthIn"
            :min="1"
            hide-controls
            :label="$t('pizza.width')"
            density="compact"
            variant="outlined"
            hide-details
          />
          <BaseNumberInput
            v-model="size.lengthIn"
            :min="1"
            hide-controls
            :label="$t('pizza.length')"
            density="compact"
            variant="outlined"
            hide-details
          />
        </template>
        <BaseNumberInput
          :model-value="size.pizzaCount"
          :min="1"
          integer
          hide-controls
          :label="$t('pizza.count')"
          density="compact"
          variant="outlined"
          hide-details
          @update:model-value="size.pizzaCount = $event ?? 0"
        />
        <BaseNumberInput
          v-model="size.doughGPerSqin"
          :min="0.5"
          hide-controls
          :label="$t('pizza.dough-load')"
          density="compact"
          variant="outlined"
          hide-details
        />
        <v-btn variant="text" size="small" rounded="lg" @click="$emit('resetSize')">
          {{ $t("pizza.reset-size") }}
        </v-btn>
      </div>
      <PizzaCrustChoice
        v-model:size="size"
        v-model:crust="crustSlug"
        :pizza-style="pizzaStyle"
        :calculator-link="calculatorLink"
        :batch-id="batchId ?? null"
      />

      <v-alert v-if="error" type="info" variant="tonal" density="compact" class="mt-3 mb-0 text-body-2">
        {{ error }}
      </v-alert>
      <div v-else-if="!plan" class="pz-plan__empty mt-3">
        {{ $t("pizza.plan-empty") }}
      </div>

      <template v-if="plan">
        <div class="pz-plan__headline">
          <div>
            <div class="pz-plan__big">
              {{ $t("pizza.dough-ball", { grams: fmt(plan.ballG) }) }}
            </div>
            <div class="pz-plan__muted">
              {{ plan.sizeLabel }} · {{ fmt(plan.doughGPerSqin) }} g/in² · {{ fmt(plan.areaSqin) }} in²
              <template v-if="plan.pizzaCount > 1">
                · {{ $t("pizza.dough-total", { grams: fmt(plan.doughTotalG) }) }}
              </template>
            </div>
          </div>
          <div class="pz-plan__links">
            <NuxtLink v-if="plan.doughRecipe" :to="`/g/${groupSlug}/r/${plan.doughRecipe.slug}`" class="pz-plan__link">
              {{ $t("pizza.from-recipe", { name: plan.doughRecipe.name }) }}
            </NuxtLink>
            <NuxtLink :to="calculatorLink" class="pz-plan__link">
              {{ $t("pizza.open-in-dough-calculator") }}
            </NuxtLink>
          </div>
        </div>
        <p v-if="!plan.doughRecipe" class="pz-plan__muted pz-plan__note">
          {{ $t("pizza.generic-dough") }}
        </p>

        <div class="pz-plan__tables">
          <table class="pz-plan__table">
            <caption>{{ $t("pizza.dough") }}</caption>
            <tbody>
              <tr v-for="(line, i) in plan.dough" :key="`d${i}`">
                <th scope="row">
                  {{ line.name }}
                  <span v-if="sections.size > 1" class="pz-plan__muted">· {{ line.section }}</span>
                </th>
                <td class="pz-plan__muted">
                  {{ fmt(line.pct) }}%
                </td>
                <td>{{ fmt(line.grams) }} g</td>
              </tr>
            </tbody>
          </table>

          <table class="pz-plan__table">
            <caption>{{ $t("pizza.on-the-pizza") }}</caption>
            <thead>
              <tr>
                <th />
                <th>{{ $t("pizza.each") }}</th>
                <th v-if="plan.pizzaCount > 1">
                  {{ $t("pizza.total") }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="part in plan.parts" :key="part.component.id">
                <th scope="row">
                  {{ part.component.name }}
                  <span class="pz-plan__muted">· {{ part.section }}</span>
                  <span v-if="part.role === 'accent' && part.placement" class="pz-plan__tag">
                    {{ $t("pizza.accent") }} · {{ $t(`pizza.placement.${part.placement}`) }}
                  </span>
                  <span v-if="part.precook" class="pz-plan__tag">{{ $t("pizza.precook") }}</span>
                </th>
                <td>{{ part.gramsEach === null ? "–" : `${fmt(part.gramsEach)} g` }}</td>
                <td v-if="plan.pizzaCount > 1">
                  {{ part.gramsTotal === null ? "–" : `${fmt(part.gramsTotal)} g` }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <h3 class="pz-plan__heading">
          {{ $t("pizza.steps") }}
        </h3>
        <ol class="pz-plan__steps">
          <li v-for="(step, i) in plan.steps" :key="i">
            <strong>{{ step.title || step.summary }}</strong>
            <span>{{ step.text }}</span>
          </li>
        </ol>
      </template>
    </template>
  </InsightPanel>
</template>

<script setup lang="ts">
import InsightPanel from "~/components/Domain/Recipe/RecipeBlend/InsightPanel.vue";
import PizzaCrustChoice from "~/components/Domain/Pizza/PizzaCrustChoice.vue";
import type { SizeInput } from "~/composables/use-pizza-builder";
import type { PizzaPlanOut, PizzaStyleOut } from "~/lib/api/types/pizza";

const props = defineProps<{
  pizzaStyle: PizzaStyleOut | null;
  plan: PizzaPlanOut | null;
  error: string;
  groupSlug: string;
  /** A saved dough batch to start from. */
  batchId?: string | null;
}>();

defineEmits<{ (e: "resetSize"): void }>();

const size = defineModel<SizeInput>("size", { required: true });
const crustSlug = ref<string | null>(null);

const calculatorLink = computed(() => {
  const plan = props.plan;
  const query: Record<string, string> = {};
  if (props.pizzaStyle) query.style = props.pizzaStyle.key;
  if (plan) {
    query.count = String(plan.pizzaCount);
    query.tf = String(plan.doughGPerSqin);
    if (plan.form === "pan" && plan.lengthIn && plan.widthIn) {
      query.l = String(plan.lengthIn);
      query.w = String(plan.widthIn);
    }
    else if (plan.diameterIn) {
      query[crustSlug.value ? "diameter" : "d"] = String(plan.diameterIn);
    }
    if (crustSlug.value) query.crust = crustSlug.value;
    else if (plan.doughRecipe) query.recipe = plan.doughRecipe.slug;
  }
  else if (crustSlug.value) {
    const s = size.value;
    query.crust = crustSlug.value;
    if (s.pizzaCount) query.count = String(s.pizzaCount);
    if (props.pizzaStyle?.form === "pan" && s.lengthIn && s.widthIn) {
      query.l = String(s.lengthIn);
      query.w = String(s.widthIn);
    }
    else if (s.diameterIn) {
      query.diameter = String(s.diameterIn);
    }
  }
  return { path: `/g/${props.groupSlug}/pizza/dough`, query };
});

const sections = computed(() => new Set(props.plan?.dough.map(d => d.section) ?? []));

function fmt(value: number) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(/\.0$/, "");
}
</script>

<style scoped>
.pz-plan__empty {
  font-size: 13.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-plan__size {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 8px;
  align-items: center;
}

.pz-plan__headline {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
  margin-top: 16px;
}

.pz-plan__big {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.pz-plan__muted {
  font-size: 12.5px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.pz-plan__note {
  margin: 4px 0 0;
}

.pz-plan__links {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
}

.pz-plan__link {
  font-size: 13px;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  text-decoration: none;
}

.pz-plan__tables {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
  margin-top: 14px;
}

.pz-plan__table {
  align-self: start;
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

.pz-plan__table caption {
  padding-bottom: 4px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-align: left;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-plan__table th,
.pz-plan__table td {
  padding: 6px 4px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.pz-plan__table th[scope="row"] {
  font-weight: 500;
  text-align: left;
}

.pz-plan__table thead th {
  font-size: 11px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-plan__tag {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 5px;
  font-size: 11px;
  background: rgba(var(--v-theme-warning), 0.15);
}

.pz-plan__heading {
  margin: 18px 0 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.pz-plan__steps {
  display: grid;
  gap: 8px;
  margin: 0;
  padding-left: 20px;
  font-size: 14px;
  line-height: 1.5;
}

.pz-plan__steps strong {
  margin-right: 6px;
}
</style>
