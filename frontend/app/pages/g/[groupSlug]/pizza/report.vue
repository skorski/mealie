<template>
  <v-container class="report" fluid>
    <header class="report__header">
      <div class="report__kicker">
        {{ $t("pizza.report.kicker") }}
      </div>
      <h1 class="report__title">
        {{ $t("pizza.report.title") }}
      </h1>
      <p class="report__dek">
        {{ $t("pizza.report.dek") }}
      </p>
      <p v-if="catalog" class="report__byline">
        {{ $t("pizza.report.byline", { sources: catalog.sources.length, crusts: catalog.crusts.length }) }}
      </p>
    </header>

    <nav class="report__nav" :aria-label="$t('pizza.report.kicker')">
      <a v-for="id in SECTIONS" :key="id" :href="`#${id}`">{{ $t(`pizza.report.${id}.title`) }}</a>
    </nav>

    <v-progress-linear v-if="!catalog" indeterminate height="2" class="my-6" />

    <template v-else>
      <section id="glance" class="report__section">
        <h2>{{ $t("pizza.report.glance.title") }}</h2>
        <p>{{ $t("pizza.report.glance.intro") }}</p>
        <div class="report__scroll">
          <table class="report__table">
            <thead>
              <tr>
                <th>{{ $t("pizza.report.glance.style") }}</th>
                <th v-for="lever in LEVERS" :key="lever" class="report__num">
                  {{ $t(`pizza.report.lever.${lever}.column`) }}
                </th>
                <th>{{ $t("pizza.report.glance.eats") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="family in families" :key="family.key" :class="{ report__dim: focus && focus !== family.key }" @click="pick(family.key)">
                <td :class="{ report__ref: family.reference }">
                  <span class="report__dot" :style="{ background: FAMILY_COLOR[family.key] }" />{{ nameOf(family.key) }}
                </td>
                <td v-for="lever in LEVERS" :key="lever" class="report__num">
                  {{ sweet(family, lever) }}
                </td>
                <td class="report__small">
                  {{ $t(`pizza.report.family.${family.key}.eats`) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section id="levers" class="report__section">
        <h2>{{ $t("pizza.report.levers.title") }}</h2>
        <p>{{ $t("pizza.report.levers.intro") }}</p>
        <p v-if="focus" class="report__focus" role="status">
          {{ $t("pizza.report.showing", { name: nameOf(focus) }) }}
          <button type="button" @click="focus = null">
            {{ $t("pizza.report.show-all") }}
          </button>
        </p>
        <div class="report__minis">
          <PizzaReportScatter
            v-for="pair in pairs"
            :key="pair.key"
            :title="$t(`pizza.report.pair.${pair.key}.title`)"
            :take="$t(`pizza.report.pair.${pair.key}.take`, temps)"
            :x-label="$t(`pizza.report.axis.${pair.x}`, temps)"
            :y-label="$t(`pizza.report.axis.${pair.y}`, temps)"
            :families="pair.data.families"
            :dots="pair.data.dots"
            :focus="focus"
            @pick="pick"
          />
        </div>
        <template v-for="lever in LEVERS" :key="lever">
          <h3>{{ $t(`pizza.report.lever.${lever}.title`) }}</h3>
          <p>{{ $t(`pizza.report.lever.${lever}.p1`, temps) }}</p>
          <p>{{ $t(`pizza.report.lever.${lever}.p2`, temps) }}</p>
          <div class="report__updown">
            <div><b>{{ $t("pizza.report.more") }}</b>{{ $t(`pizza.report.lever.${lever}.more`) }}</div>
            <div><b>{{ $t("pizza.report.less") }}</b>{{ $t(`pizza.report.lever.${lever}.less`) }}</div>
          </div>
        </template>
      </section>

      <section id="moves" class="report__section">
        <h2>{{ $t("pizza.report.moves.title") }}</h2>
        <p>{{ $t("pizza.report.moves.intro") }}</p>
        <ul class="report__moves">
          <li v-for="move in MOVES" :key="move">
            <span class="report__path">{{ $t(`pizza.report.move.${move}.from`) }}<span>→</span>{{ $t(`pizza.report.move.${move}.to`) }}</span>
            <span>{{ $t(`pizza.report.move.${move}.text`, temps) }}</span>
          </li>
        </ul>
      </section>

      <section id="tool" class="report__section">
        <h2>{{ $t("pizza.report.tool.title") }}</h2>
        <p>{{ $t("pizza.report.tool.intro") }}</p>
        <PizzaReportTool :families="catalog.families" :name-of="nameOf" />
      </section>

      <section id="styles" class="report__section">
        <h2>{{ $t("pizza.report.styles.title") }}</h2>
        <div class="report__profiles">
          <article v-for="family in families" :key="family.key" class="report__profile" :style="{ '--c': FAMILY_COLOR[family.key] }">
            <h4 :class="{ report__ref: family.reference }">
              {{ nameOf(family.key) }}
            </h4>
            <div class="report__profile-num">
              {{ $t("pizza.report.profile-numbers", { water: sweet(family, "water"), fat: sweet(family, "fat"), tf: sweet(family, "tf"), temp: sweet(family, "temp") }) }}
            </div>
            <p>{{ $t(`pizza.report.family.${family.key}.profile`) }}</p>
          </article>
        </div>
      </section>
    </template>
  </v-container>
</template>

<script setup lang="ts">
import PizzaReportScatter from "~/components/Domain/Pizza/PizzaReportScatter.vue";
import PizzaReportTool from "~/components/Domain/Pizza/PizzaReportTool.vue";
import { useCrustCatalog } from "~/composables/use-bakes";
import { useYeastSettings } from "~/composables/use-yeast-settings";
import { formatParam, formatRange } from "~/lib/pizza/crusts";
import type { CrustFamilyOut } from "~/lib/api/types/pizza";
import { FAMILY_COLOR, leverRange, leverSweetText, orderedFamilies, scatterData, sweetText, type Lever, type SourceAxis } from "~/lib/pizza/report";

definePageMeta({
  middleware: ["auth", "group-only"],
});

const SECTIONS = ["glance", "levers", "moves", "tool", "styles"];
const LEVERS: Lever[] = ["water", "fat", "tf", "temp", "time"];
const MOVES = ["ny-tavern", "tavern-st-louis", "ny-sicilian", "sicilian-detroit", "detroit-roman", "pan-deep-dish", "neapolitan-ny"];
const PAIRS: { key: string; x: SourceAxis; y: SourceAxis }[] = [
  { key: "water-tf", x: "water", y: "tf" },
  { key: "water-fat", x: "water", y: "fat" },
  { key: "tf-time", x: "tf", y: "bakeMin" },
  { key: "temp-time", x: "bakeF", y: "bakeMin" },
];

const i18n = useI18n();
const { catalog, load } = useCrustCatalog();
const { tempUnit } = useYeastSettings();

useSeoMeta({ title: i18n.t("pizza.report.page-title") });

const focus = ref<string | null>(null);

/** The oven temperatures the report's text names, in the baker's unit. */
const temps = computed(() => {
  const t = (f: number) => formatParam("bake_temp_f", f, tempUnit.value);
  return {
    unit: `°${tempUnit.value}`,
    t425: t(425),
    t500: t(500),
    t800: t(800),
    t500to550: formatRange("bake_temp_f", 500, 550, tempUnit.value),
  };
});
const families = computed(() => orderedFamilies(catalog.value?.families ?? []));

const nameOf = (key: string) => i18n.t(`pizza.report.family.${key}.name`);
const shortName = (key: string) => i18n.t(`pizza.report.family.${key}.short`);

const pairs = computed(() => PAIRS.map(pair => ({
  ...pair,
  data: scatterData(families.value, catalog.value?.sources ?? [], pair, { nameOf: shortName, temp: tempUnit.value }),
})));

function sweet(family: CrustFamilyOut, lever: Lever) {
  const range = leverRange(family, lever);
  return lever === "temp" ? leverSweetText(lever, range, tempUnit.value) : sweetText(range);
}

function pick(key: string) {
  focus.value = focus.value === key ? null : key;
}

onMounted(load);
</script>

<style scoped>
.report {
  --report-serif: "Iowan Old Style", "Charter", "Source Serif 4", "Source Serif Pro", Georgia, serif;

  max-width: 1000px;
  padding: 32px 24px 80px;
  font-size: 16px;
  line-height: 1.65;
}

.report__header {
  padding-bottom: 24px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.1);
}

.report__kicker {
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.report__title {
  margin: 8px 0 12px;
  font-family: var(--report-serif);
  font-size: 44px;
  font-weight: 600;
  line-height: 1.08;
  letter-spacing: -0.02em;
}

.report__dek {
  max-width: 760px;
  margin: 0;
  font-family: var(--report-serif);
  font-size: 20px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.78);
}

.report__byline,
.report__small,
.report__profile-num {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.report__byline {
  margin: 14px 0 0;
}

.report__nav {
  position: sticky;
  top: 64px;
  z-index: 3;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 18px;
  padding: 10px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  background: rgb(var(--v-theme-background));
  font-size: 13.5px;
}

.report__nav a {
  color: rgba(var(--v-theme-on-surface), 0.62);
  text-decoration: none;
}

.report__nav a:hover {
  color: rgb(var(--v-theme-on-surface));
}

.report__section {
  margin-top: 56px;
  scroll-margin-top: 120px;
}

.report__section h2 {
  margin: 0 0 10px;
  font-family: var(--report-serif);
  font-size: 30px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.report__section h3 {
  margin: 34px 0 6px;
  font-family: var(--report-serif);
  font-size: 21px;
  font-weight: 600;
}

.report__section p {
  max-width: 720px;
}

.report__scroll {
  overflow-x: auto;
}

.report__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.report__table th,
.report__table td {
  padding: 8px 10px;
  text-align: left;
  vertical-align: top;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.report__table th {
  border-bottom-color: rgba(var(--v-theme-on-surface), 0.7);
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.report__table tbody tr {
  cursor: pointer;
  transition: opacity 0.2s;
}

.report__table .report__num {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.report__table td:first-child {
  white-space: nowrap;
}

.report__dim {
  opacity: 0.35;
}

.report__dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 7px;
  border-radius: 50%;
  vertical-align: 1px;
}

.report__ref {
  font-style: italic;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.report__focus {
  font-size: 14px;
}

.report__focus button {
  margin-left: 6px;
  padding: 0;
  border: 0;
  background: none;
  color: rgb(var(--v-theme-primary));
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.report__minis {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px 22px;
  margin-top: 18px;
}

.report__updown {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  max-width: 720px;
  margin-top: 12px;
}

.report__updown div {
  padding: 10px 12px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  font-size: 14px;
}

.report__updown b {
  display: block;
  margin-bottom: 2px;
  font-size: 12px;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.report__moves {
  max-width: 860px;
  margin: 10px 0 0;
  padding: 0;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  list-style: none;
}

.report__moves li {
  display: grid;
  grid-template-columns: 290px 1fr;
  gap: 16px;
  padding: 11px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  font-size: 15px;
}

.report__path {
  font-family: var(--report-serif);
  font-size: 17px;
  font-weight: 600;
}

.report__path span {
  padding: 0 6px;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.report__profiles {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 14px;
  margin-top: 14px;
}

.report__profile {
  padding: 14px 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-top: 3px solid var(--c);
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
}

.report__profile h4 {
  margin: 0;
  font-family: var(--report-serif);
  font-size: 19px;
  font-weight: 600;
}

.report__profile-num {
  margin: 4px 0 8px;
  font-variant-numeric: tabular-nums;
}

.report__profile p {
  margin: 0;
  font-size: 14px;
}

@media (max-width: 860px) {
  .report__minis,
  .report__updown,
  .report__moves li {
    grid-template-columns: 1fr;
  }

  .report__moves li {
    gap: 2px;
  }

  .report__title {
    font-size: 34px;
  }
}
</style>
