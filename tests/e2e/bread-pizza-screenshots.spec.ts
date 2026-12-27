import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect, type APIRequestContext, type Browser, type Page } from "@playwright/test";

// Takes the screenshots for the bread and pizza pull request. It changes data, so it runs only when asked:
//   E2E_SCREENSHOTS=1 E2E_BASE_URL=http://localhost:3000 pnpm exec playwright test bread-pizza-screenshots --project=chromium
// Use an empty test instance. The spec adds the Baker and pizza data and the section 9.1 test library.
test.skip(!process.env.E2E_SCREENSHOTS, "Set E2E_SCREENSHOTS=1 to take the bread and pizza screenshots");
test.describe.configure({ mode: "serial" });
// E2E_CHROMIUM_PATH lets the spec use a system Chromium instead of the Playwright download
test.use({ actionTimeout: 20_000, launchOptions: { executablePath: process.env.E2E_CHROMIUM_PATH || undefined } });
test.setTimeout(240_000);

const username = process.env.E2E_USERNAME || "changeme@example.com";
const password = process.env.E2E_PASSWORD || "MyPassword";
const outDir = process.env.E2E_SCREENSHOT_DIR || join(__dirname, "screenshots");
const storageFile = join(__dirname, "test-results", "bread-pizza-auth.json");

const VIEWPORTS = {
  desktop: { width: 1440, height: 900 },
  mobile: { width: 390, height: 844 },
} as const;
type ViewportName = keyof typeof VIEWPORTS;

// Section 9.1 breads that the Baker formulas do not already cover
const LIBRARY_NAMES: Record<string, string> = {
  challah: "Challah",
  cinnamon_roll: "Cinnamon Rolls",
  milk_bread: "Milk Bread",
  brioche: "Brioche",
  baguette: "Baguettes",
  ciabatta: "Ciabatta",
  focaccia: "Focaccia",
  whole_wheat: "100% Whole Wheat",
  deli_rye: "Deli Rye",
  semolina_loaf: "Semolina Loaf",
};

interface LibraryBread {
  flours?: Record<string, number>;
  lines: Record<string, number>;
  preferment?: { name: string; lines: Record<string, number> };
  finish?: { name: string; lines: Record<string, number> };
}

const library = JSON.parse(readFileSync(join(__dirname, "..", "data", "baking", "test-library.json"), "utf-8")) as {
  ingredientNames: Record<string, string>;
  breads: Record<string, LibraryBread>;
};

// Same as library_lines in tests/unit_tests/services_tests/baking/helpers.py
function libraryLines(key: string, flourG = 500): [string | null, string][] {
  const bread = library.breads[key]!;
  const names = library.ingredientNames;
  const flours = bread.flours ?? { bread: 100 };
  const pre = bread.preferment;
  const preLines = pre?.lines ?? {};
  const grams = (pct: number) => `${(flourG * pct / 100).toFixed(4)}g`;
  const out: [string | null, string][] = [];
  if (pre) {
    for (const [item, pct] of Object.entries(preLines)) out.push([pre.name, `${grams(pct)} ${names[item]}`]);
  }
  const doughSection = pre ? "Final Dough" : null;
  for (const [flour, pct] of Object.entries(flours)) {
    const remaining = pct - (flour === "bread" ? preLines.flour ?? 0 : 0);
    out.push([doughSection, `${grams(remaining)} ${names[flour]}`]);
  }
  for (const [item, pct] of Object.entries(bread.lines)) {
    const remaining = pct - (preLines[item] ?? 0);
    if (remaining > 1e-9) out.push([doughSection, `${grams(remaining)} ${names[item]}`]);
  }
  if (bread.finish) {
    for (const [item, pct] of Object.entries(bread.finish.lines)) out.push([bread.finish.name, `${grams(pct)} ${names[item]}`]);
  }
  return out;
}

async function setLines(api: APIRequestContext, slug: string, lines: [string | null, string][], steps?: string[]) {
  const recipe = await (await api.get(`/api/recipes/${slug}`)).json();
  let section: string | null = null;
  recipe.recipeIngredient = lines.map(([title, note]) => {
    const first = title !== section;
    section = title;
    return { note, referenceId: crypto.randomUUID(), title: first ? title : null };
  });
  if (steps) {
    recipe.recipeInstructions = steps.map(text => ({ id: crypto.randomUUID(), text, ingredientReferences: [] }));
    recipe.recipeYield = "1 loaf";
  }
  const saved = await api.put(`/api/recipes/${slug}`, { data: recipe });
  expect(saved.ok(), await saved.text()).toBeTruthy();
}

async function createRecipe(api: APIRequestContext, name: string, lines: [string | null, string][], steps: string[]) {
  const created = await api.post("/api/recipes", { data: { name } });
  expect(created.ok(), await created.text()).toBeTruthy();
  const slug = (await created.json()) as string;
  await setLines(api, slug, lines, steps);
  return slug;
}

async function findRecipe(api: APIRequestContext, name: string): Promise<string | null> {
  const res = await api.get("/api/recipes", { params: { search: name, perPage: 50 } });
  const items = (await res.json()).items as { name: string; slug: string }[];
  return items.find(r => r.name === name)?.slug ?? null;
}

async function ensureRecipe(api: APIRequestContext, name: string, lines: [string | null, string][], steps: string[]) {
  return (await findRecipe(api, name)) ?? (await createRecipe(api, name, lines, steps));
}

let groupSlug = "home";
const slugs: Record<string, string> = {};
const pizzaIds = { detroit: "", cookedTomato: "" };

async function settle(page: Page) {
  await page.waitForLoadState("networkidle");
  // let transitions and chart layout finish
  await page.waitForTimeout(800);
}

async function capture(
  browser: Browser,
  name: string,
  run: (page: Page, viewport: ViewportName) => Promise<void>,
  options: { viewports?: ViewportName[]; dark?: boolean; locale?: string; fullPage?: boolean; baseURL?: string } = {},
) {
  const baseURL = options.baseURL ?? test.info().project.use.baseURL!;
  for (const viewport of options.viewports ?? (["desktop", "mobile"] as ViewportName[])) {
    const context = await browser.newContext({
      baseURL,
      storageState: storageFile,
      viewport: VIEWPORTS[viewport],
      colorScheme: options.dark ? "dark" : "light",
      locale: options.locale ?? "en-US",
    });
    const host = new URL(baseURL).hostname;
    // the saved session belongs to E2E_BASE_URL; give the same session to any other host
    const session = (await context.cookies()).filter(c => c.name.startsWith("mealie."));
    await context.addCookies([
      { name: "i18n_redirected", value: options.locale ?? "en-US", domain: host, path: "/" },
      ...session.map(c => ({ name: c.name, value: c.value, domain: host, path: "/" })),
    ]);
    const page = await context.newPage();
    const errors: string[] = [];
    page.on("pageerror", e => errors.push(e.message));
    try {
      await run(page, viewport);
      await settle(page);
      const suffix = [viewport, options.dark ? "dark" : "", options.locale ? options.locale : ""].filter(Boolean).join("-");
      await page.screenshot({ path: join(outDir, `${name}-${suffix}.png`), fullPage: options.fullPage ?? false });
      expect(errors, `page errors on ${name} (${viewport})`).toEqual([]);
    }
    finally {
      await context.close();
    }
  }
}

test.beforeAll(async ({ browser }) => {
  const context = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  const api = context.request;
  const login = await api.post("/api/auth/token", { form: { username, password } });
  expect(login.ok(), "log in with E2E_USERNAME and E2E_PASSWORD").toBeTruthy();
  await context.storageState({ path: storageFile });

  const self = await (await api.get("/api/users/self")).json();
  groupSlug = self.groupSlug;

  expect((await api.post("/api/groups/seeders/baking", { data: {} })).ok()).toBeTruthy();
  expect((await api.post("/api/groups/seeders/pizza", { data: { includeReferences: true } })).ok()).toBeTruthy();

  const styles = (await (await api.get("/api/pizza/styles")).json()) as { key: string; id: string }[];
  const components = (await (await api.get("/api/pizza/components")).json()) as { key: string; id: string }[];
  pizzaIds.detroit = styles.find(s => s.key === "detroit")!.id;
  pizzaIds.cookedTomato = components.find(c => c.key === "cooked_tomato")!.id;

  const steps = ["Mix the dough until smooth.", "Let it rise until doubled, about 1 hour.", "Shape, proof for 45 minutes and bake."];
  for (const [key, name] of Object.entries(LIBRARY_NAMES)) {
    slugs[key] = await ensureRecipe(api, name, libraryLines(key), steps);
  }
  slugs.sourdough = (await findRecipe(api, "Master Sourdough"))!;
  // a line that Bread cannot read, for the review queue
  slugs.review = await ensureRecipe(
    api,
    "Grandma's Cup Loaf",
    [[null, "4 cups bread flour"], [null, "Water"], [null, "2 tsp salt"], [null, "1 packet yeast"]],
    steps,
  );
  slugs.dynamic = await ensureRecipe(api, "Weeknight Loaf", libraryLines("basic_bread"), steps);
  // start screen 9 from the plain loaf on every run
  await setLines(api, slugs.dynamic, libraryLines("basic_bread"));

  // derivation runs after each save; wait until Bread lists every recipe
  await expect.poll(async () => {
    const res = await api.get("/api/baking/recipes", { params: { perPage: 200 } });
    return ((await res.json()).items as unknown[]).length;
  }, { timeout: 60_000 }).toBeGreaterThanOrEqual(Object.keys(LIBRARY_NAMES).length + 7);
  await context.close();
});

test("01 sidebar", async ({ browser }) => {
  const openSidebar = async (page: Page, viewport: ViewportName) => {
    await page.goto(`/g/${groupSlug}`);
    await settle(page);
    if (viewport === "mobile") await page.locator("header .v-btn").first().click();
  };
  // E2E_BEFORE_BASE_URL is the same backend served by a frontend built from the base branch
  const before = process.env.E2E_BEFORE_BASE_URL;
  if (before) {
    await capture(browser, "01-sidebar-before", async (page, viewport) => {
      await openSidebar(page, viewport);
      await expect(page.getByRole("link", { name: "Recipes", exact: true })).toBeVisible();
    }, { baseURL: before });
  }
  await capture(browser, "01-sidebar-after", async (page, viewport) => {
    await openSidebar(page, viewport);
    await expect(page.getByRole("link", { name: "Pizza", exact: true })).toBeVisible();
  });
});

test("02 bread shelves", async ({ browser }) => {
  const run = async (page: Page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await expect(page.getByText("Wet and Open").first()).toBeVisible();
  };
  await capture(browser, "02-bread-shelves", run, { fullPage: true });
  await capture(browser, "02-bread-shelves", run, { dark: true, fullPage: true });
});

test("03 bread filters", async ({ browser }) => {
  await capture(browser, "03-bread-filters", async (page, viewport) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    if (viewport === "mobile") await page.getByRole("button", { name: "Filters" }).click();
    const chip = page.locator(".v-chip", { hasText: "Moderate" }).first();
    await chip.click();
    // the tap scrolls the filter sheet; show it from the top
    await chip.evaluate((el) => {
      for (let p = el.parentElement; p; p = p.parentElement) p.scrollTop = 0;
    });
  });
});

test("04 like this but", async ({ browser }) => {
  await capture(browser, "04-like-this-but", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByPlaceholder("Search").fill("Challah");
    const card = page.locator("article", { hasText: "Challah" }).first();
    await card.getByRole("button", { name: "Like This, But…" }).click();
    await expect(card.locator(".bread-card__like-link").first()).toBeVisible();
  });
});

test("05 compare", async ({ browser }) => {
  await capture(browser, "05-compare", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    for (const name of ["Challah", "Brioche", "Baguettes"]) {
      await page.getByRole("checkbox", { name: `Compare ${name}`, exact: true }).first().check();
    }
    await page.getByRole("button", { name: "Compare", exact: true }).click();
  });
});

test("06 map", async ({ browser }) => {
  await capture(browser, "06-map", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByRole("radio", { name: "Map", exact: true }).click();
  }, { viewports: ["desktop"] });
});

// two braided loaves and twelve rolls in place of the recipe's own loaf
async function challahBake(page: Page) {
  await page.goto(`/g/${groupSlug}/r/${slugs.challah}`);
  await settle(page);
  await expect(page.locator("section[aria-label='Baker']")).toBeVisible();
  const setCount = async (input: ReturnType<Page["locator"]>, count: number) => {
    await input.fill(String(count));
    await input.dispatchEvent("change");
    await input.blur();
  };
  for (const [plural, single] of [["Challah Loaves", "Challah Loaf"], ["Challah Rolls", "Challah Roll"]] as const) {
    const input = page.getByRole("spinbutton", { name: `Number of ${plural}`, exact: true });
    if (!(await input.count())) {
      await page.getByRole("button", { name: "Add Item" }).click();
      await page.locator(".v-overlay .v-list-item", { hasText: single }).first().click();
    }
    await setCount(input, plural === "Challah Loaves" ? 2 : 12);
  }
  await setCount(page.locator(".picker__count").first(), 0);
  await expect(page.getByText(/g per strand/).first()).toBeVisible();
}

test("07 challah baker panel", async ({ browser }) => {
  await capture(browser, "07-baker-challah", challahBake, { fullPage: true });
  await capture(browser, "07-baker-challah", challahBake, { dark: true, fullPage: true });
});

test("08 sourdough baker panel", async ({ browser }) => {
  await capture(browser, "08-baker-sourdough", async (page) => {
    await page.goto(`/g/${groupSlug}/bread/${slugs.sourdough}`);
    // the old workbench link opens the recipe page
    await expect(page).toHaveURL(new RegExp(`/r/${slugs.sourdough}`));
    await expect(page.locator("section[aria-label='Baker']")).toBeVisible();
    await expect(page.getByText("Final Mix").first()).toBeVisible();
  }, { fullPage: true });
});

test("09 dynamic update", async ({ browser }) => {
  const showCard = async (page: Page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByPlaceholder("Search").fill("Weeknight Loaf");
  };
  await capture(browser, "09-dynamic-1-before", showCard);

  const context = await browser.newContext({ baseURL: test.info().project.use.baseURL, storageState: storageFile });
  const api = context.request;
  // the same edit a cook makes on the recipe page: more water, and butter and honey for a softer loaf
  const edited = libraryLines("basic_bread").map(([title, note]): [string | null, string] =>
    [title, note.endsWith(" water") ? "390g water" : note]);
  await setLines(api, slugs.dynamic, [...edited, [null, "40g unsalted butter"], [null, "30g honey"]]);
  await expect.poll(async () => {
    const res = await api.get(`/api/baking/recipes/${slugs.dynamic}`);
    return (await res.json()).profile?.fatPct ?? 0;
  }, { timeout: 30_000 }).toBeGreaterThan(0);
  await context.close();

  await capture(browser, "09-dynamic-2-recipe", async (page) => {
    await page.goto(`/g/${groupSlug}/r/${slugs.dynamic}`);
    await expect(page.getByText("unsalted butter").first()).toBeVisible();
  });
  await capture(browser, "09-dynamic-3-after", showCard);
});

test("10 find breads", async ({ browser }) => {
  await capture(browser, "10-find-breads", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByRole("button", { name: "Find Breads" }).first().click();
    await expect(page.getByText("The Fresh Loaf").first()).toBeVisible();
  });
});

const PASTED_FORMULA = `Weekend Country Loaf
Ingredients
Levain
50g bread flour
50g water
10g sourdough starter
Final Dough
450g bread flour
300g water
10g salt
Method
Mix the levain and leave it overnight.
Mix the final dough, fold three times and shape.`;

// A made-up forum post that points to a formula somewhere else
const POST_WITHOUT_FORMULA = `<html><head><title>My Rye Bake</title></head><body><div class="node"><h1>My Rye Bake</h1>
<div class="content"><p>Baked this one again today. See the formula in my other post.</p></div></div></body></html>`;

test("11 import results", async ({ browser }) => {
  await capture(browser, "11-import-success", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByRole("button", { name: "Find Breads" }).first().click();
    const source = page.locator(".source", { hasText: "King Arthur Baking" });
    await source.getByLabel("Page source or ingredient list").fill(PASTED_FORMULA);
    await source.getByRole("button", { name: "Import" }).click();
    await expect(source.getByText("Imported. The formula is ready.")).toBeVisible({ timeout: 30_000 });
  });
  await capture(browser, "11-import-no-formula", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByRole("button", { name: "Find Breads" }).first().click();
    const source = page.locator(".source", { hasText: "The Fresh Loaf" });
    await source.getByLabel("Link to the post").fill("https://www.thefreshloaf.com/node/2/my-rye-bake");
    await source.getByRole("button", { name: "Paste Instead" }).click();
    await source.getByLabel("Page source or ingredient list").fill(POST_WITHOUT_FORMULA);
    await source.getByRole("button", { name: "Import" }).click();
    await expect(source.getByText("No formula found in this post")).toBeVisible();
  });
});

test("12 review queue", async ({ browser }) => {
  await capture(browser, "12-review", async (page) => {
    await page.goto(`/g/${groupSlug}/bread`);
    await settle(page);
    await page.getByRole("button", { name: /^Review/ }).first().click();
    await expect(page.getByText("Grandma's Cup Loaf").first()).toBeVisible();
  });
});

test("13 pizza builder empty", async ({ browser }) => {
  await capture(browser, "13-pizza-empty", async (page) => {
    await page.goto(`/g/${groupSlug}/pizza`);
    await expect(page.locator(".pz-card").first()).toBeVisible({ timeout: 30_000 });
  }, { fullPage: true });
});

async function detroitAndTomato(page: Page) {
  await page.goto(`/g/${groupSlug}/pizza?style=${pizzaIds.detroit}&sauce=${pizzaIds.cookedTomato}`);
  await expect(page.getByRole("button", { name: "Unlock Detroit" }).first()).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".pz-card").first()).toBeVisible({ timeout: 30_000 });
}

test("14 pizza detroit", async ({ browser }) => {
  await capture(browser, "14-pizza-detroit", detroitAndTomato, { fullPage: true });
  await capture(browser, "14-pizza-detroit", detroitAndTomato, { dark: true, fullPage: true });
  await capture(browser, "14-pizza-detroit", detroitAndTomato, { locale: "de-DE", fullPage: true });
});

test("15 clash", async ({ browser }) => {
  await capture(browser, "15-pizza-clash", async (page) => {
    await detroitAndTomato(page);
    const toppings = page.locator("section[aria-label='Toppings']");
    await toppings.getByRole("button", { name: /Show All/ }).click();
    await page.getByRole("button", { name: "Lock Anchovy" }).click();
    await settle(page);
    const finish = page.locator("section[aria-label='Finish']");
    await finish.locator("summary").first().click();
    const reason = finish.getByText("Hot Honey and Anchovy clash.");
    await expect(reason).toBeVisible();
    // show the locks too when the reason fits on the first screen
    await reason.evaluate((el) => {
      window.scrollTo(0, 0);
      const below = el.getBoundingClientRect().bottom + 24 - window.innerHeight;
      if (below > 0) window.scrollBy(0, below);
    });
  });
});

test("16 affinity explorer", async ({ browser }) => {
  await capture(browser, "16-pizza-explorer", async (page) => {
    await detroitAndTomato(page);
    await page.getByRole("button", { name: "Pairings for Pepperoni" }).first().click();
    await expect(page.locator(".pz-graph__node").first()).toBeVisible();
  });
});

test("17 saved recipes", async ({ browser }) => {
  // save once, then capture the saved recipes at both sizes
  const context = await browser.newContext({ baseURL: test.info().project.use.baseURL, storageState: storageFile, viewport: VIEWPORTS.desktop });
  const page = await context.newPage();
  const breadName = "Challah Bake Day";
  const pizzaName = "Detroit Brick and Pepperoni";
  let breadSlug = await findRecipe(context.request, breadName);
  if (!breadSlug) {
    await challahBake(page);
    await page.getByRole("button", { name: "Save as New Recipe" }).click();
    // the new recipe opens in Bread
    await page.waitForURL(url => /\/bread\/[^/]+$/.test(url.pathname) && !url.pathname.endsWith(`/${slugs.challah}`), { timeout: 30_000 });
    const saved = page.url().replace(/\/$/, "").split("/").pop()!;
    const renamed = await context.request.patch(`/api/recipes/${saved}`, { data: { name: breadName } });
    expect(renamed.ok(), await renamed.text()).toBeTruthy();
    breadSlug = (await renamed.json()).slug as string;
  }
  let pizzaSlug = await findRecipe(context.request, pizzaName);
  if (!pizzaSlug) {
    await detroitAndTomato(page);
    await page.locator(".pz-card").first().getByRole("button", { name: "Use This Pizza" }).click();
    await settle(page);
    await page.getByRole("button", { name: "Save as Recipe" }).click();
    await page.getByLabel("Name").fill(pizzaName);
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await page.waitForURL(/\/r\//, { timeout: 30_000 });
    pizzaSlug = page.url().replace(/\/$/, "").split("/").pop()!;
  }
  await context.close();

  await capture(browser, "17-saved-bread", async (p) => {
    await p.goto(`/g/${groupSlug}/r/${breadSlug}`);
    await expect(p.getByText(/bread flour/i).first()).toBeVisible();
  }, { fullPage: true });
  await capture(browser, "17-saved-pizza", async (p) => {
    await p.goto(`/g/${groupSlug}/r/${pizzaSlug}`);
    await expect(p.getByText(/pepperoni/i).first()).toBeVisible();
  }, { fullPage: true });
});
