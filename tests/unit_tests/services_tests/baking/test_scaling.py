from types import SimpleNamespace
from uuid import uuid4

import pytest

from mealie.schema.baking.baking import BakingScaleItem
from mealie.schema.recipe.recipe_ingredient import IngredientUnitOut, RecipeIngredient
from mealie.services.baking.scaling import (
    ScaleError,
    _flour_plan,
    format_pct,
    round_grams,
    scaled_ingredients,
    starter_flour_fraction,
    yield_text,
)


def line(role: str, stage: str = "dough", grams: float | None = 100, water_g: float | None = None, flour_class=None):
    return SimpleNamespace(
        reference_id=uuid4(), role=role, stage=stage, grams=grams, water_g=water_g, flour_class=flour_class
    )


def plan(lines, pct_values, flour_mix):
    pct = {str(item.reference_id): value for item, value in zip(lines, pct_values, strict=True)}
    flour = [item for item in lines if item.role == "flour"]
    return _flour_plan(lines, flour, pct, flour_mix)


def test_starter_flour_fraction():
    assert starter_flour_fraction(line("starter", grams=None)) == 0.5
    assert starter_flour_fraction(line("starter", grams=200)) == 0.5
    assert starter_flour_fraction(line("starter", grams=200, water_g=50)) == 0.75


def test_flour_plan_without_mix_counts_starter_flour():
    lines = [line("flour"), line("starter", grams=40)]
    replaced, total = plan(lines, [90, 20], None)
    assert replaced == []
    assert total == pytest.approx(100)


def test_flour_plan_keeps_preferment_flour():
    lines = [line("flour", stage="preferment", flour_class="bread"), line("flour")]
    replaced, total = plan(lines, [30, 70], {"bread": 60, "whole_wheat": 40})
    assert replaced == [("bread", 30), ("whole_wheat", 40)]
    assert total == 100


def test_flour_plan_takes_starter_flour_from_first_class():
    lines = [line("flour"), line("starter", grams=40)]
    replaced, _ = plan(lines, [90, 20], {"bread": 80, "rye": 20})
    assert replaced == [("bread", 70), ("rye", 20)]


@pytest.mark.parametrize(
    "lines, pct, mix, message",
    [
        ([line("flour")], [100], {"bread": 90}, "add up to 100%"),
        ([line("flour", stage="preferment", flour_class="rye"), line("flour")], [20, 80], {"bread": 100}, "Keep it"),
        (
            [line("flour", stage="preferment", flour_class="bread"), line("flour")],
            [60, 40],
            {"bread": 50, "rye": 50},
            "more",
        ),
        ([line("flour"), line("starter", grams=200)], [10, 200], {"bread": 50, "rye": 50}, "starter holds"),
    ],
)
def test_flour_plan_errors(lines, pct, mix, message):
    with pytest.raises(ScaleError, match=message):
        plan(lines, pct, mix)


def test_yield_text():
    loaf = BakingScaleItem(name="loaf", plural_name="loaves", count=2, weight_g=600)
    one = BakingScaleItem(name="loaf", plural_name="loaves", count=1, weight_g=600)
    roll = BakingScaleItem(name="roll", count=12, weight_g=60)
    assert yield_text([loaf]) == (2, "loaves")
    assert yield_text([one]) == (1, "loaf")
    assert yield_text([one, roll]) == (13, "pieces (1 loaf, 12 roll)")


def test_formatting():
    assert format_pct(62.5) == "62.5%"
    assert format_pct(100.0) == "100%"
    assert round_grams(9.46) == 9.5
    assert round_grams(1092.4) == 1092


def dough_line(role: str, stage: str, pct: float, name: str, flour_class=None):
    return SimpleNamespace(
        reference_id=uuid4(),
        role=role,
        stage=stage,
        percent=pct,
        grams=pct,
        water_g=None,
        flour_class=flour_class,
        display_name=name,
    )


def scale(lines, ingredients, **kwargs):
    options = {
        "waste_pct": 0,
        "percent_edits": {},
        "flour_mix": None,
        "gram": IngredientUnitOut(id=uuid4(), name="gram", abbreviation="g"),
        "foods_by_class": {},
        "keep_reference_ids": False,
    }
    options.update(kwargs)
    items = [BakingScaleItem(name="loaf", count=1, weight_g=344)]
    return scaled_ingredients(SimpleNamespace(recipe_ingredient=ingredients), lines, items, **options)


def levain_bread():
    lines = [
        dough_line("flour", "preferment", 20, "levain flour", "bread"),
        dough_line("water", "preferment", 20, "levain water"),
        dough_line("flour", "dough", 50, "bread flour", "bread"),
        dough_line("flour", "dough", 30, "whole wheat flour", "whole_wheat"),
        dough_line("water", "dough", 50, "water"),
        dough_line("salt", "dough", 2, "salt"),
    ]
    titles = ["Levain", None, None, "Second Flour", None, None]
    ingredients = [RecipeIngredient(reference_id=ln.reference_id, title=t) for ln, t in zip(lines, titles, strict=True)]
    ingredients.append(RecipeIngredient(quantity=2, note="seeds"))
    return lines, ingredients


def test_scaled_ingredients_with_flour_mix_and_levain():
    lines, ingredients = levain_bread()
    out, flour_g = scale(lines, ingredients, flour_mix={"bread": 60, "whole_wheat": 40})

    assert flour_g == pytest.approx(200)
    assert [(i.title, i.quantity, i.note) for i in out] == [
        ("Levain", 40, "levain flour, 20%"),
        (None, 40, "levain water, 20%"),
        ("Final Dough", 80, "bread flour, 40%"),
        (None, 80, "whole wheat flour, 40%"),
        ("Second Flour", 100, "water, 50%"),
        (None, 4, "salt, 2%"),
        (None, 4, "seeds"),
    ]
    assert out[-1].reference_id != ingredients[-1].reference_id


def test_scaled_ingredients_errors():
    lines, ingredients = levain_bread()
    with pytest.raises(ScaleError, match="no dough lines"):
        scale([dough_line("topping", "topping", 5, "olives")], ingredients)
    with pytest.raises(ScaleError, match=r"cannot be negative \(salt\)"):
        scale(lines, ingredients, percent_edits={lines[5].reference_id: -1})
    with pytest.raises(ScaleError, match="add up to 100%"):
        scale(lines, ingredients, percent_edits={lines[2].reference_id: 40})
