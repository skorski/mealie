<template>
  <div class="bake-photos">
    <div v-if="photos.length" class="bake-photos__grid">
      <figure v-for="photo in photos" :key="photo.key" class="bake-photos__photo">
        <a :href="photo.url" target="_blank" rel="noopener">
          <img :src="photo.url" :alt="photoTagText(photo.tag)" loading="lazy">
        </a>
        <figcaption>
          {{ photoTagText(photo.tag) }}
          <button type="button" class="bake-photos__remove" :aria-label="$t('pizza.bakes.remove-photo')" @click="emit('remove', photo.key)">
            <v-icon :icon="$globals.icons.close" size="14" />
          </button>
        </figcaption>
      </figure>
    </div>
    <div class="bake-photos__add">
      <InsightSegmented v-model="tag" :options="tagOptions" :label="$t('pizza.bakes.photo-of')" small />
      <v-btn
        variant="tonal"
        rounded="lg"
        size="small"
        :loading="busy"
        :prepend-icon="$globals.icons.fileImage"
        @click="input?.click()"
      >
        {{ $t("pizza.bakes.add-photo") }}
      </v-btn>
      <input
        ref="input"
        type="file"
        accept="image/*"
        capture="environment"
        multiple
        class="d-none"
        @change="picked"
      >
    </div>
  </div>
</template>

<script setup lang="ts">
import InsightSegmented from "~/components/Domain/Recipe/RecipeBlend/InsightSegmented.vue";
import type { BakePhotoTag } from "~/lib/api/types/baking";
import { PHOTO_TAGS } from "~/lib/pizza/bake-compare";

export interface PhotoItem {
  key: string;
  url: string;
  tag: BakePhotoTag;
}

defineProps<{ photos: PhotoItem[]; busy?: boolean }>();

const emit = defineEmits<{
  add: [files: File[], tag: BakePhotoTag];
  remove: [key: string];
}>();

const i18n = useI18n();
const tag = ref<BakePhotoTag>("underside");
const input = ref<HTMLInputElement | null>(null);

const photoTagText = (value: BakePhotoTag) => i18n.t(`pizza.bakes.photo-tag.${value}`);
const tagOptions = computed(() => PHOTO_TAGS.map(value => ({ value, label: photoTagText(value) })));

function picked(event: Event) {
  const target = event.target as HTMLInputElement;
  const files = [...(target.files ?? [])];
  if (files.length) emit("add", files, tag.value);
  target.value = "";
}
</script>

<style scoped>
.bake-photos {
  display: grid;
  gap: 10px;
}

.bake-photos__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 8px;
}

.bake-photos__photo {
  margin: 0;
}

.bake-photos__photo img {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  border-radius: 8px;
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.bake-photos__photo figcaption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 3px;
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.bake-photos__remove {
  display: inline-flex;
  padding: 2px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.bake-photos__remove:hover {
  background: rgba(var(--v-theme-on-surface), 0.08);
}

.bake-photos__add {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
</style>
