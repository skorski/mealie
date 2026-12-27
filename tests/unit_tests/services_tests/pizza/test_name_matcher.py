from types import SimpleNamespace
from uuid import uuid4

import pytest

from mealie.services.pizza.pizza_service import NameMatcher, section_slot


def _component(key: str, slot: str, food_name: str, aliases: tuple[str, ...] = ()):
    food = SimpleNamespace(name=food_name, plural_name=None, aliases=[SimpleNamespace(name=alias) for alias in aliases])
    return SimpleNamespace(key=f"test_{key}", slot=slot, name=food_name.title(), food=food, food_id=uuid4())


@pytest.fixture(scope="module")
def matcher_and_foods():
    components = [
        _component("crushed", "sauce", "crushed tomatoes"),
        _component("mozz", "cheese", "low-moisture mozzarella", aliases=("mozzarella",)),
        _component("oregano", "finish", "oregano", aliases=("dried oregano",)),
        _component("olive", "topping", "olive"),
        _component("corn", "topping", "corn"),
        _component("mustard", "finish", "mustard"),
    ]
    return NameMatcher(components), {c.key.removeprefix("test_"): c.food_id for c in components}


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1 28-ounce can crushed tomatoes (drained)", "crushed"),
        ("7 ounces shredded low-moisture mozzarella cheese", "mozz"),
        ("1 1/2 cups shredded mozzarella", "mozz"),
        ("2 tablespoons olive oil", None),
        ("1/3 cup corn oil (for oiling the pan)", None),
        ("1 tablespoon dijon mustard", None),
        ("1/2 cup sliced olives", "olive"),
    ],
)
def test_search_matches_whole_names_and_skips_other_foods(matcher_and_foods, text, expected):
    matcher, foods = matcher_and_foods
    assert matcher.search(text) == (foods[expected] if expected else None)


def test_exact_uses_food_aliases(matcher_and_foods):
    matcher, foods = matcher_and_foods
    assert matcher.exact("Dried Oregano") == foods["oregano"]
    assert matcher.exact("oregano leaves") is None


def test_shared_name_is_dropped():
    first = _component("a", "cheese", "provolone")
    second = _component("b", "cheese", "provolone")
    matcher = NameMatcher([first, second])
    assert matcher.search("4 slices provolone") is None


@pytest.mark.parametrize(
    "title, slot",
    [("For the Sauce", "sauce"), ("Dough", "dough"), ("Toppings", "topping"), ("Instructions", None), (None, None)],
)
def test_section_slot(title, slot):
    assert section_slot(title) == slot
