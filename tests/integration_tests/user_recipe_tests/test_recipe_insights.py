import pytest
from fastapi.testclient import TestClient

from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.recipe_ingredient import IngredientFoodSave, RecipeIngredient
from mealie.services.insights import rules
from mealie.services.insights.fingerprint import fingerprint, ingredient_lines, ingredient_text
from mealie.services.insights.insights_service import InsightsService, _group_locks
from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

PIZZELLE = [
    ["2 cups all-purpose flour", "3 large eggs", "3/4 cup sugar", "1/2 cup butter, melted"],
    ["250 g flour", "150 g eggs", "200 g sugar", "100 g butter", "1 tsp anise extract"],
    ["4 cups flour", "6 eggs", "1 1/2 cups sugar", "1 cup vegetable oil"],
]


def create_recipe(user: TestUser, name: str, lines: list[str]) -> RecipeOut:
    return user.repos.recipes.create(
        RecipeDraft(
            user_id=user.user_id,
            group_id=user.group_id,
            name=name,
            recipe_ingredient=[RecipeIngredient(note=line) for line in lines],
        )
    )


def label_for(api_client: TestClient, user: TestUser, slug: str, **overrides) -> dict:
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=user.token).json()
    lines = ingredient_lines(
        ingredient_text(i.get("originalText"), i.get("display"), i.get("note")) for i in recipe["recipeIngredient"]
    )
    label = {
        "recipeId": recipe["id"],
        "fingerprint": fingerprint(recipe["name"], lines),
        "model": "test-model",
        "dish": "pizzelle",
        "variant": "anise",
        "family": "dessert",
        "kind": "cookie",
        "cuisine": "italian",
        "mainIngredient": "flour-dough",
        "vegetarian": True,
        "ingredients": [
            {"index": i, "line": line, "canonical": None, "grams": None, "optional": False, "role": "other"}
            for i, line in enumerate(lines)
        ],
    }
    return label | overrides


def test_recipe_blend_is_available_only_for_dishes_with_versions(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    recipes = [create_recipe(unique_user, f"Pizzelle {tag} {i}", lines) for i, lines in enumerate(PIZZELLE)]
    single = create_recipe(unique_user, f"Lonely Tart {tag}", ["1 cup flour"])

    response = api_client.get(api_routes.insights_recipes_slug_blend(recipes[0].slug), headers=unique_user.token)
    assert response.status_code == 200
    blend = response.json()
    assert blend["available"]
    assert blend["baseIngredient"] == "flour"
    assert {r["slug"] for r in blend["recipes"]} >= {r.slug for r in recipes}
    egg = next(i for i in blend["ingredients"] if i["canonical"] == "egg")
    assert egg["tier"] == "core"
    assert egg["percentMin"] <= egg["percentMedian"] <= egg["percentMax"]

    scaled = api_client.get(
        api_routes.insights_recipes_slug_blend(recipes[0].slug),
        params={"baseGrams": 500, "exclude": [str(recipes[2].id)]},
        headers=unique_user.token,
    ).json()
    assert scaled["standardBaseGrams"] == 500
    assert [r["included"] for r in scaled["recipes"] if r["id"] == str(recipes[2].id)] == [False]

    response = api_client.get(api_routes.insights_recipes_slug_blend(single.slug), headers=unique_user.token)
    assert response.status_code == 200
    assert not response.json()["available"]


def test_labels_replace_rule_features_only_when_they_match(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    dish = f"wafer {tag}"
    first = create_recipe(unique_user, f"Anise Wafers {tag}", PIZZELLE[0])
    second = create_recipe(unique_user, f"Ferratelle {tag}", PIZZELLE[1])
    third = create_recipe(unique_user, f"Neole {tag}", PIZZELLE[2])

    labels = [
        label_for(api_client, unique_user, first.slug, dish=dish),
        label_for(api_client, unique_user, third.slug, dish=dish),
        label_for(api_client, unique_user, second.slug, dish=dish, fingerprint="0" * 16),
        label_for(api_client, unique_user, second.slug, dish=dish, family="not-a-family"),
    ]
    response = api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=unique_user.token)
    assert response.status_code == 200
    assert response.json() == {"stored": 2, "stale": 1, "unknown": 0, "invalid": 1}

    status = api_client.get(api_routes.insights_status, headers=unique_user.token).json()
    assert status["labeled"] >= 2

    blend = api_client.get(api_routes.insights_dishes_dish_blend(dish), headers=unique_user.token).json()
    assert blend["available"]
    assert {r["slug"]: r["labeled"] for r in blend["recipes"]} == {first.slug: True, third.slug: True}


def test_labels_stay_valid_when_ingredients_are_parsed(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    dish = f"wafer {tag}"
    recipes = [create_recipe(unique_user, f"Wafer {tag} {i}", lines) for i, lines in enumerate(PIZZELLE[:2])]
    labels = [label_for(api_client, unique_user, r.slug, dish=dish) for r in recipes]
    response = api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=unique_user.token)
    assert response.json()["stored"] == 2

    food = unique_user.repos.ingredient_foods.create(
        IngredientFoodSave(name=f"flour {tag}", group_id=unique_user.group_id)
    )
    recipe = api_client.get(api_routes.recipes_slug(recipes[0].slug), headers=unique_user.token).json()
    line = recipe["recipeIngredient"][0]
    recipe["recipeIngredient"][0] = line | {
        "quantity": 2,
        "food": {"id": str(food.id), "name": food.name},
        "note": "all-purpose",
        "display": "",
        "originalText": line["note"],
    }
    response = api_client.put(api_routes.recipes_slug(recipes[0].slug), json=recipe, headers=unique_user.token)
    assert response.status_code == 200

    blend = api_client.get(api_routes.insights_dishes_dish_blend(dish), headers=unique_user.token).json()
    assert {r["slug"]: r["labeled"] for r in blend["recipes"]} == {r.slug: True for r in recipes}


def test_discover_swipe_undo_and_reset(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    for i, lines in enumerate(PIZZELLE):
        create_recipe(unique_user, f"Swipe Cookie {tag} {i}", lines)

    state = api_client.post(api_routes.insights_discover_reset, headers=unique_user.token).json()
    assert state["swipes"] == 0
    card = state["nextCards"][0]

    state = api_client.post(
        api_routes.insights_discover_swipes,
        json={"recipeId": card["recipeId"], "choice": "like"},
        headers=unique_user.token,
    ).json()
    assert state["swipes"] == 1
    assert state["likes"] == 1
    assert card["recipeId"] not in {c["recipeId"] for c in state["nextCards"]}

    state = api_client.post(api_routes.insights_discover_undo, headers=unique_user.token).json()
    assert state["swipes"] == 0

    response = api_client.post(
        api_routes.insights_discover_swipes,
        json={"recipeId": "00000000-0000-4000-8000-000000000000", "choice": "like"},
        headers=unique_user.token,
    )
    assert response.status_code == 404


def test_status_does_not_wait_for_a_running_sync(api_client: TestClient, unique_user: TestUser):
    assert api_client.get(api_routes.insights_status, headers=unique_user.token).json()["syncing"] is False

    lock = _group_locks[str(unique_user.group_id)]
    with lock:
        response = api_client.get(api_routes.insights_status, headers=unique_user.token)
    assert response.status_code == 200
    assert response.json()["syncing"] is True


def parsed_label(api_client: TestClient, user: TestUser, slug: str, **overrides) -> dict:
    """A label whose ingredient lines carry the canonical names, as a model label does."""
    label = label_for(api_client, user, slug, **overrides)
    parsed = rules.parse_lines([i["line"] for i in label["ingredients"]])
    label["ingredients"] = [
        i | {"canonical": p.canonical, "grams": p.grams, "role": p.role}
        for i, p in zip(label["ingredients"], parsed, strict=True)
    ]
    return label


def labeled_pizzelle(api_client: TestClient, user: TestUser) -> tuple[str, list[RecipeOut]]:
    tag = random_string(6)
    dish = f"pizzelle {tag}"
    recipes = [create_recipe(user, f"Pizzelle {tag} {i}", lines) for i, lines in enumerate(PIZZELLE)]
    labels = [parsed_label(api_client, user, r.slug, dish=dish) for r in recipes]
    assert api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=user.token).json()["stored"] == 3
    return dish, recipes


def test_blend_choices_network_and_elevate(api_client: TestClient, unique_user: TestUser):
    dish, recipes = labeled_pizzelle(api_client, unique_user)

    blend = api_client.get(
        api_routes.insights_dishes_dish_blend(dish),
        params={"require": ["anise extract"], "avoid": ["neutral oil"]},
        headers=unique_user.token,
    ).json()
    anise = next(i for i in blend["ingredients"] if i["canonical"] == "anise extract")
    assert anise["required"] and anise["inCombined"]
    assert {r["slug"]: r["weight"] for r in blend["recipes"]}[recipes[1].slug] == 1.0

    network = api_client.get(api_routes.insights_dishes_dish_network(dish), headers=unique_user.token).json()
    assert {n["canonical"] for n in network["nodes"]} >= {"flour", "egg", "sugar"}

    elevate = api_client.get(api_routes.insights_dishes_dish_elevate(dish), headers=unique_user.token).json()
    assert elevate["available"]
    assert elevate["family"] == "dessert"
    assert {b["element"] for b in elevate["balance"]} >= {"sweet", "acid", "crunch"}

    single = api_client.get(api_routes.insights_recipes_slug_elevate(recipes[0].slug), headers=unique_user.token)
    assert single.status_code == 200 and single.json()["available"]

    missing = api_client.get(api_routes.insights_dishes_dish_network("no such dish"), headers=unique_user.token)
    assert missing.status_code == 200 and missing.json()["nodes"] == []


def test_cook_uses_lead_version_steps_without_ai(api_client: TestClient, unique_user: TestUser):
    dish, recipes = labeled_pizzelle(api_client, unique_user)
    recipe = api_client.get(api_routes.recipes_slug(recipes[1].slug), headers=unique_user.token).json()
    recipe["recipeInstructions"] = [
        {
            "title": "",
            "summary": "",
            "text": "Beat the eggs and sugar. Add the anise extract.",
            "ingredientReferences": [],
        },
        {"title": "", "summary": "", "text": "Bake on the iron for 45 seconds.", "ingredientReferences": []},
    ]
    assert (
        api_client.put(api_routes.recipes_slug(recipes[1].slug), json=recipe, headers=unique_user.token).status_code
        == 200
    )

    response = api_client.post(
        api_routes.insights_dishes_dish_cook(dish),
        json={"require": ["anise extract"], "baseGrams": 500, "useAi": True},
        headers=unique_user.token,
    )
    assert response.status_code == 200
    cook = response.json()
    assert cook["available"] and cook["source"] == "version"
    assert not cook["aiAvailable"]
    assert cook["lead"]["slug"] == recipes[1].slug
    assert cook["baseGrams"] == 500
    assert set(cook["steps"][0]["ingredients"]) == {"egg", "sugar", "anise extract"}
    assert cook["steps"][1]["timers"] == [{"label": "45 seconds", "seconds": 45}]


def test_cook_rewrites_steps_with_the_ai_provider(api_client: TestClient, unique_user: TestUser, monkeypatch):
    dish, _ = labeled_pizzelle(api_client, unique_user)
    sent: list[str] = []

    class FakeAI:
        async def get_response(self, prompt, message, *, response_schema):
            sent.append(message)
            return response_schema(steps=[{"title": "Mix", "text": "Beat the egg with the sugar for 2 minutes."}])

    monkeypatch.setattr(InsightsService, "_ai_service", lambda self: FakeAI())
    cook = api_client.post(
        api_routes.insights_dishes_dish_cook(dish), json={"useAi": True}, headers=unique_user.token
    ).json()
    assert cook["aiAvailable"] and cook["source"] == "ai" and cook["aiError"] is None
    assert cook["steps"] == [
        {
            "title": "Mix",
            "text": "Beat the egg with the sugar for 2 minutes.",
            "ingredients": ["egg", "sugar"],
            "timers": [{"label": "2 minutes", "seconds": 120}],
            "temperatures": [],
        }
    ]
    assert "- flour:" in sent[0]

    class BrokenAI:
        async def get_response(self, prompt, message, *, response_schema):
            raise RuntimeError("provider key sk-secret is invalid")

    monkeypatch.setattr(InsightsService, "_ai_service", lambda self: BrokenAI())
    cook = api_client.post(
        api_routes.insights_dishes_dish_cook(dish), json={"useAi": True}, headers=unique_user.token
    ).json()
    assert cook["source"] == "version" and cook["aiError"] == "RuntimeError"


def test_plan_follows_cravings_and_avoid(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    mains = {
        "chicken": ["1 lb chicken thighs", "1 bunch cilantro", "2 limes"],
        "beans": ["2 cans black beans", "1 bunch cilantro", "1 onion"],
        "mushroom": ["1 lb mushrooms", "1 cup arborio rice", "1 onion"],
    }
    created = {}
    for name, lines in mains.items():
        created[name] = create_recipe(unique_user, f"Dinner {name} {tag}", lines)
    traits = [
        ("chicken", "tacos-wraps", "chicken"),
        ("beans", "bowl", "beans-legumes"),
        ("mushroom", "rice-dish", "mushrooms"),
    ]
    labels = [
        parsed_label(
            api_client,
            unique_user,
            created[name].slug,
            dish=f"{name} {tag}",
            family="main",
            kind=kind,
            cuisine="mexican",
            mainIngredient=main,
            vegetarian=name != "chicken",
        )
        for name, kind, main in traits
    ]
    assert (
        api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=unique_user.token).json()["stored"]
        == 3
    )

    response = api_client.post(
        api_routes.insights_plan,
        json={
            "nights": 2,
            "startDate": "2027-01-04",
            "cravings": [{"facet": "ingredient", "value": "cilantro"}],
            "avoid": [{"facet": "main", "value": "mushrooms"}],
        },
        headers=unique_user.token,
    )
    assert response.status_code == 200
    plan = response.json()
    assert [n["date"] for n in plan["nights"]] == ["2027-01-04", "2027-01-05"]
    assert {n["slug"] for n in plan["nights"]} == {created["chicken"].slug, created["beans"].slug}
    assert {s["ingredient"] for s in plan["shared"]} >= {"cilantro"}
    assert {"facet": "main", "value": "mushrooms"} in plan["avoid"]

    kept = api_client.post(
        api_routes.insights_plan,
        json={"nights": 2, "slots": [None, str(created["mushroom"].id)], "useProfile": False},
        headers=unique_user.token,
    ).json()
    assert kept["nights"][1]["slug"] == created["mushroom"].slug and kept["nights"][1]["locked"]


def test_discover_reports_when_the_session_started(api_client: TestClient, unique_user: TestUser):
    first = api_client.post(api_routes.insights_discover_reset, headers=unique_user.token).json()["sessionStarted"]
    assert first is not None
    create_recipe(unique_user, f"Swipe Soup {random_string(6)}", ["1 onion", "1 carrot"])
    assert api_client.get(api_routes.insights_discover, headers=unique_user.token).json()["sessionStarted"] == first
    second = api_client.post(api_routes.insights_discover_reset, headers=unique_user.token).json()["sessionStarted"]
    assert second > first


def test_discover_asks_steer_cards_recommendations_and_the_week(
    api_client: TestClient, unique_user_fn_scoped: TestUser
):
    unique_user = unique_user_fn_scoped
    tag = random_string(6)
    dishes = {
        "carrot": ["1 lb carrots", "1 onion", "2 cups stock"],
        "squash": ["1 butternut squash", "1 onion", "2 cups stock"],
        "mushroom": ["1 lb mushrooms", "1 onion", "2 cups stock"],
    }
    created = {name: create_recipe(unique_user, f"Ask Soup {name} {tag}", lines) for name, lines in dishes.items()}
    labels = [
        parsed_label(
            api_client,
            unique_user,
            recipe.slug,
            dish=f"{name} soup {tag}",
            family="soup",
            kind="creamy-soup",
            cuisine="american",
            mainIngredient="vegetables",
        )
        for name, recipe in created.items()
    ]
    assert api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=unique_user.token).json()[
        "stored"
    ] == len(labels)

    state = api_client.post(api_routes.insights_discover_reset, headers=unique_user.token).json()
    assert state["cravings"] == [] and state["avoid"] == []
    assert state["recommendations"] == []
    assert {"facet": "ingredient", "value": "onion", "recipes": 3} in state["askOptions"]

    response = api_client.put(
        api_routes.insights_discover_asks,
        json={
            "cravings": [{"facet": "ingredient", "value": " Carrot "}, {"facet": "ingredient", "value": "mushroom"}],
            "avoid": [{"facet": "ingredient", "value": "mushroom"}],
        },
        headers=unique_user.token,
    )
    assert response.status_code == 200
    state = response.json()
    # Leaving something out wins over craving it.
    assert state["cravings"] == [{"facet": "ingredient", "value": "carrot"}]
    assert state["avoid"] == [{"facet": "ingredient", "value": "mushroom"}]
    assert state["excludedRecipes"] == 1
    shown = {c["slug"] for c in state["nextCards"]} | {r["slug"] for r in state["recommendations"]}
    assert created["mushroom"].slug not in shown
    # A craving is enough for a recommendation before any swipes.
    craved = [r for r in state["recommendations"] if r["slug"] == created["carrot"].slug]
    assert craved and craved[0]["craved"]
    assert {c["slug"]: c["craved"] for c in state["nextCards"]}.get(created["carrot"].slug, True)

    plan = api_client.post(
        api_routes.insights_plan, json={"nights": 2, "families": ["soup"]}, headers=unique_user.token
    ).json()
    assert {"facet": "ingredient", "value": "carrot"} in plan["cravings"]
    assert {"facet": "ingredient", "value": "mushroom"} in plan["avoid"]
    assert created["mushroom"].slug not in {n["slug"] for n in plan["nights"]}

    state = api_client.post(api_routes.insights_discover_reset, headers=unique_user.token).json()
    assert state["cravings"] == [] and state["avoid"] == [] and state["excludedRecipes"] == 0


def test_discover_ratings_are_stored_for_the_week(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    create_recipe(user, f"Rated Cookie {random_string(6)}", ["2 cups flour", "1 cup sugar"])
    state = api_client.post(api_routes.insights_discover_reset, headers=user.token).json()
    cookie = next(t for t in state["rateable"] if t["facet"] == "kind")

    rate = {"facet": "kind", "value": cookie["value"], "parent": cookie["parent"], "rating": 2}
    state = api_client.put(api_routes.insights_discover_ratings, json=rate, headers=user.token).json()
    trait = next(t for t in state["traits"] if t["facet"] == "kind" and t["value"] == cookie["value"])
    assert trait["rating"] == 2 and trait["status"] == "likes"
    assert state["swipes"] == 0 and state["recommendations"]

    cleared = api_client.put(api_routes.insights_discover_ratings, json=rate | {"rating": None}, headers=user.token)
    assert not [t for t in cleared.json()["traits"] if t["rating"] is not None]

    api_client.put(api_routes.insights_discover_ratings, json=rate, headers=user.token)
    state = api_client.post(api_routes.insights_discover_reset, headers=user.token).json()
    assert not [t for t in state["traits"] if t["rating"] is not None]

    no_parent = api_client.put(api_routes.insights_discover_ratings, json=rate | {"parent": None}, headers=user.token)
    assert no_parent.status_code == 404
    too_strong = api_client.put(api_routes.insights_discover_ratings, json=rate | {"rating": 3}, headers=user.token)
    assert too_strong.status_code == 422


def test_recipe_weights_give_grams_and_bakers_percentages(api_client: TestClient, unique_user: TestUser):
    recipe = create_recipe(
        unique_user,
        f"Weighed Pizzelle {random_string(6)}",
        ["", "2 cups all-purpose flour", "3 large eggs", "salt to taste"],
    )
    weights = api_client.get(api_routes.insights_recipes_slug_weights(recipe.slug), headers=unique_user.token).json()
    assert weights["available"] and weights["baseIngredient"] == "flour"
    by_reference = {line["referenceId"]: line for line in weights["lines"]}
    flour, eggs, salt = (by_reference[str(i.reference_id)] for i in recipe.recipe_ingredient[1:])
    assert flour["isBase"] and flour["percent"] == 100.0 and flour["grams"] == 240.0
    assert eggs["percent"] == round(100 * eggs["grams"] / flour["grams"], 1)
    assert salt["grams"] is None and salt["percent"] is None
    assert str(recipe.recipe_ingredient[0].reference_id) not in by_reference

    missing = api_client.get(api_routes.insights_recipes_slug_weights("no-such-recipe"), headers=unique_user.token)
    assert missing.status_code == 200 and not missing.json()["available"]


def test_recipe_weights_use_the_base_of_the_dish_blend(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    lines = ["1 lb ground beef", "1/2 lb ground pork", "4 cups beef stock", "1 onion"]
    first = create_recipe(user, "Bolognese", lines)
    create_recipe(user, "Bolognese", ["2 lb ground beef", "1 carrot"])
    weights = api_client.get(api_routes.insights_recipes_slug_weights(first.slug), headers=user.token).json()
    # The stock is the heaviest line, but the blend of the dish uses the meat (protein) as the base.
    assert weights["baseIsGroup"] and weights["baseIngredient"] == "protein"
    base_lines = [line["canonical"] for line in weights["lines"] if line["isBase"]]
    assert sorted(base_lines) == ["ground beef", "pork"]
    assert weights["baseGrams"] == pytest.approx(sum(line["grams"] for line in weights["lines"] if line["isBase"]))


def chef_notes_for(api_client: TestClient, user: TestUser, slug: str, **overrides) -> dict:
    label = label_for(api_client, user, slug)
    notes = {
        "recipeId": label["recipeId"],
        "fingerprint": label["fingerprint"],
        "model": "test-model",
        "summary": "Thin, crisp and fragrant.",
        "elevations": [
            {
                "category": "texture",
                "title": "Rest the Batter",
                "why": "The flour hydrates.",
                "how": "Rest for 20 minutes.",
                "ingredients": [],
                "step": "Make the Batter",
            },
            {
                "category": "sauce",
                "title": "Honey Syrup",
                "why": "It adds shine.",
                "how": "Simmer for 5 minutes.",
                "ingredients": [{"name": "honey", "amount": "1/2 cup (170 g)"}],
                "step": None,
            },
            {
                "category": "flavor",
                "title": "Lemon Zest",
                "why": "It adds lift.",
                "how": "Fold it in.",
                "ingredients": [{"name": "lemon zest", "amount": "1 tbsp (6 g)"}],
                "step": "Bake",
            },
        ],
        "steps": [
            {
                "title": "Make the Batter",
                "text": "Beat the eggs and sugar, then add the butter and flour.",
                "ingredients": [1, 2, 3, 0],
            },
            {"title": "Bake", "text": "Bake for 30 seconds until golden.", "ingredients": []},
        ],
    }
    return notes | overrides


def test_chef_notes_map_steps_to_ingredients_and_go_stale(api_client: TestClient, unique_user: TestUser):
    tag = random_string(6)
    recipe = create_recipe(unique_user, f"Pizzelle {tag}", PIZZELLE[0])
    other = create_recipe(unique_user, f"Pizzelle {tag} Two", PIZZELLE[1])
    empty = api_client.get(api_routes.insights_recipes_slug_chef_notes(recipe.slug), headers=unique_user.token)
    assert empty.status_code == 200
    assert not empty.json()["available"]

    good = chef_notes_for(api_client, unique_user, recipe.slug)
    wrong_order = chef_notes_for(api_client, unique_user, other.slug)
    wrong_order["elevations"] = list(reversed(wrong_order["elevations"]))
    bad_index = chef_notes_for(api_client, unique_user, other.slug)
    bad_index["steps"][1]["ingredients"] = [9]
    stale = chef_notes_for(api_client, unique_user, other.slug, fingerprint="0" * 16)
    body = {"notes": [good, wrong_order, bad_index, stale]}
    result = api_client.put(api_routes.insights_chef_notes, json=body, headers=unique_user.token).json()
    assert result == {"stored": 1, "stale": 1, "unknown": 0, "invalid": 2}

    notes = api_client.get(api_routes.insights_recipes_slug_chef_notes(recipe.slug), headers=unique_user.token).json()
    assert notes["available"] and not notes["stale"]
    assert [e["category"] for e in notes["elevations"]] == ["texture", "sauce", "flavor"]
    assert [e["stepIndex"] for e in notes["elevations"]] == [0, None, 1]
    references = [i.reference_id for i in recipe.recipe_ingredient]
    assert notes["steps"][0]["references"] == [str(references[n]) for n in (1, 2, 3, 0)]
    assert notes["steps"][1]["references"] == []

    listed = api_client.get(api_routes.insights_chef_notes, headers=unique_user.token).json()
    assert [item["slug"] for item in listed if tag in item["name"]] == [recipe.slug]

    data = api_client.get(api_routes.recipes_slug(recipe.slug), headers=unique_user.token).json()
    data["recipeIngredient"].append({"note": "1 tsp anise seed", "quantity": 0})
    assert api_client.put(api_routes.recipes_slug(recipe.slug), json=data, headers=unique_user.token).status_code == 200
    changed = api_client.get(api_routes.insights_recipes_slug_chef_notes(recipe.slug), headers=unique_user.token).json()
    assert changed["available"] and changed["stale"]
    assert changed["steps"] == []
    assert [e["stepIndex"] for e in changed["elevations"]] == [None, None, None]


def find_recipe(user: TestUser, name: str, lines: list[str], **fields) -> RecipeOut:
    return user.repos.recipes.create(
        RecipeDraft(
            user_id=user.user_id,
            group_id=user.group_id,
            name=name,
            recipe_ingredient=[RecipeIngredient(note=line) for line in lines],
            **fields,
        )
    )


def favorite_ids(api_client: TestClient, user: TestUser) -> set[str]:
    response = api_client.get(api_routes.users_self_favorites, headers=user.token)
    return {r["recipeId"] for r in response.json()["ratings"]}


def facet(result: dict, name: str) -> dict[str, int]:
    return {v["value"]: v["count"] for f in result["facets"] if f["name"] == name for v in f["values"]}


def test_find_filters_counts_and_passes(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    tag = random_string(6)
    pasta = find_recipe(
        user, f"Pasta {tag}", PIZZELLE[0], org_url="https://www.seriouseats.com/pasta", total_time_seconds=1200
    )
    tacos = find_recipe(user, f"Tacos {tag}", PIZZELLE[1], org_url="https://seriouseats.com/tacos", total_time="1 hour")
    lasagna = find_recipe(user, f"Lasagna {tag}", PIZZELLE[2], org_url="https://www.budgetbytes.com/lasagna")
    mine = find_recipe(user, f"Nonna Cookies {tag}", ["1 cup flour"])
    labels = [
        label_for(api_client, user, pasta.slug, family="main", kind="pasta", cuisine="italian"),
        label_for(api_client, user, tacos.slug, family="main", kind="tacos-wraps", cuisine="mexican"),
        label_for(api_client, user, lasagna.slug, family="main", kind="casserole", cuisine="italian"),
        label_for(api_client, user, mine.slug, cuisine="italian"),
    ]
    response = api_client.put(api_routes.insights_labels, json={"labels": labels}, headers=user.token)
    assert response.json()["stored"] == 4

    params = {"cuisine": ["italian"], "source": ["seriouseats.com"]}
    result = api_client.get(api_routes.insights_find, params=params, headers=user.token).json()
    assert [r["slug"] for r in result["items"]] == [pasta.slug]
    item = result["items"][0]
    assert item["sourceName"] == "Serious Eats"
    assert item["totalMinutes"] == 20
    assert item["favorite"] is False
    assert facet(result, "cuisine") == {"italian": 1, "mexican": 1}
    assert facet(result, "source") == {"seriouseats.com": 1, "budgetbytes.com": 1, "none": 1}
    assert result["flags"]["quick"] == 1

    quick = api_client.get(api_routes.insights_find, params={"quick": True}, headers=user.token).json()
    assert [r["slug"] for r in quick["items"]] == [pasta.slug]
    mine_only = api_client.get(api_routes.insights_find, params={"source": ["none"]}, headers=user.token).json()
    assert [r["sourceName"] for r in mine_only["items"]] == ["Your recipes"]
    text = api_client.get(api_routes.insights_find, params={"q": f"taco {tag}"}, headers=user.token).json()
    assert [r["slug"] for r in text["items"]] == [tacos.slug]

    api_client.post(api_routes.insights_discover_reset, headers=user.token)
    api_client.post(
        api_routes.insights_discover_swipes,
        json={"recipeId": str(lasagna.id), "choice": "dislike"},
        headers=user.token,
    )
    # A pass stays hidden in Find after a new Discover week, until the user asks to see passes.
    api_client.post(api_routes.insights_discover_reset, headers=user.token)
    hidden = api_client.get(api_routes.insights_find, params={"cuisine": ["italian"]}, headers=user.token).json()
    assert lasagna.slug not in {r["slug"] for r in hidden["items"]}
    assert hidden["flags"]["passed"] == 1
    shown = api_client.get(
        api_routes.insights_find, params={"cuisine": ["italian"], "includePassed": True}, headers=user.token
    ).json()
    assert {r["slug"]: r["passed"] for r in shown["items"]}[lasagna.slug] is True

    # Discover does not deal a recipe that was passed in an earlier week.
    state = api_client.get(api_routes.insights_discover, headers=user.token).json()
    assert str(lasagna.id) not in {c["recipeId"] for c in state["nextCards"]}

    api_client.post(api_routes.users_id_favorites_slug(user.user_id, pasta.slug), headers=user.token)
    liked = api_client.get(api_routes.insights_find, params={"liked": True}, headers=user.token).json()
    assert [(r["slug"], r["favorite"]) for r in liked["items"]] == [(pasta.slug, True)]


def test_discover_like_is_a_favorite_and_undo_keeps_older_favorites(
    api_client: TestClient, unique_user_fn_scoped: TestUser
):
    user = unique_user_fn_scoped
    tag = random_string(6)
    recipes = [create_recipe(user, f"Fave Cookie {tag} {i}", lines) for i, lines in enumerate(PIZZELLE)]
    old_favorite, fresh, _ = recipes
    api_client.post(api_routes.users_id_favorites_slug(user.user_id, old_favorite.slug), headers=user.token)

    state = api_client.post(api_routes.insights_discover_reset, headers=user.token).json()
    # A favorite counts as a like and is not dealt again.
    assert str(old_favorite.id) not in {c["recipeId"] for c in state["nextCards"]}

    api_client.post(
        api_routes.insights_discover_swipes, json={"recipeId": str(fresh.id), "choice": "like"}, headers=user.token
    )
    assert favorite_ids(api_client, user) == {str(old_favorite.id), str(fresh.id)}
    api_client.post(api_routes.insights_discover_undo, headers=user.token)
    assert favorite_ids(api_client, user) == {str(old_favorite.id)}

    # Undo does not remove a favorite that existed before the like.
    store = InsightsService(user.repos, user.repos, user._group_id).store
    session_id = store.active_session(user.user_id)
    assert session_id
    store.add_swipe(session_id, str(old_favorite.id), "like")
    api_client.post(api_routes.insights_discover_undo, headers=user.token)
    assert favorite_ids(api_client, user) == {str(old_favorite.id)}

    # A favorite removed anywhere in the app is no longer a like in Discover.
    api_client.post(
        api_routes.insights_discover_swipes, json={"recipeId": str(fresh.id), "choice": "like"}, headers=user.token
    )
    api_client.delete(api_routes.users_id_favorites_slug(user.user_id, fresh.slug), headers=user.token)
    service = InsightsService(user.repos, user.repos, user._group_id)
    taste, _, favorites = service._taste_swipes(user.user_id, session_id)
    assert dict(taste) == {str(old_favorite.id): "like", str(fresh.id): "skip"}
    assert favorites == {str(old_favorite.id)}


def test_backfill_makes_old_likes_favorites_once(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    tag = random_string(6)
    liked, passed, reliked = (create_recipe(user, f"Old Cookie {tag} {i}", lines) for i, lines in enumerate(PIZZELLE))
    service = InsightsService(user.repos, user.repos, user._group_id)
    service.sync()
    store = service.store
    old_week = store.start_session(user.user_id)
    store.add_swipe(old_week, str(liked.id), "like")
    store.add_swipe(old_week, str(passed.id), "like")
    store.add_swipe(old_week, str(reliked.id), "dislike")
    this_week = store.start_session(user.user_id)
    store.add_swipe(this_week, str(passed.id), "dislike")
    store.add_swipe(this_week, str(reliked.id), "like")

    assert service.backfill_favorites(user.user_id) == 2
    assert favorite_ids(api_client, user) == {str(liked.id), str(reliked.id)}
    api_client.delete(api_routes.users_id_favorites_slug(user.user_id, liked.slug), headers=user.token)
    assert service.backfill_favorites(user.user_id) == 0
    assert favorite_ids(api_client, user) == {str(reliked.id)}

    # The backfill marks the like of this week, so undo of that like removes its favorite.
    api_client.post(api_routes.insights_discover_undo, headers=user.token)
    assert favorite_ids(api_client, user) == set()
