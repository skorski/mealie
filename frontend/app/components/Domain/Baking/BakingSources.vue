<template>
  <div class="sources">
    <div v-for="source in sources" :key="source.key" class="source">
      <div class="source__head">
        <div>
          <div class="source__name">
            {{ source.name }}
          </div>
          <div class="source__mode">
            {{ $t(`baking.source-mode-${source.mode}`) }}
          </div>
        </div>
        <v-btn
          :href="source.homeUrl"
          target="_blank"
          rel="noopener noreferrer"
          variant="tonal"
          size="small"
          rounded="lg"
          :append-icon="$globals.icons.openInNew"
        >
          {{ $t("baking.open-site") }}
        </v-btn>
      </div>
      <p class="source__note">
        {{ source.mode === "browser_capture" ? $t("baking.capture-help") : $t("baking.single-url-help") }}
      </p>

      <v-text-field
        v-model="forms[source.key]!.url"
        :label="source.mode === 'browser_capture' ? $t('baking.recipe-link-optional') : $t('baking.recipe-link')"
        :placeholder="`https://${source.domains[0]}/…`"
        density="compact"
        variant="outlined"
        hide-details="auto"
        type="url"
        class="mb-2"
      />
      <v-textarea
        v-if="source.mode === 'browser_capture' || forms[source.key]!.paste"
        v-model="forms[source.key]!.text"
        :label="$t('baking.paste-label')"
        :placeholder="$t('baking.paste-placeholder')"
        density="compact"
        variant="outlined"
        rows="4"
        auto-grow
        max-rows="10"
        hide-details
        class="mb-2"
      />
      <div class="source__actions">
        <v-btn
          v-if="source.mode === 'single_url' && !forms[source.key]!.paste"
          variant="text"
          size="small"
          rounded="lg"
          :prepend-icon="$globals.icons.contentPaste"
          @click="forms[source.key]!.paste = true"
        >
          {{ $t("baking.paste-instead") }}
        </v-btn>
        <v-spacer />
        <v-btn
          color="primary"
          variant="flat"
          rounded="lg"
          :loading="forms[source.key]!.busy"
          :disabled="!canImport(source)"
          :prepend-icon="$globals.icons.import"
          @click="run(source)"
        >
          {{ $t("baking.import") }}
        </v-btn>
      </div>

      <v-alert
        v-if="forms[source.key]!.error"
        type="warning"
        variant="tonal"
        density="compact"
        class="mt-3"
        :text="forms[source.key]!.error ?? ''"
      />
      <v-alert
        v-if="forms[source.key]!.done"
        type="success"
        variant="tonal"
        density="compact"
        class="mt-3"
      >
        <div>{{ forms[source.key]!.done!.status === "ready" ? $t("baking.import-ready") : $t("baking.import-review") }}</div>
        <div class="source__links">
          <NuxtLink :to="`/g/${groupSlug}/bread/${forms[source.key]!.done!.slug}`">
            {{ $t("baking.open-workbench") }}
          </NuxtLink>
          <NuxtLink :to="`/g/${groupSlug}/r/${forms[source.key]!.done!.slug}`">
            {{ $t("baking.open-recipe") }}
          </NuxtLink>
        </div>
      </v-alert>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { BakingImportOut, BakingSourceOut } from "~/lib/api/types/baking";

defineProps<{
  groupSlug: string;
}>();

const emit = defineEmits<{
  (e: "imported", result: BakingImportOut): void;
}>();

const i18n = useI18n();
const api = useUserApi();

interface SourceForm {
  url: string;
  text: string;
  paste: boolean;
  busy: boolean;
  error: string | null;
  done: BakingImportOut | null;
}

const sources = ref<BakingSourceOut[]>([]);
const forms = reactive<Record<string, SourceForm>>({});

onMounted(async () => {
  const { data } = await api.baking.getSources();
  for (const s of data ?? []) {
    forms[s.key] = { url: "", text: "", paste: false, busy: false, error: null, done: null };
  }
  sources.value = data ?? [];
});

function canImport(source: BakingSourceOut) {
  const form = forms[source.key]!;
  if (source.mode === "browser_capture") {
    return !!form.text.trim();
  }
  return !!form.url.trim() || !!form.text.trim();
}

async function run(source: BakingSourceOut) {
  const form = forms[source.key]!;
  form.busy = true;
  form.error = null;
  form.done = null;
  const { data, error } = await api.baking.importFromSource(source.key, {
    url: form.url.trim() || null,
    text: form.text.trim() || null,
  });
  form.busy = false;
  if (data) {
    form.done = data;
    form.text = "";
    form.url = "";
    emit("imported", data);
    return;
  }
  const detail = (error as { response?: { data?: { detail?: { message?: string } } } } | null)?.response?.data?.detail;
  form.error = detail?.message ?? i18n.t("baking.import-failed");
}
</script>

<style scoped>
.sources {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px;
}

.source {
  padding: 16px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
}

.source__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.source__name {
  font-size: 15px;
  font-weight: 600;
}

.source__mode {
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.source__note {
  margin: 8px 0 12px;
  font-size: 13px;
  line-height: 1.5;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.source__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.source__links {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  margin-top: 4px;
  font-weight: 600;
  white-space: nowrap;
}
</style>
