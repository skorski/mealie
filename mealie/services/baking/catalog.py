"""Built-in baking composition data, used when a food has no stored profile."""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

CATALOG_PATH = Path(__file__).parent / "data" / "baking_foods.json"

ROLES = ("flour", "liquid", "egg", "fat", "sugar", "salt", "yeast", "starter", "improver", "inclusion", "other")
FLOUR_CLASSES = ("bread", "all_purpose", "00", "whole_wheat", "rye", "spelt", "semolina", "other")


@dataclass(frozen=True)
class Composition:
    """The values that dough math needs from one food."""

    key: str | None
    role: str
    water_pct: float = 0.0
    fat_pct: float = 0.0
    sugar_pct: float = 0.0
    density_g_per_ml: float | None = None
    piece_g: float | None = None
    flour_class: str | None = None
    is_whole_grain: bool = False
    diet_flags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_dairy(self) -> bool:
        return "dairy" in self.diet_flags

    @property
    def is_listed_liquid(self) -> bool:
        """Water, milk and buttermilk count as listed hydration. Cream and eggs do not."""
        return self.role == "liquid" and self.water_pct >= 85


@dataclass(frozen=True)
class CatalogFood:
    key: str
    names: tuple[str, ...]
    composition: Composition


def normalize(text: str) -> str:
    text = text.replace("’", "'").replace("–", "-").replace("—", "-")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9%'\- ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@cache
def catalog() -> tuple[CatalogFood, ...]:
    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    foods: list[CatalogFood] = []
    for item in raw["foods"]:
        comp = Composition(
            key=item["key"],
            role=item["role"],
            water_pct=item.get("water_pct") or 0.0,
            fat_pct=item.get("fat_pct") or 0.0,
            sugar_pct=item.get("sugar_pct") or 0.0,
            density_g_per_ml=item.get("density_g_per_ml"),
            piece_g=item.get("piece_g"),
            flour_class=item.get("flour_class"),
            is_whole_grain=bool(item.get("is_whole_grain")),
            diet_flags=tuple(item.get("diet_flags") or ()),
        )
        foods.append(CatalogFood(key=item["key"], names=tuple(normalize(n) for n in item["names"]), composition=comp))
    return tuple(foods)


@cache
def _alias_patterns() -> tuple[tuple[re.Pattern[str], int, CatalogFood], ...]:
    patterns = []
    for food in catalog():
        for name in food.names:
            patterns.append((re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])"), len(name), food))
    patterns.sort(key=lambda p: -p[1])
    return tuple(patterns)


def by_key(key: str) -> CatalogFood | None:
    return next((f for f in catalog() if f.key == key), None)


def match(text: str | None) -> CatalogFood | None:
    """Return the catalog food whose longest alias occurs in the text."""
    if not text:
        return None
    norm = normalize(text)
    if not norm:
        return None
    for pattern, _, food in _alias_patterns():
        if pattern.search(norm):
            return food
    return None
