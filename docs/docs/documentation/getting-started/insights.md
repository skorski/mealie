# Find, Recipe Blends, Discover, Elevate, Chef's Elevations, This Week, and the Modernist layout

This fork adds four features to Mealie v3.33.0. They keep their data in
`DATA_DIR/insights.db`, a separate SQLite file. They do not change the Mealie
database, so you can go back to the official image at any time. The one
exception is the favorites: a like in Discover sets the Mealie favorite of the
recipe (see [Likes are favorites](#likes-are-favorites)).

## Find

**Find** shows a grid of recipe pictures, and filters let you get to a small
set of recipes quickly. Open it from the sidebar.

- **Filter rows.** Click a chip to filter by cuisine, course, type, main
  ingredient, or source (the website of the recipe; *Your recipes* is for
  recipes with no source URL). Click the chip again to remove the filter.
  Values in one row add to each other (*Italian* or *Mexican*). Different rows
  must all match (*Italian* and *Pasta*). Each chip shows the number of recipes
  that you get if you add it. Chips with no recipes are dimmed. Selected chips
  move to the start of the row. A row with many values shows **+N more**.
- **Quick filters.** *Liked* shows only your favorites. *Not made* hides
  recipes that have a "made" date. *Quick* shows recipes with a total time of
  30 minutes or less. *Vegetarian* shows recipes with no meat or fish. *Show
  passed* also shows the recipes that you passed in Discover; they have a
  *Passed* tag.
- **Search.** Type in the search box, or press `/` to go to it. The search
  looks at the recipe name, the dish, and the source.
- **Sort.** *Best match* puts name matches first, then recipes with a picture,
  then the recipes that Discover thinks you like. **Surprise me** shows the
  recipes in a new random order.
- **Plan.** Click **Plan** on a picture to add the recipe as dinner on the first
  day, from today, that has no dinner in the meal plan. The message at the
  bottom shows the date and has **Undo**. Click the arrow next to **Plan** to
  pick a different day in the next 14 days. Days that have a dinner are marked.

The filters are in the page URL, so you can bookmark a view, and the browser
back button goes to the previous filters. Click a picture to open the recipe.
The heart on a picture adds or removes the favorite.

## Recipe Blends

When your recipes have two or more versions of the same dish, **Recipe Blends**
(in the sidebar) combines them into one recipe:

- The **base** is the largest ingredient that most versions share: flour for
  baked goods, or the protein for dishes such as bolognese. When versions use
  different flours or proteins, the base is the total of that group.
- Each ingredient shows its **bakers' percentage**: its weight as a percentage
  of the base weight. The range bar has one dot for each version, and the
  median is marked.
- The **range plots** have two scales. **Log** puts all ingredients on one
  logarithmic axis, so a 0.5% spice and a 100% flour are both readable.
  **Own range** gives each ingredient its own axis from its smallest to its
  largest amount, so you can compare the spread. The diamond is the amount in
  your recipe.
- **Build your recipe**: set each ingredient to *must have*, *blend decides*,
  or *leave out*. Versions that match your choices count fully, and the other
  versions count 15%. The combined recipe then uses the weighted median amount
  of each ingredient that has at least half of the weight. The choices are in
  the URL, so you can bookmark a blend.
- **Your recipe** (on the right) lists the amounts, scaled to the base weight
  that you set.
- The **ingredient network** shows the ingredients of the versions. Two
  ingredients are linked when they occur together in your recipes more often
  than chance (normalized pointwise mutual information). Colors are clusters
  (Louvain communities) of ingredients that go together. Known groups such as
  mirepoix, holy trinity, woody herbs, or warm spices are named, with members
  that are often part of the group but missing from these versions. Other
  groups of three that the versions use together are also shown. Click an
  ingredient to cycle its choice, or use a whole group.
- The **presence matrix** shows the bakers' percentage of each ingredient in
  each version. Orange is more than the median and blue is less.
- Turn versions off to see how the ranges change.
- **Cook this** opens cook mode: the scaled ingredients as a checklist, then one
  step at a time in large text, with the ingredients and amounts of that step,
  timers that you can start, and temperatures. The steps come from the version
  that matches your choices best, with a list of what to leave out or add. When
  the group has an AI provider (Settings → AI), **Write steps with AI** writes
  new steps for the exact blend from up to three versions. Cook mode keeps the
  screen on.

A recipe page shows a banner that opens the blend when the dish has two or
more versions.

## Discover

**Discover** shows one recipe card at a time. Swipe right (or press →) to like
a recipe, and swipe left (or press ←) to pass. Backspace undoes the last swipe.

Above the cards, Discover asks the two questions to put to the table each week:

- **Craving anything?** Add ingredients (for example *salmon* or *butternut
  squash*), dish types, or cuisines. Recipes that match come up more often as
  cards and rank higher in the matches, marked *Craving*. A craving is enough
  for a match before any swipes.
- **Anything to leave out?** Recipes that match are hidden from the cards and
  the matches this week, and the page shows how many are hidden.

The answers belong to the week. **This Week** plans with them, and **New week**
clears them with the swipes. They do not change the taste model, which learns
from the swipes and the ratings.

**Rate a taste**, in the taste profile, is a faster way to teach it. Pick a dish
type, cuisine, course, or main ingredient and give it one of five steps, from
*Really don't like it* to *Really love it*. Each trait in the profile also has
the five steps. A rating counts as much as several swipes: the model settles the
trait at once and changes the cards and matches. Click the same step again to
remove the rating. Ratings belong to the week, so **New week** clears them.

Discover fits a Bayesian preference model (a probit model with a Laplace
approximation) on the course, dish type, cuisine, and main ingredient of each
recipe. For the next card, it picks the recipe with the highest expected
information gain, so it first finds the course you like (for example
desserts), then the dish type (cookies or pies), and then the cuisine and main
ingredient. After about 40–50 swipes the profile is clear, and Discover
recommends recipes that you will probably like. Swipes, the profile, and the
predictions are stored on the server for each user.

The cards and best matches are at the top. Below them, **This week** shows what
you are craving now: what you said first (*You said*), then the main
ingredients and dishes that your swipes show you like, and what to leave out
this week. Traits that are not certain yet but that your swipes lean
toward are marked *leaning*. Cravings change, so **New week** starts a new
session; Discover suggests it when the session is more than 7 days old. The
full taste profile is below.

### Likes are favorites

A like in Discover is the same as the heart (favorite) of Mealie:

- When you like a recipe in Discover, Mealie adds it to your favorites. The
  heart shows on the recipe cards, on the recipe page, and in Find.
- When you undo a like, Discover removes the favorite only if the like added
  it. If the recipe was a favorite before, it stays a favorite.
- Discover uses all your favorites as likes when it learns your taste. When you
  remove a heart anywhere in Mealie, Discover no longer counts that recipe as a
  like.
- Discover does not show a card for a recipe that is a favorite, or for a
  recipe that you passed. A pass stays after **New week**: Find hides the
  recipes that you passed last, from all weeks, until you turn on *Show passed*.
  A recipe that is a favorite is never hidden as passed.

Likes from before this change become favorites one time. Mealie does this when
the insights sync starts, and again when you first open Find or Discover. For
each recipe, the last swipe of all your weeks counts. Mealie does not do it
again, so a favorite that you remove later does not come back.

### Best match on the main page

The main recipe page uses the **Best Match** sort by default. It puts the
recipes that you are most likely to like at the top. Mealie gives each recipe a
score:

- The chance that you like it, from the same taste model as Discover
  (0.5 when there are no swipes or the recipe has no traits).
- Plus 0.3 if the recipe is a favorite.
- Minus 0.4 if your last Discover swipe on it is a pass and it is not a favorite.
- Plus 0.08 for each star above 3 (minus below 3) of your own rating. When you
  did not rate it, plus 0.04 for each star above 3 of the household rating.
- Plus 0.03 if it has a picture.

Equal scores go to the newest recipe. All filters, search and the other sorts
work as before. With search text, the search relevance comes first and the
score orders recipes with the same relevance. With PostgreSQL fuzzy search,
the relevance is a distance, so the score changes the order only for ties.

The order of one list stays the same while you scroll, so pages do not repeat
or skip recipes. A new search or a page reload uses your newest swipes,
favorites and ratings. You can select a different sort, and Mealie keeps it.
Best Match is available only for your own group. Other groups and public pages
use *Created* (newest first). In the API, use `orderBy=match` on
`GET /api/recipes`; Mealie ignores `orderDirection` for it.

## Elevate

**Elevate** compares a recipe with similar dishes and suggests one ingredient
that could make it better. It is on each recipe page (above the ingredients)
and at the bottom of each blend.

- **Balance** scores ten elements: salt, acid, sweet, bitter, umami, heat,
  richness, fresh, crunch, and creamy. Each score comes from the flavor profile
  of each ingredient. The mark is the typical score of the same dish type (and
  cuisine, when there are enough recipes). An element is *low* when the recipe
  is in the lowest 20% of similar dishes.
- **Suggestions** have four kinds: an ingredient that adds a *low* element, a
  *texture* (crunch) for dishes that need it, a *classic* that 20% or more of
  similar dishes use, and a *wild card* that few similar dishes use but that
  pairs well with the ingredients. Pairing scores come from your recipes and
  from FlavorGraph. Meat and fish are suggested only as a finishing touch (for
  example bacon or anchovy), and never for a vegetarian dish.

The flavor profile of each ingredient (tastes, aromas, textures, season, how
long it keeps, and a short tip) is in
`mealie/services/insights/data/flavor_atlas.json`. GitHub Copilot wrote it with
`dev/scripts/insights_flavor_atlas.py`.

## This Week

**This Week** plans dinners for 3–7 nights. Add what you are craving (an
ingredient, a dish type, or a cuisine) and what to leave out; your Discover
cravings are added when **Use my Discover cravings** is on. The planner:

- prefers recipes that you are likely to like and that match a craving,
- does not repeat the same dish type or main ingredient,
- chooses recipes that share fresh ingredients (for example one bunch of
  cilantro for two dinners) and puts the dinner with the shortest-lived
  ingredient first, so less food goes to waste,
- answers a craving with one or two dinners, not every night: after a night
  answers a craving, the craving counts for only 20% on the other nights,
- adds one Elevate twist to each dinner.

**Set a direction** on a night to steer only that night: add words such as
*vegetarian*, *pizza*, *salad*, *italian*, or *salmon* (up to five). The night
picks the recipe that meets the most words, and a dish type, course, cuisine,
or main ingredient counts more than a word in the name or an ingredient. Such a
night may pick any course, for example *breakfast*. **Swap** keeps the
direction, so the new dinner goes the same way. A word that no recipe meets is
shown struck through.

**Find a dinner**, the search box at the top, searches all recipes. Choose the
night in **for**, then pick a recipe: it goes on that night and is locked.

Lock a dinner to keep it, swap one dinner, or shuffle all unlocked dinners.
**Add to meal plan** adds the dinners to the household meal plan.

## Modernist recipe layout

In **Settings → Profile → Preferences → Recipe layout**, choose **Classic** or
**Modernist**. You can also change it with the switch above the ingredients of
any recipe. The choice is kept in the browser.

The Modernist layout shows the recipe as a parametric table, as in *Modernist
Cuisine*: each numbered step is next to the ingredients it uses, in the order
they are used. Each ingredient shows its weight in grams (with the recipe's own
measure below it) and its *scaling*, the weight as a percentage of the base
ingredient (for example flour = 100%). The base is the base of the dish's blend
when the dish has other versions (for example all the meat together for
bolognese, shown in bold), else the largest ingredient of the recipe.
The grams change with the recipe scale; the percentages do not. An ingredient
goes to the step that is linked to it, else to the step that names it. Grams
are estimates from the recipe's measures; an ingredient without a known weight
shows only its measure.

## Chef's Elevations

For a share of the recipes, an offline job asks GitHub Copilot to take the view
of a Michelin-starred chef. Each of these recipes gets:

- a one-sentence summary of what makes the dish good;
- three elevations, one for each category: **Texture**, **Sauce** and
  **Flavor**. Each one says why it works, how to do it, the extra ingredients
  with amounts, and the step where it fits;
- **Chef's Steps**: the recipe's own method as precise steps, with
  temperatures, times and doneness cues. The ingredients and amounts do not
  change. Each ingredient line goes with the step that first uses it.

A recipe with notes shows a **Chef's Elevations** bar near the top and the
three elevations below the steps. In the Modernist layout, the table uses the
Chef's Steps, and each elevation shows on its step. Use the **Chef's Steps** /
**Original Steps** switch to see the recipe's own steps. **Chef's Elevations**
in the sidebar lists all recipes with notes; filter by category or search the
ideas.

When a recipe changes, its notes stay, but the Chef's Steps are not shown until
the job runs again. The notes are AI text: check doneness and safe temperatures
yourself.

To write the notes, run the job. It writes notes for every recipe with at
least three ingredient lines and some steps, and adds new recipes as the
library grows. `--share 0.15` limits it to a stable 15% (the recipes with the
lowest hash of their ID):

```bash
export MEALIE_TOKEN=...   # API token of a user with "manage group" permission
uv run dev/scripts/insights_chef_notes.py --base-url http://127.0.0.1:9000 --upload
```

The job uses `gpt-6.3-astra` through the GitHub Copilot SDK (`--model` picks
another). For each recipe it passes the flavor gaps and pairing ideas from
Elevate, and asks for ideas specific to the dish rather than stock additions
such as citrus zest or brown butter.

The job caches notes in `~/.local/state/mealie-insights/chef_notes.jsonl` and
writes notes only for new or changed recipes. Each note records the prompt
version (`PROMPT_VERSION` in the script); after a prompt change, the next run
rewrites the older notes, and Mealie keeps showing them until it does. Use `--share` to change the
share, `--only` for some slugs. With `--upload`, notes are sent in groups of 30
while the job runs, so they appear in Mealie before it ends; `--upload-only`
sends the cached notes again. Run the labeler first: the job uses the labels to skip section headings.

## Scaling text ingredients

A recipe whose ingredients were not parsed keeps each line as text, for example
"4 tablespoons (57g) butter, softened". The scale buttons now change the
amounts in that text: the leading amount, a range ("2-3"), amounts after
"plus", and conversions in parentheses ("(57g)" becomes "(114g)" at 2x). A size
right after a count ("1 (14 oz) can") is the size of one item and does not
change. A line that does not start with an amount, such as "salt to taste",
does not change.

## Labels

Both features need labels for each recipe: the canonical dish, course, dish
type, cuisine, main ingredient, and the weight in grams and role of each
ingredient. The server makes rule-based labels for each new or changed recipe.
For better labels, run the offline labeler, which uses the GitHub Copilot SDK:

```bash
export MEALIE_TOKEN=...   # API token of a user with "manage group" permission
uv run dev/scripts/insights_label_recipes.py --base-url http://127.0.0.1:9000 --upload
```

The labeler needs a signed-in GitHub Copilot CLI. It caches labels in
`~/.local/state/mealie-insights/labels.jsonl`, and labels only recipes that
are new or changed. Use `--upload-only` to send the cached labels again.

## API

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/api/insights/status` | Number of recipes, labeled recipes, and dishes with versions |
| `PUT` | `/api/insights/labels` | Upload labels (needs "manage group" permission) |
| `GET` | `/api/insights/dishes` | Dishes with two or more versions |
| `GET` | `/api/insights/dishes/{dish}/blend` | Blend of a dish |
| `GET` | `/api/insights/recipes/{slug}/blend` | Blend of the dish of a recipe |
| `GET` | `/api/insights/find` | Find: filtered recipe cards with counts for each filter value |
| `GET` | `/api/insights/discover` | Discover state: next card, profile, recommendations |
| `POST` | `/api/insights/discover/swipes` | Record a swipe |
| `POST` | `/api/insights/discover/undo` | Undo the last swipe |
| `POST` | `/api/insights/discover/reset` | Start a new week |
| `PUT` | `/api/insights/discover/asks` | Set this week's cravings and things to leave out |
| `PUT` | `/api/insights/discover/ratings` | Rate a trait from -2 (really don't like it) to 2 (really love it), or `null` to remove the rating |
| `GET` | `/api/insights/recipes/{slug}/weights` | Grams and scaling (percentage of the base) of each ingredient of a recipe |
| `GET` | `/api/insights/dishes/{dish}/network` | Ingredient network, clusters, and groups of a dish |
| `GET` | `/api/insights/dishes/{dish}/elevate` | Balance and suggestions for the blend of a dish |
| `GET` | `/api/insights/recipes/{slug}/elevate` | Balance and suggestions for a recipe |
| `GET` | `/api/insights/recipes/{slug}/chef-notes` | Chef's elevations and steps of a recipe (`stale` is true when the recipe changed after the notes were written) |
| `GET` | `/api/insights/chef-notes` | All recipes with chef's notes |
| `PUT` | `/api/insights/chef-notes` | Upload chef's notes (needs "manage group" permission) |
| `POST` | `/api/insights/dishes/{dish}/cook` | Cook mode: scaled ingredients and steps |
| `POST` | `/api/insights/plan` | Plan dinners for a week (`nightTerms` gives the search words for each night) |

`/api/insights/find` takes these query parameters: `cuisine`, `family`
(course), `kind` (type, as `family/kind`), `mainIngredient`, and `source` (the
website domain, or `none`), which you can give more than one time; the flags
`liked`, `untried`, `quick`, `vegetarian`, and `includePassed`; `q` (search
text); `sort` (`best`, `newest`, `quick`, `name`, or `random`); `seed` (for
`random`); `page`; and `perPage` (1 to 200, default 48). The response has the
recipes of the page, the total, and the facets. The count of each facet value
is the number of results with the other filters and that value applied.

The blend, elevate, and cook endpoints take `require` and `avoid` lists of
ingredient names (query parameters for `GET`), and `exclude` for recipe IDs.

## Data and attribution

The ingredient pairing data is from
[FlavorGraph](https://github.com/lamypark/FlavorGraph) by Park et al.,
"FlavorGraph: a large-scale food-chemical graph for generating food
representations and recommending food pairings", *Scientific Reports* 11, 931
(2021), licensed under the Apache License 2.0. The fork keeps the ingredients
that occur in your recipes and their pairs, in
`mealie/services/insights/data/flavorgraph.json`. To build the data again:

```bash
uv run dev/scripts/insights_flavor_atlas.py
uv run dev/scripts/insights_flavorgraph.py
```

The flavor atlas script reads the ingredients from the label cache of
`insights_label_recipes.py`, so run the labeler first. It needs a signed-in
GitHub Copilot CLI and caches its answers in
`~/.local/state/mealie-insights/atlas.jsonl`. Run the FlavorGraph script after
the atlas: it keeps the FlavorGraph ingredients that match an ingredient of the
labels or of the atlas. `data/NOTICE` lists the changes to the FlavorGraph
data, and `data/FLAVORGRAPH_LICENSE` is its license.
