<template>
  <v-card class="bake-detail" rounded="xl">
    <header class="bake-detail__head">
      <div>
        <div class="bake-detail__when">
          {{ dayText(bake.bakedAt) }} · {{ timeText(bake.bakedAt) }}
          <span v-if="bake.userName"> · {{ bake.userName }}</span>
        </div>
        <h2 class="bake-detail__name">
          <span v-if="bake.isBest" class="bake-detail__best" :aria-label="$t('pizza.bakes.best')">★</span>
          {{ name || $t("pizza.bakes.a-bake") }}
        </h2>
        <div v-if="batchName" class="bake-detail__batch">
          {{ $t("pizza.bakes.from-batch", { name: batchName }) }}
        </div>
      </div>
      <v-btn icon variant="text" size="small" :aria-label="$t('general.close')" @click="emit('close')">
        <v-icon :icon="$globals.icons.close" />
      </v-btn>
    </header>

    <dl class="bake-detail__settings">
      <dt>{{ $t("pizza.bakes.setting.oven") }}</dt>
      <dd>
        <BakeStepEditor editable :label="$t('pizza.bakes.adjust-oven')" :title="$t('pizza.bakes.setting.oven')" :fields="ovenFields" @apply="applyOven">
          {{ ovenText }}
        </BakeStepEditor>
      </dd>
      <dt>{{ $t("pizza.bakes.setting.surface") }}</dt>
      <dd>
        <PizzaBakeTextEdit
          :label="$t('pizza.bakes.setting.surface')"
          :title="$t('pizza.bakes.setting.surface')"
          :value="bake.surface"
          :options="surfaces"
          @apply="save({ surface: $event })"
        >
          {{ bake.surface ? valueText("surface", bake.surface) : $t("pizza.bakes.add") }}
        </PizzaBakeTextEdit>
        <span class="bake-detail__sep">·</span>
        <PizzaBakeTextEdit :label="$t('pizza.bakes.setting.rack')" :title="$t('pizza.bakes.setting.rack')" :value="bake.rack" @apply="save({ rack: $event })">
          {{ bake.rack ? $t("pizza.bakes.rack-text", { rack: bake.rack }) : $t("pizza.bakes.add-rack") }}
        </PizzaBakeTextEdit>
      </dd>
      <template v-for="group in numberGroups" :key="group.key">
        <dt>{{ group.title }}</dt>
        <dd>
          <BakeStepEditor
            editable
            :label="group.title"
            :title="group.title"
            :fields="group.fields"
            @apply="applyGroup(group.key, $event)"
          >
            {{ group.text }}
          </BakeStepEditor>
        </dd>
      </template>
      <dt>{{ $t("pizza.bakes.experiment") }}</dt>
      <dd>
        <PizzaBakeTextEdit
          :label="$t('pizza.bakes.experiment')"
          :title="$t('pizza.bakes.experiment')"
          :value="bake.experiment"
          @apply="save({ experiment: $event })"
        >
          {{ bake.experiment || $t("pizza.bakes.add") }}
        </PizzaBakeTextEdit>
      </dd>
    </dl>

    <section class="bake-detail__section">
      <h3>{{ $t("pizza.bakes.how-it-came-out") }}</h3>
      <v-rating
        :model-value="bake.rating ?? 0"
        density="compact"
        color="warning"
        active-color="warning"
        :aria-label="$t('pizza.rating')"
        @update:model-value="save({ rating: Number($event) || null })"
      />
      <PizzaBakeTags :model-value="bake.tags" @update:model-value="save({ tags: $event })" />
      <v-textarea
        v-model="notes"
        :label="$t('pizza.notes')"
        variant="outlined"
        density="compact"
        rows="2"
        auto-grow
        hide-details
        @blur="saveNotes"
      />
    </section>

    <section class="bake-detail__section">
      <h3>{{ $t("pizza.bakes.photos") }}</h3>
      <PizzaBakePhotos :photos="photoItems" :busy="uploading" @add="upload" @remove="removePhoto" />
    </section>

    <PizzaBakeDetailActions
      :bake="bake"
      :can-star="canStar"
      @changed="emit('changed', $event)"
      @deleted="emit('deleted', $event)"
      @try="emit('try', bake)"
    />
  </v-card>
</template>

<script setup lang="ts">
import PizzaBakeDetailActions from "~/components/Domain/Pizza/PizzaBakeDetailActions.vue";
import PizzaBakePhotos from "~/components/Domain/Pizza/PizzaBakePhotos.vue";
import PizzaBakeTags from "~/components/Domain/Pizza/PizzaBakeTags.vue";
import PizzaBakeTextEdit from "~/components/Domain/Pizza/PizzaBakeTextEdit.vue";
import BakeStepEditor, { type EditorField } from "~/components/Domain/Baking/BakeStepEditor.vue";
import type { PhotoItem } from "~/components/Domain/Pizza/PizzaBakePhotos.vue";
import { useUserApi } from "~/composables/api";
import { useBakeFormat } from "~/composables/use-bakes";
import type { BakeLogOut, BakeLogUpdate, BakePhotoTag } from "~/lib/api/types/baking";
import { updateBody } from "~/lib/pizza/bake-compare";

const props = defineProps<{
  bake: BakeLogOut;
  name: string;
  batchName?: string | null;
  canStar: boolean;
}>();

const emit = defineEmits<{
  changed: [bake: BakeLogOut];
  deleted: [id: string];
  try: [bake: BakeLogOut];
  close: [];
}>();

const i18n = useI18n();
const api = useUserApi();
const { toUnit, fromUnit, tempUnit, valueText, settingLabel, unitOf, surfaces, dayText, timeText } = useBakeFormat();

const notes = ref(props.bake.notes ?? "");
const uploading = ref(false);
watch(() => props.bake.notes, (value) => { notes.value = value ?? ""; });

async function save(patch: BakeLogUpdate) {
  const { data } = await api.bakes.update(props.bake.id, updateBody(props.bake, patch));
  if (data) emit("changed", data);
}

function saveNotes() {
  const value = notes.value.trim() || null;
  if (value !== props.bake.notes) save({ notes: value });
}

const ovenText = computed(() => {
  const b = props.bake;
  const parts = [
    b.ovenTempF !== null ? valueText("ovenTempF", b.ovenTempF) : null,
    b.bakeMinutes !== null ? i18n.t("pizza.bakes.bake-text", { minutes: b.bakeMinutes }) : null,
    b.preheatMinutes !== null ? i18n.t("pizza.bakes.preheat-text", { minutes: b.preheatMinutes }) : null,
  ].filter(Boolean);
  return parts.join(" · ") || i18n.t("pizza.bakes.add");
});

const ovenFields = computed<EditorField[]>(() => [
  { key: "ovenTemp", label: settingLabel("ovenTempF"), value: props.bake.ovenTempF === null ? null : toUnit(props.bake.ovenTempF), suffix: `°${tempUnit.value}`, min: 0 },
  { key: "bakeMinutes", label: settingLabel("bakeMinutes"), value: props.bake.bakeMinutes, suffix: "min", min: 0 },
  { key: "preheatMinutes", label: settingLabel("preheatMinutes"), value: props.bake.preheatMinutes, suffix: "min", min: 0 },
]);

function applyOven(values: Record<string, number | null>) {
  const temp = values.ovenTemp ?? null;
  save({
    ovenTempF: temp === null ? null : fromUnit(temp),
    bakeMinutes: values.bakeMinutes ?? null,
    preheatMinutes: values.preheatMinutes ?? null,
  });
}

type GroupKey = "process" | "formula";

const numberGroups = computed(() => (["process", "formula"] as GroupKey[]).flatMap((key) => {
  const entries = Object.entries(props.bake[key] ?? {}).filter((e): e is [string, number] => typeof e[1] === "number");
  if (!entries.length) return [];
  const settings = entries.map(([k, value]) => ({ key: `${key}:${k}`, value }));
  return [{
    key,
    title: i18n.t(`pizza.bakes.${key}`),
    text: settings.map(s => `${settingLabel(s.key)} ${valueText(s.key, s.value)}`).join(" · "),
    fields: entries.map(([k, value]) => ({ key: k, label: settingLabel(`${key}:${k}`), value, suffix: unitOf(`${key}:${k}`).trim() || undefined, min: 0 })),
  }];
}));

function applyGroup(key: GroupKey, values: Record<string, number | null>) {
  const merged = { ...(props.bake[key] ?? {}), ...values };
  const next = Object.fromEntries(Object.entries(merged).filter((e): e is [string, number | string] => e[1] !== null));
  save({ [key]: next });
}

const photoItems = computed<PhotoItem[]>(() => props.bake.photos.map(p => ({ key: p.id, url: p.url, tag: p.tag })));

async function upload(files: File[], tag: BakePhotoTag) {
  uploading.value = true;
  for (const file of files) await api.bakes.uploadPhoto(props.bake.id, file, tag);
  uploading.value = false;
  await refresh();
}

async function removePhoto(photoId: string) {
  await api.bakes.deletePhoto(props.bake.id, photoId);
  await refresh();
}

async function refresh() {
  const { data } = await api.bakes.get(props.bake.id);
  if (data) emit("changed", data);
}
</script>

<style scoped>
.bake-detail {
  padding: 20px 22px 16px;
}

.bake-detail__head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.bake-detail__when,
.bake-detail__batch {
  font-size: 13px;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.bake-detail__name {
  margin: 2px 0 0;
  font-size: 21px;
  font-weight: 650;
  letter-spacing: -0.015em;
}

.bake-detail__best {
  color: rgb(var(--v-theme-warning));
}

.bake-detail__settings {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 8px 18px;
  margin: 0 0 6px;
  padding: 14px 0;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  font-size: 15px;
}

.bake-detail__settings dt {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  line-height: 22px;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.bake-detail__settings dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
}

.bake-detail__sep {
  padding: 0 6px;
  color: rgba(var(--v-theme-on-surface), 0.4);
}

.bake-detail__section {
  display: grid;
  gap: 10px;
  padding: 14px 0 4px;
}

.bake-detail__section h3 {
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.5);
}
</style>
