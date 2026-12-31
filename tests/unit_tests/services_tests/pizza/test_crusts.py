import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mealie.schema.recipe.recipe_ingredient import IngredientFoodCreate, RecipeIngredient
from mealie.services.baking.bake_crusts import scale_ingredients
from mealie.services.baking.bakes import best_rating
from mealie.services.pizza.crusts import CrustExtras, crust_extras_from_seed, crust_families, crust_sources

BAKER_RECIPES = Path(__file__).parents[4] / "mealie" / "repos" / "seed" / "resources" / "baking" / "baker_recipes.json"


def house_crusts() -> list[dict]:
    recipes = json.loads(BAKER_RECIPES.read_text(encoding="utf-8"))["recipes"]
    return [r for r in recipes if "crust" in r]


def test_every_house_crust_has_a_known_family():
    families = {f.key: f for f in crust_families()}
    crusts = house_crusts()
    assert len(crusts) == 11
    for data in crusts:
        extras = crust_extras_from_seed(data)
        assert extras.family in families
        assert data["seedKey"] in families[extras.family].house_recipe_keys
        assert extras.bake.temperature_f
        assert CrustExtras.parse(extras.to_json()) == extras


def test_reference_families_and_sources():
    families = {f.key: f for f in crust_families()}
    assert families["ref_new_york"].reference and families["ref_neapolitan"].reference
    assert families["ref_new_york"].house_recipe_keys == []
    assert sum(f.reference for f in families.values()) == 2
    for family in families.values():
        for param in family.params.values():
            assert param.min <= param.sweet[0] <= param.sweet[1] <= param.max
    assert len(crust_sources()) == 36


def test_parse_rejects_bad_json():
    assert CrustExtras.parse(None) is None
    assert CrustExtras.parse("{not json") is None
    assert CrustExtras.parse('{"styles": []}') is None


def bake(rating: int | None, user_id, is_best: bool = False) -> SimpleNamespace:
    return SimpleNamespace(rating=rating, user_id=user_id, is_best=is_best)


def test_best_rating_prefers_the_users_star():
    me, other = uuid4(), uuid4()
    bakes = [bake(5, me), bake(2, me, is_best=True), bake(4, other, is_best=True)]
    assert best_rating(bakes, me) == 2  # type: ignore[arg-type]
    assert best_rating(bakes, uuid4()) == 5  # type: ignore[arg-type]
    assert best_rating([bake(None, me)], me) is None  # type: ignore[arg-type]


def line(quantity: float, food: str, title: str | None = None) -> RecipeIngredient:
    return RecipeIngredient(quantity=quantity, title=title, food=IngredientFoodCreate(name=food))


def test_scale_ingredients_keeps_flour_and_later_sections():
    lines = [line(500, "bread flour"), line(300, "water"), line(10, "salt"), line(15, "oil", title="Pan")]
    scaled = scale_ingredients(lines, {"bread_flour": 100, "water": 70, "salt": 2.5, "oil": 4})
    assert [i.quantity for i in scaled] == [500, 350, 12.5, 15]
    assert scaled[0].reference_id != lines[0].reference_id
    assert lines[1].quantity == 300


def test_scale_ingredients_without_flour_changes_nothing():
    scaled = scale_ingredients([line(300, "water")], {"water": 70})
    assert scaled[0].quantity == pytest.approx(300)
