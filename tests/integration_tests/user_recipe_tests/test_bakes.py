import importlib.util
from pathlib import Path
from uuid import UUID

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from mealie.db.models.baking.bakes import BakeLogModel
from mealie.db.models.pizza import PizzaBuildModel
from tests import data as test_data
from tests.utils import api_routes
from tests.utils.fixture_schemas import TestUser

MIGRATION = next(
    (Path(__file__).parents[3] / "mealie" / "alembic" / "versions").glob("*_9d23ff91b650_add_dough_batches_*.py")
)


@pytest.fixture(scope="module")
def baker(api_client: TestClient, unique_user: TestUser) -> TestUser:
    assert api_client.post(api_routes.groups_seeders_baking, headers=unique_user.token).status_code == 200
    response = api_client.post(
        api_routes.groups_seeders_pizza, json={"includeReferences": False}, headers=unique_user.token
    )
    assert response.status_code == 200, response.text
    return unique_user


def catalog(api_client: TestClient, user: TestUser) -> dict:
    response = api_client.get(api_routes.pizza_crusts, headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()


def crust(api_client: TestClient, user: TestUser, name: str) -> dict:
    return next(c for c in catalog(api_client, user)["crusts"] if c["name"] == name)


def create_bake(api_client: TestClient, user: TestUser, body: dict) -> dict:
    response = api_client.post(api_routes.baking_bakes, json=body, headers=user.token)
    assert response.status_code == 201, response.text
    return response.json()


def test_crust_catalog_lists_the_house_crusts(api_client: TestClient, baker: TestUser):
    data = catalog(api_client, baker)
    house = [c for c in data["crusts"] if not c["isMine"]]
    assert len(house) == 11
    detroit = next(c for c in house if c["name"] == "Detroit Pan Crust")
    assert detroit["family"] == "pan_detroit"
    assert detroit["styleKeys"] == ["detroit"]
    assert (detroit["form"], detroit["lengthIn"], detroit["widthIn"]) == ("pan", 14.0, 10.0)
    assert detroit["bakersPercent"]["water"] == 72
    assert (detroit["bakeTempF"], detroit["bakeContainer"]) == (550, "detroit-pan")

    families = {f["key"]: f for f in data["families"]}
    assert families["ref_new_york"]["reference"] and families["ref_neapolitan"]["reference"]
    assert not families["pan_detroit"]["reference"]
    assert families["pan_detroit"]["params"]["hydration_pct"]["sweet"][0] <= 72
    assert len(data["sources"]) == 36


def test_new_styles_link_to_house_crusts(api_client: TestClient, baker: TestUser):
    styles = {s["key"]: s for s in api_client.get(api_routes.pizza_styles, headers=baker.token).json()}
    assert styles["st_louis"]["doughRecipeName"] == "St. Louis Cracker Crust (Yeast-Free)"
    assert styles["roman_teglia"]["doughRecipeName"] == "Roman Teglia Crust"
    assert styles["cast_iron_pan"]["doughRecipeName"] == "Cast-Iron Pan Crust"


def test_batches_belong_to_the_household(api_client: TestClient, baker: TestUser, h2_user: TestUser):
    recipe_id = crust(api_client, baker, "Detroit Pan Crust")["recipeId"]
    body = {
        "recipeId": recipe_id,
        "name": "Friday Detroit",
        "ballCount": 2,
        "form": "pan",
        "lengthIn": 14,
        "widthIn": 10,
        "ballG": 560,
        "formula": {"bread_flour": 100, "water": 72},
        "grams": [{"name": "bread flour", "grams": 650}],
        "timeline": [{"title": "Mix", "minutes": 8, "startAt": "2026-01-02T18:00:00Z"}],
        "mode": "ready_by",
        "readyBy": "2026-01-03T18:00:00Z",
    }
    response = api_client.post(api_routes.baking_batches, json=body, headers=baker.token)
    assert response.status_code == 201, response.text
    batch = response.json()
    assert (batch["status"], batch["ballCount"], batch["grams"][0]["grams"]) == ("planned", 2, 650)

    listed = api_client.get(api_routes.baking_batches, params={"recipe_id": recipe_id}, headers=baker.token).json()
    assert listed[0]["id"] == batch["id"]

    body["status"] = "in_progress"
    response = api_client.put(api_routes.baking_batches_item_id(batch["id"]), json=body, headers=baker.token)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_progress"

    assert api_client.get(api_routes.baking_batches_item_id(batch["id"]), headers=h2_user.token).status_code == 404
    assert batch["id"] not in {b["id"] for b in api_client.get(api_routes.baking_batches, headers=h2_user.token).json()}
    assert api_client.delete(api_routes.baking_batches_item_id(batch["id"]), headers=h2_user.token).status_code == 404

    bake = create_bake(api_client, baker, {"title": "Batch bake", "batchId": batch["id"]})

    assert api_client.delete(api_routes.baking_batches_item_id(batch["id"]), headers=baker.token).status_code == 200
    assert api_client.get(api_routes.baking_batches_item_id(batch["id"]), headers=baker.token).status_code == 404

    # SQLite does not enforce ON DELETE SET NULL, so the bake can keep the old batch id. It must stay editable.
    current = api_client.get(api_routes.baking_bakes_item_id(bake["id"]), headers=baker.token).json()
    edit = {"title": "Batch bake", "batchId": current["batchId"], "notes": "Still editable"}
    response = api_client.put(api_routes.baking_bakes_item_id(bake["id"]), json=edit, headers=baker.token)
    assert response.status_code == 200, response.text
    assert api_client.delete(api_routes.baking_bakes_item_id(bake["id"]), headers=baker.token).status_code == 200


def test_bake_summary_and_best(api_client: TestClient, baker: TestUser, h2_user: TestUser):
    detroit = crust(api_client, baker, "Detroit Pan Crust")
    recipe_id = detroit["recipeId"]
    first = create_bake(api_client, baker, {"recipeId": recipe_id, "bakedAt": "2026-01-01T18:00:00Z", "rating": 3})
    second = create_bake(api_client, baker, {"recipeId": recipe_id, "rating": 5, "tags": ["crisp"]})
    assert second["userName"] == baker.full_name

    summary = api_client.get(api_routes.baking_bakes_summary, params={"recipe_id": recipe_id}, headers=baker.token)
    assert summary.status_code == 200, summary.text
    assert (summary.json()["last"]["id"], summary.json()["best"], summary.json()["count"]) == (second["id"], None, 2)

    assert api_client.post(api_routes.baking_bakes_item_id_best(first["id"]), headers=baker.token).json()["isBest"]
    assert api_client.post(api_routes.baking_bakes_item_id_best(second["id"]), headers=baker.token).json()["isBest"]
    assert not api_client.get(api_routes.baking_bakes_item_id(first["id"]), headers=baker.token).json()["isBest"]
    summary = api_client.get(api_routes.baking_bakes_summary, params={"recipe_id": recipe_id}, headers=baker.token)
    assert summary.json()["best"]["id"] == second["id"]

    unstarred = api_client.delete(api_routes.baking_bakes_item_id_best(second["id"]), headers=baker.token)
    assert not unstarred.json()["isBest"]

    listed = api_client.get(api_routes.baking_bakes, params={"recipe_id": recipe_id}, headers=baker.token).json()
    assert [b["id"] for b in listed][:2] == [second["id"], first["id"]]
    assert api_client.get(api_routes.baking_bakes_item_id(first["id"]), headers=h2_user.token).status_code == 404

    household_recipe = api_client.get(
        api_routes.households_self_recipes_recipe_slug(detroit["slug"]), headers=baker.token
    ).json()
    assert household_recipe["lastMade"] is not None
    events = api_client.get(
        api_routes.recipes_timeline_events,
        params={"queryFilter": f"recipe_id={recipe_id}", "perPage": -1},
        headers=baker.token,
    ).json()["items"]
    assert sum(e["subject"] == f"{baker.full_name} baked this" for e in events) == 2


def test_bake_photos(api_client: TestClient, baker: TestUser):
    bake = create_bake(api_client, baker, {"title": "Photo bake"})
    with open(test_data.images_test_image_2, "rb") as f:
        response = api_client.post(
            api_routes.baking_bakes_item_id_photos(bake["id"]),
            files={"image": ("crumb.png", f, "image/png")},
            data={"tag": "crumb"},
            headers=baker.token,
        )
    assert response.status_code == 201, response.text
    photo = response.json()
    assert (photo["tag"], photo["position"]) == ("crumb", 0)

    image = api_client.get(photo["url"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/webp"
    assert api_client.get(
        api_routes.media_bakes_bake_id_file_name(bake["id"], "..%2F..%2Fsecret.webp")
    ).status_code in (
        400,
        404,
    )

    bad = api_client.post(
        api_routes.baking_bakes_item_id_photos(bake["id"]),
        files={"image": ("notes.txt", b"not an image", "text/plain")},
        headers=baker.token,
    )
    assert bad.status_code == 400

    got = api_client.get(api_routes.baking_bakes_item_id(bake["id"]), headers=baker.token).json()
    assert [p["id"] for p in got["photos"]] == [photo["id"]]
    deleted = api_client.delete(
        api_routes.baking_bakes_item_id_photos_photo_id(bake["id"], photo["id"]), headers=baker.token
    )
    assert deleted.status_code == 200
    assert api_client.get(photo["url"]).status_code == 404


def test_save_as_crust(api_client: TestClient, baker: TestUser):
    detroit = crust(api_client, baker, "Detroit Pan Crust")
    formula = {"bread_flour": 100, "water": 75, "salt": 2.5, "instant_yeast": 0.9, "oil": 2}
    bake = create_bake(
        api_client,
        baker,
        {"recipeId": detroit["recipeId"], "formula": formula, "ovenTempF": 525, "process": {"pan_proof_minutes": 120}},
    )
    response = api_client.post(
        api_routes.baking_bakes_item_id_save_as_crust(bake["id"]), json={"name": "Wetter Detroit"}, headers=baker.token
    )
    assert response.status_code == 201, response.text
    saved = response.json()

    mine = crust(api_client, baker, "Wetter Detroit")
    assert mine["isMine"]
    assert mine["basedOnRecipeId"] == detroit["recipeId"]
    assert mine["bakersPercent"]["water"] == 75
    assert (mine["bakeTempF"], mine["process"]["pan_proof_minutes"]) == (525, 120)

    recipe = api_client.get(api_routes.recipes_slug(saved["slug"]), headers=baker.token).json()
    assert {"Pizza", "Pizza Crust", "My Crust"} <= {t["name"] for t in recipe["tags"]}
    water = next(i for i in recipe["recipeIngredient"] if i["food"] and i["food"]["name"] == "water")
    assert water["quantity"] == pytest.approx(243.8)
    assert "seedKey" not in recipe["extras"]

    no_recipe = create_bake(api_client, baker, {"title": "No recipe"})
    response = api_client.post(
        api_routes.baking_bakes_item_id_save_as_crust(no_recipe["id"]), json={"name": "X"}, headers=baker.token
    )
    assert response.status_code == 400


def test_build_best_rating(api_client: TestClient, baker: TestUser):
    styles = {s["key"]: s for s in api_client.get(api_routes.pizza_styles, headers=baker.token).json()}
    body = {"name": "Rated", "styleId": styles["neapolitan"]["id"], "parts": []}
    build = api_client.post(api_routes.pizza_builds, json=body, headers=baker.token).json()
    assert (build["bestRating"], build["bakeCount"]) == (None, 0)

    low = create_bake(api_client, baker, {"pizzaBuildId": build["id"], "rating": 2})
    create_bake(api_client, baker, {"pizzaBuildId": build["id"], "rating": 4})
    got = api_client.get(api_routes.pizza_builds_item_id(build["id"]), headers=baker.token).json()
    assert (got["bestRating"], got["bakeCount"]) == (4, 2)

    api_client.post(api_routes.baking_bakes_item_id_best(low["id"]), headers=baker.token)
    listed = api_client.get(api_routes.pizza_builds, headers=baker.token).json()
    assert next(b for b in listed if b["id"] == build["id"])["bestRating"] == 2


def test_migration_copies_build_ratings_to_bakes(api_client: TestClient, baker: TestUser):
    styles = {s["key"]: s for s in api_client.get(api_routes.pizza_styles, headers=baker.token).json()}
    body = {"name": "Old rated", "styleId": styles["neapolitan"]["id"], "rating": 4, "notes": "Good char"}
    build = api_client.post(api_routes.pizza_builds, json=body, headers=baker.token).json()

    spec = importlib.util.spec_from_file_location("bake_migration", MIGRATION)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    session = baker.repos.session
    build_id = UUID(build["id"])
    try:
        assert migration.copy_build_ratings(session.connection()) >= 1
        bake = session.scalars(sa.select(BakeLogModel).where(BakeLogModel.pizza_build_id == build_id)).one()
        source = session.get(PizzaBuildModel, build_id)
        assert source is not None
        assert (bake.rating, bake.notes, bake.user_id, bake.tags) == (4, "Good char", source.user_id, [])
        assert bake.household_id == source.household_id
    finally:
        session.rollback()
