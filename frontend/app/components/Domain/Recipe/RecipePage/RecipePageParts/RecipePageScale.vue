<template>
  <div class="d-flex align-center ga-2 pt-2 pb-3">
    <RecipeUnitSystemButton
      v-if="!isEditMode"
      :recipe="recipe"
    />
    <RecipeScaleEditButton
      v-if="!isEditMode && !hideScale"
      v-model.number="scale"
      :recipe-servings="recipeServings"
      :edit-scale="hasFoodOrUnit && !isEditMode"
    />
  </div>
</template>

<script setup lang="ts">
import RecipeScaleEditButton from "~/components/Domain/Recipe/RecipeScaleEditButton.vue";
import RecipeUnitSystemButton from "~/components/Domain/Recipe/RecipeUnitSystemButton.vue";
import type { RecipeOut } from "~/lib/api/types/recipe";
import { hasScalableAmount } from "~/lib/recipe/scale-text";
import { usePageState } from "~/composables/recipe-page/shared-state";

const props = defineProps<{
  recipe: RecipeOut;
  /** Hidden while the Baker panel scales the recipe, so the page has one scale control. */
  hideScale?: boolean;
}>();

const scale = defineModel<number>({ default: 1 });

const { isEditMode } = usePageState(props.recipe.slug);

const recipeServings = computed<number>(() => {
  return props.recipe.recipeServings || props.recipe.recipeYieldQuantity || 1;
});

// Parsed lines scale by quantity; text-only lines scale the amounts in their text.
const hasFoodOrUnit = computed(() =>
  (props.recipe.recipeIngredient ?? []).some(
    ingredient => ingredient.food || ingredient.unit || (ingredient.quantity && Number(ingredient.quantity) !== 0) || hasScalableAmount(ingredient.note),
  ),
);
</script>
