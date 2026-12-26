from fastapi.testclient import TestClient

from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.recipe_ingredient import IngredientFoodSave, RecipeIngredient
from mealie.services.insights.fingerprint import fingerprint, ingredient_lines, ingredient_text
from mealie.services.insights.insights_service import _group_locks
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
