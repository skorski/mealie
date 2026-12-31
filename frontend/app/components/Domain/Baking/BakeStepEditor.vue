<template>
  <span v-if="!editable" class="phrase">
    <slot />
  </span>
  <v-menu
    v-else
    v-model="open"
    :close-on-content-click="false"
    location="bottom start"
    :offset="6"
    @after-enter="focusFirst"
  >
    <template #activator="{ props: activator }">
      <button
        ref="trigger"
        v-bind="activator"
        type="button"
        class="phrase phrase--edit"
        :aria-label="label"
        aria-haspopup="dialog"
        :aria-expanded="open"
      >
        <slot />
      </button>
    </template>
    <v-card
      ref="card"
      role="dialog"
      :aria-label="label"
      rounded="lg"
      elevation="0"
      class="editor"
    >
      <form class="editor__form" @submit.prevent="apply">
        <div class="editor__title">
          {{ title }}
        </div>
        <div class="editor__fields">
          <BaseNumberInput
            v-for="field in fields"
            :key="field.key"
            v-model="draft[field.key]"
            :min="field.min ?? -Infinity"
            hide-controls
            :suffix="field.suffix"
            :label="field.label"
            :disabled="field.disabled"
            density="compact"
            variant="underlined"
            color="primary"
            hide-details
            class="editor__field"
          />
        </div>
        <p v-for="note in notes" :key="note" class="editor__note">
          {{ note }}
        </p>
        <div class="editor__actions">
          <v-btn variant="text" size="small" rounded="lg" @click="cancel">
            {{ $t("general.cancel") }}
          </v-btn>
          <v-btn type="submit" color="primary" variant="flat" size="small" rounded="lg">
            {{ $t("baking.timeline.apply") }}
          </v-btn>
        </div>
      </form>
    </v-card>
  </v-menu>
</template>

<script setup lang="ts">
/** A number to change in the editor. Disabled fields show their value but stay as they are. */
export interface EditorField {
  key: string;
  label: string;
  value: number | null;
  suffix?: string;
  min?: number;
  disabled?: boolean;
}

const props = defineProps<{
  /** False shows the phrase as plain text. */
  editable: boolean;
  /** The accessible name of the phrase, such as "Adjust Bulk Fermentation". */
  label: string;
  title: string;
  fields: EditorField[];
  notes?: string[];
}>();

const emit = defineEmits<{
  apply: [values: Record<string, number | null>];
}>();

const open = ref(false);
const trigger = ref<HTMLButtonElement | null>(null);
const draft = ref<Record<string, number | null>>({});

const card = ref<{ $el: HTMLElement } | null>(null);

// The menu takes focus as it opens, so move it to the first field it can change once it has.
function focusFirst() {
  const input = card.value?.$el.querySelector<HTMLInputElement>("input:not([disabled])");
  input?.focus();
  input?.select();
}

// A fresh draft each time it opens, so closing without Apply discards the edits.
watch(open, (isOpen, wasOpen) => {
  if (isOpen) {
    draft.value = Object.fromEntries(props.fields.map(f => [f.key, f.value]));
  }
  else if (wasOpen) {
    nextTick(() => trigger.value?.focus());
  }
});

function apply() {
  const changed = Object.fromEntries(props.fields.filter(f => !f.disabled).map(f => [f.key, draft.value[f.key] ?? null]));
  emit("apply", changed);
  open.value = false;
}

function cancel() {
  open.value = false;
}
</script>

<style scoped>
.phrase {
  font-variant-numeric: tabular-nums;
}

/* A setting that came from the recipe: it reads as text, with a faint underline that says it can change. */
.phrase--edit {
  appearance: none;
  border: 0;
  background: transparent;
  padding: 0 1px;
  margin: 0 -1px;
  border-radius: 3px;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: underline dotted rgba(var(--v-theme-on-surface), 0.35);
  text-decoration-thickness: 1px;
  text-underline-offset: 4px;
  cursor: pointer;
  transition:
    text-decoration-color 0.15s,
    background-color 0.15s;
}

.phrase--edit:hover,
.phrase--edit[aria-expanded="true"] {
  text-decoration-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.06);
}

.phrase--edit:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.editor {
  width: 300px;
  max-width: calc(100vw - 24px);
  box-shadow:
    0 16px 40px -12px rgba(0, 0, 0, 0.22),
    0 0 0 1px rgba(var(--v-theme-on-surface), 0.08) !important;
}

.editor__form {
  display: grid;
  gap: 10px;
  padding: 14px 16px 10px;
}

.editor__title {
  font-size: 13px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.87);
}

.editor__fields {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
}

.editor__field {
  flex: 1 1 76px;
  max-width: 120px;
}

.editor__fields :deep(.v-field) {
  --v-field-padding-start: 0;
  --v-field-padding-end: 0;
}

.editor__fields :deep(.v-field__input) {
  font-size: 15px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.editor__fields :deep(.v-field--disabled) {
  opacity: 1;
}

.editor__fields :deep(.v-field--disabled .v-field__input) {
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.editor__fields :deep(.v-field--disabled .v-field__outline::before) {
  border-style: dotted;
}

.editor__note {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.editor__actions {
  display: flex;
  justify-content: flex-end;
  gap: 4px;
}
</style>
