import pytest

from mealie.services.baking import formula
from mealie.services.baking.lines import LineInput, LineOverride, parse_line, section_stage


def parse(text: str, section: str | None = None, **kwargs):
    return parse_line(LineInput(note=text, section=section, **kwargs), section_stage_kind=section_stage(section))


@pytest.mark.parametrize(
    "text, grams, source, role",
    [
        ("3 3/4 cups (450g) bread flour", 450, "text", "flour"),
        ("3 tablespoons (63g) honey", 63, "text", "sugar"),
        ("Bread flour: 450g", 450, "text", "flour"),
        ("450g bread flour", 450, "text", "flour"),
        ("1 kg strong white flour", 1000, "text", "flour"),
        ("2 large eggs", 100, "piece", "egg"),
        ("3 egg yolks", 54, "piece", "egg"),
        ("1 packet active dry yeast", 7, "piece", "yeast"),
        ("1 cup water", 236.588, "volume", "liquid"),
        ("King Arthur Golden Wheat Flour: 120g", 120, "text", "flour"),
        ("1 ½ cups (340g) lukewarm water", 340, "text", "liquid"),
        ("1 1/2 teaspoons fine sea salt", 1.5 * 4.929 * 1.22, "volume", "salt"),
        ("3/4 teaspoon baking powder", 0.75 * 4.929 * 0.81, "volume", "other"),
        ("5 cloves garlic (sliced)", 25, "piece", "inclusion"),
        ("1 and 1/2 cups water", 1.5 * 236.588, "volume", "liquid"),
        ("1-1/2 cups water", 1.5 * 236.588, "volume", "liquid"),
        ("1 and 1/2 cups (360ml) water, close to room temperature", 360, "volume", "liquid"),
        ("1/2 cup (120 ml) whole milk", 120 * 1.03, "volume", "liquid"),
    ],
)
def test_grams_from_text(text: str, grams: float, source: str, role: str):
    line = parse(text)
    assert line.grams == pytest.approx(grams, rel=1e-3)
    assert line.grams_source == source
    assert line.role == role
    assert line.stage in ("dough", "inclusion")


def test_range_uses_midpoint_and_is_estimated():
    line = parse("480g to 510g water")
    assert line.grams == pytest.approx(495)
    assert line.is_estimated


def test_volume_range_is_estimated():
    line = parse("2 to 3 tablespoons water")
    assert line.grams == pytest.approx(2.5 * 14.787, rel=1e-3)
    assert line.is_estimated


def test_alternative_uses_first():
    line = parse("1 packet active dry yeast or 2 1/4 teaspoons instant yeast")
    assert line.grams == 7
    assert line.composition.key == "active_dry_yeast"


def test_alternative_with_written_weight():
    line = parse("2 1/4 teaspoons (7g) instant yeast or active dry yeast")
    assert line.grams == 7
    assert line.composition.key == "instant_yeast"


def test_yolk_with_side_remark_is_dough():
    line = parse("1 large egg yolk (white reserved for the topping)")
    assert line.stage == "dough"
    assert line.grams == 18
    assert line.composition.key == "egg_yolk"


@pytest.mark.parametrize(
    "text",
    [
        "Cornmeal, for dusting",
        "1 egg, beaten, for egg wash",
        "Olive oil, for greasing the pan",
        "Flaky salt for sprinkling",
        "Vegetable oil (for bowl)",
        "Coarse or flaky sea salt (for sprinkling)",
        "Avocado oil (or other neutral oil // for greasing pan)",
        "2 tablespoons olive oil, for the pan",
        "Vegetable oil (for frying)",
        "10 g unsalted butter (room temp for greasing the loaf pan)",
    ],
)
def test_finishing_lines_are_skipped(text: str):
    assert parse(text).stage == "finish"


def test_plus_more_for_dusting_stays_in_dough():
    line = parse("500g bread flour, plus more for dusting")
    assert line.stage == "dough"
    assert line.grams == 500


@pytest.mark.parametrize("text", ["All of the poolish", "All the preferment", "The ripe levain"])
def test_preferment_reference_is_not_counted_twice(text: str):
    line = parse(text)
    assert line.as_needed
    assert not line.is_counted
    assert not line.needs_attention


def test_as_needed_line_needs_no_attention():
    line = parse("Water, as needed")
    assert line.as_needed
    assert not line.needs_attention
    assert not line.is_counted


def test_unknown_amount_needs_attention():
    line = parse("Some bread flour")
    assert line.needs_attention


def test_structured_weight_unit():
    line = parse_line(
        LineInput(quantity=325, unit_name="gram", unit_abbreviation="g", unit_standard_unit="gram", food_name="water")
    )
    assert line.grams == 325
    assert line.grams_source == "unit"


def test_structured_volume_prefers_written_weight():
    line = parse_line(
        LineInput(quantity=3, unit_name="tablespoon", unit_abbreviation="tbsp", food_name="honey", note="(63g)")
    )
    assert line.grams == 63
    assert line.grams_source == "text"


def test_structured_piece_unit_is_a_count():
    line = parse_line(LineInput(quantity=2, unit_name="clove", food_name="garlic", original_text="2 garlic cloves"))
    assert line.grams == 10
    assert line.grams_source == "piece"


def test_structured_count():
    line = parse_line(LineInput(quantity=2, food_name="egg"))
    assert line.grams == 100
    assert line.grams_source == "piece"


def test_user_override_wins():
    line = parse_line(LineInput(note="1 cup water"), override=LineOverride(grams=250, stage="preferment"))
    assert line.grams == 250
    assert line.grams_source == "user"
    assert line.stage == "preferment"


def test_percent_is_read():
    assert parse("Bread flour 100%").written_percent == 100


@pytest.mark.parametrize(
    "title, stage, kind",
    [
        ("Levain", "preferment", "levain"),
        ("For the poolish", "preferment", "poolish"),
        ("Biga", "preferment", "biga"),
        ("Sponge", "preferment", "sponge"),
        ("Pâte Fermentée", "preferment", "pate_fermentee"),
        ("Tangzhong", "preferment", "tangzhong"),
        ("Final Dough", "dough", None),
        ("Sauce", "not_dough", None),
        ("Topping", "not_dough", None),
        ("Assembly", "not_dough", None),
        ("To Finish", "finish", None),
        (None, None, None),
    ],
)
def test_section_stage(title, stage, kind):
    assert section_stage(title) == (stage, kind)


def test_single_starter_line_counts_as_half_flour_half_water():
    lines = [parse("400g bread flour"), parse("280g water"), parse("100g ripe sourdough starter"), parse("9g salt")]
    result = formula.compute(formula.from_parsed(lines))
    assert result.flour_g == pytest.approx(450)
    assert result.hydration_effective == pytest.approx(330 / 450 * 100)
    assert result.leavening == "sourdough"
    assert result.preferment_kind == "levain"


def test_starter_hydration_override():
    starter = parse_line(LineInput(note="150g starter"), override=LineOverride(hydration=50))
    result = formula.compute(formula.from_parsed([parse("400g bread flour"), parse("300g water"), starter]))
    assert result.flour_g == pytest.approx(500)


def test_tangzhong_is_not_leavening():
    lines = [
        parse("25g bread flour", "Tangzhong"),
        parse("125g milk", "Tangzhong"),
        parse("325g bread flour", "Dough"),
        parse("7g instant yeast", "Dough"),
    ]
    result = formula.compute(formula.from_parsed(lines))
    assert result.preferment_kind == "tangzhong"
    assert result.prefermented_flour_pct == 0
    assert result.leavening == "commercial_yeast"


def test_sectioned_pizza_uses_only_dough():
    lines = [
        parse("360g bread flour", "Dough"),
        parse("270g water", "Dough"),
        parse("15g olive oil", "Dough"),
        parse("2g instant yeast", "Dough"),
        parse("8g salt", "Dough"),
        parse("2 tablespoons (25g) olive oil", "Sauce"),
        parse("1 tablespoon (12g) sugar", "Sauce"),
    ]
    result = formula.compute(formula.from_parsed(lines))
    assert result.fat_pct == pytest.approx(15 / 360 * 100)
    assert result.sugar_pct == 0


@pytest.mark.parametrize(
    "text, water_g", [("3/4 cup (170g) pumpkin purée", 153), ("5 tablespoons mascarpone (75g)", 33.75)]
)
def test_purees_and_soft_cheeses_carry_water(text: str, water_g: float):
    line = parse(text)
    assert line.stage == "dough"
    assert line.grams is not None
    assert line.grams * line.composition.water_pct / 100 == pytest.approx(water_g)


def test_display_name_keeps_the_food_when_the_first_alternative_lacks_it():
    line = parse("1/2 cup packed light or dark brown sugar")
    assert line.composition.key == "brown_sugar"
    assert line.display_name == "Packed light or dark brown sugar"
