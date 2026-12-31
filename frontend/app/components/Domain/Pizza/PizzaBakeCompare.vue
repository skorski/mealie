<template>
  <section class="compare" :aria-label="$t('pizza.bakes.compare')">
    <div class="compare__scroll">
      <table class="compare__table">
        <thead>
          <tr>
            <th scope="col" />
            <th v-for="bake in bakes" :key="bake.id" scope="col">
              <button type="button" class="compare__head" @click="emit('open', bake)">
                <span class="compare__date">{{ shortDate(bake.bakedAt) }}<span v-if="bake.isBest" class="compare__best"> ★</span></span>
                <span class="compare__name">{{ nameOf(bake) }}</span>
                <span class="compare__stars" :aria-label="$t('pizza.bakes.rated', { rating: bake.rating ?? 0 })">{{ stars(bake.rating) }}</span>
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.key">
            <th scope="row">
              {{ settingLabel(row.key) }}
            </th>
            <td v-for="(value, i) in row.values" :key="i">
              {{ valueText(row.key, value) }}
            </td>
          </tr>
          <tr v-if="!rows.length">
            <th scope="row" />
            <td :colspan="bakes.length" class="compare__same">
              {{ $t("pizza.bakes.same-settings") }}
            </td>
          </tr>
          <tr v-if="hasText">
            <th scope="row">
              {{ $t("pizza.bakes.experiment") }}
            </th>
            <td v-for="bake in bakes" :key="bake.id">
              {{ bake.experiment || "—" }}
            </td>
          </tr>
          <tr>
            <th scope="row">
              {{ $t("pizza.bakes.tags") }}
            </th>
            <td v-for="bake in bakes" :key="bake.id">
              {{ bake.tags.map(tagText).join(", ") || "—" }}
            </td>
          </tr>
          <tr v-for="tag in photoTags" :key="tag">
            <th scope="row">
              {{ $t(`pizza.bakes.photo-tag.${tag}`) }}
            </th>
            <td v-for="bake in bakes" :key="bake.id">
              <img v-if="firstPhoto(bake, tag)" :src="firstPhoto(bake, tag)!.url" :alt="$t(`pizza.bakes.photo-tag.${tag}`)" class="compare__photo">
              <span v-else class="compare__none">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useBakeFormat } from "~/composables/use-bakes";
import type { BakeLogOut } from "~/lib/api/types/baking";
import { compareRows, firstPhoto, photoTagsIn } from "~/lib/pizza/bake-compare";

const props = defineProps<{
  bakes: BakeLogOut[];
  nameOf: (bake: BakeLogOut) => string;
}>();

const emit = defineEmits<{ open: [bake: BakeLogOut] }>();

const { settingLabel, valueText, tagText, shortDate } = useBakeFormat();

const rows = computed(() => compareRows(props.bakes));
const photoTags = computed(() => photoTagsIn(props.bakes));
const hasText = computed(() => props.bakes.some(b => b.experiment));

function stars(rating: number | null) {
  return rating ? "★".repeat(rating) + "☆".repeat(5 - rating) : "☆☆☆☆☆";
}
</script>

<style scoped>
.compare {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
}

.compare__scroll {
  overflow-x: auto;
}

.compare__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.compare__table th,
.compare__table td {
  padding: 10px 14px;
  text-align: left;
  vertical-align: top;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.compare__table tbody tr:last-child > * {
  border-bottom: 0;
}

.compare__table tbody th {
  width: 1%;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.compare__head {
  display: grid;
  gap: 2px;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.compare__date {
  font-weight: 650;
}

.compare__best,
.compare__stars {
  color: rgb(var(--v-theme-warning));
}

.compare__name {
  font-size: 13px;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.compare__stars {
  font-size: 12px;
  letter-spacing: 1px;
}

.compare__photo {
  display: block;
  width: 100%;
  max-width: 180px;
  aspect-ratio: 1;
  object-fit: cover;
  border-radius: 10px;
}

.compare__same,
.compare__none {
  color: rgba(var(--v-theme-on-surface), 0.5);
}
</style>
