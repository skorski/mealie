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
    style_revisions: list[dict[str, Any]]
    """Corrected style values: the style key, the `since` tag and the old values the correction replaces."""
    references: list[dict[str, Any]]
    added_pairs: list[tuple[str, str, int]]
    """The pairs and clashes in the "accent" section, which groups seeded before it get by a top-up."""
    added_clashes: list[tuple[str, str]]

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
    """`reviewed` adds the pairs and clashes from the wildcard review to the PRD's own. The pairs for the
    accent cheese and the parts added after the PRD always load."""

    def read(name: str) -> dict[str, Any]:
        return json.loads((SEED_DIR / name).read_text(encoding="utf-8"))

    styles = read("styles.json")
    affinities = read("affinities.json")
    added = affinities.get("accent", {})
    sections = [affinities, added]
    if reviewed:
        sections.append(affinities.get("reviewed", {}))
    return PizzaSeed(
        components=read("components.json")["components"],
        pairs=[(a, b, int(level)) for section in sections for a, b, level in section.get("pairs", [])],
        clashes=[(a, b) for section in sections for a, b in section.get("clashes", [])],
        styles=styles["styles"],
        dough_recipe_styles=styles.get("dough_recipe_styles", []),
        style_revisions=styles.get("revisions", []),
        references=read("references.json")["references"],
        added_pairs=[(a, b, int(level)) for a, b, level in added.get("pairs", [])],
        added_clashes=[(a, b) for a, b in added.get("clashes", [])],
    )
