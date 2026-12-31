<template>
  <v-dialog v-model="open" max-width="620" :fullscreen="xs" scrollable>
    <v-card class="recorder" :rounded="xs ? 0 : 'xl'">
      <header class="recorder__head">
        <div>
          <div class="recorder__overline">
            {{ from ? $t("pizza.bakes.try-a-change") : $t("pizza.bakes.log-a-bake") }}
          </div>
          <h2 class="recorder__title">
            {{ subjectName || $t("pizza.bakes.what-was-baked") }}
          </h2>
        </div>
        <v-btn icon variant="text" size="small" :aria-label="$t('general.close')" @click="open = false">
          <v-icon :icon="$globals.icons.close" />
        </v-btn>
      </header>

      <v-card-text class="recorder__body">
        <p v-if="from" class="recorder__note">
          {{ $t("pizza.bakes.change-from", { date: shortDate(from.bakedAt) }) }}
        </p>
        <p v-else-if="startedFrom" class="recorder__note">
          {{ startedFrom === 'best' ? $t("pizza.bakes.started-from-best") : $t("pizza.bakes.last-used", { date: shortDate(summary!.last!.bakedAt) }) }}
          <button v-if="canStartFromBest" type="button" class="recorder__link" @click="prefill(summary!.best!, 'best')">
            {{ $t("pizza.bakes.start-from-best") }}
          </button>
        </p>

        <v-text-field
          v-if="from"
          v-model="draft.experiment"
          :label="$t('pizza.bakes.what-are-you-changing')"
          :placeholder="$t('pizza.bakes.experiment-placeholder')"
          variant="outlined"
          density="comfortable"
          autofocus
        />

        <div class="recorder__grid">
          <v-select
            v-if="!subject"
            v-model="draft.recipeId"
            :items="crustItems"
            :label="$t('pizza.bakes.what-was-baked')"
            variant="outlined"
            density="comfortable"
            class="recorder__wide"
          />
          <v-select
            v-if="batches.length"
            v-model="draft.batchId"
            :items="batchItems"
            :label="$t('pizza.bakes.batch')"
            variant="outlined"
            density="comfortable"
            clearable
            class="recorder__wide"
          />
          <BaseNumberInput
            v-model="ovenTemp"
            :label="$t('pizza.bakes.setting.oven')"
            :suffix="`°${tempUnit}`"
            :min="0"
            hide-controls
            variant="outlined"
            density="comfortable"
          />
          <BaseNumberInput
            v-model="draft.bakeMinutes"
            :label="$t('pizza.bakes.setting.bake')"
            suffix="min"
            :min="0"
            hide-controls
            variant="outlined"
            density="comfortable"
          />
          <v-select
            v-model="draft.surface"
            :items="surfaces"
            :label="$t('pizza.bakes.setting.surface')"
            variant="outlined"
            density="comfortable"
            clearable
          />
          <v-text-field v-model="draft.rack" :label="$t('pizza.bakes.setting.rack')" :placeholder="$t('pizza.bakes.rack-placeholder')" variant="outlined" density="comfortable" />
          <BaseNumberInput
            v-model="draft.preheatMinutes"
            :label="$t('pizza.bakes.setting.preheat')"
            suffix="min"
            :min="0"
            hide-controls
            variant="outlined"
            density="comfortable"
          />
          <BaseNumberInput
            v-for="field in processFields"
            :key="field.key"
            :model-value="field.value"
            :label="field.label"
            :suffix="field.suffix"
            :min="0"
            hide-controls
            variant="outlined"
            density="comfortable"
            @update:model-value="setProcess(field.key, $event)"
          />
        </div>

        <v-text-field
          v-if="!from"
          v-model="draft.experiment"
          :label="$t('pizza.bakes.experiment')"
          :placeholder="$t('pizza.bakes.experiment-placeholder')"
          variant="outlined"
          density="comfortable"
        />

        <div class="recorder__section">
          <span class="recorder__label">{{ $t("pizza.bakes.how-it-came-out") }}</span>
          <v-rating v-model="rating" density="compact" color="warning" active-color="warning" :aria-label="$t('pizza.rating')" />
        </div>
        <PizzaBakeTags v-model="tags" />
        <v-textarea
          v-model="draft.notes"
          :label="$t('pizza.notes')"
          variant="outlined"
          density="comfortable"
          rows="2"
          auto-grow
          hide-details
        />

        <div class="recorder__section recorder__section--photos">
          <span class="recorder__label">{{ $t("pizza.bakes.photos") }}</span>
          <PizzaBakePhotos :photos="pendingItems" @add="addPending" @remove="removePending" />
        </div>
      </v-card-text>

      <v-card-actions class="recorder__actions">
        <v-spacer />
        <v-btn variant="text" rounded="lg" @click="open = false">
          {{ $t("general.cancel") }}
        </v-btn>
        <v-btn
          color="primary"
          variant="flat"
          rounded="lg"
          :loading="saving"
          :disabled="!canSave"
          @click="save"
        >
          {{ $t("pizza.bakes.save-bake") }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import PizzaBakePhotos from "~/components/Domain/Pizza/PizzaBakePhotos.vue";
import PizzaBakeTags from "~/components/Domain/Pizza/PizzaBakeTags.vue";
import { useDisplay } from "vuetify";
import type { PhotoItem } from "~/components/Domain/Pizza/PizzaBakePhotos.vue";
import { useUserApi } from "~/composables/api";
import { alert } from "~/composables/use-toast";
import { fetchBatches, useBakeFormat, useCrustCatalog } from "~/composables/use-bakes";
import type { BakeLogCreate, BakeLogOut, BakePhotoTag, BakeSummaryOut, DoughBatchOut } from "~/lib/api/types/baking";
import { startFrom } from "~/lib/pizza/bake-compare";

/** A fixed thing being baked, such as a saved pizza build. */
export interface RecorderSubject {
  recipeId: string | null;
  pizzaBuildId?: string | null;
  name: string;
}

const props = defineProps<{
  subject?: RecorderSubject | null;
  /** Try a change: the new bake starts from this one. */
  from?: BakeLogOut | null;
}>();

const emit = defineEmits<{ saved: [bake: BakeLogOut] }>();

const open = defineModel<boolean>({ default: false });

const api = useUserApi();
const i18n = useI18n();
const { xs } = useDisplay();
const { tempUnit, toUnit, fromUnit, settingLabel, unitOf, surfaces, shortDate } = useBakeFormat();
const { catalog, load: loadCatalog } = useCrustCatalog();

const draft = ref<BakeLogCreate>({ tags: [] });
const summary = ref<BakeSummaryOut | null>(null);
const startedFrom = ref<"last" | "best" | null>(null);
const batches = ref<DoughBatchOut[]>([]);
const pending = ref<{ file: File; url: string; tag: BakePhotoTag }[]>([]);
const saving = ref(false);

const crustItems = computed(() => (catalog.value?.crusts ?? []).map(c => ({ value: c.recipeId, title: c.name })));
const subjectName = computed(() => props.subject?.name ?? crustItems.value.find(c => c.value === draft.value.recipeId)?.title ?? "");
const batchItems = computed(() => batches.value.map(b => ({ value: b.id, title: b.createdAt ? `${b.name} · ${shortDate(b.createdAt)}` : b.name })));
const canStartFromBest = computed(() => !!summary.value?.best && startedFrom.value !== "best" && summary.value.best.id !== summary.value.last?.id);
const canSave = computed(() => !!(draft.value.recipeId || draft.value.pizzaBuildId));
const pendingItems = computed<PhotoItem[]>(() => pending.value.map((p, i) => ({ key: String(i), url: p.url, tag: p.tag })));

const ovenTemp = computed({
  get: () => (draft.value.ovenTempF == null ? null : toUnit(draft.value.ovenTempF)),
  set: (value: number | null) => { draft.value.ovenTempF = value === null ? null : fromUnit(value); },
});

const rating = computed({
  get: () => draft.value.rating ?? 0,
  set: (value: number | string) => { draft.value.rating = Number(value) || null; },
});

const tags = computed({
  get: () => draft.value.tags ?? [],
  set: (value: string[]) => { draft.value.tags = value; },
});

const processFields = computed(() => Object.entries(draft.value.process ?? {})
  .filter((e): e is [string, number] => typeof e[1] === "number")
  .map(([key, value]) => ({ key, value, label: settingLabel(`process:${key}`), suffix: unitOf(key).trim() || undefined })));

function setProcess(key: string, value: number | null) {
  draft.value.process = { ...(draft.value.process ?? {}), [key]: value ?? 0 };
}

function prefill(bake: BakeLogOut | null, source: "last" | "best" | null) {
  const keep = { recipeId: draft.value.recipeId, pizzaBuildId: draft.value.pizzaBuildId };
  draft.value = { ...startFrom(bake), ...keep, experiment: null, notes: null, rating: null };
  startedFrom.value = bake ? source : null;
}

async function loadSubject(recipeId: string | null | undefined) {
  const pizzaBuildId = props.subject?.pizzaBuildId;
  batches.value = recipeId ? await fetchBatches(recipeId) : [];
  if (!recipeId && !pizzaBuildId) return;
  const { data } = await api.bakes.summary(pizzaBuildId ? { pizzaBuildId } : { recipeId });
  summary.value = data ?? null;
  if (!props.from) prefill(data?.last ?? null, "last");
}

async function reset() {
  pending.value = [];
  summary.value = null;
  startedFrom.value = null;
  loadCatalog();
  if (props.from) {
    draft.value = { ...startFrom(props.from), basedOnId: props.from.id };
  }
  else {
    draft.value = { tags: [], recipeId: props.subject?.recipeId ?? null, pizzaBuildId: props.subject?.pizzaBuildId ?? null };
  }
  await loadSubject(draft.value.recipeId);
}

watch(open, (isOpen) => { if (isOpen) reset(); });
watch(() => draft.value.recipeId, (id, old) => {
  if (open.value && !props.subject && !props.from && old !== undefined && id !== old) loadSubject(id);
});

function addPending(files: File[], tag: BakePhotoTag) {
  pending.value = [...pending.value, ...files.map(file => ({ file, url: URL.createObjectURL(file), tag }))];
}

function removePending(key: string) {
  pending.value = pending.value.filter((_, i) => String(i) !== key);
}

async function save() {
  saving.value = true;
  const title = props.subject?.name ?? subjectName.value;
  const { data } = await api.bakes.create({ ...draft.value, title: title || null, bakedAt: new Date().toISOString() });
  if (data) {
    for (const photo of pending.value) await api.bakes.uploadPhoto(data.id, photo.file, photo.tag);
    const fresh = pending.value.length ? (await api.bakes.get(data.id)).data : data;
    emit("saved", fresh ?? data);
    open.value = false;
  }
  else {
    alert.error(i18n.t("pizza.bakes.save-failed"));
  }
  saving.value = false;
}
</script>

<style scoped>
.recorder__head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 22px 6px;
}

.recorder__overline,
.recorder__label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.recorder__title {
  margin: 2px 0 0;
  font-size: 21px;
  font-weight: 650;
  letter-spacing: -0.015em;
}

.recorder__body {
  display: grid;
  gap: 12px;
  padding: 10px 22px 8px !important;
}

.recorder__note {
  margin: 0;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.recorder__link {
  margin-left: 8px;
  padding: 0;
  border: 0;
  background: none;
  color: rgb(var(--v-theme-primary));
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.recorder__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 0 12px;
}

.recorder__wide {
  grid-column: 1 / -1;
}

.recorder__section {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 14px;
}

.recorder__section--photos {
  display: grid;
}

.recorder__actions {
  padding: 8px 18px 16px;
}
</style>
