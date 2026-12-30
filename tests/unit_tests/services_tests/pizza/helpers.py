"""Builds a pizza engine from the seed files, the same way the pizza service does from the database."""

import itertools
import uuid

from mealie.services.pizza.engine import (
    DEFAULT_MELT,
    EngineComponent,
    EngineReference,
    EngineStyle,
    FoodLink,
    PizzaEngine,
)
from mealie.services.pizza.seed_data import load_seed

NS = uuid.UUID("6f1d2c1e-0000-4000-8000-000000000000")


def cid(key: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"component:{key}")


def sid(key: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"style:{key}")


def fid(key: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"food:{key}")


def rid(name: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"recipe:{name}")


def seed_engine(with_references: bool = True, reviewed: bool = True) -> PizzaEngine:
    """`reviewed=False` uses only the PRD's pairs and clashes, for the scores the PRD lists."""
    seed = load_seed(reviewed)
    components = [
        EngineComponent(
            id=cid(c["key"]),
            key=c["key"],
            name=c["name"],
            slot=c["slot"],
            food_id=fid(seed.food_key(c["key"])),
            tastes=seed.tastes(c),  # type: ignore[arg-type]
            moisture=c["moisture"],
            texture=c["texture"],
            accent_only=c["accent_only"],
            melt=c.get("melt", DEFAULT_MELT),
            diet_flags=frozenset(c["diet_flags"]),
        )
        for c in seed.components
    ]
    styles = [
        EngineStyle(
            id=sid(s["key"]),
            key=s["key"],
            name=s["name"],
            moisture_budget=s["moisture_budget"],
            max_toppings=s["max_toppings"],
            preferred_sauces=frozenset(s["preferred_sauces"]),
            preferred_cheeses=frozenset(s["preferred_cheeses"]),
        )
        for s in seed.styles
    ]

    def food_pair(a: str, b: str) -> tuple[uuid.UUID, uuid.UUID] | None:
        x, y = fid(seed.food_key(a)), fid(seed.food_key(b))
        if x == y:
            return None
        return (x, y) if x < y else (y, x)

    levels: dict[tuple, int] = {}
    for a, b, level in seed.pairs:
        key = food_pair(a, b)
        if key:
            levels[key] = max(levels.get(key, 0), level)
    clashes = {k for a, b in seed.clashes if (k := food_pair(a, b))}
    refs: set[tuple] = set()
    references = []
    if with_references:
        for r in seed.references:
            for a, b in itertools.combinations(r["components"], 2):
                if key := food_pair(a, b):
                    refs.add(key)
            references.append(
                EngineReference(
                    rid(r["name"]), r["name"], r["name"].lower(), frozenset(cid(k) for k in r["components"])
                )
            )
    links = {
        key: FoodLink(level=None if key in clashes else levels.get(key), is_clash=key in clashes, reference=key in refs)
        for key in set(levels) | clashes | refs
    }
    return PizzaEngine(components, styles, links, references)
