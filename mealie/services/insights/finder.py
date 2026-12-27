"""Find: filter the group's recipes by facets and give live counts for each facet value.

The functions here work on plain rows, so a request reads the data once and does the rest in memory.
"""

import random
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from urllib.parse import urlparse

from mealie.repos.repository_insights import FindFeatureRow, FindRecipeRow

QUICK_MINUTES = 30
NO_SOURCE = "none"
UNKNOWN = "unknown"

# Facets with many values. Each takes a list of values; a recipe matches when it has one of them.
FACETS = ("cuisine", "family", "kind", "main_ingredient", "source")
FLAGS = ("liked", "untried", "quick", "vegetarian", "passed")

SOURCE_NAMES = {
    "allrecipes.com": "Allrecipes",
    "anitalianinmykitchen.com": "An Italian in My Kitchen",
    "atlasobscura.com": "Atlas Obscura",
    "bonappetit.com": "Bon Appétit",
    "budgetbytes.com": "Budget Bytes",
    "crustfundpizza.com": "Crust Fund Pizza",
    "food52.com": "Food52",
    "foodnetwork.com": "Food Network",
    "inspiredtaste.net": "Inspired Taste",
    "justonecookbook.com": "Just One Cookbook",
    "keepingitsimpleblog.com": "Keeping It Simple",
    "kingarthurbaking.com": "King Arthur Baking",
    "loveandlemons.com": "Love and Lemons",
    "maangchi.com": "Maangchi",
    "minimalistbaker.com": "Minimalist Baker",
    "nytimes.com": "NYT Cooking",
    "pinchofyum.com": "Pinch of Yum",
    "pizzatoday.com": "Pizza Today",
    "preppykitchen.com": "Preppy Kitchen",
    "recipetineats.com": "RecipeTin Eats",
    "robbreport.com": "Robb Report",
    "sallysbakingaddiction.com": "Sally's Baking Addiction",
    "seriouseats.com": "Serious Eats",
    "simplyrecipes.com": "Simply Recipes",
    "singleplatform.com": "SinglePlatform",
    "sipandfeast.com": "Sip and Feast",
    "smittenkitchen.com": "Smitten Kitchen",
    "thewoksoflife.com": "The Woks of Life",
    "timeout.com": "Time Out",
}
NO_SOURCE_NAME = "Your recipes"
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}

_FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}
_ISO = re.compile(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", re.IGNORECASE)
_PART = re.compile(r"(\d+(?:[.,]\d+)?)?\s*([½¼¾⅓⅔])?\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m)\b", re.IGNORECASE)


def source_key(org_url: str | None) -> str:
    """The registrable domain of the recipe URL, such as seriouseats.com, or `none`."""
    if not org_url:
        return NO_SOURCE
    url = org_url.strip()
    if "://" not in url:
        url = f"https://{url}"
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    labels = [label for label in host.split(".") if label]
    if len(labels) < 2:
        return host or NO_SOURCE
    keep = 3 if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL else 2
    return ".".join(labels[-keep:])


def source_name(key: str) -> str:
    if key == NO_SOURCE:
        return NO_SOURCE_NAME
    if key in SOURCE_NAMES:
        return SOURCE_NAMES[key]
    name = key.split(".")[0]
    return " ".join(word.capitalize() for word in re.split(r"[-_]+", name) if word) or key


def parse_minutes(text: str | None) -> int | None:
    """Minutes in a time such as "1 hour 10 minutes", "1½ hours", or "PT45M". None when no time is found."""
    if not text:
        return None
    value = text.strip()
    iso = _ISO.match(value)
    if iso and any(iso.groups()):
        days, hours, minutes, seconds = (int(g or 0) for g in iso.groups())
        total = days * 1440 + hours * 60 + minutes + seconds / 60
        return round(total) if total > 0 else None
    total = 0.0
    for number, fraction, unit in _PART.findall(value):
        amount = float(number.replace(",", ".")) if number else 0.0
        amount += _FRACTIONS.get(fraction, 0.0)
        if not amount:
            continue
        first = unit[0].lower()
        total += amount * (1440 if first == "d" else 60 if first == "h" else 1)
    return round(total) if total > 0 else None


def total_minutes(row: FindRecipeRow) -> int | None:
    if row.total_time_seconds and row.total_time_seconds > 0:
        return round(row.total_time_seconds / 60)
    parts = [s for s in (row.prep_time_seconds, row.perform_time_seconds) if s and s > 0]
    if parts:
        return round(sum(parts) / 60)
    return parse_minutes(row.total_time)


def kind_key(family: str, kind: str) -> str:
    return f"{family}/{kind}"


def humanize(value: str) -> str:
    text = value.replace("-", " ")
    return text[:1].upper() + text[1:]


def kind_label(key: str) -> str:
    family, _, kind = key.partition("/")
    return f"Other {family.replace('-', ' ')}" if kind == "other" else humanize(kind)


@dataclass
class FindItem:
    row: FindRecipeRow
    source: str
    minutes: int | None
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    vegetarian: bool
    dish: str
    passed: bool
    predicted_like: float | None = None
    text: str = ""

    def facet(self, name: str) -> str:
        if name == "kind":
            return kind_key(self.family, self.kind)
        if name == "source":
            return self.source
        return str(getattr(self, name))

    def flag(self, name: str) -> bool:
        if name == "liked":
            return self.row.favorite
        if name == "untried":
            return self.row.last_made is None
        if name == "quick":
            return self.minutes is not None and self.minutes <= QUICK_MINUTES
        if name == "vegetarian":
            return self.vegetarian
        return self.passed


def build_items(
    rows: Iterable[FindRecipeRow],
    features: dict[str, FindFeatureRow],
    choices: dict[str, str],
    predictions: dict[str, float],
) -> list[FindItem]:
    """Join the Mealie rows with the insights features and the newest Discover swipe of each recipe.

    A recipe is passed when its newest swipe is a dislike and it is not a favorite now.
    """
    items = []
    for row in rows:
        feature = features.get(row.recipe_id)
        source = source_key(row.org_url)
        item = FindItem(
            row=row,
            source=source,
            minutes=total_minutes(row),
            family=feature.family if feature else UNKNOWN,
            kind=feature.kind if feature else UNKNOWN,
            cuisine=feature.cuisine if feature else UNKNOWN,
            main_ingredient=feature.main_ingredient if feature else UNKNOWN,
            vegetarian=feature.vegetarian if feature else False,
            dish=feature.dish if feature else "",
            passed=choices.get(row.recipe_id) == "dislike" and not row.favorite,
            predicted_like=predictions.get(row.recipe_id),
        )
        item.text = " ".join((row.name, item.dish, source_name(source))).lower()
        items.append(item)
    return items


@dataclass
class FindFilters:
    facets: dict[str, set[str]] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    include_passed: bool = False
    terms: list[str] = field(default_factory=list)


@dataclass
class FindResult:
    items: list[FindItem]
    facet_counts: dict[str, Counter[str]]
    flag_counts: Counter[str]


def _has_facet(name: str, wanted: set[str], item: FindItem) -> bool:
    return item.facet(name) in wanted


def _has_flag(name: str, item: FindItem) -> bool:
    return item.flag(name)


def _checks(filters: FindFilters) -> dict[str, Callable[[FindItem], bool]]:
    """One check for each filter that is set, by the name of the facet or flag it counts against."""
    checks: dict[str, Callable[[FindItem], bool]] = {}
    for name in FACETS:
        wanted = filters.facets.get(name)
        if wanted:
            checks[name] = partial(_has_facet, name, wanted)
    for name in FLAGS:
        if name in filters.flags and name != "passed":
            checks[name] = partial(_has_flag, name)
    if not filters.include_passed:
        checks["passed"] = lambda item: not item.passed
    return checks


def search(items: list[FindItem], filters: FindFilters) -> FindResult:
    """Filter the items and count each facet value with all other filters applied.

    The count of a value is the number of results if the user also picks that value. For a facet, the
    filters on that same facet are left out; for a toggle, the toggle itself is left out. The `passed`
    count is the number of passed recipes that the other filters keep.
    """
    checks = _checks(filters)
    terms = filters.terms
    matched: list[FindItem] = []
    facet_counts: dict[str, Counter[str]] = {name: Counter() for name in FACETS}
    flag_counts: Counter[str] = Counter()
    for item in items:
        if terms and not all(term in item.text for term in terms):
            continue
        failed = [name for name, check in checks.items() if not check(item)]
        if len(failed) > 1:
            continue
        if not failed:
            matched.append(item)
        for name in FACETS:
            if not failed or failed == [name]:
                facet_counts[name][item.facet(name)] += 1
        for name in FLAGS:
            if (not failed or failed == [name]) and item.flag(name):
                flag_counts[name] += 1
    return FindResult(matched, facet_counts, flag_counts)


def _text_rank(item: FindItem, terms: list[str]) -> int:
    name = item.row.name.lower()
    phrase = " ".join(terms)
    if name.startswith(phrase):
        return 0
    if phrase in name:
        return 1
    if all(term in name for term in terms):
        return 2
    return 3


def _newest(item: FindItem) -> float:
    created = item.row.created_at
    return -created.timestamp() if isinstance(created, datetime) else 0.0


def sort_items(items: list[FindItem], sort: str, terms: list[str], seed: int) -> list[FindItem]:
    """Order the results. `best` puts name matches first, then recipes with a picture, then the user's taste.

    The random order of a seed is always the same, and recipes with a picture come first.
    """
    if sort == "random":
        shuffled = sorted(items, key=lambda i: i.row.recipe_id)
        random.Random(seed).shuffle(shuffled)
        return sorted(shuffled, key=lambda i: not i.row.image)
    if sort == "newest":
        return sorted(items, key=lambda i: (_newest(i), i.row.name.lower()))
    if sort == "name":
        return sorted(items, key=lambda i: i.row.name.lower())
    if sort == "quick":
        return sorted(items, key=lambda i: (i.minutes is None, i.minutes or 0, i.row.name.lower()))

    def best(item: FindItem) -> tuple:
        taste = item.predicted_like if item.predicted_like is not None else 0.5
        rating = item.row.user_rating or item.row.rating or 0.0
        return (
            _text_rank(item, terms) if terms else 0,
            not item.row.image,
            -round(taste, 2),
            -rating,
            _newest(item),
            item.row.name.lower(),
        )

    return sorted(items, key=best)


def facet_label(name: str, value: str) -> str:
    if name == "source":
        return source_name(value)
    if name == "kind":
        return kind_label(value)
    return humanize(value)
