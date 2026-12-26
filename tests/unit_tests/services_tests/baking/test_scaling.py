from types import SimpleNamespace
from uuid import uuid4

import pytest

from mealie.schema.baking.baking import BakingScaleItem
from mealie.services.baking.scaling import (
    ScaleError,
    _flour_plan,
    format_pct,
    round_grams,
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
