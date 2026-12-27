import { useUserApi } from "~/composables/api";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import type { ChefNotesOut } from "~/lib/api/types/insights";
import type { RecipeOut } from "~/lib/api/types/recipe";

// Keyed by slug and update time, so an edited recipe loads its notes again (they may have gone stale).
const cache = new Map<string, Promise<ChefNotesOut | null>>();

/**
 * The chef's notes of one recipe, loaded once and shared by the parts of the recipe page that show them.
 * Null until loaded, and for recipes of other groups.
 */
export function useRecipeChefNotes(recipe: () => RecipeOut | undefined) {
  const api = useUserApi();
  const { isOwnGroup } = useLoggedInState();
  const notes = ref<ChefNotesOut | null>(null);

  const key = computed(() => {
    const current = recipe();
    return current?.slug && isOwnGroup.value ? `${current.slug}|${current.dateUpdated ?? ""}` : "";
  });

  watch(
    key,
    async (value) => {
      notes.value = null;
      const slug = recipe()?.slug;
      if (!value || !slug) {
        return;
      }
      if (!cache.has(value)) {
        cache.set(value, api.insights.getRecipeChefNotes(slug).then(({ data }) => data ?? null));
      }
      const data = await cache.get(value);
      if (key.value === value) {
        notes.value = data ?? null;
      }
    },
    { immediate: true },
  );
  return notes;
}
