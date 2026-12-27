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

### Dough balls

The **Dough Calculator** tells you how much dough to make and what goes in
it. To open it, use one of these:

- In the sidebar, select **Pizza → Dough Calculator**.
- On the Pizza Builder or Saved Builds page, select **Dough Calculator**.
- In **Weights and Steps**, select **Open in Dough Calculator**. The
  calculator opens with the style, size, number of pizzas and dough recipe
  of the build.

The page keeps your last inputs in this browser. **Reset Calculator** sets
all inputs back to the defaults.

#### Balls and size

1. Type the number of dough balls (or pans).
2. Select how to set the ball weight:
    - **From Pizza Size**: select a style, or **Custom**. Type the diameter
      (round) or the length and width (pan) in inches, and the dough in grams
      per square inch (the thickness factor). The style gives the thickness
      factor.
    - **Ball Weight**: type the weight of one ball in grams.

The calculator always shows the ball weight, the area and the thickness
factor.

- Area of a round pizza = π × (diameter ÷ 2)².
- Area of a pan pizza = length × width.
- Ball weight = area × thickness factor (g/in²).

#### Formula

- **Style Defaults**: 100% bread flour (00 flour for Neapolitan), with the
  hydration, salt and oil of the style.
- **From a Recipe**: select a pizza dough recipe with a ready baking profile.
  The calculator uses the baker's percentages of the recipe: each flour,
  the hydration, salt, oil, sugar, yeast or starter, and extras such as
  diastatic malt. All liquids count as water at the effective hydration of
  the recipe.

You can change each percentage.

The calculator adds a bowl allowance (default 2%) for dough that stays in
the bowl and on the bench:

- Dough to mix = balls × ball weight × (1 + allowance ÷ 100).
- Total % = 100 + hydration + salt + oil + sugar + extras + yeast.
- Flour = dough to mix × 100 ÷ total %.
- Each other ingredient = flour × its % ÷ 100.

The calculator rounds yeast to 0.1 g. It rounds other ingredients to 1 g,
but ingredients less than 10 g to 0.1 g.

#### Yeast and timing

Type the hours at room temperature, the hours in the fridge and the room
temperature in °F. The calculator suggests a yeast amount for this plan.
The model is simple and careful:

1. The reference is 0.45% instant dry yeast for a dough that rises for 7
   hours at 70 °F.
2. Yeast works about two times faster for each 18 °F (10 °C) of warmth. One
   room hour counts as 2^((temperature − 70) ÷ 18) hours at 70 °F.
3. One fridge hour counts as 0.2 hours at 70 °F.
4. Equivalent hours = room hours × 2^((temperature − 70) ÷ 18) + fridge
   hours × 0.2. The minimum is 1 hour.
5. Instant dry yeast % = 0.45 × 7 ÷ equivalent hours. The limits are 0.02%
   and 2%.
6. Active dry yeast = instant dry yeast × 1.25. Fresh yeast = instant dry
   yeast × 3.
7. Sourdough starter (100% hydration) % = 20 × 7 ÷ equivalent hours,
   rounded to 0.5%. The limits are 5% and 30%.

For example, 2 hours at 70 °F and 24 hours in the fridge give 6.8 equivalent
hours and 0.46% instant dry yeast.

When you use a starter, half of the starter is flour and half is water. The
calculator removes this flour and water from the main flour and water, so the
total hydration does not change. If the starter has more water than the
formula, the calculator shows a warning.

You can type your own yeast %. When a recipe gives a yeast %, the calculator
uses it. Select **Use Suggested** to use the suggestion. Select **How This
Works** to read the model on the page.

!!! warning "Limits of the yeast model"
    The model is only a guide. Flour, starter strength, fridge temperature
    and dough temperature all change how fast dough rises. The model does
    not know these values. Watch the dough, not the clock. When you know an
    amount that works for you, type it.

#### Results

The results show the total dough, the ball weight, and a table with the
grams and baker's % of each ingredient. The schedule shows when to mix, let
the dough rise, divide it into balls, put it in the fridge, take it out and
bake. The last part of the room time (up to 3 hours) is the proof after you
divide the dough.

- **Copy as Text** copies the formula and schedule.
- **Print** prints only the results.

## API

Both workspaces have API routes under `/api/baking` and `/api/pizza`. See the
interactive API documentation at `/docs` on your server.
