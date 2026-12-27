import { beforeEach, describe, expect, test, vi } from "vitest";
import { useUserSortPreferences } from "./preferences";

const STORAGE_KEY = "recipe-section-preferences";

describe("useUserSortPreferences", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("useNuxtApp", () => ({ $globals: { icons: { sparkles: "sparkles" } } }));
  });

  test("moves a sort stored before Best match to Best match once", async () => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ orderBy: "created_at", orderDirection: "asc", useMobileCards: true }));

    const preferences = useUserSortPreferences();
    expect(preferences.value).toMatchObject({ orderBy: "match", orderDirection: "desc", useMobileCards: true, version: 1 });

    preferences.value.orderBy = "name";
    await nextTick();
    expect(useUserSortPreferences().value.orderBy).toBe("name");
  });

  test("starts new users on Best match", () => {
    expect(useUserSortPreferences().value.orderBy).toBe("match");
  });
});
