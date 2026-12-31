<template>
  <v-menu v-model="open" :close-on-content-click="false" location="bottom start" :offset="6">
    <template #activator="{ props: activator }">
      <button
        v-bind="activator"
        type="button"
        class="phrase"
        :aria-label="label"
        aria-haspopup="dialog"
        :aria-expanded="open"
      >
        <slot />
      </button>
    </template>
    <v-card role="dialog" :aria-label="label" rounded="lg" elevation="0" class="text-edit">
      <form class="text-edit__form" @submit.prevent="apply">
        <div class="text-edit__title">
          {{ title }}
        </div>
        <v-combobox
          v-if="options"
          v-model="draft"
          :items="options"
          item-title="title"
          item-value="value"
          :return-object="false"
          density="compact"
          variant="underlined"
          hide-details
          autofocus
        />
        <v-text-field
          v-else
          v-model="draft"
          density="compact"
          variant="underlined"
          hide-details
          autofocus
        />
        <div class="text-edit__actions">
          <v-btn variant="text" size="small" rounded="lg" @click="open = false">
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
const props = defineProps<{
  label: string;
  title: string;
  value: string | null;
  options?: { value: string; title: string }[];
}>();

const emit = defineEmits<{ apply: [value: string | null] }>();

const open = ref(false);
const draft = ref<string | null>(null);

watch(open, (isOpen) => {
  if (isOpen) draft.value = props.value;
});

function apply() {
  emit("apply", draft.value?.trim() || null);
  open.value = false;
}
</script>

<style scoped>
.phrase {
  appearance: none;
  padding: 0 1px;
  margin: 0 -1px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: inherit;
  font: inherit;
  text-decoration: underline dotted rgba(var(--v-theme-on-surface), 0.35);
  text-decoration-thickness: 1px;
  text-underline-offset: 4px;
  cursor: pointer;
}

.phrase:hover,
.phrase[aria-expanded="true"] {
  text-decoration-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.06);
}

.phrase:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.text-edit {
  width: 280px;
  max-width: calc(100vw - 24px);
  box-shadow:
    0 16px 40px -12px rgba(0, 0, 0, 0.22),
    0 0 0 1px rgba(var(--v-theme-on-surface), 0.08) !important;
}

.text-edit__form {
  display: grid;
  gap: 10px;
  padding: 14px 16px 10px;
}

.text-edit__title {
  font-size: 13px;
  font-weight: 600;
}

.text-edit__actions {
  display: flex;
  justify-content: flex-end;
  gap: 4px;
}
</style>
