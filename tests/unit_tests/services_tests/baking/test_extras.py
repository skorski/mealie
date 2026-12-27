from mealie.services.baking import formula
from mealie.services.baking.baking_service import review_reasons
from mealie.services.baking.extras import mark_extras
from mealie.services.baking.lines import LineInput, ParsedLine, parse_line, section_stage


def parse(*lines: str | tuple[str, str], is_pizza: bool = False, locked: tuple[str, ...] = ()) -> list[ParsedLine]:
    """Parse lines as a recipe. A (section, text) tuple puts the line in a section."""
    parsed = []
    for i, line in enumerate(lines):
        section, text = line if isinstance(line, tuple) else (None, line)
        parsed.append(
            parse_line(
                LineInput(reference_id=str(i), position=i, note=text, section=section),
                section_stage_kind=section_stage(section),
            )
        )
    mark_extras(parsed, is_pizza=is_pizza, locked=locked)
    return parsed


def kinds(parsed: list[ParsedLine]) -> dict[str, str | None]:
    return {p.text: p.extra_kind for p in parsed}


def status(parsed: list[ParsedLine]) -> tuple[list[str], formula.FormulaResult]:
    result = formula.compute(formula.from_parsed(parsed))
    return review_reasons(parsed, result), result


BAGELS = (
    "4 1/4 cups bread flour (, white (Note 1))",
    "1 1/2 cups tap water (, warm (not hot))",
    "1 3/4 tsp (6 g) instant yeast",
    "2 tbsp (25 g) white sugar",
    "2 3/4 tsp (15 g) kosher salt",
    "2 litres / 2 quarts water",
    "3 tbsp honey (Note 3)",
    "1 3/4 tsp (10 g) baking soda (Note 3)",
    "1 egg white (, at room temperature)",
    "1/2 tsp water",
    "Everything Bagel Seasoning (1 full batch will top 8 bagels, 1 1/2 tsp per bagel)",
    "12 tsp white sesame seeds (1 1/2 tsp per bagel)",
    "8 tsp poppyseeds (1 tsp per bagel)",
)


def test_bagel_boil_wash_and_seeds_are_extras():
    parsed = parse(*BAGELS)
    got = kinds(parsed)
    assert [got[t] for t in BAGELS[:5]] == [None] * 5
    assert [got[t] for t in BAGELS[5:8]] == ["boil"] * 3
    assert [got[t] for t in BAGELS[8:10]] == ["wash"] * 2
    assert [got[t] for t in BAGELS[10:]] == ["topping"] * 3

    reasons, result = status(parsed)
    assert reasons == []
    assert 150 < result.total_pct < 190
    assert 60 < result.hydration_effective < 75


def test_parker_house_rolls_keep_flour_with_dusting_remark():
    parsed = parse(
        "1 (1/4-oz.) envelope active dry yeast (about 2 1/4 tsp.)",
        "1 cup whole milk",
        "1/4 cup vegetable shortening",
        "3 Tbsp. sugar",
        "1 1/2 tsp. kosher salt",
        "1 large egg, room temperature",
        "3 1/2 cups (438 g) all-purpose flour, plus more for dusting",
        "Vegetable oil (for bowl)",
        "4 Tbsp. unsalted butter, melted",
        "Flaky sea salt",
    )
    got = kinds(parsed)
    assert got["3 1/2 cups (438 g) all-purpose flour, plus more for dusting"] is None
    assert got["Vegetable oil (for bowl)"] == "greasing"
    assert got["Flaky sea salt"] == "topping"
    reasons, result = status(parsed)
    assert reasons == []
    assert result.flour_g == 438


def test_cinnamon_roll_filling_and_icing_leave_the_dough():
    parsed = parse(
        "1 cup (240g) whole milk",
        "1/3 cup (67g) sugar",
        "4 cups (500g) bread flour",
        "1 tablespoon active dry yeast",
        "1 1/2 teaspoons salt",
        "1/2 cup (113g) unsalted butter, softened",
        "2/3 cup (135g) dark brown sugar",
        "1 tablespoon ground cinnamon",
        "1/4 cup (57g) unsalted butter, softened",
        "5 ounces cream cheese",
        "1 1/2 cups powdered sugar",
    )
    got = kinds(parsed)
    assert got["1/2 cup (113g) unsalted butter, softened"] is None
    assert got["2/3 cup (135g) dark brown sugar"] == "filling"
    assert got["1 tablespoon ground cinnamon"] == "filling"
    assert got["5 ounces cream cheese"] == "filling"
    assert got["1 1/2 cups powdered sugar"] == "glaze"
    reasons, result = status(parsed)
    assert reasons == []
    assert result.flour_g == 500
    assert round(result.total_pct) < 200


def test_sectioned_focaccia_topping_oil_is_an_extra():
    parsed = parse(
        ("Dough", "500g bread flour"),
        ("Dough", "400g water"),
        ("Dough", "10g salt"),
        ("Dough", "3g instant yeast"),
        ("Dough", "30g olive oil"),
        ("Topping", "60g olive oil"),
        ("Topping", "Flaky salt"),
        ("Topping", "Rosemary"),
    )
    got = kinds(parsed)
    assert got["30g olive oil"] is None
    assert got["60g olive oil"] == "topping"
    reasons, result = status(parsed)
    assert reasons == []
    assert result.total_pct == 188.6


def test_bassinage_water_and_late_butter_stay_in_the_dough():
    parsed = parse(
        "350g water",
        "500g bread flour",
        "10g salt",
        "2g instant yeast",
        "30g water, added after the first fold",
        "40g butter, softened",
    )
    assert all(p.extra_kind is None for p in parsed)
    assert status(parsed)[0] == []


def test_brioche_butter_after_the_eggs_is_dough_and_glaze_is_not():
    parsed = parse(
        "2 3/4 cups (330g) all-purpose flour",
        "1/4 cup (28g) dry milk",
        "3 tablespoons (35g) granulated sugar",
        "1 1/4 teaspoons (8g) table salt",
        "1 tablespoon instant yeast",
        "3 large eggs, cold from the refrigerator",
        "1/4 cup (57g) water, cool",
        "10 tablespoons (142g) unsalted butter, at cool room temperature",
        "1 cup (113g) confectioners' sugar",
        "2 to 3 teaspoons heavy cream",
    )
    got = kinds(parsed)
    assert got["1/4 cup (57g) water, cool"] is None
    assert got["10 tablespoons (142g) unsalted butter, at cool room temperature"] is None
    assert got["1 cup (113g) confectioners' sugar"] == "glaze"
    assert got["2 to 3 teaspoons heavy cream"] == "glaze"


def test_frying_oil_is_an_extra():
    parsed = parse("1 cup (240g) whole milk", "4 cups (500g) all-purpose flour", "2 quarts (1.9L) vegetable oil")
    assert kinds(parsed)["2 quarts (1.9L) vegetable oil"] == "frying"


def test_pizza_toppings_without_sections_are_extras():
    parsed = parse(
        "500g 00 flour", "325g water", "10g salt", "1g instant yeast", "8 oz fresh mozzarella", is_pizza=True
    )
    assert kinds(parsed)["8 oz fresh mozzarella"] == "topping"
    assert status(parsed)[0] == []


def test_user_set_stage_is_kept():
    parsed = parse("500g bread flour", "350g water", "10g salt", "2 quarts water for boiling", locked=("3",))
    assert parsed[3].extra_kind is None
    assert parsed[3].stage == "dough"


def test_missing_core_dough_amount_still_needs_review():
    parsed = parse("500g bread flour", "Water", "10g salt", "2g instant yeast")
    assert status(parsed)[0] == ["missing_grams:Water"]


def test_unweighed_minor_lines_do_not_need_review():
    parsed = parse("500g bread flour", "350g water", "10g salt", "2g instant yeast", "Zest of 1 orange", "Fresh herbs")
    assert status(parsed)[0] == []
    assert all(p.as_needed for p in parsed[4:])


def test_no_flour_and_wild_totals_need_review():
    assert status(parse("350g water", "10g salt"))[0] == ["no_flour_weight"]
    assert status(parse("100g bread flour", "800g milk", "10g salt", "2g instant yeast"))[0] == ["check_totals"]
