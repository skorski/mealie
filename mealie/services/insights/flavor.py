"""Flavor data for Elevate and the week planner.

Two data files back this module:

- `data/flavor_atlas.json`: for each canonical ingredient, its tastes, richness,
  aromas, textures, accent tip and amount, peak season, shelf life, and classic
  partners. It is generated offline with the GitHub Copilot SDK
  (dev/scripts/insights_flavor_atlas.py).
- `data/flavorgraph.json`: the part of FlavorGraph (Park et al., 2021, Apache
  License 2.0) that matches the recipe corpus: how strongly two ingredients go
  together across about one million recipes, and the flavor compounds of each
  ingredient (dev/scripts/insights_flavorgraph.py).

An ingredient that is not in the atlas gets a profile from its role in the
recipe labels, so every recipe has a flavor profile.
"""

import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from mealie.services.insights.rules import normalize_canonical

DATA = Path(__file__).parent / "data"

# Elements of a balanced dish. Tastes come from the atlas; the others from richness, aromas, and textures.
ELEMENTS = ("salt", "acid", "sweet", "bitter", "umami", "heat", "richness", "fresh", "crunch", "creamy")
TASTE_ELEMENTS = {
    "salty": "salt",
    "sour": "acid",
    "sweet": "sweet",
    "bitter": "bitter",
    "umami": "umami",
    "heat": "heat",
}
FRESH_AROMAS = {"herbal", "green", "citrus"}
CRUNCH_TEXTURES = {"crunchy", "crispy", "flaky"}
CREAMY_TEXTURES = {"creamy", "silky"}

# Profiles for ingredients that the atlas does not know, from the role in the recipe labels.
ROLE_PROFILES: dict[str, dict[str, float]] = {
    "salt": {"salt": 3},
    "fat": {"richness": 3},
    "sugar-sweetener": {"sweet": 3},
    "dairy": {"richness": 2, "creamy": 1},
    "cheese": {"salt": 1, "umami": 2, "richness": 2},
    "herb": {"fresh": 2},
    "flavoring-spice": {"heat": 1},
    "sauce-condiment": {"salt": 1, "umami": 1, "acid": 1},
    "nut-seed": {"crunch": 2, "richness": 1},
    "fruit": {"sweet": 2, "acid": 1},
    "protein": {"umami": 1, "richness": 1},
    "egg": {"richness": 1},
}

# Ingredients that go with almost everything; they are not anchors for pairing and not suggestions.
STAPLES = {
    "salt", "kosher salt", "sea salt", "table salt", "black pepper", "salt and pepper", "pepper", "water", "ice",
    "hot water", "warm water", "cold water", "ice water", "pasta water", "vegetable oil", "neutral oil", "oil",
    "canola oil", "cooking spray", "nonstick spray", "flour", "all-purpose flour", "sugar", "toppings",
}  # fmt: skip


@dataclass
class IngredientFlavor:
    name: str
    category: str = "other"
    levels: dict[str, float] = field(default_factory=dict)
    aromas: tuple[str, ...] = ()
    textures: tuple[str, ...] = ()
    finishing: bool = False
    accent_tip: str = ""
    accent_amount: str = ""
    season: tuple[int, ...] = ()
    shelf_life_days: int = 30
    pantry: bool = False
    affinities: tuple[str, ...] = ()
    generic: str = ""
    known: bool = False

    def level(self, element: str) -> float:
        return self.levels.get(element, 0.0)

    @property
    def perishable(self) -> bool:
        return not self.pantry and self.shelf_life_days <= 7


@lru_cache(maxsize=1)
def atlas() -> dict[str, dict]:
    """Atlas entries by normalized canonical name. An entry under the exact name wins over a variant."""
    path = DATA / "flavor_atlas.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8")).get("ingredients", {})
    entries: dict[str, dict] = {}
    for name in sorted(raw, key=lambda n: (normalize_canonical(n) != n, n)):
        key = normalize_canonical(name)
        if key and key not in entries:
            entries[key] = raw[name]
    return entries


@dataclass
class FlavorGraph:
    names: list[str]
    index: dict[str, int]
    pairs: dict[tuple[int, int], float]
    neighbors: dict[int, dict[int, float]]
    compounds: dict[int, frozenset[int]]

    def node(self, name: str) -> int | None:
        for candidate in graph_candidates(name):
            if candidate in self.index:
                return self.index[candidate]
        entry = atlas().get(name)
        if entry and entry.get("generic") and entry["generic"] != name:
            for candidate in graph_candidates(entry["generic"]):
                if candidate in self.index:
                    return self.index[candidate]
        return None

    def score(self, a: str, b: str) -> float:
        i, j = self.node(a), self.node(b)
        if i is None or j is None or i == j:
            return 0.0
        return self.pairs.get((min(i, j), max(i, j)), 0.0)

    def shared_compounds(self, a: str, b: str) -> int:
        i, j = self.node(a), self.node(b)
        if i is None or j is None or i == j:
            return 0
        return len(self.compounds.get(i, frozenset()) & self.compounds.get(j, frozenset()))


@lru_cache(maxsize=1)
def flavor_graph() -> FlavorGraph:
    path = DATA / "flavorgraph.json"
    if not path.is_file():
        return FlavorGraph([], {}, {}, {}, {})
    data = json.loads(path.read_text(encoding="utf-8"))
    names = data["names"]
    pairs: dict[tuple[int, int], float] = {}
    neighbors: dict[int, dict[int, float]] = {}
    for a, b, score in data["pairs"]:
        pairs[(min(a, b), max(a, b))] = score
        neighbors.setdefault(a, {})[b] = score
        neighbors.setdefault(b, {})[a] = score
    compounds = {int(k): frozenset(v) for k, v in data["compounds"].items()}
    return FlavorGraph(names, {name: i for i, name in enumerate(names)}, pairs, neighbors, compounds)


def graph_candidates(name: str) -> list[str]:
    """Names to try in FlavorGraph for one canonical ingredient, best first."""
    base = name.strip().lower().replace("_", " ").replace("-", " ")
    base = " ".join(base.split())
    if not base:
        return []
    out = [base]
    if base.endswith("es"):
        out.append(base[:-2])
    if base.endswith("s"):
        out.append(base[:-1])
    else:
        out.append(base + "s")
    out += [f"{base} cheese", f"fresh {base}", f"ground {base}", f"dried {base}"]
    for suffix in (" paste", " extract", " powder", " leaves", " leaf"):
        if base.endswith(suffix):
            out.append(base.removesuffix(suffix))
    return list(dict.fromkeys(out))


def flavor_of(name: str, role: str = "other") -> IngredientFlavor:
    """The flavor profile of one canonical ingredient."""
    entry = atlas().get(name)
    if entry is None:
        levels = dict(ROLE_PROFILES.get(role, {}))
        return IngredientFlavor(name=name, levels=levels, pantry=name in STAPLES, generic=name)
    levels = {TASTE_ELEMENTS[taste]: float(value) for taste, value in entry["taste"].items() if value}
    if entry["richness"]:
        levels["richness"] = float(entry["richness"])
    aromas = tuple(entry["aromas"])
    textures = tuple(entry["textures"])
    fresh = (
        2.0 if FRESH_AROMAS & set(aromas) and entry["category"] in {"herb", "vegetable", "fruit", "aromatic"} else 0.0
    )
    if entry["category"] == "herb":
        fresh = 3.0
    if fresh:
        levels["fresh"] = fresh
    if CRUNCH_TEXTURES & set(textures):
        levels["crunch"] = 3.0 if entry["category"] in {"nut-seed", "baking"} or entry["finishing"] else 2.0
    if CREAMY_TEXTURES & set(textures):
        levels["creamy"] = 2.0
    return IngredientFlavor(
        name=name,
        category=entry["category"],
        levels=levels,
        aromas=aromas,
        textures=textures,
        finishing=entry["finishing"],
        accent_tip=entry["accent_tip"],
        accent_amount=entry["accent_amount"],
        season=tuple(entry["season"]),
        shelf_life_days=int(entry["shelf_life_days"]),
        pantry=bool(entry["pantry"]) or name in STAPLES,
        affinities=tuple(entry["affinities"]),
        generic=entry["generic"],
        known=True,
    )


def element_scores(ingredients: list[tuple[str, str, bool]]) -> dict[str, float]:
    """How much of each element a recipe has, from 0 to 1.

    `ingredients` holds (canonical, role, optional). Each source adds to an element with diminishing returns:
    one strong source gives about 0.63, two give about 0.86.
    """
    totals = dict.fromkeys(ELEMENTS, 0.0)
    for name, role, optional in ingredients:
        profile = flavor_of(name, role)
        weight = 0.5 if optional else 1.0
        for element in ELEMENTS:
            totals[element] += profile.level(element) / 3 * weight
    return {element: round(1 - math.exp(-total), 4) for element, total in totals.items()}


def in_season(profile: IngredientFlavor, month: int) -> bool:
    return bool(profile.season) and month in profile.season
