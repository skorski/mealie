"""Reads the pizza seed files in mealie/repos/seed/resources/pizza."""

import json
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path
from typing import Any

from mealie.services.pizza.engine import TASTES

SEED_DIR = Path(__file__).parents[2] / "repos" / "seed" / "resources" / "pizza"


@dataclass(frozen=True)
class PizzaSeed:
    components: list[dict[str, Any]]
    pairs: list[tuple[str, str, int]]
    clashes: list[tuple[str, str]]
    styles: list[dict[str, Any]]
    dough_recipe_styles: list[dict[str, Any]]
    references: list[dict[str, Any]]

    def food_key(self, component_key: str) -> str:
        """Components that share a food name the other component; the rest own their food."""
        component = self.by_key[component_key]
        return component.get("same_food_as") or component_key

    @cached_property
    def by_key(self) -> dict[str, dict[str, Any]]:
        return {c["key"]: c for c in self.components}

    @staticmethod
    def tastes(component: dict[str, Any]) -> tuple[int, ...]:
        return tuple(int(component["tastes"][t]) for t in TASTES)


@cache
def load_seed(reviewed: bool = True) -> PizzaSeed:
    """`reviewed` adds the pairs and clashes from the wildcard review to the PRD's own."""

    def read(name: str) -> dict[str, Any]:
        return json.loads((SEED_DIR / name).read_text(encoding="utf-8"))

    styles = read("styles.json")
    affinities = read("affinities.json")
    extra = affinities.get("reviewed", {}) if reviewed else {}
    return PizzaSeed(
        components=read("components.json")["components"],
        pairs=[(a, b, int(level)) for a, b, level in [*affinities["pairs"], *extra.get("pairs", [])]],
        clashes=[(a, b) for a, b in [*affinities["clashes"], *extra.get("clashes", [])]],
        styles=styles["styles"],
        dough_recipe_styles=styles.get("dough_recipe_styles", []),
        references=read("references.json")["references"],
    )
