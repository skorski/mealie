# Bread and Pizza

This fork adds two workspaces to the sidebar: **Bread** and **Pizza**. They work
on your normal Mealie recipes. When you add, edit or delete a recipe, Bread and
Pizza update in the background. Nothing in them needs AI.

## Start with data

Mealie adds the Baker formulas and all the pizza data to each group one time:
when the group has no pizza styles and no pizza components. This occurs when
Mealie starts, and every 5 minutes for a new group. You do not have to do
anything.

| Data | What it adds |
| --- | --- |
| **Baker Formulas** | Nine bread and pizza formulas in grams, baking profiles for flours, fats and sweeteners, and the default dough items (loaves, rolls, buns, bagels, challah). |
| **Pizza Data** | Ten pizza styles, 79 components with tastes, curated pairings and clashes, and 24 reference pizzas. Two styles, Your Pizza Dough and Sfincione, use the Baker formulas. |

The formulas and reference pizzas are normal recipes. You can edit or delete
them. Mealie does not add them again after they are deleted.

To add items that are missing, use **Add Baker Formulas** or **Add Pizza Data**.
These buttons are in three places:

- During first-time setup, on the last page.
- On **Data Management → Recipes**, in the Bread and Pizza card.
- On the Bread page, in the **More Actions** menu.

A repeat run adds only what is missing and keeps your changes.

When Mealie starts, it reads all the recipes that are new or changed. A library
of 5,000 recipes takes about 10 minutes. Until then, the Bread page says how many
recipes are left. After that, Mealie reads changed recipes in the background,
about 500 every 5 minutes. An administrator can choose **Rescan Library** in the
**More Actions** menu on the Bread page to read all of them again.

## Bread

### Shelves

The Bread page puts each bread on a shelf by what is in the dough:

| Shelf | Rule |
| --- | --- |
| Crusty and Lean | Little fat or sugar |
| Wet and Open | Effective hydration 74% or more |
| Stiff and Chewy | Effective hydration under 55% |
| Soft and Everyday | Fat and sugar 4% or more |
| Sweet and Rich | Fat and sugar 20% or more |
| Whole Grain | Whole-grain flour 30% or more |

Each card shows a fingerprint: water, fat, sugar, egg and dairy, and whole
grain as bakers' percentages. **Effective hydration** counts the water in milk,
eggs, butter and honey too, so an enriched dough and a lean dough compare
fairly.

- **Filters** narrow the list by enrichment, flour, leavening, preferment,
  shape, total time and source. On a phone, tap **Filters**.
- **Like This, But…** on a card lists the nearest bread that is wetter,
  stiffer, richer or leaner.
- Tick up to three cards and tap **Compare** to see their formulas side by
  side.
- **Map** plots every bread on two traits that you choose. Tap a dot to see the
  breads at that spot.

### Workbench

Open a bread to scale it.

- **What Are You Making?** Set how many of each item you want, for example
  2 challah loaves and 12 rolls. Each item has a weight that you can change.
  You can also scale by total dough, by the flour you have, or add extra for
  waste.
- **Divide and Shape** gives the weight of each piece. A braid also gives the
  weight of each strand.
- **Formula** shows bakers' percentages and grams. Change a percentage and the
  grams rebalance; the number and weight of the pieces stay the same. Flour is
  always 100%.
- When the dough has a preferment, the formula has **Build** and **Final Mix**
  columns. Turn on **I Have This Much Starter** to build the formula around the
  starter you have.
- **Flour Mix** changes the flours. The sliders always add up to 100%.
- **Steps** come from the recipe. When the steps have times, set **Ready By**
  and Bread plans backward to when each step starts.
- **Save Changes** updates the recipe at this scale. **Save as New Recipe**
  keeps the original. You can also add the scaled recipe to a meal plan or a
  shopping list.

### Review

Some lines cannot be read without help, for example "Water" with no amount, or
a filling in a recipe that has no ingredient sections. **Review** lists these
recipes. For each line, type the grams, or mark it **Dough**, **Finish** or
**Not Dough**. Your answer stays when the recipe is edited later. Tap
**Not a Dough** to take a whole recipe out of Bread.

## Find Breads: the two sources

**Find Breads** brings a formula in from a baking site. Each import is a normal,
private recipe with a link to the original and a source badge.

| Source | How it works |
| --- | --- |
| King Arthur Baking | **Paste from your browser.** The site's terms do not allow automated access, so Mealie never contacts it. Open the recipe in your browser, then paste the page source or the ingredient list. The link is optional and is kept for credit. |
| The Fresh Loaf | **Import one page by link.** Paste the link to one post. Mealie reads the main post only, never the comments. You can also tap **Paste Instead** and paste the page. |

Sections such as *Levain* and *Final Dough* are kept, so a preferment is not
mixed into the final dough. If a forum post has no amounts, the import stops
with "No formula found in this post". Mealie does not guess missing amounts.
When one or more lines need a check, the import says so and the recipe goes to
Review.

Mealie's normal **Import from URL** page is not changed.

## Pizza

### Builder

The Pizza Builder has four columns: **Base** (the style), **Sauce**, **Baked
Toppings** (cheese and up to two toppings) and **Finish**.

- Tap a choice to lock it. Tap it again to open it. Locks are kept in the page
  link, so you can bookmark a pizza.
- After each change, the open choices re-rank around what you locked. Each
  choice shows how well it is known: **Classic**, **Works** or **New Pairing**.
- Choices that clash with a lock move into **Unlikely**, with the reason, for
  example "Hot Honey and Anchovy clash."
- **Use What I Have** shows only foods that are marked *on hand* in Mealie.
  **Vegetarian** leaves out meat and fish. **Exclude Ingredients** leaves out
  any food that you pick.

Below the columns:

- **Complete My Pizza** (or **Surprise Me** when nothing is locked) gives five
  different pizzas that keep every locked part. Each one explains why it works.
- **Wildcards** are less familiar pizzas. At least half of their pairs are
  new, they cover at least five of the six jobs (rich, savory, sharp, sweet, kick
  and crunch), and they keep one familiar pairing. Turn them off with
  **Show Wildcards**.
- **Balance** shows the tastes of the locked parts and one tip.
- **Weights and Steps** gives the dough and topping weights for your pan size
  and number of pizzas, and the build steps in the right order for the style.
  For example, a Detroit pizza puts the cheese to the edges first and the
  sauce on top in stripes.

**Save Build** keeps the locks. **Save as Recipe** writes a normal Mealie
recipe with the weights in grams and the steps. **Saved Builds** lists your
builds. Rate a build after you bake it.

### Pairings

Tap the pairing icon next to any choice, or **Pairings** on a food in
**Data Management → Foods**, to open the pairing explorer for that food:

- A graph of its pairings by level, with clashes on the outer ring.
- Lists by level. You can change a level or add your own pairing. Your
  pairings are marked **Yours**. Pairs that occur together in your recipes are
  marked **In Your Recipes**.
- **Untested, But Fills a Gap**: foods with no pairing yet that add two or
  more jobs this food lacks.
- **Groups** and **Reference Pizzas** that use the food.

## API

Both workspaces have API routes under `/api/baking` and `/api/pizza`. See the
interactive API documentation at `/docs` on your server.
