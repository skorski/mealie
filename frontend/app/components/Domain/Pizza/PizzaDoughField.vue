<template>
  <div class="dough-field">
    <BaseNumberInput
      v-model="model"
      v-bind="$attrs"
      density="compact"
      variant="outlined"
      hide-details
    />
    <p v-if="hint" class="dough-field__hint" :class="`dough-field__hint--${hint.status}`">
      {{ $t(hint.messageKey, { range: hint.range }) }}
    </p>
  </div>
</template>

<script setup lang="ts">
import type { RangeHint } from "~/lib/pizza/crusts";

defineOptions({ inheritAttrs: false });

defineProps<{
  /** The crust's range for this field, or null without a crust. */
  hint: RangeHint | null;
}>();

const model = defineModel<number | null>();
</script>

<style scoped>
.dough-field {
  min-width: 0;
}

.dough-field__hint {
  margin: 4px 2px 0;
  font-size: 12px;
  line-height: 1.35;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.dough-field__hint--sweet::before {
  content: "";
  display: inline-block;
  width: 6px;
  height: 6px;
  margin-right: 6px;
  border-radius: 50%;
  vertical-align: 1px;
  background: rgb(var(--v-theme-success));
}

.dough-field__hint--out {
  color: rgb(var(--v-theme-warning));
}
</style>
