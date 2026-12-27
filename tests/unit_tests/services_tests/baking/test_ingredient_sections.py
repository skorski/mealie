from types import SimpleNamespace

from mealie.services.scraper.ingredient_sections import (
    clean_title,
    from_html,
    from_scraper_groups,
    is_text_heading,
    parse_plain_text,
    to_ingredients,
)

POOLISH = ["100g bread flour", "100g water", "0.1g instant yeast"]
DOUGH = ["400g bread flour", "250g water", "10g salt"]


def group(purpose, ingredients):
    return SimpleNamespace(purpose=purpose, ingredients=ingredients)


def test_scraper_groups_become_sections():
    groups = [group("Poolish:", POOLISH), group("Final Dough", DOUGH)]
    sections = from_scraper_groups(groups, POOLISH + DOUGH)
    assert sections == [("Poolish", line) for line in POOLISH] + [("Final Dough", line) for line in DOUGH]


def test_scraper_groups_keep_the_original_text():
    groups = [group("Poolish", ["100 g bread flour"]), group("Dough", ["400 g bread flour"])]
    sections = from_scraper_groups(groups, ["100 g Bread Flour", "400 g Bread Flour"])
    assert sections == [("Poolish", "100 g Bread Flour"), ("Dough", "400 g Bread Flour")]


def test_scraper_groups_fall_back():
    assert from_scraper_groups(None, POOLISH) is None
    assert from_scraper_groups(42, POOLISH) is None
    assert from_scraper_groups([group(None, POOLISH)], POOLISH) is None
    assert from_scraper_groups([group("A", POOLISH[:1]), group("B", POOLISH[1:2])], POOLISH) is None
    assert from_scraper_groups([group("Ingredients", POOLISH), group(None, DOUGH)], POOLISH + DOUGH) is None


def test_html_soft_headings():
    html = f"""
    <div><p><strong>Levain</strong></p><ul>{"".join(f"<li>{x}</li>" for x in POOLISH)}</ul>
    <p>Dough:</p><ul>{"".join(f"<li>{x}</li>" for x in DOUGH)}</ul></div>
    """
    sections = from_html(html, POOLISH + DOUGH)
    assert [title for title, _ in sections] == ["Levain"] * 3 + ["Dough"] * 3


def test_html_ignores_long_paragraphs_and_single_lists():
    long_text = "Mix the starter the night before and leave it covered on the counter overnight"
    html = f"""<p>{long_text}</p><ul>{"".join(f"<li>{x}</li>" for x in POOLISH)}</ul>"""
    assert from_html(html, POOLISH) is None
    assert from_html("<ul><li>1 cup water</li></ul>", ["2 cups milk"]) is None
    assert from_html(None, POOLISH) is None


def test_titles_and_ingredients():
    assert clean_title(" Ingredients: ") is None
    assert clean_title("Sponge:") == "Sponge"
    ingredients = to_ingredients([("Sponge", "1 cup water"), ("Sponge", "1 cup flour"), (None, "1 tsp salt")])
    assert [i.title for i in ingredients] == ["Sponge", None, None]


def test_text_headings():
    assert is_text_heading("For the topping", "1 cup cheese")
    assert is_text_heading("Final Dough", None)
    assert not is_text_heading("Bread flour", "450g")
    assert not is_text_heading("Salt, to taste", None)
    assert not is_text_heading("500g flour", None)


def test_plain_text_with_name_sections_and_steps():
    text = """Country Loaf
    Ingredients
    Levain:
    - 50g whole wheat flour
    - 50g water
    Final Dough
    • 450g bread flour
    • 10g salt
    Instructions
    1. Mix the levain.
    Step 2: Bake.
    """
    name, sections, steps = parse_plain_text(text)
    assert name == "Country Loaf"
    assert sections == [
        ("Levain", "50g whole wheat flour"),
        ("Levain", "50g water"),
        ("Final Dough", "450g bread flour"),
        ("Final Dough", "10g salt"),
    ]
    assert steps == ["Mix the levain.", "Bake."]
