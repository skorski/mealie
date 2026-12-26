from mealie.services.insights import blend, cook, elevate, network, planner, rules
from mealie.services.insights.features import IngredientFeature, RecipeFeatures


def features(
    recipe_id: str,
    items: list[tuple[str, float | None, str]],
    *,
    dish: str = "stew",
    family: str = "main",
    kind: str = "stew-braise",
    cuisine: str = "french",
    main: str = "beef",
) -> RecipeFeatures:
    return RecipeFeatures(
        recipe_id=recipe_id,
        slug=recipe_id,
        name=f"{dish} {recipe_id}",
        image=None,
        recipe_updated="",
        fingerprint=recipe_id,
        source="llm",
        dish=dish,
        dish_key=rules.dish_key(dish),
        variant="",
        family=family,
        kind=kind,
        cuisine=cuisine,
        main_ingredient=main,
        vegetarian=False,
        ingredients=[
            IngredientFeature(index, f"{grams} g {name}", name, grams, False, role)
            for index, (name, grams, role) in enumerate(items)
        ],
    )


def test_normalize_canonical_merges_variants_but_keeps_distinct_ingredients():
    assert rules.normalize_canonical("Black Beans") == "black bean"
    assert rules.normalize_canonical("green onions") == "scallion"
    assert rules.normalize_canonical("Parmesan Cheese") == "parmesan"
    assert rules.normalize_canonical("bay leaves") == "bay leaf"
    assert rules.normalize_canonical("rolled oats") == "rolled oats"
    assert rules.normalize_canonical("molasses") == "molasses"
    assert rules.normalize_canonical("ground beef") == "ground beef"
    assert rules.normalize_canonical("dried oregano") == "dried oregano"


def mirepoix_corpus() -> list[RecipeFeatures]:
    soups = [
        features(f"s{i}", [("onion", 100, "vegetable"), ("carrot", 80, "vegetable"), ("celery", 60, "vegetable")])
        for i in range(6)
    ]
    cakes = [
        features(
            f"c{i}",
            [("cinnamon", 2, "flavoring-spice"), ("nutmeg", 1, "flavoring-spice"), ("clove", 1, "flavoring-spice")],
            dish="cake",
            family="dessert",
            kind="cake",
        )
        for i in range(6)
    ]
    return soups + cakes


def test_louvain_separates_ingredients_that_never_meet():
    corpus = network.build_corpus(mirepoix_corpus())
    names = ["onion", "carrot", "celery", "cinnamon", "nutmeg", "clove"]
    weights = {(a, b): corpus.npmi(a, b) for i, a in enumerate(names) for b in names[i + 1 :] if corpus.npmi(a, b) > 0}
    clusters = network.louvain(names, weights)
    assert clusters["onion"] == clusters["carrot"] == clusters["celery"]
    assert clusters["cinnamon"] == clusters["nutmeg"] == clusters["clove"]
    assert clusters["onion"] != clusters["cinnamon"]


def test_named_group_reports_missing_member_and_drops_smaller_overlaps():
    corpus = network.build_corpus(mirepoix_corpus())
    groups = network.named_groups({"onion", "carrot", "celery"}, corpus)
    assert [g.name for g in groups] == ["mirepoix"]
    partial = network.named_groups({"onion", "carrot"}, corpus)
    assert partial[0].name == "mirepoix"
    assert partial[0].missing == ["celery"]


def test_discovered_groups_leave_out_the_main_protein():
    stews = [
        features(f"b{i}", [("beef chuck", 800, "protein"), ("red wine", 200, "liquid"), ("bay leaf", 1, "herb"),
                           ("juniper", 1, "flavoring-spice")])
        for i in range(6)
    ]  # fmt: skip
    found = network.discovered_groups(
        [{"beef chuck", "red wine", "bay leaf", "juniper"}], network.build_corpus(stews), []
    )
    assert [g.members for g in found] == [["bay leaf", "juniper", "red wine"]]


def test_discovered_trio_must_be_used_together_in_the_dish():
    corpus = network.build_corpus(mirepoix_corpus())
    sets = [{"cinnamon", "nutmeg"}, {"clove"}]
    assert network.discovered_groups(sets, corpus, []) == []
    found = network.discovered_groups([{"cinnamon", "nutmeg", "clove"}], corpus, [])
    assert found[0].members == ["cinnamon", "clove", "nutmeg"]


VERSIONS = [
    features("plain", [("flour", 200, "flour-starch"), ("sugar", 150, "sugar-sweetener")], dish="cookie"),
    features("plain2", [("flour", 200, "flour-starch"), ("sugar", 140, "sugar-sweetener")], dish="cookie"),
    features(
        "cocoa",
        [("flour", 200, "flour-starch"), ("sugar", 200, "sugar-sweetener"), ("cocoa powder", 20, "other")],
        dish="cookie",
    ),
]


def test_wanted_ingredient_moves_the_blend_to_the_versions_that_use_it():
    plain = blend.blend(VERSIONS)
    sugar = next(s for s in plain.ingredients if s.canonical == "sugar")
    cocoa = next(s for s in plain.ingredients if s.canonical == "cocoa powder")
    assert sugar.combined_grams == 150.0
    assert not cocoa.in_combined

    chosen = blend.blend(VERSIONS, require={"cocoa powder"})
    assert chosen.weights == {"cocoa": 1.0, "plain": 0.15, "plain2": 0.15}
    sugar = next(s for s in chosen.ingredients if s.canonical == "sugar")
    cocoa = next(s for s in chosen.ingredients if s.canonical == "cocoa powder")
    assert sugar.combined_grams == 200.0
    assert cocoa.in_combined and cocoa.required and cocoa.combined_grams == 20.0

    avoided = blend.blend(VERSIONS, require={"cocoa powder"}, avoid={"cocoa powder", "sugar"})
    assert next(s for s in avoided.ingredients if s.canonical == "cocoa powder").in_combined
    assert not next(s for s in avoided.ingredients if s.canonical == "sugar").in_combined


def test_weighted_median():
    assert blend.weighted_median([(1, 1), (2, 1), (3, 1)]) == 2
    assert blend.weighted_median([(1, 1), (10, 5)]) == 10
    assert blend.weighted_median([(1, 1), (3, 1)]) == 2


def test_cook_steps_find_timers_temperatures_and_ingredients():
    steps = cook.build_steps(
        [
            ("", "Heat the oven to 375°F. Cream the butter with the brown sugar and the sugar."),
            ("Bake", "Bake 8 to 10 minutes."),
        ],
        ["butter", "sugar", "brown sugar", "flour"],
    )
    assert steps[0].temperatures == ["375°F"]
    assert steps[0].ingredients == ["butter", "sugar", "brown sugar"]
    assert [(t.label, t.seconds) for t in steps[1].timers] == [("8 to 10 minutes", 480)]
    assert cook.timers_in("pasta 5 minutes") == [cook.CookTimer("5 minutes", 300)]


def test_cook_leads_with_the_version_that_matches_the_choices():
    result = blend.blend(VERSIONS, require={"cocoa powder"})
    assert cook.lead_version(result) == "cocoa"
    assert cook.adaptation_notes(blend.blend(VERSIONS), "cocoa") == ["leave-out:cocoa powder"]


def test_elevate_finds_a_missing_acid_and_suggests_a_partner():
    acids = ["lemon juice", "red wine vinegar", "lime juice", "white wine vinegar", "tomato paste"]
    corpus = []
    for i in range(40):
        acid = acids[i % len(acids)]
        corpus.append(
            features(
                f"r{i}",
                [
                    ("beef chuck", 800, "protein"),
                    ("carrot", 200, "vegetable"),
                    ("thyme", 2, "herb"),
                    (acid, 15, "sauce-condiment"),
                ],  # fmt: skip
            )
        )
    # Unrelated recipes keep each acid below the "used everywhere" limit.
    for i in range(60):
        corpus.append(
            features(
                f"x{i}",
                [("flour", 200, "flour-starch"), ("egg", 50, "egg")],
                dish="cake",
                family="dessert",
                kind="cake",
            )
        )
    flat = [("beef chuck", "protein", False), ("carrot", "vegetable", False), ("thyme", "herb", False)]
    context = elevate.build_context(corpus)
    result = elevate.elevate(context, flat, "main", "stew-braise", "french")
    acid = next(b for b in result.balance if b.element == "acid")
    assert acid.status == "low"
    balance = [s for s in result.suggestions if s.kind == "balance" and s.element == "acid"]
    assert balance
    assert balance[0].ingredient in acids
    assert set(balance[0].partners) <= {"beef chuck", "carrot", "thyme"}
    vegetarian = [("carrot", "vegetable", False), ("thyme", "herb", False), ("onion", "vegetable", False)]
    for item in elevate.elevate(context, vegetarian, "main", "stew-braise", "french").suggestions:
        assert item.category not in elevate.SAVORY_ONLY
    avoided = elevate.elevate(context, flat, "main", "stew-braise", "french", avoid={"vinegar", "lemon", "lime"})
    assert all("vinegar" not in s.ingredient and "lemon" not in s.ingredient for s in avoided.suggestions)


def test_plan_reuses_perishables_avoids_and_keeps_slots():
    recipes = [
        features("a", [("cilantro", 10, "herb"), ("chicken thigh", 500, "protein")], dish="tacos", kind="taco"),
        features("b", [("cilantro", 10, "herb"), ("black bean", 400, "protein")], kind="bowl", main="beans-legumes"),
        features("c", [("parsley", 10, "herb"), ("salmon", 500, "protein")], dish="salmon", kind="roast", main="fish"),
        features("d", [("mushroom", 300, "vegetable")], dish="risotto", kind="risotto", main="mushrooms"),
    ]  # fmt: skip
    result = planner.plan_week(recipes, {}, 2, [planner.Craving("ingredient", "cilantro")], [], month=6)
    assert {n.recipe.recipe_id for n in result.nights} == {"a", "b"}
    assert result.shared == {"cilantro": [0, 1]}
    assert any(r.kind == "reuse" for r in result.nights[0].reasons)

    no_mushroom = planner.plan_week(recipes, {}, 4, [], [planner.Craving("ingredient", "mushroom")], month=6)
    assert "d" not in {n.recipe.recipe_id for n in no_mushroom.nights}

    kept = planner.plan_week(recipes, {}, 2, [], [], month=6, slots=[None, "d"], exclude={"a"})
    assert kept.nights[1].recipe.recipe_id == "d" and kept.nights[1].locked
    assert kept.nights[0].recipe.recipe_id != "a"
