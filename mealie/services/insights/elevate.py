"""Elevate: what would make a recipe better, and with what.

A recipe gets a score from 0 to 1 for each element of flavor (salt, acid,
sweet, bitter, umami, heat, richness, freshness, crunch, creaminess). Each score
is compared with the recipes of the same family in the corpus: an element is a
gap when the recipe is in the lowest fifth for that element and the element is
usual in the family (a stew with almost no acid; a salad with no crunch).

Suggestions are ingredients that the recipe does not use:

- balance: fills a gap of taste and goes with the recipe's main ingredients,
- texture: brings crunch or creaminess when the recipe has none,
- classic: often in recipes of the same kind, but not in this one,
- wild card: shares many flavor compounds with a main ingredient (FlavorGraph)
  but is rare in this kind of recipe.

How well a candidate goes with the recipe is the mean of its three best pair
scores with the recipe's ingredients. A pair score is the larger of the corpus
NPMI and the FlavorGraph score, plus a bonus when the flavor atlas names the two
as classic partners.
"""

import bisect
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from mealie.services.insights.features import RecipeFeatures
from mealie.services.insights.flavor import (
    ELEMENTS,
    STAPLES,
    IngredientFlavor,
    atlas,
    element_scores,
    flavor_graph,
    flavor_of,
)
from mealie.services.insights.network import Corpus, build_corpus, ingredient_set

GAP_PERCENTILE = 0.2
USUAL = 0.35
AFFINITY_BONUS = 0.15
# Bitterness is left out: a dish rarely needs more of it.
TASTE_GAPS = ("salt", "acid", "sweet", "umami", "heat", "richness", "fresh")
# Ingredients in this share of all recipes (garlic, butter, olive oil) are basics, not elevations.
UBIQUITOUS = 0.15
TEXTURE_GAPS = ("crunch", "creamy")
NO_TEXTURE_FAMILIES = {"drink", "sauce-condiment"}
SAVORY_ONLY = {"meat", "poultry", "seafood"}
# Roles that change how a recipe works, not how it tastes; swapping them is not an elevation.
STRUCTURAL_ROLES = {"leavener", "flour-starch", "egg", "liquid", "grain-pasta", "fat"}
CLASSIC_SHARE = 0.2
MIN_PEERS = 5
WILD_SHARE = 0.03


@dataclass
class FlavorContext:
    """Corpus facts that Elevate and the planner need, built once per corpus revision."""

    corpus: Corpus
    family_scores: dict[str, dict[str, list[float]]]
    kind_counts: dict[str, Counter[str]]
    kind_sizes: Counter[str]
    recipe_scores: dict[str, dict[str, float]]

    def percentile(self, family: str, element: str, value: float) -> float:
        values = self.family_scores.get(family, {}).get(element) or []
        if not values:
            return 0.5
        return bisect.bisect_right(values, value) / len(values)

    def typical(self, family: str, element: str) -> float:
        values = self.family_scores.get(family, {}).get(element) or []
        return values[len(values) // 2] if values else 0.0

    def kind_share(self, kind: str, name: str) -> float:
        size = self.kind_sizes.get(kind, 0)
        return self.kind_counts.get(kind, Counter())[name] / size if size else 0.0

    def peer_key(self, family: str, kind: str, cuisine: str) -> str:
        """The most specific group of similar recipes with enough members: same kind and cuisine, else kind."""
        specific = f"{family}/{kind}/{cuisine}"
        return specific if self.kind_sizes.get(specific, 0) >= MIN_PEERS else f"{family}/{kind}"


def recipe_ingredients(recipe: RecipeFeatures) -> list[tuple[str, str, bool]]:
    return [(i.canonical, i.role, i.optional) for i in recipe.ingredients if i.canonical]


def build_context(recipes: list[RecipeFeatures]) -> FlavorContext:
    family_scores: defaultdict[str, defaultdict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    kind_counts: defaultdict[str, Counter[str]] = defaultdict(Counter)
    kind_sizes: Counter[str] = Counter()
    recipe_scores = {}
    for recipe in recipes:
        scores = element_scores(recipe_ingredients(recipe))
        recipe_scores[recipe.recipe_id] = scores
        for element, value in scores.items():
            family_scores[recipe.family][element].append(value)
        names = ingredient_set(recipe)
        for key in (f"{recipe.family}/{recipe.kind}", f"{recipe.family}/{recipe.kind}/{recipe.cuisine}"):
            kind_sizes[key] += 1
            kind_counts[key].update(names)
    return FlavorContext(
        corpus=build_corpus(recipes),
        family_scores={f: {e: sorted(v) for e, v in elements.items()} for f, elements in family_scores.items()},
        kind_counts=dict(kind_counts),
        kind_sizes=kind_sizes,
        recipe_scores=recipe_scores,
    )


@dataclass
class ElementBalance:
    element: str
    score: float
    typical: float
    percentile: float
    status: str  # "low" for a gap, otherwise "ok"


@dataclass
class Suggestion:
    ingredient: str
    kind: str
    score: float
    element: str | None = None
    partners: list[str] = field(default_factory=list)
    shared_compounds: int = 0
    compound_partner: str | None = None
    kind_share: float = 0.0
    tip: str = ""
    amount: str = ""
    category: str = "other"
    in_season: bool = False


@dataclass
class ElevateResult:
    balance: list[ElementBalance]
    suggestions: list[Suggestion]


def avoided(name: str, avoid: set[str]) -> bool:
    return any(re.search(rf"\b{re.escape(term)}\b", name) or name in term for term in avoid if term)


def pair_score(context: FlavorContext, a: str, b: str, profile_a: IngredientFlavor) -> float:
    score = max(context.corpus.npmi(a, b), flavor_graph().score(a, b))
    if b in profile_a.affinities or a in flavor_of(b).affinities:
        score += AFFINITY_BONUS
    return score


def balance_of(
    context: FlavorContext, family: str, ingredients: list[tuple[str, str, bool]]
) -> tuple[list[ElementBalance], set[str]]:
    scores = element_scores(ingredients)
    balance, gaps = [], set()
    for element in ELEMENTS:
        value = scores[element]
        typical = context.typical(family, element)
        percentile = context.percentile(family, element, value)
        status = "ok"
        if element in TASTE_GAPS and percentile <= GAP_PERCENTILE and typical >= USUAL:
            status = "low"
        elif element in TEXTURE_GAPS and value < 0.2 and family not in NO_TEXTURE_FAMILIES:
            status = "low" if element == "crunch" or typical >= USUAL else "ok"
        if status == "low":
            gaps.add(element)
        balance.append(ElementBalance(element, round(value, 3), round(typical, 3), round(percentile, 3), status))
    return balance, gaps


def elevate(
    context: FlavorContext,
    ingredients: list[tuple[str, str, bool]],
    family: str,
    kind: str,
    cuisine: str = "other",
    avoid: set[str] | None = None,
    month: int | None = None,
    limit: int = 8,
) -> ElevateResult:
    avoid = {a.strip().lower() for a in avoid or set() if a.strip()}
    present = {name for name, _, _ in ingredients}
    anchors = sorted(
        name for name, role, _ in ingredients if name not in STAPLES and role not in {"leavener", "liquid"}
    ) or sorted(present)
    anchors = list(dict.fromkeys(anchors))
    balance, gaps = balance_of(context, family, ingredients)
    kind_key = context.peer_key(family, kind, cuisine)
    graph = flavor_graph()
    # Meat or fish only goes into a dish that already has some; a vegetarian dish stays vegetarian.
    has_meat = any(flavor_of(name).category in SAVORY_ONLY for name in present)

    candidates: list[tuple[str, IngredientFlavor, float, list[str]]] = []
    for name in sorted(atlas()):
        if name in present or name in STAPLES or context.corpus.counts[name] < 2 or avoided(name, avoid):
            continue
        profile = flavor_of(name)
        if profile.category in SAVORY_ONLY and (
            not profile.finishing or not has_meat or family in {"dessert", "drink", "breakfast", "bread"}
        ):
            continue
        if context.corpus.roles.get(name) == "protein" and not profile.finishing:
            continue
        if context.corpus.roles.get(name) in STRUCTURAL_ROLES and not profile.finishing:
            continue
        if profile.pantry and not profile.finishing:
            continue
        if context.corpus.counts[name] / context.corpus.recipes >= UBIQUITOUS:
            continue
        pairs = sorted(((pair_score(context, name, a, profile), a) for a in anchors), reverse=True)
        top = [p for p in pairs[:3] if p[0] > 0]
        if len(top) < min(2, len(anchors)):
            continue
        affinity = sum(p for p, _ in top) / 3
        candidates.append((name, profile, affinity, [a for _, a in top]))

    def make(name: str, profile: IngredientFlavor, kind_name: str, score: float, partners: list[str], element=None):
        best_compounds, compound_partner = 0, None
        for anchor in anchors:
            shared = graph.shared_compounds(name, anchor)
            if shared > best_compounds:
                best_compounds, compound_partner = shared, anchor
        return Suggestion(
            ingredient=name,
            kind=kind_name,
            score=round(score, 4),
            element=element,
            partners=partners,
            shared_compounds=best_compounds,
            compound_partner=compound_partner,
            kind_share=round(context.kind_share(kind_key, name), 3),
            tip=profile.accent_tip,
            amount=profile.accent_amount,
            category=profile.category,
            in_season=bool(month and month in profile.season),
        )

    chosen: dict[str, Suggestion] = {}

    def add(suggestion: Suggestion) -> None:
        if suggestion.ingredient not in chosen and len(chosen) < limit:
            chosen[suggestion.ingredient] = suggestion

    # Balance: the best partner for each gap, strongest gaps first.
    gap_order = sorted(
        (g for g in gaps if g in TASTE_GAPS),
        key=lambda g: next(b.percentile for b in balance if b.element == g),
    )
    for element in gap_order[:3]:
        ranked = sorted(
            ((affinity * profile.level(element) / 3, name, profile, partners)
             for name, profile, affinity, partners in candidates if profile.level(element) >= 2),
            key=lambda x: (-x[0], x[1]),
        )  # fmt: skip
        for score, name, profile, partners in ranked:
            if name not in chosen:
                add(make(name, profile, "balance", score, partners, element))
                break

    for element in (g for g in TEXTURE_GAPS if g in gaps):
        ranked = sorted(
            ((affinity * profile.level(element) / 3 * (1.2 if profile.finishing else 1.0), name, profile, partners)
             for name, profile, affinity, partners in candidates if profile.level(element) >= 2),
            key=lambda x: (-x[0], x[1]),
        )  # fmt: skip
        for score, name, profile, partners in ranked[:1]:
            add(make(name, profile, "texture", score, partners, element))

    classics = sorted(
        ((context.kind_share(kind_key, name) * (0.5 + affinity), name, profile, partners)
         for name, profile, affinity, partners in candidates
         if context.kind_share(kind_key, name) >= CLASSIC_SHARE and context.kind_sizes.get(kind_key, 0) >= MIN_PEERS),
        key=lambda x: (-x[0], x[1]),
    )  # fmt: skip
    for score, name, profile, partners in classics[:2]:
        add(make(name, profile, "classic", score, partners))

    wild = []
    for name, profile, affinity, partners in candidates:
        share = context.kind_share(kind_key, name)
        if share > WILD_SHARE or affinity < 0.15:
            continue
        compounds = max((graph.shared_compounds(name, anchor) for anchor in anchors), default=0)
        wild.append((affinity * (1 + math.log1p(compounds) / 3), name, profile, partners))
    wild.sort(key=lambda x: (-x[0], x[1]))
    for score, name, profile, partners in wild[:2]:
        add(make(name, profile, "wild-card", score, partners))

    order = {"balance": 0, "texture": 1, "classic": 2, "wild-card": 3}
    suggestions = sorted(chosen.values(), key=lambda s: (order[s.kind], -s.score))
    return ElevateResult(balance=balance, suggestions=suggestions)
