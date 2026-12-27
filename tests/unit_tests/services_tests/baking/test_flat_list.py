from mealie.services.baking.baking_service import _flat_list_extras
from mealie.services.baking.lines import LineInput, parse_line


def flat(*texts: str):
    return [
        parse_line(LineInput(reference_id=str(i), position=i, note=text), section_stage_kind=(None, None))
        for i, text in enumerate(texts)
    ]


def test_filling_and_frosting_after_the_flour_need_review():
    parsed = flat(
        "1 cup milk",
        "1/3 cup sugar",
        "3 1/2 cups bread flour",
        "1 tablespoon active dry yeast",
        "1 1/2 teaspoons salt",
        "2/3 cup dark brown sugar",
        "1/2 cup unsalted butter, softened",
        "5 ounces cream cheese",
        "1 1/2 cups powdered sugar",
    )
    assert _flat_list_extras(parsed, {}) == ["Dark brown sugar", "Cream cheese", "Powdered sugar"]


def test_boiling_bath_and_its_baking_soda_need_review():
    parsed = flat(
        "1 1/2 cups warm water",
        "1 packet instant yeast",
        "4 cups (495g) all-purpose flour",
        "2/3 cup baking soda (250g)",
        "10 cups water (2.4 liters)",
    )
    assert _flat_list_extras(parsed, {}) == ["Baking soda", "Water"]


def test_frying_oil_needs_review():
    parsed = flat("1 cup (240g) whole milk", "4 cups (500g) all-purpose flour", "2 quarts (1.9L) vegetable oil")
    assert _flat_list_extras(parsed, {}) == ["Vegetable oil"]


def test_plain_dough_and_bassinage_water_need_no_review():
    parsed = flat(
        "350g water",
        "500g bread flour",
        "10g salt",
        "2g instant yeast",
        "30g water, added after the first fold",
        "40g butter, softened",
    )
    assert _flat_list_extras(parsed, {}) == []


def test_a_sorted_line_needs_no_review():
    parsed = flat("1 cup milk", "1/4 cup sugar", "3 cups bread flour", "1 cup powdered sugar")
    assert _flat_list_extras(parsed, {"3": object()}) == []  # type: ignore[dict-item]


def test_dough_pairs_listed_together_need_no_review():
    challah = flat(
        "500g bread flour", "162g water", "80g eggs", "29g egg yolks", "35g vegetable oil", "53g sugar", "9g salt"
    )
    rolls = flat(
        "500g bread flour", "264g whole milk", "57g sugar", "44g eggs", "25g butter", "21g vegetable oil", "9g salt"
    )
    assert _flat_list_extras(challah, {}) == []
    assert _flat_list_extras(rolls, {}) == []
