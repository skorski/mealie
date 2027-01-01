from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from mealie.db.models.baking import FoodAffinityModel
from mealie.db.models.pizza import PizzaComponentModel, PizzaProfileModel, PizzaStyleModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.services.baking.defaults import needs_defaults, seed_group_defaults
from mealie.services.pizza.pizza_service import PizzaService
from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser


def seed(api_client: TestClient, user: TestUser, include_references: bool = True) -> dict:
    response = api_client.post(
        api_routes.groups_seeders_pizza, json={"includeReferences": include_references}, headers=user.token
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture(scope="module")
def seeded(api_client: TestClient, unique_user: TestUser) -> TestUser:
    seed(api_client, unique_user)
    return unique_user


def components(api_client: TestClient, user: TestUser) -> dict[str, dict]:
    response = api_client.get(api_routes.pizza_components, headers=user.token)
    assert response.status_code == 200, response.text
    return {c["key"]: c for c in response.json()}


def styles(api_client: TestClient, user: TestUser) -> dict[str, dict]:
    response = api_client.get(api_routes.pizza_styles, headers=user.token)
    assert response.status_code == 200, response.text
    return {s["key"]: s for s in response.json()}


def create_pizza(api_client: TestClient, user: TestUser, name: str, sections: list[tuple[str, list[dict]]]) -> dict:
    slug = api_client.post(api_routes.recipes, json={"name": name}, headers=user.token).json()
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=user.token).json()
    ingredients = []
    for title, foods in sections:
        for i, food in enumerate(foods):
            ingredients.append(
                {
                    "quantity": 0,
                    "food": {"id": food["foodId"], "name": food["foodName"]},
                    "note": "",
                    "referenceId": str(uuid4()),
                    "title": title if i == 0 else None,
                }
            )
    recipe["recipeIngredient"] = ingredients
    response = api_client.put(api_routes.recipes_slug(slug), json=recipe, headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()


def test_seed_loads_everything_once(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    first = seed(api_client, user)
    assert first["created"] > 0
    session = user.repos.session
    group_id = user.group_id

    assert session.query(PizzaComponentModel).filter_by(group_id=group_id).count() == 81
    curated = session.query(FoodAffinityModel).filter_by(group_id=group_id, source="curated")
    assert curated.filter_by(is_clash=False).count() == 450
    assert curated.filter_by(is_clash=True).count() == 76
    assert session.query(PizzaStyleModel).filter_by(group_id=group_id).count() == 11
    references = api_client.get(api_routes.pizza_recipes, headers=user.token).json()
    assert len(references) == 24
    assert all(r["status"] == "ready" for r in references)
    rosa = next(r for r in references if r["name"] == "Rosa")
    assert [p["component"]["key"] for p in rosa["parts"]] == [
        "garlic_oil",
        "hard_cheese",
        "red_onion",
        "pistachio",
        "rosemary",
    ]
    assert session.query(FoodAffinityModel).filter_by(group_id=group_id, source="reference").count() > 100

    api_client.delete(api_routes.recipes_slug(rosa["slug"]), headers=user.token)
    second = seed(api_client, user)
    assert second["created"] == 0
    assert len(api_client.get(api_routes.pizza_recipes, headers=user.token).json()) == 23


def test_seed_without_references(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    seed(api_client, user, include_references=False)
    assert api_client.get(api_routes.pizza_recipes, headers=user.token).json() == []
    assert len(components(api_client, user)) == 81


def test_baker_doughs_become_bases(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    assert api_client.post(api_routes.groups_seeders_baking, headers=user.token).status_code == 200
    seed(api_client, user, include_references=False)
    all_styles = styles(api_client, user)
    assert len(all_styles) == 13
    assert all_styles["your_pizza_dough"]["doughRecipeName"] == "Pizza Dough"
    assert all_styles["sfincione"]["doughGPerSqin"] == 5.7
    library = api_client.get(api_routes.pizza_library, headers=user.token).json()
    assert {"Pizza Dough", "Sfincione"} <= {r["name"] for r in library["doughRecipes"]}


def test_recommend_detroit_with_cooked_tomato(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    body = {"styleId": style["detroit"]["id"], "sauceId": comp["cooked_tomato"]["id"], "useCooccurrence": False}
    response = api_client.post(api_routes.pizza_recommend, json=body, headers=seeded.token)
    assert response.status_code == 200, response.text
    data = response.json()
    got = [
        ([b["cheese"]["key"], *[t["key"] for t in b["toppings"]], b["finish"]["key"]], b["score"])
        for b in data["builds"]
    ]
    assert got == [
        (["brick", "pepperoni", "hot_honey"], 100.0),
        (["lm_mozz", "fennel_sausage", "giardiniera", "oregano"], 93.9),
        (["lm_mozz", "mushroom", "pepperoni", "parmesan"], 96.5),
        (["fresh_mozz", "cherry_tomato", "soppressata", "basil"], 87.6),
        (["lm_mozz", "pickled_jalapeno", "soppressata", "hot_honey"], 94.8),
    ]
    assert data["builds"][0]["reasons"][0]["code"] == "classic-partner"
    assert len(data["wildcards"]) == 5
    for w in data["wildcards"]:
        assert w["style"]["key"] == "detroit"
        assert w["sauce"]["key"] == "cooked_tomato"
        assert w["closestReference"] is not None
        assert w["closestReferenceId"] == w["closestReference"]["recipeId"]
    safe = {frozenset(p["key"] for p in [b["sauce"], b["cheese"], *b["toppings"], b["finish"]]) for b in data["builds"]}
    wild = {frozenset(p["key"] for p in w["parts"]) for w in data["wildcards"]}
    assert not safe & wild
    assert "cheese" in data["options"] and "sauce" not in data["options"]


def test_recommend_explains_an_empty_result(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    body = {"sauceId": comp["bbq"]["id"], "toppingIds": [comp["anchovy"]["id"]]}
    data = api_client.post(api_routes.pizza_recommend, json=body, headers=seeded.token).json()
    assert data["builds"] == []
    assert data["emptyReason"]["code"] == "clash"
    assert set(data["emptyReason"]["componentIds"]) == {comp["bbq"]["id"], comp["anchovy"]["id"]}

    wrong_slot = {"sauceId": comp["brick"]["id"]}
    assert api_client.post(api_routes.pizza_recommend, json=wrong_slot, headers=seeded.token).status_code == 400
    missing = {"sauceId": str(uuid4())}
    assert api_client.post(api_routes.pizza_recommend, json=missing, headers=seeded.token).status_code == 404


def test_vegetarian_filter_keeps_locked_meat(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    meat = {c["id"] for c in comp.values() if "meat" in c["dietFlags"]}
    body = {"toppingIds": [comp["pepperoni"]["id"]], "excludeDietFlags": ["meat"], "includeWildcards": False}
    data = api_client.post(api_routes.pizza_recommend, json=body, headers=seeded.token).json()
    assert data["builds"]
    for b in data["builds"]:
        parts = {p["id"] for p in [b["sauce"], b["cheese"], *b["toppings"], b["finish"]] if p}
        assert parts & meat == {comp["pepperoni"]["id"]}


def test_score_with_tip(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    body = {
        "styleId": style["detroit"]["id"],
        "sauceId": comp["bechamel"]["id"],
        "cheeseId": comp["brick"]["id"],
        "toppingIds": [comp["bacon"]["id"]],
        "finishId": comp["burrata"]["id"],
        "useCooccurrence": False,
    }
    data = api_client.post(api_routes.pizza_score, json=body, headers=seeded.token).json()
    assert data["score"] == pytest.approx(51.2, abs=0.1)
    assert data["tip"]["code"] == "needs-cut"
    assert data["tastes"]["fat"] >= 6

    clash = {
        "styleId": style["new_york"]["id"],
        "sauceId": comp["bbq"]["id"],
        "cheeseId": comp["lm_mozz"]["id"],
        "toppingIds": [comp["anchovy"]["id"]],
        "finishId": comp["basil"]["id"],
    }
    data = api_client.post(api_routes.pizza_score, json=clash, headers=seeded.token).json()
    assert data["score"] is None
    assert data["rejected"]["code"] == "clash"


def test_pizza_recipes_add_and_remove_reference_pairs(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    session = seeded.repos.session
    fig, nduja = comp["fig_jam"]["foodId"], comp["nduja"]["foodId"]
    a, b = sorted([fig, nduja])

    def reference_rows() -> int:
        session.expire_all()
        return (
            session.query(FoodAffinityModel)
            .filter_by(group_id=seeded.group_id, source="reference")
            .filter(FoodAffinityModel.food_a_id == a, FoodAffinityModel.food_b_id == b)
            .count()
        )

    assert reference_rows() == 0
    recipe = create_pizza(
        api_client,
        seeded,
        f"Fig and Nduja Pizza {random_string(4)}",
        [("Sauce", [comp["fig_jam"]]), ("Baked Toppings", [comp["gorgonzola"], comp["nduja"]])],
    )
    assert reference_rows() == 1
    listed = {r["slug"]: r for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json()}
    assert [p["component"]["key"] for p in listed[recipe["slug"]]["parts"]] == ["fig_jam", "gorgonzola", "nduja"]

    api_client.delete(api_routes.recipes_slug(recipe["slug"]), headers=seeded.token)
    assert reference_rows() == 0
    session.expire_all()
    assert session.query(PizzaProfileModel).filter_by(recipe_id=recipe["id"]).count() == 0


def test_flat_pizza_recipe_keeps_toppings_and_skips_dough(api_client: TestClient, seeded: TestUser):
    slug = api_client.post(
        api_routes.recipes, json={"name": f"Flat Pan Pizza {random_string(4)}"}, headers=seeded.token
    )
    recipe = api_client.get(api_routes.recipes_slug(slug.json()), headers=seeded.token).json()
    lines = [
        "500g bread flour",
        "350g water",
        "10g salt",
        "2g instant yeast",
        "2 tablespoons olive oil",
        "1 28-ounce can crushed tomatoes",
        "2 cups shredded low-moisture mozzarella",
    ]
    recipe["recipeIngredient"] = [{"note": line, "referenceId": str(uuid4())} for line in lines]
    response = api_client.put(api_routes.recipes_slug(recipe["slug"]), json=recipe, headers=seeded.token)
    assert response.status_code == 200, response.text

    listed = {r["slug"]: r for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json()}
    profile = listed[recipe["slug"]]
    assert profile["status"] == "ready"
    assert {p["component"]["key"] for p in profile["parts"]} == {"crushed_tomato", "lm_mozz"}
    assert profile["unmatchedFoods"] == []


def test_topping_lists_are_not_references(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    toppings = [comp[k] for k in ("pepperoni", "mushroom", "olive", "ham", "bacon", "pineapple", "kale")]
    recipe = create_pizza(
        api_client,
        seeded,
        f"Pizza Toppings {random_string(4)}",
        [("Sauce", [comp["cooked_tomato"]]), ("Cheese", [comp["lm_mozz"]]), ("Toppings", toppings)],
    )
    session = seeded.repos.session
    session.expire_all()
    profile = session.query(PizzaProfileModel).filter_by(recipe_id=recipe["id"]).one()
    assert profile.status == "too_many_parts"
    assert recipe["slug"] not in {
        r["slug"] for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json()
    }
    rows = api_client.get(api_routes.pizza_recipes, params={"status": "too_many_parts"}, headers=seeded.token).json()
    assert recipe["slug"] in {r["slug"] for r in rows}


def test_private_pizzas_of_other_households_stay_hidden(api_client: TestClient, seeded: TestUser, h2_user: TestUser):
    comp = components(api_client, seeded)
    private = create_pizza(
        api_client,
        h2_user,
        f"Secret Pizza {random_string(4)}",
        [("Sauce", [comp["crushed_tomato"]]), ("Baked Toppings", [comp["fresh_mozz"]])],
    )
    private["settings"]["public"] = False
    api_client.put(api_routes.recipes_slug(private["slug"]), json=private, headers=h2_user.token)
    slugs = {r["slug"] for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json()}
    assert private["slug"] not in slugs
    assert private["slug"] in {
        r["slug"] for r in api_client.get(api_routes.pizza_recipes, headers=h2_user.token).json()
    }


def test_build_saves_as_recipe_in_layer_order(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    body = {
        "name": f"Detroit Test {random_string(4)}",
        "styleId": style["detroit"]["id"],
        "doughGPerSqin": 3.8,
        "parts": [
            {"componentId": comp["cooked_tomato"]["id"], "wasLocked": True},
            {"componentId": comp["brick"]["id"]},
            {"componentId": comp["pepperoni"]["id"]},
            {"componentId": comp["hot_honey"]["id"]},
        ],
    }
    response = api_client.post(api_routes.pizza_builds, json=body, headers=seeded.token)
    assert response.status_code == 201, response.text
    build = response.json()
    assert build["score"] == 100.0
    assert [p["component"]["key"] for p in build["parts"]] == ["cooked_tomato", "brick", "pepperoni", "hot_honey"]

    response = api_client.post(api_routes.pizza_builds_item_id_recipe(build["id"]), headers=seeded.token)
    assert response.status_code == 201, response.text
    recipe = response.json()
    ingredients = recipe["recipeIngredient"]
    titles = [i["title"] for i in ingredients if i["title"]]
    assert titles == ["Dough", "Baked Toppings", "Sauce", "Finish"]
    dough_end = next(n for n, i in enumerate(ingredients) if i["title"] == "Baked Toppings")
    assert sum(i["quantity"] for i in ingredients[:dough_end]) == pytest.approx(532, abs=1)
    names = [i["food"]["id"] for i in ingredients[dough_end:]]
    assert names.index(comp["brick"]["foodId"]) < names.index(comp["cooked_tomato"]["foodId"])
    assert names[-1] == comp["hot_honey"]["foodId"]
    steps = [s["summary"] for s in recipe["recipeInstructions"]]
    assert steps.index("Cheese") < steps.index("Sauce") < steps.index("Bake") < steps.index("Finish")
    assert recipe["extras"]["pizzaBuildId"] == build["id"]
    assert "Pizza" in {t["name"] for t in recipe["tags"]}

    again = api_client.get(api_routes.pizza_builds_item_id(build["id"]), headers=seeded.token).json()
    assert again["recipeSlug"] == recipe["slug"]
    assert api_client.post(api_routes.pizza_builds_item_id_recipe(build["id"]), headers=seeded.token).status_code == 409

    # the saved pizza is a pizza recipe too
    listed = {r["slug"] for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json()}
    assert recipe["slug"] in listed


def test_plan_matches_the_saved_recipe_and_writes_nothing(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    session = seeded.repos.session
    before = session.query(RecipeModel).filter_by(group_id=seeded.group_id).count()
    body = {
        "styleId": style["detroit"]["id"],
        "doughGPerSqin": 3.8,
        "pizzaCount": 2,
        "parts": [
            {"componentId": comp["cooked_tomato"]["id"]},
            {"componentId": comp["brick"]["id"]},
            {"componentId": comp["pepperoni"]["id"]},
            {"componentId": comp["hot_honey"]["id"]},
        ],
    }
    response = api_client.post(api_routes.pizza_plan, json=body, headers=seeded.token)
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["sizeLabel"] == "10 × 14 in pan"
    assert plan["ballG"] == pytest.approx(532, abs=0.1)
    assert plan["doughTotalG"] == pytest.approx(1064, abs=1)
    assert [p["section"] for p in plan["parts"]] == ["Baked Toppings", "Baked Toppings", "Sauce", "Finish"]
    assert [p["component"]["key"] for p in plan["parts"]] == ["brick", "pepperoni", "cooked_tomato", "hot_honey"]
    sauce = next(p for p in plan["parts"] if p["component"]["key"] == "cooked_tomato")
    assert sauce["gramsTotal"] == pytest.approx(sauce["gramsEach"] * 2)
    steps = [st["summary"] for st in plan["steps"]]
    assert steps.index("Cheese") < steps.index("Sauce") < steps.index("Bake") < steps.index("Finish")
    session.expire_all()
    assert session.query(RecipeModel).filter_by(group_id=seeded.group_id).count() == before

    body["parts"].append({"componentId": comp["brick"]["id"]})
    assert api_client.post(api_routes.pizza_plan, json=body, headers=seeded.token).status_code == 400


def test_explore_groups_links_and_fills_gaps(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    response = api_client.get(api_routes.pizza_explore_food_id(comp["anchovy"]["foodId"]), headers=seeded.token)
    assert response.status_code == 200, response.text
    out = response.json()
    assert [c["key"] for c in out["components"]] == ["anchovy"]
    by_food = {link["foodId"]: link for link in out["links"]}
    assert by_food[comp["olive"]["foodId"]]["level"] == 3
    assert by_food[comp["hot_honey"]["foodId"]]["isClash"] is True
    linked = {fid for fid, link in by_food.items() if link["level"] or link["isClash"]}
    assert out["gapFillers"]
    for filler in out["gapFillers"]:
        assert filler["foodId"] not in linked
        assert len(filler["jobs"]) >= 2
        assert not set(filler["jobs"]) & set(out["jobs"])

    honey = api_client.get(api_routes.pizza_explore_food_id(comp["hot_honey"]["foodId"]), headers=seeded.token).json()
    assert "Bee Sting" in {r["name"] for r in honey["references"]}

    missing = api_client.get(api_routes.pizza_explore_food_id(str(uuid4())), headers=seeded.token)
    assert missing.status_code == 404


def test_builds_belong_to_the_household(api_client: TestClient, seeded: TestUser, h2_user: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    body = {"name": "Mine", "styleId": style["neapolitan"]["id"], "parts": [{"componentId": comp["basil"]["id"]}]}
    build = api_client.post(api_routes.pizza_builds, json=body, headers=seeded.token).json()
    assert build["id"] not in {b["id"] for b in api_client.get(api_routes.pizza_builds, headers=h2_user.token).json()}
    assert api_client.get(api_routes.pizza_builds_item_id(build["id"]), headers=h2_user.token).status_code == 404
    assert api_client.delete(api_routes.pizza_builds_item_id(build["id"]), headers=seeded.token).status_code == 200


def test_new_component_matches_existing_recipes(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    food = api_client.post(
        api_routes.foods, json={"name": f"Smoked Eel {random_string(4)}"}, headers=seeded.token
    ).json()
    recipe = create_pizza(
        api_client,
        seeded,
        f"Eel Pizza {random_string(4)}",
        [("Sauce", [comp["crushed_tomato"]]), ("Baked Toppings", [{"foodId": food["id"], "foodName": food["name"]}])],
    )
    profile = next(
        r
        for r in api_client.get(api_routes.pizza_recipes, params={"status": "any"}, headers=seeded.token).json()
        if r["slug"] == recipe["slug"]
    )
    assert profile["status"] == "no_parts"
    assert [u["name"] for u in profile["unmatchedFoods"]] == [food["name"]]

    new = {"key": f"eel_{random_string(4).lower()}", "name": "Smoked Eel", "slot": "topping", "foodId": food["id"]}
    response = api_client.post(api_routes.pizza_components, json=new, headers=seeded.token)
    assert response.status_code == 201, response.text
    profile = next(
        r for r in api_client.get(api_routes.pizza_recipes, headers=seeded.token).json() if r["slug"] == recipe["slug"]
    )
    assert profile["status"] == "ready"
    assert profile["unmatchedFoods"] == []

    duplicate = api_client.post(api_routes.pizza_components, json=new, headers=seeded.token)
    assert duplicate.status_code == 409


def test_affinity_edit_changes_next_recommendation(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    body = {"sauceId": comp["cooked_tomato"]["id"], "toppingIds": [comp["pepperoni"]["id"]], "includeWildcards": False}
    before = api_client.post(api_routes.pizza_recommend, json=body, headers=seeded.token).json()
    finishes = {o["componentId"]: o for o in before["options"]["finish"]}
    assert finishes[comp["hot_honey"]["id"]]["label"] == "classic"

    pepperoni, honey = comp["pepperoni"]["foodId"], comp["hot_honey"]["foodId"]
    response = api_client.put(
        api_routes.foods_item_id_affinities_other_id(pepperoni, honey), json={"isClash": True}, headers=seeded.token
    )
    assert response.status_code == 200, response.text
    after = api_client.post(api_routes.pizza_recommend, json=body, headers=seeded.token).json()
    finishes = {o["componentId"]: o for o in after["options"]["finish"]}
    assert finishes[comp["hot_honey"]["id"]]["label"] == "clash"
    assert all(b["finish"]["key"] != "hot_honey" for b in after["builds"])
    api_client.delete(api_routes.foods_item_id_affinities_other_id(pepperoni, honey), headers=seeded.token)


def test_backfill_derives_old_pizza_recipes(api_client: TestClient, seeded: TestUser):
    from mealie.services.scheduler.tasks.backfill_baking_profiles import backfill_baking_profiles

    comp = components(api_client, seeded)
    recipe = create_pizza(
        api_client,
        seeded,
        f"Old Pizza {random_string(4)}",
        [("Sauce", [comp["crushed_tomato"]]), ("Baked Toppings", [comp["fresh_mozz"]])],
    )
    session = seeded.repos.session
    session.execute(sa.delete(PizzaProfileModel).where(PizzaProfileModel.recipe_id == recipe["id"]))
    session.commit()
    assert recipe["id"] in {str(i) for i in PizzaService(session, seeded.group_id).missing_profile_ids()}

    backfill_baking_profiles(limit=None)
    session.expire_all()
    assert session.query(PizzaProfileModel).filter_by(recipe_id=recipe["id"]).one().status == "ready"


def test_merging_foods_keeps_pizza_components(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    target = api_client.post(api_routes.foods, json={"name": f"Hot Honey {random_string(4)}"}, headers=seeded.token)
    target_id = target.json()["id"]
    response = api_client.put(
        api_routes.foods_merge,
        json={"fromFood": comp["hot_honey"]["foodId"], "toFood": target_id},
        headers=seeded.token,
    )
    assert response.status_code == 200, response.text
    after = components(api_client, seeded)
    assert after["hot_honey"]["id"] == comp["hot_honey"]["id"]
    assert after["hot_honey"]["foodId"] == target_id
    assert after["hot_honey"]["tastes"] == comp["hot_honey"]["tastes"]


def test_plan_uses_the_linked_dough_recipe(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    assert api_client.post(api_routes.groups_seeders_baking, headers=user.token).status_code == 200
    seed(api_client, user, include_references=False)
    comp = components(api_client, user)
    style = styles(api_client, user)["your_pizza_dough"]
    parts = [
        {"componentId": comp["cooked_tomato"]["id"]},
        {"componentId": comp["fresh_mozz"]["id"]},
        {"componentId": comp["mushroom"]["id"]},
    ]
    body = {"styleId": style["id"], "diameterIn": 12, "pizzaCount": 2, "doughGPerSqin": 2, "parts": parts}
    response = api_client.post(api_routes.pizza_plan, json=body, headers=user.token)
    assert response.status_code == 200, response.text
    plan = response.json()

    # a 12 in round at 2 g per sq in is 226 g; the Pizza Dough formula sets the lines
    assert plan["sizeLabel"] == "12 in round"
    assert plan["ballG"] == 226
    assert plan["doughRecipe"]["name"] == "Pizza Dough"
    lines = {line["name"]: line for line in plan["dough"]}
    assert lines["bread flour"]["pct"] == pytest.approx(86)
    assert lines["whole wheat flour"]["pct"] == pytest.approx(14)
    assert lines["water"]["pct"] == pytest.approx(62)
    assert sum(line["grams"] for line in plan["dough"]) == pytest.approx(452, abs=2)
    steps = {st["summary"]: st["text"] for st in plan["steps"]}
    assert "Knead until smooth" in " ".join(st["text"] for st in plan["steps"])
    assert "Slice and sauté until the liquid cooks off." in steps["Prepare"]
    assert steps["Shape"] == "Divide the dough into 2 pieces of 226 g. Stretch each piece into a 12 in round."

    build = {"name": f"Mushroom Test {random_string(4)}", **body}
    created = api_client.post(api_routes.pizza_builds, json=build, headers=user.token)
    assert created.status_code == 201, created.text
    response = api_client.post(api_routes.pizza_builds_item_id_recipe(created.json()["id"]), headers=user.token)
    assert response.status_code == 201, response.text
    recipe = response.json()
    assert recipe["extras"]["sourceDoughRecipeId"] == style["doughRecipeId"]
    dough = [i for i in recipe["recipeIngredient"] if i["food"] and i["food"]["name"] == "whole wheat flour"]
    assert dough and dough[0]["quantity"] == pytest.approx(lines["whole wheat flour"]["grams"])


def test_new_group_gets_all_pizza_data_one_time(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    session = user.repos.session
    assert needs_defaults(session, user.group_id)

    assert seed_group_defaults(session, user.group_id)
    all_styles = styles(api_client, user)
    assert len(all_styles) == 13
    assert all_styles["your_pizza_dough"]["doughRecipeName"] == "Pizza Dough"
    assert len(components(api_client, user)) == 81
    references = api_client.get(api_routes.pizza_recipes, headers=user.token).json()
    # the 24 reference pizzas, plus the Baker Sfincione, which is also a pizza
    assert len(references) == 25
    assert "Sfincione" in {r["name"] for r in references}
    bread = api_client.get(api_routes.baking_recipes, params={"perPage": -1}, headers=user.token).json()
    # the 9 Baker formulas and the 11 house crusts
    assert bread["total"] == 20

    api_client.delete(api_routes.recipes_slug(references[0]["slug"]), headers=user.token)
    assert not needs_defaults(session, user.group_id)
    assert not seed_group_defaults(session, user.group_id)
    assert len(api_client.get(api_routes.pizza_recipes, headers=user.token).json()) == 24


def test_plan_places_the_accent_cheese(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    assert comp["gorgonzola"]["accentPlacement"] == "under"
    assert comp["ricotta"]["accentPlacement"] == "dollops"

    def plan(accent: str, placement: str | None = None) -> dict:
        body = {
            "styleId": style["new_york"]["id"],
            "parts": [
                {"componentId": comp["buffalo_sauce"]["id"]},
                {"componentId": comp["lm_mozz"]["id"]},
                {"componentId": comp[accent]["id"], "role": "accent", "placement": placement},
                {"componentId": comp["chicken"]["id"]},
                {"componentId": comp["scallion"]["id"]},
            ],
        }
        response = api_client.post(api_routes.pizza_plan, json=body, headers=seeded.token)
        assert response.status_code == 200, response.text
        return response.json()

    under = plan("gorgonzola")
    parts = {p["component"]["key"]: p for p in under["parts"]}
    assert parts["gorgonzola"]["role"] == "accent" and parts["gorgonzola"]["placement"] == "under"
    assert parts["lm_mozz"]["role"] is None
    # the main cheese keeps the full load; the accent adds a quarter of it
    assert parts["gorgonzola"]["gramsEach"] == pytest.approx(parts["lm_mozz"]["gramsEach"] / 4, abs=1)
    keys = [p["component"]["key"] for p in under["parts"]]
    assert keys.index("gorgonzola") < keys.index("lm_mozz")
    cheese = next(st["text"] for st in under["steps"] if st["summary"] == "Cheese")
    assert cheese.index("gorgonzola") < cheese.index("mozzarella")

    dollops = plan("ricotta")
    assert "Accent cheese" in [st["summary"] for st in dollops["steps"]]
    after = plan("pecorino", "after")
    finish = next(st["text"] for st in after["steps"] if st["summary"] == "Finish")
    assert "pecorino" in finish.lower()
    assert next(p for p in after["parts"] if p["component"]["key"] == "pecorino")["section"] == "Finish"

    no_main = {
        "styleId": style["new_york"]["id"],
        "parts": [{"componentId": comp["gorgonzola"]["id"], "role": "accent"}],
    }
    assert api_client.post(api_routes.pizza_plan, json=no_main, headers=seeded.token).status_code == 400


def test_builds_keep_the_accent_cheese(api_client: TestClient, seeded: TestUser):
    comp = components(api_client, seeded)
    style = styles(api_client, seeded)
    body = {
        "name": "Buffalo Chicken",
        "styleId": style["new_york"]["id"],
        "parts": [
            {"componentId": comp["buffalo_sauce"]["id"]},
            {"componentId": comp["lm_mozz"]["id"]},
            {"componentId": comp["gorgonzola"]["id"], "role": "accent", "placement": "under"},
            {"componentId": comp["chicken"]["id"]},
        ],
    }
    response = api_client.post(api_routes.pizza_builds, json=body, headers=seeded.token)
    assert response.status_code == 201, response.text
    build = response.json()
    accent = next(p for p in build["parts"] if p["component"]["key"] == "gorgonzola")
    assert accent["role"] == "accent" and accent["placement"] == "under"
    assert build["score"] is not None

    recipe = api_client.post(api_routes.pizza_builds_item_id_recipe(build["id"]), headers=seeded.token)
    assert recipe.status_code == 201, recipe.text
    notes = [i["note"] for i in recipe.json()["recipeIngredient"]]
    assert "accent cheese, under the main cheese" in notes

    rec = api_client.post(
        api_routes.pizza_recommend,
        json={
            "sauceId": comp["buffalo_sauce"]["id"],
            "accentCheeseId": comp["gorgonzola"]["id"],
            "toppingIds": [comp["chicken"]["id"]],
        },
        headers=seeded.token,
    ).json()
    assert rec["builds"]
    assert all(b["accentCheese"]["key"] == "gorgonzola" for b in rec["builds"])
    assert all(b["accentPlacement"] == "under" for b in rec["builds"])

    scored = api_client.post(
        api_routes.pizza_score,
        json={
            "styleId": style["new_york"]["id"],
            "sauceId": comp["buffalo_sauce"]["id"],
            "cheeseId": comp["lm_mozz"]["id"],
            "accentCheeseId": comp["gorgonzola"]["id"],
            "toppingIds": [comp["chicken"]["id"]],
        },
        headers=seeded.token,
    ).json()
    assert scored["score"] == build["score"]


def test_top_up_adds_new_components_once(api_client: TestClient, unique_user_fn_scoped: TestUser):
    from mealie.db.models.baking import BakingSeedRecordModel
    from mealie.services.baking.defaults import top_up_group

    user = unique_user_fn_scoped
    seed(api_client, user, include_references=False)
    session = user.repos.session
    group_id = user.group_id

    def keys() -> set[str]:
        session.expire_all()
        return {c.key for c in session.query(PizzaComponentModel).filter_by(group_id=group_id)}

    assert {"ricotta", "buffalo_sauce"} <= keys()
    # the pizza seeder does not add Baker formulas, so the first top-up adds the formulas marked `since`
    top_up_group(session, group_id)
    assert top_up_group(session, group_id) == 0

    # a group seeded before these were added to the seed
    for c in session.query(PizzaComponentModel).filter_by(group_id=group_id):
        if c.key in ("ricotta", "buffalo_sauce"):
            session.delete(c)
    added = ["pizza-component:ricotta", "pizza-component:buffalo_sauce", "pizza-pairs:accent"]
    session.query(BakingSeedRecordModel).filter(
        BakingSeedRecordModel.group_id == group_id, BakingSeedRecordModel.seed_key.in_(added)
    ).delete(synchronize_session=False)
    session.commit()
    assert not {"ricotta", "buffalo_sauce"} & keys()

    assert top_up_group(session, group_id) > 0
    assert {"ricotta", "buffalo_sauce"} <= keys()
    comp = components(api_client, user)
    assert comp["ricotta"]["foodId"] == comp["ricotta_cream"]["foodId"]

    # a component the user deletes afterwards stays deleted
    api_client.delete(api_routes.pizza_components_item_id(comp["buffalo_sauce"]["id"]), headers=user.token)
    assert top_up_group(session, group_id) == 0
    assert "buffalo_sauce" not in keys()


def test_top_up_corrects_old_style_values_once(api_client: TestClient, unique_user_fn_scoped: TestUser):
    from mealie.db.models.baking import BakingSeedRecordModel
    from mealie.services.baking.defaults import top_up_group

    user = unique_user_fn_scoped
    seed(api_client, user, include_references=False)
    session = user.repos.session
    group_id = user.group_id
    top_up_group(session, group_id)

    def style(key: str) -> PizzaStyleModel:
        session.expire_all()
        return session.query(PizzaStyleModel).filter_by(group_id=group_id, key=key).one()

    # a group seeded with the old values, where the user has changed the deep dish oil
    sicilian, deep_dish = style("sicilian"), style("deep_dish")
    sicilian.hydration_pct, sicilian.dough_g_per_sqin = 58.5, 6.05
    deep_dish.hydration_pct, deep_dish.oil_pct, deep_dish.dough_g_per_sqin = 47.5, 20, 5.15
    session.query(BakingSeedRecordModel).filter(
        BakingSeedRecordModel.group_id == group_id,
        BakingSeedRecordModel.seed_key.like("pizza-style-revision:%"),
    ).delete(synchronize_session=False)
    session.commit()

    top_up_group(session, group_id)
    assert (style("sicilian").hydration_pct, style("sicilian").dough_g_per_sqin) == (67, 4.0)
    assert (style("deep_dish").hydration_pct, style("deep_dish").oil_pct, style("deep_dish").dough_g_per_sqin) == (
        64,
        20,
        6.0,
    )

    # the correction runs one time, so a value the user sets back afterwards stays
    sicilian = style("sicilian")
    sicilian.hydration_pct = 58.5
    session.commit()
    top_up_group(session, group_id)
    assert style("sicilian").hydration_pct == 58.5
