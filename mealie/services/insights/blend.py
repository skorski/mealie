"""Combine several versions of one dish into a single blended recipe.

Each ingredient is expressed as a bakers' percentage: its weight relative to the
base, the largest ingredient that the versions share. The base is one ingredient,
or a group of ingredients with the same role (all flours and starches, or all
meats and proteins) when the versions use different kinds, as in bakers'
percentages where all flours together are 100%. The blend reports the range of
each percentage across versions and a combined recipe built from the median
percentages.

A cook can mark ingredients as wanted or avoided. Versions that agree with
these choices then count more: a version that lacks a wanted ingredient, or
uses an avoided one, counts as `MISS` of a version for each disagreement. The
combined recipe uses the weighted presence and the weighted median, so the
rest of the recipe follows the versions that are closest to the choices.
"""

import statistics
from dataclasses import dataclass, field

from mealie.services.insights.features import RecipeFeatures

CORE = 0.75
COMMON = 0.5
GROUP_ROLES = ("flour-starch", "protein")
GROUP_PREFIX = "role:"
# A single ingredient is a clearer base than a group, so it wins when the scores are close.
SINGLE_PREFERENCE = 1.02
# Water and ice are often the heaviest ingredient, but they do not define a dish (bread is about flour).
MISS = 0.15
NOT_A_BASE = {"water", "ice", "ice water", "ice cube", "pasta water", "hot water", "warm water", "cold water"}


@dataclass
class RecipeAmounts:
    recipe: RecipeFeatures
    grams: dict[str, float | None] = field(default_factory=dict)
    lines: dict[str, list[str]] = field(default_factory=dict)
    roles: dict[str, str] = field(default_factory=dict)
    optional: dict[str, bool] = field(default_factory=dict)


@dataclass
class IngredientStats:
    canonical: str
    role: str
    recipe_count: int
    presence: float
    tier: str
    is_base: bool
    percents: dict[str, float]
    grams: dict[str, float | None]
    lines: dict[str, list[str]]
    percent_min: float | None = None
    percent_q1: float | None = None
    percent_median: float | None = None
    percent_q3: float | None = None
    percent_max: float | None = None
    combined_grams: float | None = None
    in_combined: bool = False
    weighted_presence: float = 0.0
    required: bool = False
    avoided: bool = False


@dataclass
class BlendResult:
    recipes: list[RecipeFeatures]
    included: list[str]
    base_ingredient: str | None
    base_role: str | None
    base_is_group: bool
    base_grams: dict[str, float]
    median_base_grams: float | None
    standard_base_grams: float | None
    ingredients: list[IngredientStats]
    weights: dict[str, float] = field(default_factory=dict)


def amounts_for(recipe: RecipeFeatures) -> RecipeAmounts:
    """Total grams per canonical ingredient. None when a line of that ingredient has no weight."""
    result = RecipeAmounts(recipe)
    for item in recipe.ingredients:
        if not item.canonical:
            continue
        name = item.canonical
        result.lines.setdefault(name, []).append(item.line)
        result.roles.setdefault(name, item.role)
        result.optional[name] = result.optional.get(name, True) and item.optional
        if item.grams is None or item.grams <= 0:
            result.grams.setdefault(name, None)
            continue
        current = result.grams.get(name)
        result.grams[name] = (current or 0.0) + item.grams
    return result


def quartiles(values: list[float]) -> tuple[float, float, float, float, float]:
    ordered = sorted(values)
    if len(ordered) == 1:
        v = ordered[0]
        return v, v, v, v, v
    q1, median, q3 = statistics.quantiles(ordered, n=4, method="inclusive")
    return ordered[0], q1, median, q3, ordered[-1]


def weighted_median(values: list[tuple[float, float]]) -> float:
    """Median of (value, weight) pairs: the smallest value at which half of the total weight is reached."""
    ordered = sorted(values)
    total = sum(w for _, w in ordered)
    if total <= 0:
        return statistics.median(v for v, _ in ordered)
    running = 0.0
    for index, (value, weight) in enumerate(ordered):
        running += weight
        if abs(running - total / 2) < 1e-9 and index + 1 < len(ordered):
            return (value + ordered[index + 1][0]) / 2
        if running > total / 2:
            return value
    return ordered[-1][0]


def version_weights(amounts: list[RecipeAmounts], require: set[str], avoid: set[str]) -> dict[str, float]:
    """How much each version counts, from 0 to 1, given wanted and avoided ingredients."""
    weights = {}
    for a in amounts:
        weight = 1.0
        for name in require:
            if name not in a.lines:
                weight *= MISS
        for name in avoid:
            if name in a.lines:
                weight *= MISS
        weights[a.recipe.recipe_id] = weight
    top = max(weights.values(), default=1.0)
    return {k: round(v / top, 4) for k, v in weights.items()}


def round_base(grams: float) -> float:
    step = 5 if grams < 200 else 10 if grams < 1000 else 50
    return float(max(step, round(grams / step) * step))


def base_weight(amounts: RecipeAmounts, base: str) -> float | None:
    """Grams of the base in one version. None when the version does not use it or a weight is unknown."""
    if not base.startswith(GROUP_PREFIX):
        return amounts.grams.get(base) or None
    role = base.removeprefix(GROUP_PREFIX)
    parts = [
        grams
        for name, grams in amounts.grams.items()
        if amounts.roles.get(name) == role and not amounts.optional.get(name)
    ]
    if not parts or any(grams is None for grams in parts):
        return None
    total = sum(grams for grams in parts if grams)
    return total or None


def choose_base(amounts: list[RecipeAmounts]) -> str | None:
    """The largest ingredient, or role group, that the versions share.

    Each candidate scores the share of versions that use it with a known weight, times its median weight.
    Candidates that at least half of the versions use come first.
    """
    if not amounts:
        return None
    candidates = {
        name
        for a in amounts
        for name, grams in a.grams.items()
        if grams and not a.optional.get(name) and name not in NOT_A_BASE
    }
    roles = {a.roles.get(name) for a in amounts for name in candidates if name in a.roles}
    candidates |= {f"{GROUP_PREFIX}{role}" for role in GROUP_ROLES if role in roles}
    if not candidates:
        return None

    def score(candidate: str) -> tuple[bool, float, str]:
        weights = [grams for a in amounts if (grams := base_weight(a, candidate))]
        coverage = len(weights) / len(amounts)
        value = coverage * statistics.median(weights) if weights else 0.0
        if not candidate.startswith(GROUP_PREFIX):
            value *= SINGLE_PREFERENCE
        return coverage >= COMMON, value, candidate

    return max(candidates, key=score)


def blend(
    recipes: list[RecipeFeatures],
    exclude: set[str] | None = None,
    base_grams: float | None = None,
    require: set[str] | None = None,
    avoid: set[str] | None = None,
) -> BlendResult:
    exclude = exclude or set()
    require = require or set()
    avoid = (avoid or set()) - require
    ordered = sorted(recipes, key=lambda r: (r.name.lower(), r.recipe_id))
    included = [r for r in ordered if r.recipe_id not in exclude]
    amounts = [amounts_for(r) for r in included]
    base = choose_base(amounts)
    weights = version_weights(amounts, require, avoid)
    total_weight = sum(weights.values()) or 1.0

    clean_base = {a.recipe.recipe_id: grams for a in amounts if base and (grams := base_weight(a, base))}
    median_base = statistics.median(clean_base.values()) if clean_base else None
    standard = base_grams if base_grams and base_grams > 0 else (round_base(median_base) if median_base else None)

    names: dict[str, str] = {}
    for a in amounts:
        for name, role in a.roles.items():
            names.setdefault(name, role)

    stats: list[IngredientStats] = []
    total = len(amounts)
    for name, role in names.items():
        users = [a for a in amounts if name in a.lines]
        presence = len(users) / total if total else 0.0
        percents = {
            a.recipe.recipe_id: (a.grams[name] or 0.0) / clean_base[a.recipe.recipe_id] * 100
            for a in users
            if a.grams.get(name) and a.recipe.recipe_id in clean_base
        }
        mostly_optional = sum(1 for a in users if a.optional.get(name)) > len(users) / 2
        weighted = sum(weights[a.recipe.recipe_id] for a in users) / total_weight
        tier = "core" if presence >= CORE else "common" if presence >= COMMON else "occasional"
        item = IngredientStats(
            canonical=name,
            role=role,
            recipe_count=len(users),
            presence=round(presence, 4),
            tier=tier,
            is_base=name == base,
            percents={k: round(v, 2) for k, v in percents.items()},
            grams={a.recipe.recipe_id: a.grams.get(name) for a in users},
            lines={a.recipe.recipe_id: a.lines[name] for a in users},
            weighted_presence=round(weighted, 4),
            required=name in require,
            avoided=name in avoid,
        )
        if percents:
            low, q1, median, q3, high = quartiles(list(percents.values()))
            item.percent_min, item.percent_q1, item.percent_median = round(low, 2), round(q1, 2), round(median, 2)
            item.percent_q3, item.percent_max = round(q3, 2), round(high, 2)
            chosen = weighted_median([(v, weights[k]) for k, v in percents.items()]) if require or avoid else median
            if item.required:
                item.in_combined = True
            elif item.avoided:
                item.in_combined = False
            else:
                item.in_combined = weighted >= COMMON and not mostly_optional
            if item.in_combined and standard:
                item.combined_grams = round(chosen * standard / 100, 1)
        stats.append(item)

    stats.sort(key=lambda s: (not s.is_base, -s.presence, -(s.percent_median or 0), s.canonical))
    return BlendResult(
        recipes=ordered,
        included=[r.recipe_id for r in included],
        base_ingredient=base.removeprefix(GROUP_PREFIX) if base else None,
        base_role=base.removeprefix(GROUP_PREFIX) if base and base.startswith(GROUP_PREFIX) else names.get(base or ""),
        base_is_group=bool(base and base.startswith(GROUP_PREFIX)),
        base_grams=clean_base,
        median_base_grams=round(median_base, 1) if median_base else None,
        standard_base_grams=standard,
        ingredients=stats,
        weights=weights,
    )
