<template>
  <footer class="bake-actions">
    <div v-if="mode === 'crust'" class="bake-actions__inline">
      <v-text-field
        v-model="crustName"
        :label="$t('pizza.bakes.crust-name')"
        density="compact"
        variant="outlined"
        hide-details
        autofocus
        @keydown.enter="saveCrust"
      />
      <v-btn variant="text" rounded="lg" @click="mode = 'idle'">
        {{ $t("general.cancel") }}
      </v-btn>
      <v-btn
        color="primary"
        variant="flat"
        rounded="lg"
        :loading="busy"
        :disabled="!crustName.trim()"
        @click="saveCrust"
      >
        {{ $t("general.save") }}
      </v-btn>
    </div>
    <div v-else-if="mode === 'delete'" class="bake-actions__inline">
      <span class="bake-actions__ask">{{ $t("pizza.bakes.delete-confirm") }}</span>
      <v-btn variant="text" rounded="lg" @click="mode = 'idle'">
        {{ $t("general.cancel") }}
      </v-btn>
      <v-btn color="error" variant="flat" rounded="lg" :loading="busy" @click="remove">
        {{ $t("general.delete") }}
      </v-btn>
    </div>
    <template v-else>
      <p v-if="savedCrust" class="bake-actions__saved" role="status">
        {{ $t("pizza.bakes.crust-saved") }}
        <NuxtLink :to="`/g/${groupSlug}/r/${savedCrust.slug}`">
          {{ savedCrust.name }}
        </NuxtLink>
      </p>
      <div class="bake-actions__row">
        <v-btn
          v-if="canStar"
          variant="tonal"
          rounded="lg"
          size="small"
          :color="bake.isBest ? undefined : 'warning'"
          :prepend-icon="$globals.icons.star"
          :loading="busy"
          @click="toggleBest"
        >
          {{ bake.isBest ? $t("pizza.bakes.unstar") : $t("pizza.bakes.star") }}
        </v-btn>
        <v-btn variant="tonal" rounded="lg" size="small" :prepend-icon="$globals.icons.testTube" @click="emit('try')">
          {{ $t("pizza.bakes.try-a-change") }}
        </v-btn>
        <v-btn v-if="bake.recipeId" variant="tonal" rounded="lg" size="small" @click="startCrust">
          {{ $t("pizza.bakes.save-as-crust") }}
        </v-btn>
        <v-spacer />
        <v-btn variant="text" rounded="lg" size="small" color="error" @click="mode = 'delete'">
          {{ $t("general.delete") }}
        </v-btn>
      </div>
    </template>
  </footer>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { BakeCrustRecipeOut, BakeLogOut } from "~/lib/api/types/baking";

const props = defineProps<{ bake: BakeLogOut; canStar: boolean }>();

const emit = defineEmits<{
  changed: [bake: BakeLogOut];
  deleted: [id: string];
  try: [];
}>();

const api = useUserApi();
const route = useRoute();
const groupSlug = computed(() => route.params.groupSlug as string);

const mode = ref<"idle" | "crust" | "delete">("idle");
const busy = ref(false);
const crustName = ref("");
const savedCrust = ref<BakeCrustRecipeOut | null>(null);

watch(() => props.bake.id, () => {
  mode.value = "idle";
  savedCrust.value = null;
});

async function toggleBest() {
  busy.value = true;
  const { data } = props.bake.isBest ? await api.bakes.unstar(props.bake.id) : await api.bakes.star(props.bake.id);
  busy.value = false;
  if (data) emit("changed", data);
}

function startCrust() {
  crustName.value = props.bake.experiment ? props.bake.experiment : "";
  mode.value = "crust";
}

async function saveCrust() {
  const name = crustName.value.trim();
  if (!name) return;
  busy.value = true;
  const { data } = await api.bakes.saveAsCrust(props.bake.id, { name });
  busy.value = false;
  if (data) {
    savedCrust.value = data;
    mode.value = "idle";
  }
}

async function remove() {
  busy.value = true;
  const { data } = await api.bakes.delete(props.bake.id);
  busy.value = false;
  if (data) emit("deleted", props.bake.id);
}
</script>

<style scoped>
.bake-actions {
  padding-top: 14px;
  margin-top: 10px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.bake-actions__row,
.bake-actions__inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.bake-actions__inline .v-text-field {
  flex: 1 1 200px;
}

.bake-actions__ask {
  flex: 1 1 auto;
  font-size: 14px;
}

.bake-actions__saved {
  margin: 0 0 10px;
  font-size: 14px;
}
</style>
