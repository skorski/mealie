import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from mealie.db.models.baking import BakingProfileModel, FoodAffinityModel, FoodProfileModel
from mealie.schema.recipe.recipe_ingredient import IngredientFoodSave
from mealie.services.baking import sources
from mealie.services.baking.baking_service import BakingService
from tests.utils import api_routes
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

LOAF = ["500g bread flour", "325g water", "10g salt", "5g instant yeast"]


def create(api_client: TestClient, user: TestUser, name: str, lines: list[str], titles: dict[int, str] | None = None):
    slug = api_client.post(api_routes.recipes, json={"name": name}, headers=user.token).json()
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=user.token).json()
    recipe["recipeIngredient"] = [
        {"note": line, "referenceId": str(uuid4()), "title": (titles or {}).get(i)} for i, line in enumerate(lines)
    ]
    response = api_client.put(api_routes.recipes_slug(slug), json=recipe, headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()


def bake(api_client: TestClient, user: TestUser, slug: str) -> dict:
    response = api_client.get(api_routes.baking_recipes_slug(slug), headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()


def listed(api_client: TestClient, user: TestUser, **params) -> list[dict]:
    response = api_client.get(api_routes.baking_recipes, params=params, headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_recipe_changes_update_bread(api_client: TestClient, unique_user: TestUser):
    recipe = create(api_client, unique_user, f"Test Loaf {random_string(5)}", LOAF)
    detail = bake(api_client, unique_user, recipe["slug"])
    profile = detail["profile"]
    assert profile["kind"] == "bread"
    assert profile["status"] == "ready"
    assert profile["hydrationEffective"] == pytest.approx(65)
    assert profile["shelf"] == "crusty_lean"
    assert recipe["slug"] in {i["recipe"]["slug"] for i in listed(api_client, unique_user, kind="bread")}

    recipe["recipeIngredient"][1]["note"] = "350g water"
    api_client.put(api_routes.recipes_slug(recipe["slug"]), json=recipe, headers=unique_user.token)
    assert bake(api_client, unique_user, recipe["slug"])["profile"]["hydrationEffective"] == pytest.approx(70)

    duplicate = api_client.post(
        api_routes.recipes_slug_duplicate(recipe["slug"]),
        json={"name": f"{recipe['name']} Copy"},
        headers=unique_user.token,
    ).json()
    assert bake(api_client, unique_user, duplicate["slug"])["profile"]["hydrationEffective"] == pytest.approx(70)

    api_client.delete(api_routes.recipes_slug(recipe["slug"]), headers=unique_user.token)
    assert recipe["slug"] not in {i["recipe"]["slug"] for i in listed(api_client, unique_user)}
    assert unique_user.repos.session.query(BakingProfileModel).filter_by(recipe_id=recipe["id"]).count() == 0


def test_user_correction_survives_recipe_edit(api_client: TestClient, unique_user: TestUser):
    recipe = create(
        api_client,
        unique_user,
        f"Cup Loaf {random_string(5)}",
        ["4 cups bread flour", "Water", "2 tsp salt", "1 packet yeast"],
    )
    detail = bake(api_client, unique_user, recipe["slug"])
    assert detail["profile"]["status"] == "needs_review"
    assert recipe["slug"] not in {i["recipe"]["slug"] for i in listed(api_client, unique_user, kind="bread")}
    assert recipe["slug"] in {
        i["recipe"]["slug"] for i in listed(api_client, unique_user, kind="bread", status="listed")
    }
    water_ref = recipe["recipeIngredient"][1]["referenceId"]

    response = api_client.put(
        api_routes.baking_recipes_slug_overrides(recipe["slug"]),
        json={"lines": [{"referenceId": water_ref, "grams": 340}]},
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    assert response.json()["profile"]["status"] == "ready"

    recipe["name"] = recipe["name"] + " Edited"
    recipe["recipeIngredient"][2]["note"] = "2 1/2 tsp salt"
    updated = api_client.put(api_routes.recipes_slug(recipe["slug"]), json=recipe, headers=unique_user.token).json()
    detail = bake(api_client, unique_user, updated["slug"])
    water = next(line for line in detail["lines"] if line["referenceId"] == water_ref)
    assert water["grams"] == 340
    assert water["gramsSource"] == "user"
    assert detail["profile"]["status"] == "ready"


def test_derivation_error_never_blocks_save(api_client: TestClient, unique_user: TestUser, monkeypatch):
    def broken(*_, **__):
        raise RuntimeError("boom")

    monkeypatch.setattr(BakingService, "derive", broken)
    recipe = create(api_client, unique_user, f"Broken Loaf {random_string(5)}", LOAF)
    assert recipe["name"].startswith("Broken Loaf")
    profile = unique_user.repos.session.query(BakingProfileModel).filter_by(recipe_id=recipe["id"]).one()
    assert profile.status == "failed"


def test_cookies_cakes_and_quick_breads_are_left_out(api_client: TestClient, unique_user: TestUser):
    tag = random_string(5)
    cookie = create(
        api_client,
        unique_user,
        f"Cookies {tag}",
        ["250g all-purpose flour", "200g sugar", "115g butter", "1 tsp baking soda"],
    )
    cake = create(
        api_client, unique_user, f"Cake {tag}", ["300g cake flour", "4 eggs", "250g sugar", "2 tsp baking powder"]
    )
    banana = create(api_client, unique_user, f"Banana Bread {tag}", ["250g flour", "3 bananas", "1 tsp baking soda"])
    discard = create(
        api_client,
        unique_user,
        f"Discard Crackers {tag}",
        ["120g all-purpose flour", "227g sourdough starter discard", "57g butter", "1 tsp salt"],
    )
    fritters = create(
        api_client,
        unique_user,
        f"Corn Fritters {tag}",
        ["120g all-purpose flour", "2 tablespoons nutritional yeast", "200g corn", "1 tsp baking powder"],
    )
    slugs = {i["recipe"]["slug"] for i in listed(api_client, unique_user, kind="dough", status="any")}
    for recipe in (cookie, cake, banana, discard, fritters):
        assert bake(api_client, unique_user, recipe["slug"])["profile"]["kind"] == "none"
        assert recipe["slug"] not in slugs


def test_sectioned_pizza_uses_dough_section_only(api_client: TestClient, unique_user: TestUser):
    recipe = create(
        api_client,
        unique_user,
        f"Pan Pizza {random_string(5)}",
        [
            "360g bread flour",
            "270g water",
            "15g olive oil",
            "2g instant yeast",
            "8g salt",
            "25g olive oil",
            "12g sugar",
            "400g crushed tomatoes",
        ],
        titles={0: "Dough", 5: "Sauce"},
    )
    profile = bake(api_client, unique_user, recipe["slug"])["profile"]
    assert profile["kind"] == "pizza"
    assert profile["fatPct"] == pytest.approx(15 / 360 * 100)
    assert profile["sugarPct"] == 0
    assert profile["status"] == "ready"


def test_unsectioned_pizza_topping_is_an_extra(api_client: TestClient, unique_user: TestUser):
    recipe = create(
        api_client,
        unique_user,
        f"Quick Pizza {random_string(5)}",
        ["360g bread flour", "250g water", "7g yeast", "8g salt", "200g mozzarella"],
    )
    detail = bake(api_client, unique_user, recipe["slug"])
    assert detail["profile"]["status"] == "ready"
    assert detail["profile"]["doughG"] == 625
    cheese = recipe["recipeIngredient"][4]["referenceId"]
    line = next(line for line in detail["lines"] if line["referenceId"] == cheese)
    assert line["extraKind"] == "topping"

    # a stage that the user sets wins over the extras rules
    fixed = api_client.put(
        api_routes.baking_recipes_slug_overrides(recipe["slug"]),
        json={"lines": [{"referenceId": cheese, "stage": "dough"}]},
        headers=unique_user.token,
    ).json()
    line = next(line for line in fixed["lines"] if line["referenceId"] == cheese)
    assert line["extraKind"] is None
    assert fixed["profile"]["doughG"] == 825


def test_other_groups_and_private_households_never_appear(
    api_client: TestClient, unique_user: TestUser, h2_user: TestUser, g2_user: TestUser
):
    tag = random_string(5)
    own = create(api_client, unique_user, f"Own Loaf {tag}", LOAF)
    other_group = create(api_client, g2_user, f"Other Group Loaf {tag}", LOAF)
    private = create(api_client, h2_user, f"Private Loaf {tag}", LOAF)
    private["settings"]["public"] = False
    api_client.put(api_routes.recipes_slug(private["slug"]), json=private, headers=h2_user.token)
    public = create(api_client, h2_user, f"Public Loaf {tag}", LOAF)
    public["settings"]["public"] = True
    api_client.put(api_routes.recipes_slug(public["slug"]), json=public, headers=h2_user.token)

    slugs = {i["recipe"]["slug"] for i in listed(api_client, unique_user)}
    assert own["slug"] in slugs
    assert public["slug"] in slugs
    assert private["slug"] not in slugs
    assert other_group["slug"] not in slugs
    assert api_client.get(api_routes.baking_recipes_slug(private["slug"]), headers=unique_user.token).status_code == 404
    assert (
        api_client.get(api_routes.baking_recipes_slug(other_group["slug"]), headers=unique_user.token).status_code
        == 404
    )


def test_seeding_is_idempotent_and_respects_user_changes(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    first = api_client.post(api_routes.groups_seeders_baking, headers=user.token)
    assert first.status_code == 200, first.text
    items = listed(api_client, user, kind="dough", status="any")
    names = {i["recipe"]["name"]: i for i in items}
    assert len([n for n in names if n in {"Bagels", "Hoagie Buns", "Master Sourdough", "Sfincione"}]) == 4
    assert all(i["profile"]["status"] == "ready" for i in items), [
        (i["recipe"]["name"], i["profile"]["reviewReasons"]) for i in items
    ]
    assert names["Hoagie Buns"]["profile"]["totalPct"] == pytest.approx(164.53, abs=0.1)
    assert names["Hoagie Buns"]["profile"]["preferment" + "Kind"] == "pate_fermentee"
    assert names["Master Sourdough"]["profile"]["hydrationEffective"] == pytest.approx(71.4, abs=0.1)
    assert names["Parker House Rolls"]["profile"]["totalPct"] == pytest.approx(238.53, abs=0.1)
    assert names["Hamburger Buns"]["profile"]["fatPct"] == pytest.approx(14.0, abs=0.1)
    assert names["Sfincione"]["profile"]["kind"] == "pizza"
    assert names["Pizza Dough"]["profile"]["kind"] == "pizza"

    units = api_client.get(api_routes.units, params={"perPage": -1}, headers=user.token).json()["items"]
    gram = next(u for u in units if u["name"] == "gram")
    assert gram["fraction"] is False

    bagels = names["Bagels"]["recipe"]["slug"]
    bagel_recipe = api_client.get(api_routes.recipes_slug(bagels), headers=user.token).json()
    bagel_recipe["description"] = "My own notes"
    api_client.put(api_routes.recipes_slug(bagels), json=bagel_recipe, headers=user.token)
    api_client.delete(api_routes.recipes_slug(names["Basic Bread"]["recipe"]["slug"]), headers=user.token)

    second = api_client.post(api_routes.groups_seeders_baking, headers=user.token).json()
    assert second["created"] == 0
    after = {i["recipe"]["name"]: i for i in listed(api_client, user, kind="dough", status="any")}
    assert "Basic Bread" not in after
    assert len(after) == len(names) - 1
    assert api_client.get(api_routes.recipes_slug(bagels), headers=user.token).json()["description"] == "My own notes"


def test_merging_foods_keeps_flavor_data(api_client: TestClient, unique_user: TestUser):
    repos = unique_user.repos
    session = repos.session
    tag = random_string(5)
    a = repos.ingredient_foods.create(IngredientFoodSave(group_id=unique_user.group_id, name=f"Tomato {tag}"))
    b = repos.ingredient_foods.create(IngredientFoodSave(group_id=unique_user.group_id, name=f"Tomatoes {tag}"))
    basil = repos.ingredient_foods.create(IngredientFoodSave(group_id=unique_user.group_id, name=f"Basil {tag}"))
    profile = api_client.put(
        api_routes.foods_item_id_profile(a.id), json={"acid": 3, "sweet": 1, "role": "other"}, headers=unique_user.token
    )
    assert profile.status_code == 200, profile.text
    pair = api_client.put(
        api_routes.foods_item_id_affinities_other_id(a.id, basil.id), json={"level": 3}, headers=unique_user.token
    )
    assert pair.status_code == 200, pair.text

    empty = {f["id"] for f in api_client.get(api_routes.foods_empty, headers=unique_user.token).json()}
    assert str(a.id) not in empty
    assert str(basil.id) not in empty
    assert str(b.id) in empty

    response = api_client.put(
        api_routes.foods_merge, json={"fromFood": str(a.id), "toFood": str(b.id)}, headers=unique_user.token
    )
    assert response.status_code == 200, response.text
    session.expire_all()
    assert session.query(FoodProfileModel).filter_by(food_id=b.id).one().acid == 3
    rows = (
        session.query(FoodAffinityModel)
        .filter((FoodAffinityModel.food_a_id == b.id) | (FoodAffinityModel.food_b_id == b.id))
        .all()
    )
    assert len(rows) == 1
    assert {rows[0].food_a_id, rows[0].food_b_id} == {b.id, basil.id}
    assert rows[0].food_a_id < rows[0].food_b_id
    affinities = api_client.get(api_routes.foods_item_id_affinities(b.id), headers=unique_user.token).json()
    assert [i["foodName"] for i in affinities["items"]] == [basil.name]


SECTIONED_PAGE = """
<html><head><script type="application/ld+json">{data}</script></head><body>
<h1>Weeknight Pan Pizza</h1>
<div class="ingredients">
  <h3>Dough</h3>
  <ul>{dough}</ul>
  <h3>Sauce</h3>
  <ul>{sauce}</ul>
</div>
</body></html>
"""
DOUGH = ["360g bread flour", "270g water", "15g olive oil", "2g instant yeast", "8g salt"]
SAUCE = ["25g olive oil", "12g sugar", "400g crushed tomatoes"]


def sectioned_page() -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": "Weeknight Pan Pizza",
        "recipeIngredient": DOUGH + SAUCE,
        "recipeInstructions": [{"@type": "HowToStep", "text": "Mix the dough."}],
    }
    return SECTIONED_PAGE.format(
        data=json.dumps(data),
        dough="".join(f"<li>{x}</li>" for x in DOUGH),
        sauce="".join(f"<li>{x}</li>" for x in SAUCE),
    )


def test_import_keeps_sections(api_client: TestClient, unique_user: TestUser):
    response = api_client.post(
        api_routes.recipes_create_html_or_json, json={"data": sectioned_page()}, headers=unique_user.token
    )
    assert response.status_code == 201, response.text
    recipe = api_client.get(api_routes.recipes_slug(response.json()), headers=unique_user.token).json()
    titles = [i.get("title") for i in recipe["recipeIngredient"]]
    assert titles[0] == "Dough"
    assert titles[len(DOUGH)] == "Sauce"
    profile = bake(api_client, unique_user, recipe["slug"])["profile"]
    assert profile["fatPct"] == pytest.approx(15 / 360 * 100)


def test_king_arthur_url_is_refused_before_any_network_call(api_client: TestClient, unique_user: TestUser, monkeypatch):
    def no_network(*_, **__):
        raise AssertionError("network call")

    monkeypatch.setattr(sources, "fetch_page", no_network)
    response = api_client.post(
        api_routes.baking_sources_key_import("king_arthur"),
        json={"url": "https://www.kingarthurbaking.com/recipes/test-recipe"},
        headers=unique_user.token,
    )
    assert response.status_code == 400
    assert "paste" in response.json()["detail"]["message"].lower()


def test_king_arthur_paste_imports_private_recipe(api_client: TestClient, unique_user: TestUser, monkeypatch):
    monkeypatch.setattr(sources, "fetch_page", lambda *_: (_ for _ in ()).throw(AssertionError("network call")))
    response = api_client.post(
        api_routes.baking_sources_key_import("king_arthur"),
        json={"url": "https://www.kingarthurbaking.com/recipes/test-recipe", "text": sectioned_page()},
        headers=unique_user.token,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["profile"]["kind"] == "pizza"
    recipe = api_client.get(api_routes.recipes_slug(body["slug"]), headers=unique_user.token).json()
    assert recipe["settings"]["public"] is False
    assert recipe["orgURL"] == "https://www.kingarthurbaking.com/recipes/test-recipe"
    assert recipe["image"] in (None, "")
    assert body["profile"]["sourceKey"] == "king_arthur"


def test_plain_text_paste_with_sections(api_client: TestClient, unique_user: TestUser):
    text = "\n".join(
        [
            "Overnight Country Loaf",
            "Levain:",
            "50g bread flour",
            "50g water",
            "10g ripe sourdough starter",
            "Final Dough",
            "400g bread flour",
            "300g water",
            "10g salt",
            "Instructions",
            "1. Mix the levain and leave it overnight.",
            "2. Mix the final dough.",
        ]
    )
    response = api_client.post(
        api_routes.baking_sources_key_import("king_arthur"), json={"text": text}, headers=unique_user.token
    )
    assert response.status_code == 201, response.text
    recipe = api_client.get(api_routes.recipes_slug(response.json()["slug"]), headers=unique_user.token).json()
    assert recipe["name"] == "Overnight Country Loaf"
    assert [i.get("title") for i in recipe["recipeIngredient"]][:4] == ["Levain", None, None, "Final Dough"]
    assert len(recipe["recipeInstructions"]) == 2
    profile = response.json()["profile"]
    assert profile["preferment" + "Kind"] == "levain"
    assert profile["leavening"] == "sourdough"


FRESH_LOAF_POST = """
<html><head><title>My Rye | The Fresh Loaf</title><meta property="og:image" content="https://example.com/rye.jpg"></head>
<body><div class="node">
<h1>My Weekend Rye</h1><div class="submitted"><span class="username">testbaker</span></div>
<div class="content"><div class="field-name-body">
<p>A rye I like.</p>
<table><tr><th>Ingredient</th><th>Grams</th><th>%</th></tr>
<tr><td>Bread flour</td><td>300 g</td><td>60%</td></tr>
<tr><td>Rye flour</td><td>200 g</td><td>40%</td></tr>
<tr><td>Water</td><td>340 g</td><td>68%</td></tr>
<tr><td>Salt</td><td>10 g</td><td>2%</td></tr>
<tr><td>Instant yeast</td><td>5 g</td><td>1%</td></tr></table>
<p>Mix everything, ferment for two hours, shape, proof and bake hot for forty minutes.</p>
</div></div></div>
<div id="comments"><div class="comment"><p>Try 50g honey instead, and 100g whole wheat flour.</p></div></div>
</body></html>
"""


def test_fresh_loaf_reads_main_post_only(api_client: TestClient, unique_user: TestUser, monkeypatch):
    calls: list[str] = []

    async def fake_fetch(url: str) -> str:
        calls.append(url)
        return FRESH_LOAF_POST

    monkeypatch.setattr(sources, "fetch_page", fake_fetch)
    monkeypatch.setattr("mealie.services.recipe.recipe_data_service.RecipeDataService.scrape_image", _no_image)
    response = api_client.post(
        api_routes.baking_sources_key_import("fresh_loaf"),
        json={"url": "https://www.thefreshloaf.com/node/1/my-weekend-rye"},
        headers=unique_user.token,
    )
    assert response.status_code == 201, response.text
    assert len(calls) == 1
    recipe = api_client.get(api_routes.recipes_slug(response.json()["slug"]), headers=unique_user.token).json()
    notes = " ".join(i["note"] for i in recipe["recipeIngredient"])
    assert "honey" not in notes.lower()
    assert recipe["name"] == "My Weekend Rye"
    assert "testbaker" in recipe["description"]
    profile = response.json()["profile"]
    assert profile["wholeGrainPct"] == pytest.approx(40)
    assert profile["shelf"] == "whole_grain"


async def _no_image(*_, **__):
    return None


def test_fresh_loaf_without_formula(api_client: TestClient, unique_user: TestUser, monkeypatch):
    async def fake_fetch(url: str) -> str:
        return (
            "<html><body><div class='node'><h1>Rye</h1><div class='content'>"
            "<p>See the formula in my other post.</p></div></div></body></html>"
        )

    monkeypatch.setattr(sources, "fetch_page", fake_fetch)
    response = api_client.post(
        api_routes.baking_sources_key_import("fresh_loaf"),
        json={"url": "https://www.thefreshloaf.com/node/2/rye"},
        headers=unique_user.token,
    )
    assert response.status_code == 422
    assert response.json()["detail"]["message"] == "No formula found in this post"


def test_source_link_must_match(api_client: TestClient, unique_user: TestUser):
    response = api_client.post(
        api_routes.baking_sources_key_import("fresh_loaf"),
        json={"url": "https://example.com/node/2/rye"},
        headers=unique_user.token,
    )
    assert response.status_code == 400


def test_scale_saves_new_recipe(api_client: TestClient, unique_user: TestUser):
    challah = create(
        api_client,
        unique_user,
        f"Challah {random_string(5)}",
        [
            "500g bread flour",
            "162.5g water",
            "80.5g eggs",
            "29g egg yolks",
            "35.5g vegetable oil",
            "53g sugar",
            "9.5g salt",
            "9g instant yeast",
        ],
    )
    response = api_client.post(
        api_routes.baking_recipes_slug_scale(challah["slug"]),
        json={
            "items": [
                {"name": "loaf", "pluralName": "loaves", "count": 2, "weightG": 600},
                {"name": "roll", "pluralName": "rolls", "count": 12, "weightG": 60},
            ],
            "mode": "new",
        },
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    new = response.json()
    assert new["recipeYield"] == "pieces (2 loaves, 12 rolls)"
    assert new["name"] == f"{challah['name']} (2 loaves, 12 rolls)"
    assert new["recipeYieldQuantity"] == 14
    flour = next(i for i in new["recipeIngredient"] if "bread flour" in i["note"].lower())
    assert flour["quantity"] == pytest.approx(1092, abs=1)
    assert flour["unit"]["name"] == "gram"
    # gram amounts show as decimals, not fractions
    assert flour["unit"]["fraction"] is False
    assert new["extras"]["sourceDoughRecipeId"] == challah["id"]

    shopping = api_client.post(
        api_routes.households_shopping_lists, json={"name": random_string()}, headers=unique_user.token
    )
    assert shopping.status_code == 201, shopping.text
    list_id = shopping.json()["id"]
    response = api_client.post(
        api_routes.households_shopping_lists_item_id_recipe(list_id),
        json=[{"recipeId": new["id"]}],
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    items = api_client.get(api_routes.households_shopping_lists_item_id(list_id), headers=unique_user.token).json()
    flour_item = next(i for i in items["listItems"] if "bread flour" in (i["display"] or "").lower())
    assert flour_item["quantity"] == pytest.approx(flour["quantity"])
    assert flour_item["unit"]["name"] == "gram"
    total = sum(i["quantity"] for i in new["recipeIngredient"])
    assert abs(total - 1920) / 1920 * 100 <= 1
    assert bake(api_client, unique_user, new["slug"])["profile"]["totalPct"] == pytest.approx(175.8, abs=0.2)


def test_rescan_requires_admin(api_client: TestClient, unique_user: TestUser):
    assert api_client.post(api_routes.baking_rescan, headers=unique_user.token).status_code == 403


def test_food_profile_change_updates_bread(api_client: TestClient, unique_user: TestUser):
    food = api_client.post(api_routes.foods, json={"name": f"house whey {random_string(6)}"}, headers=unique_user.token)
    assert food.status_code == 201, food.text
    food = food.json()
    recipe = create(
        api_client, unique_user, f"Whey Loaf {random_string(5)}", ["500g bread flour", "10g salt", "5g instant yeast"]
    )
    recipe["recipeIngredient"].append({"note": "300g", "food": food, "referenceId": str(uuid4())})
    response = api_client.put(api_routes.recipes_slug(recipe["slug"]), json=recipe, headers=unique_user.token)
    assert response.status_code == 200, response.text
    assert bake(api_client, unique_user, recipe["slug"])["profile"]["hydrationEffective"] == pytest.approx(0)

    response = api_client.put(
        api_routes.foods_item_id_profile(food["id"]),
        json={"role": "liquid", "waterPct": 90},
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    assert bake(api_client, unique_user, recipe["slug"])["profile"]["hydrationEffective"] == pytest.approx(54, abs=0.1)


def test_backfill_derives_recipes_without_profiles(api_client: TestClient, unique_user_fn_scoped: TestUser):
    from mealie.services.scheduler.tasks.backfill_baking_profiles import backfill_baking_profiles

    user = unique_user_fn_scoped
    recipe = create(api_client, user, f"Old Loaf {random_string(5)}", LOAF)
    session = user.repos.session
    session.query(BakingProfileModel).filter_by(recipe_id=recipe["id"]).delete()
    session.commit()

    backfill_baking_profiles(limit=None)

    session.expire_all()
    profile = session.query(BakingProfileModel).filter_by(recipe_id=recipe["id"]).one()
    assert profile.status == "ready"
    assert profile.hydration_effective == pytest.approx(65)


def test_scale_updates_recipe_with_flour_mix(api_client: TestClient, unique_user: TestUser):
    loaf = create(api_client, unique_user, f"Mix Loaf {random_string(5)}", LOAF)
    route = api_routes.baking_recipes_slug_scale(loaf["slug"])
    item = {"name": "boule", "count": 1, "weightG": 840}

    response = api_client.post(
        route, json={"items": [item], "flourMix": {"bread": 50}, "mode": "update"}, headers=unique_user.token
    )
    assert response.status_code == 400
    assert "100%" in response.json()["detail"]["message"]

    response = api_client.post(
        route,
        json={"items": [item], "flourMix": {"bread": 70, "whole_wheat": 30}, "mode": "update"},
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["id"] == loaf["id"]
    assert updated["recipeYield"] == "boule"
    grams = sorted(i["quantity"] for i in updated["recipeIngredient"])
    assert grams[-3:] == [150, 325, 350]
    profile = bake(api_client, unique_user, loaf["slug"])["profile"]
    assert profile["flourMix"] == pytest.approx({"bread": 70, "whole_wheat": 30})
    assert profile["hydrationEffective"] == pytest.approx(65, abs=0.1)


def test_scale_weighs_yeast_to_hundredths(api_client: TestClient, unique_user: TestUser):
    loaf = create(api_client, unique_user, f"Cold Loaf {random_string(5)}", LOAF)
    yeast = next(line for line in bake(api_client, unique_user, loaf["slug"])["lines"] if line["role"] == "yeast")
    response = api_client.post(
        api_routes.baking_recipes_slug_scale(loaf["slug"]),
        json={
            "items": [{"name": "boule", "count": 1, "weightG": 835.24}],
            "percentEdits": {yeast["referenceId"]: 0.048},
            "mode": "update",
        },
        headers=unique_user.token,
    )
    assert response.status_code == 200, response.text
    line = next(i for i in response.json()["recipeIngredient"] if i["referenceId"] == yeast["referenceId"])
    assert line["quantity"] == pytest.approx(0.24)
    assert "0.048%" in line["note"]


def test_admin_rescan_writes_report(api_client: TestClient, unique_user: TestUser, unique_admin: TestUser):
    create(api_client, unique_user, f"Rescan Loaf {random_string(5)}", LOAF)
    response = api_client.post(api_routes.baking_rescan, headers=unique_admin.token)
    assert response.status_code == 202, response.text
    report = api_client.get(api_routes.groups_reports_item_id(response.json()["reportId"]), headers=unique_admin.token)
    assert report.status_code == 200, report.text
    assert report.json()["status"] == "success"
    assert report.json()["entries"][0]["message"].startswith("Checked ")


def test_item_types_start_with_defaults(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    first = api_client.get(api_routes.baking_item_types, headers=user.token)
    assert first.status_code == 200, first.text
    by_key = {i["key"]: i for i in first.json()}
    assert by_key["challah_loaf"]["defaultWeightG"] == 600
    assert by_key["challah_loaf"]["strandOptions"] == [3, 4, 6]
    assert by_key["bagel"]["defaultWeightG"] == 140

    created = api_client.post(
        api_routes.baking_item_types,
        json={"key": "pan_loaf", "name": "Pan Loaf", "pluralName": "Pan Loaves", "defaultWeightG": 700, "shape": "pan"},
        headers=user.token,
    )
    assert created.status_code == 201, created.text
    second = api_client.get(api_routes.baking_item_types, headers=user.token).json()
    assert len(second) == len(by_key) + 1


def test_pasted_fresh_loaf_post_without_formula(api_client: TestClient, unique_user: TestUser):
    html = (
        "<html><body><div class='node'><h1>Rye</h1>"
        "<div class='content'><p>No numbers here.</p></div></div></body></html>"
    )
    response = api_client.post(
        api_routes.baking_sources_key_import("fresh_loaf"),
        json={"url": "https://www.thefreshloaf.com/node/3/rye", "text": html},
        headers=unique_user.token,
    )
    assert response.status_code == 422
    assert response.json()["detail"]["message"] == "No formula found in this post"


def test_pasted_page_without_schema_reads_the_text(api_client: TestClient, unique_user: TestUser):
    html = (
        "<html><body><h1>Plain Page Loaf</h1>"
        "<ul><li>500g bread flour</li><li>350g water</li><li>10g salt</li></ul></body></html>"
    )
    response = api_client.post(
        api_routes.baking_sources_key_import("fresh_loaf"), json={"text": html}, headers=unique_user.token
    )
    assert response.status_code == 201, response.text
    recipe = api_client.get(api_routes.recipes_slug(response.json()["slug"]), headers=unique_user.token).json()
    assert len(recipe["recipeIngredient"]) == 3


def test_import_needs_a_link_or_text(api_client: TestClient, unique_user: TestUser):
    response = api_client.post(api_routes.baking_sources_key_import("fresh_loaf"), json={}, headers=unique_user.token)
    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Paste a link or the recipe text."
