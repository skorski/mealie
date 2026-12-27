from datetime import UTC, datetime

import pytest

from mealie.repos.repository_insights import FindFeatureRow, FindRecipeRow, MatchRow
from mealie.services.insights import best_match, blend, discover, finder, rules
from mealie.services.insights.features import IngredientFeature, RecipeFeatures
from mealie.services.insights.fingerprint import fingerprint, ingredient_lines


def make_recipe(
    recipe_id: str,
    lines: list[str],
    *,
    dish: str = "pizzelle",
    family: str = "dessert",
    kind: str = "cookie",
    cuisine: str = "italian",
    main: str = "flour-dough",
    source: str = "rules",
) -> RecipeFeatures:
    parsed = rules.parse_lines(lines)
    return RecipeFeatures(
        recipe_id=recipe_id,
        slug=recipe_id,
        name=f"{dish} {recipe_id}",
        image=None,
        recipe_updated="",
        fingerprint=fingerprint(dish, lines),
        source=source,
        dish=dish,
        dish_key=rules.dish_key(dish),
        variant="",
        family=family,
        kind=kind,
        cuisine=cuisine,
        main_ingredient=main,
        vegetarian=True,
        ingredients=[IngredientFeature(p.index, p.line, p.canonical, p.grams, p.optional, p.role) for p in parsed],
    )


PIZZELLE = [
    make_recipe("a", ["2 cups all-purpose flour", "3 large eggs", "3/4 cup sugar", "1/2 cup butter, melted"]),
    make_recipe("b", ["250 g flour", "150 g eggs", "200 g sugar", "100 g butter", "1 tsp anise extract"]),
    make_recipe("c", ["4 cups flour", "6 eggs", "1 1/2 cups sugar", "1 cup vegetable oil"]),
]


@pytest.mark.parametrize(
    "line, canonical, grams",
    [
        ("2 cups all-purpose flour", "flour", 240.0),
        ("3 large eggs", "egg", 150.0),
        ("1 (28 oz) can crushed tomatoes", "crushed tomato", 793.8),
        ("1/2 cup (1 stick) butter, melted", "butter", 113.5),
        ("1 lb ground beef", "ground beef", 453.6),
    ],
)
def test_parse_line_weights(line: str, canonical: str, grams: float):
    parsed = rules.parse_line(0, line)
    assert parsed.canonical == canonical
    assert parsed.grams == pytest.approx(grams, abs=0.1)


def test_parse_line_marks_optional_garnish_without_weight():
    parsed = rules.parse_line(0, "powdered sugar, for dusting (optional)")
    assert parsed.optional
    assert parsed.grams is None


@pytest.mark.parametrize(
    "name, dish",
    [
        ("Nonna's Pizzelle", "pizzelle"),
        ("Chocolate Chip Cookies", "chocolate chip cookie"),
        ("Easy Homemade Brownies", "brownie"),
    ],
)
def test_dish_from_name(name: str, dish: str):
    assert rules.dish_from_name(name) == dish


def test_fingerprint_follows_name_and_ingredient_lines():
    lines = ingredient_lines(["  2 cups flour ", "", None, "3 eggs"])
    assert lines == ["2 cups flour", "3 eggs"]
    assert fingerprint("Pizzelle", lines) == fingerprint("Pizzelle", list(lines))
    assert fingerprint("Pizzelle", lines) != fingerprint("Pizzelle", [*lines, "1 cup sugar"])
    assert fingerprint("Pizzelle", lines) != fingerprint("Waffles", lines)


def test_blend_uses_flour_as_base_and_reports_bakers_percentages():
    result = blend.blend(PIZZELLE)
    assert result.base_ingredient == "flour"
    stats = {s.canonical: s for s in result.ingredients}

    assert stats["flour"].is_base
    assert stats["flour"].percent_median == pytest.approx(100.0)
    assert stats["egg"].percent_min == pytest.approx(60.0)
    assert stats["egg"].percent_max == pytest.approx(62.5)
    assert stats["sugar"].percent_min == pytest.approx(62.5)
    assert stats["sugar"].percent_max == pytest.approx(80.0)

    assert stats["egg"].tier == "core"
    assert stats["butter"].recipe_count == 2
    assert stats["butter"].tier == "common"
    assert stats["anise extract"].tier == "occasional"
    assert not stats["anise extract"].in_combined


def test_blend_scales_combined_recipe_to_requested_base():
    result = blend.blend(PIZZELLE, base_grams=500)
    stats = {s.canonical: s for s in result.ingredients}
    assert result.standard_base_grams == 500
    assert stats["flour"].combined_grams == pytest.approx(500)
    assert stats["egg"].combined_grams == pytest.approx(500 * stats["egg"].percent_median / 100, abs=0.1)


def test_blend_excludes_versions():
    result = blend.blend(PIZZELLE, exclude={"c"})
    assert result.included == ["a", "b"]
    assert "vegetable oil" not in {s.canonical for s in result.ingredients}


def test_blend_uses_all_flours_as_base_when_versions_use_different_flours():
    pancakes = [
        make_recipe("a", ["200 g flour", "150 g milk", "50 g egg"], dish="pancake"),
        make_recipe("b", ["100 g whole wheat flour", "100 g spelt flour", "140 g milk", "50 g egg"], dish="pancake"),
        make_recipe("c", ["180 g self-rising flour", "135 g milk", "50 g egg"], dish="pancake"),
    ]
    result = blend.blend(pancakes)
    assert result.base_is_group
    assert result.base_ingredient == "flour-starch"
    assert result.base_grams == {"a": 200, "b": 200, "c": 180}
    milk = next(s for s in result.ingredients if s.canonical == "milk")
    assert milk.percent_min == pytest.approx(70)
    assert milk.percent_max == pytest.approx(75)


def test_blend_never_uses_water_as_base():
    breads = [
        make_recipe("a", ["500 g bread flour", "650 g water", "10 g salt"], dish="bread"),
        make_recipe("b", ["450 g bread flour", "600 g water", "9 g salt"], dish="bread"),
    ]
    result = blend.blend(breads)
    assert result.base_ingredient == "bread flour"
    assert not result.base_is_group


def dessert_corpus() -> list[RecipeFeatures]:
    recipes = []
    for i in range(6):
        cuisine = ("italian", "american", "french")[i % 3]
        recipes.append(make_recipe(f"cookie{i}", ["1 cup flour"], dish=f"cookie {i}", cuisine=cuisine))
        recipes.append(make_recipe(f"pie{i}", ["1 cup flour"], dish=f"pie {i}", kind="pie", cuisine=cuisine))
        recipes.append(
            make_recipe(
                f"beef{i}",
                ["1 lb ground beef"],
                dish=f"beef {i}",
                family="main",
                kind="casserole",
                cuisine=("italian", "american", "french")[i % 3],
                main="beef",
            )
        )
    return recipes


def test_discover_learns_kind_within_a_course():
    recipes = dessert_corpus()
    swipes = [(f"cookie{i}", "like") for i in range(4)] + [(f"pie{i}", "dislike") for i in range(4)]
    result = discover.evaluate("session", recipes, swipes)

    status = {(t.facet, t.value): t.status for t in result.traits}
    assert status[("kind", "cookie")] == "likes"
    assert status[("kind", "pie")] == "dislikes"
    assert result.predictions["cookie5"][0] > 0.5 > result.predictions["pie5"][0]

    recommended = [r.recipe_id for r, _ in result.recommendations]
    assert set(recommended[:2]) == {"cookie4", "cookie5"}
    assert all(probability >= discover.RECOMMEND_MIN for _, probability in result.recommendations)
    assert not discover.evaluate("session", recipes, []).recommendations


def test_discover_never_offers_a_swiped_recipe_and_is_deterministic():
    recipes = dessert_corpus()
    swipes = [("cookie0", "like"), ("beef0", "skip")]
    first = discover.evaluate("session", recipes, swipes)
    second = discover.evaluate("session", recipes, swipes)

    cards = [c.recipe.recipe_id for c in first.candidates]
    assert cards == [c.recipe.recipe_id for c in second.candidates]
    assert not {"cookie0", "beef0"} & set(cards)
    assert len({c.recipe.dish_key for c in first.candidates}) == len(cards)
    assert set(first.predictions) == {r.recipe_id for r in recipes}


def test_discover_cravings_lead_the_deck_and_left_out_recipes_never_show():
    recipes = dessert_corpus()
    craved = {f"pie{i}": 1 for i in range(6)}
    avoided = {f"beef{i}" for i in range(6)}
    plain = discover.evaluate("session", recipes, [], count=3)
    result = discover.evaluate("session", recipes, [], count=3, craved=craved, avoided=avoided)

    cards = [c.recipe.recipe_id for c in result.candidates]
    assert [c.craved for c in result.candidates][:2] == [True, True]
    assert cards[0].startswith("pie") and cards[1].startswith("pie")
    # Every third card is chosen on information alone, so the deck keeps exploring.
    assert not cards[2].startswith("pie")
    shown = set(cards) | {r.recipe_id for r, _ in result.recommendations}
    assert not shown & avoided
    # A craving is enough for a recommendation before any swipes; the like estimate is unchanged.
    assert {r.recipe_id for r, _ in result.recommendations} <= set(craved)
    assert result.recommendations and result.craved == set(craved)
    assert result.predictions == plain.predictions


def test_discover_ratings_settle_traits_without_swipes():
    recipes = dessert_corpus()
    ratings = {"kind:dessert/cookie": 2, "main:beef": -2}
    result = discover.evaluate("session", recipes, [], ratings=ratings)

    rated = {(t.facet, t.value): t for t in result.traits}
    assert rated[("kind", "cookie")].rating == 2 and rated[("kind", "cookie")].status == "likes"
    assert rated[("main", "beef")].rating == -2 and rated[("main", "beef")].status == "dislikes"
    assert result.predictions["cookie0"][0] > 0.75 > 0.25 > result.predictions["beef0"][0]
    recommended = [r.recipe_id for r, _ in result.recommendations]
    assert len(recommended) == discover.PER_KIND and all(r.startswith("cookie") for r in recommended)
    assert result.progress > discover.evaluate("session", recipes, []).progress
    assert ("kind", "pie", "dessert") in {t[:3] for t in result.rateable}

    # Swipes still count after a rating: disliking cookies pulls the rated trait down.
    swipes = [(f"cookie{i}", "dislike") for i in range(6)]
    after = discover.evaluate("session", recipes, swipes, ratings=ratings)
    assert after.predictions["cookie0"][0] < result.predictions["cookie0"][0]


def test_trait_key_round_trips_trait_label():
    for trait in ("family:dessert", "kind:dessert/cookie", "cuisine:thai", "main:beef"):
        assert discover.trait_key(*discover.trait_label(trait)) == trait
    assert discover.trait_key("kind", "cookie") is None
    assert discover.trait_key("ingredient", "salmon") is None


@pytest.mark.parametrize(
    "url, key, name",
    [
        ("https://www.kingarthurbaking.com/recipes/bread", "kingarthurbaking.com", "King Arthur Baking"),
        ("https://assets.atlasobscura.com/foods/pizza", "atlasobscura.com", "Atlas Obscura"),
        ("www.seriouseats.com/eggs", "seriouseats.com", "Serious Eats"),
        ("https://www.bbcgoodfood.co.uk/recipes/x", "bbcgoodfood.co.uk", "Bbcgoodfood"),
        ("https://the-pasta-blog.com/x", "the-pasta-blog.com", "The Pasta Blog"),
        (None, "none", "Your recipes"),
        ("", "none", "Your recipes"),
    ],
)
def test_find_source_key_and_name(url: str | None, key: str, name: str):
    assert finder.source_key(url) == key
    assert finder.source_name(key) == name


@pytest.mark.parametrize(
    "text, minutes",
    [
        ("45 minutes", 45),
        ("1 hour 10 minutes", 70),
        ("1½ hours", 90),
        ("30 minutes (plus marinating)", 30),
        ("PT1H30M", 90),
        ("2 hrs", 120),
        ("overnight", None),
        (None, None),
    ],
)
def test_find_parse_minutes(text: str | None, minutes: int | None):
    assert finder.parse_minutes(text) == minutes


def find_row(recipe_id: str, **overrides) -> FindRecipeRow:
    values = {
        "recipe_id": recipe_id,
        "slug": recipe_id,
        "name": f"Recipe {recipe_id}",
        "image": "img",
        "org_url": None,
        "total_time": None,
        "total_time_seconds": None,
        "prep_time_seconds": None,
        "perform_time_seconds": None,
        "rating": None,
        "user_rating": None,
        "favorite": False,
        "last_made": None,
        "created_at": None,
    }
    return FindRecipeRow(**(values | overrides))


def find_feature(recipe_id: str, cuisine: str, family: str = "main", kind: str = "pasta") -> FindFeatureRow:
    return FindFeatureRow(recipe_id, "dish", family, kind, cuisine, "beef", False)


def test_find_counts_each_facet_with_the_other_filters():
    rows = [
        find_row("a", org_url="https://seriouseats.com/a", total_time_seconds=20 * 60),
        find_row("b", org_url="https://seriouseats.com/b", favorite=True),
        find_row("c", org_url="https://budgetbytes.com/c"),
        find_row("d", org_url="https://budgetbytes.com/d"),
    ]
    features = {
        "a": find_feature("a", "italian"),
        "b": find_feature("b", "mexican", "dessert", "cookie"),
        "c": find_feature("c", "italian"),
        "d": find_feature("d", "italian"),
    }
    items = finder.build_items(rows, features, {"d": "dislike", "b": "dislike"}, {})
    filters = finder.FindFilters(facets={"cuisine": {"italian"}, "source": {"seriouseats.com"}})
    result = finder.search(items, filters)

    assert [i.row.recipe_id for i in result.items] == ["a"]
    # Cuisine counts keep the source filter: two Serious Eats recipes, one of each cuisine.
    assert result.facet_counts["cuisine"] == {"italian": 1, "mexican": 1}
    # Source counts keep the cuisine filter; the passed recipe d stays hidden.
    assert result.facet_counts["source"] == {"seriouseats.com": 1, "budgetbytes.com": 1}
    assert result.facet_counts["kind"] == {"main/pasta": 1}
    assert result.flag_counts["quick"] == 1
    # A favorite is never hidden as passed, even when its newest swipe is a dislike.
    assert not next(i for i in items if i.row.recipe_id == "b").passed

    shown = finder.search(items, finder.FindFilters(facets={"cuisine": {"italian"}}, include_passed=True))
    assert {i.row.recipe_id for i in shown.items} == {"a", "c", "d"}
    hidden = finder.search(items, finder.FindFilters(facets={"cuisine": {"italian"}}))
    assert {i.row.recipe_id for i in hidden.items} == {"a", "c"}
    assert hidden.flag_counts["passed"] == 1


def test_find_random_order_repeats_for_a_seed():
    rows = [find_row(str(i), image=None if i % 3 == 0 else "img") for i in range(30)]
    items = finder.build_items(rows, {}, {}, {})
    first = [i.row.recipe_id for i in finder.sort_items(items, "random", [], 7)]
    assert first == [i.row.recipe_id for i in finder.sort_items(items, "random", [], 7)]
    assert first != [i.row.recipe_id for i in finder.sort_items(items, "random", [], 8)]
    # Recipes with a picture come first, also in a random order.
    assert {int(recipe_id) % 3 for recipe_id in first[-10:]} == {0}


def match_row(recipe_id: str, **fields) -> MatchRow:
    defaults: dict = {"has_image": False, "favorite": False, "user_rating": None, "rating": None, "created_at": None}
    return MatchRow(recipe_id=recipe_id, **(defaults | fields))


def test_best_match_rank_uses_own_rating_before_group_rating_and_newest_on_ties():
    old, new = datetime(2024, 1, 1, tzinfo=UTC), datetime(2025, 1, 1, tzinfo=UTC)
    rows = [
        match_row("own-low", user_rating=1, rating=5),
        match_row("group-high", rating=5),
        match_row("old", created_at=old),
        match_row("new", created_at=new),
        match_row("passed-favorite", favorite=True),
        match_row("picture", has_image=True, created_at=old),
    ]
    positions = best_match.rank(rows, {}, passed={"passed-favorite"})
    assert sorted(positions, key=positions.__getitem__) == [
        "passed-favorite",
        "group-high",
        "picture",
        "new",
        "old",
        "own-low",
    ]
