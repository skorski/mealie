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
  shape, total time, source and status. On a phone, tap **Filters**.
- **Like This, But…** on a card lists the nearest bread that is wetter,
  stiffer, richer or leaner.
- Tick up to three cards and tap **Compare** to see their formulas side by
  side.
- **Map** plots every bread on two traits that you choose. Tap a dot to see the
  breads at that spot.

### Baker panel

A bread or pizza dough opens on the normal recipe page, the same as all other
recipes. The **Classic** and **Modernist** layouts, favorites, ratings, edit,
cook mode and the timeline work the same. Old links to `/bread/{recipe}` go to
the recipe page and keep the scale.

When Mealie finds a dough in the recipe, the page also shows a **Baker** section
above the ingredients. Its top line sums up the bake: the pieces, the
hydration, the yeast and the ready time. The section contains the parts that
are different for dough:

- **What Are You Making?** Set how many of each item you want, for example
  2 challah loaves and 12 rolls. Each item has a weight that you can change.
  You can also scale by total dough, by the flour you have, or add extra for
  waste. Below, **Divide and Shape** gives the weight of each piece. A braid
  also gives the weight of each strand.
- This is the scale for the whole page. The page's own serving scale is hidden
  for doughs, so there is one scale control. In **Cook Mode** the normal
  ingredient list and scale come back.
- **Ingredients** is the formula in grams for what you are making, with
  bakers' percentages. It shows the total dough, the hydration and the yeast;
  select **More** for the total flour, listed hydration, fat, sugar and whole
  grain. Change a percentage and the grams rebalance; the number and weight
  of the pieces stay the same. Flour is always 100%. When the dough has a
  preferment, the table has **Build** and **Final Mix** columns.
- The recipe's own ingredient list moves behind **Show the Recipe's List** in
  the ingredients column, so the ingredients do not show twice.
- **Flour Mix**, under the formula, changes the flours. The sliders always add
  up to 100%.
- **Extras** lists the lines that are not part of the dough, by type: topping,
  filling, glaze or icing, wash, boil, for the pan, for frying, sauce and for
  serving.
- **Timeline** is the recipe's steps with a start time for each, starting
  now, and what to add at each step. See [Timeline](#timeline).
- When you change the formula, the flour mix or the timeline, a bar shows at
  the top of the section. **Save Changes** writes the changes into the recipe
  at this scale, **Save as New Recipe** keeps the original, and **Discard**
  goes back to the recipe.

#### Timeline

The timeline puts the preferment, the yeast and the schedule in one place.
It reads the recipe's steps:

- Steps named for a sponge, poolish, biga, levain or preferment that take
  30 minutes or more are the **preferment build**. A step such as "ferment at
  27 °C for 3 hours, then refrigerate overnight" becomes 3 warm hours at 81 °F
  and the rest in the fridge.
- Steps named **Bulk**, **Rise** or **Ferment** are the bulk rise, steps named
  **Proof** are the final proof, and a proof or rise in the fridge is fridge
  time. The first temperature in a step's text is its temperature.
- The first mixing step is where the yeast goes in.
- The first step with an oven temperature, such as "bake at 190 °C (375 °F)
  for 25–30 minutes", is the bake.

The timeline is a recipe card, in the style of Modernist Cuisine and Cooking
for Engineers: what goes in, with grams, on the left, and the numbered steps
on the right. The steps are grouped by what they make: the preferment (named
for it, such as **Sponge** or **Poolish**), the **Dough**, and the **Bake**.
The preferment's flour, water and yeast are at the step that builds it, and
the group ends with what it makes, such as "Makes Sponge 507 g", and when it's
ready. The step that mixes the final dough lists the preferment first, with
"from step 2" (or "on hand"), then the rest of the dough. Extras such as an
egg wash are at the step that names them. A step's linked ingredients come
first; otherwise, an ingredient goes to the step whose text names it. The
calculated yeast is highlighted with its percentage. On a phone, each step
shows what goes in, then the recipe's text.

Each step leads with what to do; its start time is small, on the right. At
the top, the ready time and the oven temperature sit side by side. For a pizza
the bake has no time of its own, so the top says **Into the oven**. The oven
shows again at the bake step, in both °F and °C, with the bake time and when
to preheat: 45 minutes before, or an hour for an oven at 500 °F (260 °C) or
hotter. A thin line under them shows the shape of the whole bake: amber while
the dough rises warm, slate blue in the fridge, and ember at the oven. Notes
such as "the rise is fitted to your time" show as one line under the header.

For doughs with commercial yeast, the timeline calculates the yeast by
default. The settings come from the recipe and read as a phrase under each
step, such as "3 h at 81°F, then 21 h in the fridge", "Mix to a dough
temperature of 77°F" or "24 h in the fridge at 38°F". A setting you can change
has a dotted underline. Select it to open its settings, change them, and
select **Apply** (or press Enter); **Cancel**, Escape or clicking away leaves
it as it was. When you change one, the step times, the start time and the yeast
all change together. The mixing step also shows the water temperature for
that dough temperature, by hand and in a stand mixer. The yeast for the final
mix shows at the mixing step, and the yeast for the preferment at the
preferment step. The calculated yeast lines are marked **Calculated** in the
formula. See [Yeast and timing](#yeast-and-timing).

- **Then Fridge**, in the bulk rise's settings, adds a cold rise after the
  bulk rise when the recipe has none. Set it to 0 for none.
- **Keep Yeast as Written** keeps the recipe's yeast and its step times; the
  settings show as plain text.
  **Calculate Yeast** turns the calculator back on.
- **Reset to Recipe** goes back to the times in the recipe's steps.
- Your times are saved per recipe on this device. The calculated yeast counts
  as a change to save only after you change the timeline.

The preferment group's header sums it up, such as "Build 507 g, 35% of the
flour". Select **Change** there, then **I'll Build It** to build it with the
recipe, or **I Have Some Ready** to use a preferment that you already have.
With a preferment ready, type its grams and hydration, or select **Use
Target**. Its build steps are skipped, and the mixing step shows what to add
to the bowl; see [Preferment on hand](#preferment-on-hand). It opens by itself
when it needs the grams or there's a warning. When the recipe has no
preferment, select **Add One** and its flour and water come out of the bowl.
For a pizza, **Change** or **Add One** sets the preferment's kind, share and
hydration.

A sourdough levain stays as written: the timeline shows the recipe's step
times, and you can still use a levain that you have.

The timeline starts now and shows in large type when the bread will be
ready. To finish at a set time, open the timing button (**Start Now**),
select **Be Ready By**, and choose a date and time. It shows how many hours
you have. Then choose one:

- **Fit the rise to my time** changes the rise to fit the hours you have, and
  the yeast changes to match, so you start now. With less time, the dough's
  fridge time goes first, then the preferment's fridge time, then the bulk
  rise and the proof shrink together, to 1 hour and 30 minutes at least. With
  more time, the fridge time grows; without fridge time, the room rise grows
  up to 8 hours and the rest goes in the fridge. A setting whose hours were
  fitted is tagged **fitted**; its hours can't be changed while it is on, but
  the temperatures can. Turn it off and the recipe's hours come back. If even the shortest
  rise doesn't fit, the timeline says how long the bake needs and keeps the
  recipe's times. The rise is fitted only when the yeast is calculated.
- **Keep the recipe's times** keeps the times and the yeast, and works back
  from the ready-by time to tell you when to start. If that start has passed,
  the timeline says so.

**°F** and **°C** switch the unit everywhere; it starts in °F for a US English
language and in °C otherwise.

### Extras

Many bread recipes list more than the dough: a topping, a filling, an icing,
an egg wash, a boil bath for bagels or oil for the pan. Mealie finds these lines
and keeps them out of the dough. They do not count in the flour, the dough
weight or the bakers' percentages. A missing amount on an extra does not send
the recipe to review.

Mealie finds extras from these signs, in this order:

1. The ingredient section title, for example *Topping*, *Filling*, *Glaze*,
   *Egg Wash* or *For Serving*.
2. Words in the line, for example "for brushing", "for dusting", "for the
   pan", "to sprinkle", "egg wash", "everything bagel seasoning", "flaky salt"
   or "for frying".
3. The position of the line. In a recipe with no sections, the extras usually
   come after the dough. When a second sugar, liquid, fat or egg starts after
   the dough, Mealie marks it and the lines after it as extras. It does not do
   this when the later lines contain yeast, starter, much flour or much liquid
   with no sign of an extra.
4. The weights. Fat that weighs more than the flour is for frying. When there
   is more than one water line, water that weighs more than the flour is a boil
   bath.

Lines with no amount, such as zest or "salt to taste", are **as needed**. They
do not count in the dough.

### Check

A bread gets a **Check** badge when Mealie cannot be sure of the numbers:

- A dough line has no weight and Mealie cannot estimate it.
- The recipe has no flour weight.
- The totals are too high to be correct: effective hydration more than 200%,
  or a total of more than 450%.

Breads with a **Check** badge stay on the Bread page with estimated numbers.
Use the **Status** filter to show only the breads that are ready or only the
breads to check. The Baker panel of such a bread shows a warning and a link to
**Review**.

When the rules change, Mealie reads all the recipes again after the update.
You do not have to do anything.

### Review

Some lines cannot be read without help, for example "Water" with no amount.
**Review** lists these recipes. For each line, type the grams, or mark it
**Dough**, **Finish** or **Not Dough**. Your answer stays when the recipe is
edited later. Tap **Not a Dough** to take a whole recipe out of Bread.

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
Toppings** (cheese, accent cheese and up to two toppings) and **Finish**.

- Tap a choice to lock it. Tap it again to open it. Locks are kept in the page
  link, so you can bookmark a pizza.
- After each change, the open choices re-rank around what you locked. Each
  choice shows how well it is known: **Classic**, **Works** or **New Pairing**.
- Choices that clash with a lock move into **Unlikely**, with the reason, for
  example "Hot Honey and Anchovy clash."
- **Accent Cheese** adds a second cheese to the main one, such as blue cheese
  under the mozzarella on a buffalo chicken pizza, or ricotta in dollops on a
  red pie. Lock one and pick where it goes:
    - **Under**: scattered first, so it melts under the main cheese.
    - **Mixed in**: tossed with the main cheese.
    - **Dollops**: spooned on top of the cheese.
    - **After bake**: added after the bake, like grated pecorino.

  Each cheese has its own placement, for example gorgonzola goes under and
  ricotta in dollops. When the accent is open, a suggestion gets one only if it
  pairs well with the pizza (Works or Classic) and raises the score by at least
  1 point. Choose **No Accent** to keep a single cheese. A garlic, cream and
  ricotta layer under the cheese is a sauce: use **Ricotta Cream**.
- **Use What I Have** shows only foods that are marked *on hand* in Mealie.
  **Vegetarian** leaves out meat and fish. **Exclude Ingredients** leaves out
  any food that you pick.

Below the columns:

- **Complete My Pizza** (or **Surprise Me** when nothing is locked) gives five
  different pizzas that keep every locked part. Each one explains why it works.
- **Wildcards** are less familiar pizzas. At least half of their pairs are
  new, they cover at least four of the six jobs (rich, savory, sharp, sweet,
  kick and crunch), and they keep one familiar pairing. Their cheese must melt
  into a real cheese layer, so goat cheese, feta, gorgonzola or stracciatella
  is never the only cheese. Wildcards rank first by how well their parts pair,
  then by how well the cheese melts, the taste balance and the textures. Turn
  them off with **Show Wildcards**.
- **Balance** shows the tastes of the locked parts and one tip.
- **Weights and Steps** gives the dough and topping weights for your pan size
  and number of pizzas, and the build steps in the right order for the style.
  For example, a Detroit pizza puts the cheese to the edges first and the
  sauce on top in stripes. The main cheese keeps the style's full cheese
  weight. The accent cheese adds a quarter of that weight, or a tenth after
  the bake. The steps follow its placement.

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

The starter pairings and clashes include the ones from a review of 1000
wildcard pizzas: pairs that the reviewers kept praising, such as soppressata
with caramelized onion, and clashes that they kept faulting, such as barbecue
sauce with feta. A clash that a reference pizza uses was left out. Your own
pairings always win over the starter ones.

Each cheese has a melt value from 0 (does not melt, such as feta) to 3 (melts
and stretches, such as mozzarella). Change it with the `melt` field of
`PUT /api/pizza/components/{item_id}`. A cheese without a value counts as 2.
Its `accentPlacement` (`under`, `mixed`, `dollops` or `after`) sets where it
goes as an accent cheese. A cheese without a placement is mixed in.

New starter parts, such as Ricotta (the cheese) and Buffalo Sauce, are added
to groups that already have pizza data one time, when Mealie starts. A part
that you delete afterwards is not added again.

### Dough balls

The **Dough Calculator** tells you how much dough to make and what goes in
it. To open it, use one of these:

- In the sidebar, select **Pizza → Dough Calculator**, or **Bread → Dough
  Calculator** to open it set to **By Product**.
- On the Pizza Builder or Saved Builds page, select **Dough Calculator**.
- In **Weights and Steps**, select **Open in Dough Calculator**. The
  calculator opens with the style, size, number of pizzas and dough recipe
  of the build.

The page keeps your last inputs in this browser. **Reset Calculator** sets
all inputs back to the defaults.

#### Balls and size

1. Type the number of dough balls (or pans).
2. Select how to set the dough weight:
    - **From Pizza Size**: select a style, or **Custom**. Type the diameter
      (round) or the length and width (pan) in inches, and the dough in grams
      per square inch (the thickness factor). The style gives the thickness
      factor.
    - **Ball Weight**: type the weight of one ball in grams.
    - **By Product**: set how many of each product you want, with − and +:
      Loaf (850 g), Roll (50 g), Pizza 16 in (685 g), Dutch Oven (1150 g)
      and Bagel (120 g). Type a different weight to change it. The weights
      are saved in this browser and the Baker panel uses them too. The dough
      is the sum of count × weight of each product. The number of balls is
      not used in this mode.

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

The calculator rounds yeast to 0.01 g. It rounds other ingredients to 1 g,
but ingredients less than 10 g to 0.1 g.

#### Yeast and timing

The Dough Calculator and the Baker panel use the same yeast calculator and
the same **Timeline**: the preferment build, mixing, bulk rise, the fridge,
the warm-up or final proof, and the bake, starting now or ready at a set
time, with what to add at each step and the oven temperature. Type the
hours and temperature in each step, and the temperature of the **Dough After
Mixing**. Select **°F** or **°C**. The calculator then gives the commercial
yeast for the final mix and, with a poolish, biga or sponge, the yeast for the
preferment. In the Dough Calculator, choose the yeast type, a different yeast
%, and the bowl allowance in the **Yeast** card.

The calculator uses the yeast prediction model by Craig ("TXCraig1") from the
[Pizza Making Forum](https://www.pizzamaking.com/forum/index.php?topic=26831.0):

1. Yeast speed at a temperature T (°C) is a × x^b × e^(c × x), where
   x = 45 − T, a = 0.02645608, b = 2.037020784 and c = −0.198964236. The speed
   is highest near 35 °C (95 °F).
2. Each hour counts as (speed at its temperature ÷ speed at 70 °F) hours at
   70 °F. With a fridge, the bulk rise is before the fridge and the final
   proof after it. The proof is the hours in the proof step; without one, it
   is the last room hours (up to 3, at most half).
3. The dough does not change temperature at once. It starts at the dough
   temperature after mixing and moves toward the room or fridge temperature.
   The chart assumes a dough mixed at 77 °F (25 °C), so the calculator adds
   the difference between your dough and a dough mixed at 77 °F. A large
   dough changes temperature more slowly than a ball.
4. Instant dry yeast % = 0.048 × (equivalent hours ÷ 12)^−1.6. So 0.048%
   instant dry yeast is ready in 12 hours at 70 °F.
5. A short schedule needs more yeast than the chart, which is made for long
   pizza doughs: the % is multiplied by 1 + 4.5 × e^(−hours ÷ 2). This is
   about 2 times at 3 hours, 22% more at 6 hours and 3% more at 10 hours.
   The limits are 0.003% and 3%.
6. Active dry yeast = instant dry yeast ÷ 0.762. Fresh yeast = instant dry
   yeast × 2.381 ÷ 0.762 (about 1.31× and 3.12×).
7. **Your Adjustment** (for example, +20% or −15%) changes all of the yeast
   for your flour, kitchen and taste. It is saved on this device and used in
   both places.

For example, 500 g flour that rises for 12 hours at 70 °F needs 0.24 g
(0.048%) instant dry yeast. With 2 hours at room temperature and 24 hours in
a 39 °F fridge, a dough mixed at 78 °F needs 0.25% and a dough mixed at
70 °F needs 0.31%.

The calculator also shows the water temperature for the dough temperature
you want: water = 3 × dough − 2 × room − friction. The friction is 7 °F by
hand and 22 °F with a mixer.

**Preferments.** A poolish, biga, sponge or pâte fermentée has its own clock:
type its warm hours and temperature, and any fridge hours after (each type has
a default, for example 14 hours at 70 °F for a poolish). Fridge hours count
at the fridge temperature, as for the dough. The calculator gives its yeast as a % of
the preferment flour, from the same model. A ripe preferment brings its yeast
into the final mix: at least 0.33% instant dry yeast on the preferment flour.
The calculator subtracts this from the yeast the final mix needs. When the
preferment brings enough yeast, the final mix needs no more yeast and a note
shows.

Sourdough starter does not use this model. The starter % suggestion is
20 × 7 ÷ equivalent hours, rounded to 0.5%, with limits of 5% and 30%. One
room hour counts as 2^((temperature − 70) ÷ 18) hours and one fridge hour as
0.2 hours.

When you use a starter, its flour and water come from its hydration (100% by
default: half flour, half water). The calculator removes this flour and water
from the main flour and water, so the total hydration does not change.

#### Preferment

- With a starter, the starter is the preferment.
- With commercial yeast, select a **Preferment** (poolish, biga, sponge…) at
  the first step of the timeline, its **Share of Flour** % and its
  **Hydration**. A recipe with a preferment fills these in. Preferment = total
  flour × share of flour % ÷ 100 × (1 + hydration ÷ 100).
- Select **I Have Some Ready** and type the **Preferment on hand** in grams,
  or select **Use Target**. The ingredients table then has a **Grams** column
  (what the formula calls for) and a **Final Mix** column (what to add with
  the preferment you have).

#### Preferment on hand

The Dough Calculator and the Baker panel use the same math.

1. The formula gives the total flour and water, including the flour and water
   in the preferment that the formula needs (the target).
2. The preferment you have is split by its hydration: flour = grams ÷ (1 +
   hydration ÷ 100), water = grams − flour.
3. Bowl flour = total flour − preferment flour. Bowl water = total water −
   preferment water. The salt, yeast and other ingredients do not change.

For example, the recipe has 1000 g flour and 700 g water, with 200 g levain at
100%. You have 150 g (75 g flour, 75 g water). The bowl gets 925 g flour and
625 g water: 25 g more flour and 25 g more water than with 200 g of levain.
With 250 g, the bowl gets 25 g less of each.

When the recipe has no preferment, the target is 0 and all of the flour and
water of your preferment come out of the bowl. When your preferment has a
different hydration than the recipe's, the total hydration of the dough stays
the same. The bowl amounts never go below 0: when the preferment has more
flour or water than the dough allows, a warning shows how much more, and the
dough is heavier by that amount.

You can type your own yeast %. When a recipe gives a yeast %, the calculator
uses it. Select **Use Suggested** to use the suggestion. Select **How This
Works** to read the model on the page.

!!! warning "Limits of the yeast model"
    The model is only a guide. Flour, salt, sugar, fat, starter strength and
    the yeast itself all change how fast dough rises. The model does not know
    these values. The short-schedule factor and the preferment amounts are
    estimates. Watch the dough, not the clock. When you know an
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
