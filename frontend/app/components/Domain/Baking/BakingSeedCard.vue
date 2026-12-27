<template>
  <section class="mt-10">
    <BaseCardSectionTitle
      :icon="$globals.icons.breadSlice"
      section
      :title="$t('baking.starter-recipes')"
    >
      {{ $t('baking.starter-recipes-description') }}
    </BaseCardSectionTitle>
    <v-card variant="outlined" class="pa-4">
      <div class="d-flex flex-wrap align-center ga-4">
        <div class="flex-grow-1">
          <div class="text-subtitle-1 font-weight-medium">
            {{ $t('baking.seed-baker') }}
          </div>
          <div class="text-body-2 text-medium-emphasis">
            {{ $t('baking.seed-baker-description') }}
          </div>
        </div>
        <BaseButton :loading="seeding" @click="seed">
          <template #icon>
            {{ $globals.icons.database }}
          </template>
          {{ $t('baking.add') }}
        </BaseButton>
      </div>
      <v-alert v-if="result" type="success" variant="tonal" class="mt-4 mb-0 text-body-2">
        {{ $t('baking.seed-result', { created: result.created, skipped: result.skipped }) }}
      </v-alert>
      <v-divider class="my-4" />
      <div class="d-flex flex-wrap align-center ga-4">
        <div class="flex-grow-1">
          <div class="text-subtitle-1 font-weight-medium">
            {{ $t('pizza.seed') }}
          </div>
          <div class="text-body-2 text-medium-emphasis">
            {{ $t('pizza.seed-description') }}
          </div>
        </div>
        <BaseButton :loading="seedingPizza" @click="seedPizza">
          <template #icon>
            {{ $globals.icons.pizza }}
          </template>
          {{ $t('baking.add') }}
        </BaseButton>
      </div>
      <v-alert v-if="pizzaResult" type="success" variant="tonal" class="mt-4 mb-0 text-body-2">
        {{ $t('baking.seed-result', { created: pizzaResult.created, skipped: pizzaResult.skipped }) }}
      </v-alert>
    </v-card>
  </section>
</template>

<script setup lang="ts">
import { useUserApi } from "~/composables/api";
import type { SeederOut } from "~/lib/api/types/baking";

const api = useUserApi();
const seeding = ref(false);
const result = ref<SeederOut | null>(null);

const seedingPizza = ref(false);
const pizzaResult = ref<SeederOut | null>(null);

async function seedPizza() {
  seedingPizza.value = true;
  const { data } = await api.seeders.pizza({ includeReferences: true });
  seedingPizza.value = false;
  pizzaResult.value = data ?? null;
}

async function seed() {
  seeding.value = true;
  const { data } = await api.seeders.baking();
  seeding.value = false;
  result.value = data ?? null;
}
</script>
