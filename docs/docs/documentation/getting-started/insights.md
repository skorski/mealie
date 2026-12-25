# Recipe Blends and Discover

This fork adds two features to Mealie v3.33.0. They keep their data in
`DATA_DIR/insights.db`, a separate SQLite file. They do not change the Mealie
database, so you can go back to the official image at any time.

## Recipe Blends

When your recipes have two or more versions of the same dish, **Recipe Blends**
(in the sidebar) combines them into one recipe:

- The **base** is the largest ingredient that most versions share: flour for
  baked goods, or the protein for dishes such as bolognese. When versions use
  different flours or proteins, the base is the total of that group.
- Each ingredient shows its **bakers' percentage**: its weight as a percentage
  of the base weight. The range bar has one dot for each version, and the
  median is marked.
- The **combined recipe** uses the median percentage of each ingredient that
  at least half of the versions use, scaled to a standard base weight.
- The **presence matrix** shows which version uses which ingredient.
- Turn versions off to see how the ranges change.

A recipe page shows a banner that opens the blend when the dish has two or
more versions.

## Discover

**Discover** shows one recipe card at a time. Swipe right (or press →) to like
a recipe, and swipe left (or press ←) to pass. Backspace undoes the last swipe.

Discover fits a Bayesian preference model (a probit model with a Laplace
approximation) on the course, dish type, cuisine, and main ingredient of each
recipe. For the next card, it picks the recipe with the highest expected
information gain, so it first finds the course you like (for example
desserts), then the dish type (cookies or pies), and then the cuisine and main
ingredient. After about 40–50 swipes the profile is clear, and Discover
recommends recipes that you will probably like. Swipes, the profile, and the
predictions are stored on the server for each user.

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
| `GET` | `/api/insights/discover` | Discover state: next card, profile, recommendations |
| `POST` | `/api/insights/discover/swipes` | Record a swipe |
| `POST` | `/api/insights/discover/undo` | Undo the last swipe |
| `POST` | `/api/insights/discover/reset` | Start again |
