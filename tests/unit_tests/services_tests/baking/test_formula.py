import pytest

from mealie.services.baking import formula
from mealie.services.baking.formula import ScaleItem, Traits

from .helpers import derive_text, library_lines, load

LIBRARY = load("test-library.json")["breads"]


@pytest.mark.parametrize("key", list(LIBRARY))
def test_library_bread_derives_expected_values(key: str):
    result = derive_text(library_lines(key))
    expected = LIBRARY[key]["expected"]

    assert result.flour_g == pytest.approx(500, abs=0.1)
    assert result.total_pct == pytest.approx(expected["totalPct"], abs=0.1)
    for field, attr in [
        ("hydrationListed", "hydration_listed"),
        ("hydrationEffective", "hydration_effective"),
        ("fatPct", "fat_pct"),
        ("sugarPct", "sugar_pct"),
    ]:
        if expected[field] is not None:
            assert getattr(result, attr) == pytest.approx(expected[field], abs=0.1), field
    assert result.enrichment_level == expected["enrichment"]
    assert sum(result.flour_mix.values()) == pytest.approx(100, abs=0.1)


def test_library_shelves():
    shelves = {key: derive_text(library_lines(key)).shelf for key in LIBRARY}
    assert shelves["challah"] == "sweet_rich"
    assert shelves["brioche"] == "sweet_rich"
    assert shelves["bagel"] == "stiff_chewy"
    assert shelves["ciabatta"] == "wet_open"
    assert shelves["focaccia"] == "wet_open"
    assert shelves["white_sandwich"] == "soft_everyday"
    assert shelves["hamburger_bun"] == "soft_everyday"
    assert shelves["baguette"] == "crusty_lean"
    assert shelves["sourdough"] == "crusty_lean"
    assert shelves["whole_wheat"] == "whole_grain"
    assert shelves["deli_rye"] == "whole_grain"
    assert shelves["parker_house"] == "sweet_rich"


def test_library_preferments_and_leavening():
    sourdough = derive_text(library_lines("sourdough"))
    assert sourdough.preferment_kind == "levain"
    assert sourdough.leavening == "sourdough"
    assert sourdough.prefermented_flour_pct == pytest.approx(16.88, abs=0.01)
    hoagie = derive_text(library_lines("hoagie"))
    assert hoagie.preferment_kind == "pate_fermentee"
    assert hoagie.leavening == "commercial_yeast"
    assert derive_text(library_lines("hamburger_bun")).preferment_kind == "sponge"


def _traits(key: str) -> Traits:
    r = derive_text(library_lines(key))
    return Traits(
        hydration=r.hydration_effective,
        fat=r.fat_pct,
        sugar=r.sugar_pct,
        egg=r.egg_pct,
        dairy=r.dairy_pct,
        whole_grain=r.whole_grain_pct,
        sourdough=formula.sourdough_trait(r.leavening),
    )


def test_like_this_but_for_challah():
    traits = {key: _traits(key) for key in LIBRARY}
    others = [(k, t) for k, t in traits.items() if k != "challah"]
    assert formula.nearest_in_direction(traits["challah"], others, "wetter") == "cinnamon_roll"
    assert formula.nearest_in_direction(traits["challah"], others, "richer") == "brioche"
    assert formula.nearest_in_direction(traits["challah"], others, "leaner") == "bagel"


def test_like_this_but_leaves_out_missing_direction():
    traits = {key: _traits(key) for key in LIBRARY}
    others = [(k, t) for k, t in traits.items() if k != "brioche"]
    assert formula.nearest_in_direction(traits["brioche"], others, "richer") is None


def _check_grams(actual: float, expected: float):
    if expected < 10:
        assert actual == pytest.approx(expected, abs=0.1)
    else:
        assert formula.display_grams(actual) == f"{expected:.0f}"


@pytest.mark.parametrize("case", load("scaling-cases.json")["cases"], ids=lambda c: c["name"])
def test_scaling_cases(case: dict):
    items = [ScaleItem(count=i["count"], weight_g=i["weightG"]) for i in case["items"]]
    target = formula.dough_target(items)
    total_pct = sum(line["pct"] for line in case["formula"])
    flour = formula.flour_for(target, total_pct)
    expected = case["expected"]

    assert target == pytest.approx(expected["doughG"])
    _check_grams(flour, expected["flourG"])
    grams: dict[str, float] = {}
    pre_total = 0.0
    for line in case["formula"]:
        total = formula.grams_for(flour, line["pct"])
        pre = formula.grams_for(flour, line.get("prefermentPct", 0))
        pre_total += pre
        if pre and line["name"] == "bread flour":
            grams["levain flour"] = pre
            grams["final bread flour"] = total - pre
        elif pre and line["name"] == "water" and case["name"] == "sourdough":
            grams["levain water"] = pre
            grams["final water"] = total - pre
        else:
            grams[line["name"]] = total
    for name, value in expected["grams"].items():
        _check_grams(grams[name], value)
    if "prefermentG" in expected:
        _check_grams(pre_total, expected["prefermentG"])
    if "strandG" in expected:
        _check_grams(formula.strand_weight(case["strandItemWeightG"], case["strands"]), expected["strandG"])
    displayed = sum(float(formula.display_grams(formula.grams_for(flour, ln["pct"]))) for ln in case["formula"])
    assert abs(displayed - target) / target * 100 <= load("scaling-cases.json")["tolerancePct"]


def test_display_grams():
    assert formula.display_grams(7.44) == "7.4"
    assert formula.display_grams(9.96) == "10.0"
    assert formula.display_grams(10.4) == "10"
    assert formula.display_grams(1091.6) == "1092"


def test_piece_weight_prefers_recipe_yield():
    assert formula.piece_weight(1187, 2, 850) == pytest.approx(593.5)
    assert formula.piece_weight(1187, None, 850) == 850


def test_enrichment_levels():
    assert formula.enrichment_level(3, 3, 0) == "lean"
    assert formula.enrichment_level(3, 3, 1) == "light"
    assert formula.enrichment_level(10, 10, 16) == "moderate"
    assert formula.enrichment_level(21, 0, 0) == "rich"
