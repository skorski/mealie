<template>
  <v-btn
    variant="text"
    size="small"
    rounded="lg"
    :prepend-icon="$globals.icons.save"
    :disabled="!draft"
    :loading="saving"
    @click="save"
  >
    {{ $t("pizza.batch.save") }}
  </v-btn>
  <v-snackbar v-model="snackbar" :timeout="6000" location="bottom" rounded="lg">
    {{ saved ? $t("pizza.batch.saved") : $t("pizza.batch.save-failed") }}
    <template v-if="saved" #actions>
      <v-btn variant="text" color="primary" :to="`/g/${groupSlug}/pizza?batch=${saved.id}`">
        {{ $t("pizza.batch.use-in-builder") }}
      </v-btn>
    </template>
  </v-snackbar>
</template>

<script setup lang="ts">
import { useDoughBatches } from "~/composables/use-dough-batches";
import type { DoughBatchCreate, DoughBatchOut } from "~/lib/api/types/baking";

const props = defineProps<{
  /** The batch as the calculator stands, or null when there is nothing to save. */
  draft: DoughBatchCreate | null;
  groupSlug: string;
}>();

const { create } = useDoughBatches();
const saving = ref(false);
const snackbar = ref(false);
const saved = ref<DoughBatchOut | null>(null);

async function save() {
  if (!props.draft) return;
  saving.value = true;
  saved.value = await create(props.draft);
  saving.value = false;
  snackbar.value = true;
}
</script>
