"""This Week: a dinner plan from what the household craves and wants to avoid.

Each recipe starts with how much the cook will probably like it (the Discover
model of the current week), plus a bonus for each craving it matches and for
produce that is in season. Recipes are then picked one at a time. A pick costs
more when it repeats the dish type, main ingredient, or cuisine of an earlier
pick, and it gains when it reuses a perishable ingredient that an earlier pick
needs (buy one bunch of cilantro, use it twice). The nights are ordered so
that the most perishable ingredients are cooked first.
"""

import re
from dataclasses import dataclass, field

from mealie.services.insights.features import RecipeFeatures
from mealie.services.insights.flavor import STAPLES, flavor_of
from mealie.services.insights.network import ingredient_set

DEFAULT_FAMILIES = ("main", "soup", "salad")
NEUTRAL = 0.5
CRAVING_BONUS = 0.3
CRAVING_CAP = 0.6
SEASON_BONUS = 0.1
REPEAT_KIND = 0.3
REPEAT_MAIN = 0.25
REPEAT_CUISINE = 0.1
REUSE_BONUS = 0.08
REUSE_CAP = 3
WASTE_COST = 0.02


@dataclass
class Craving:
    facet: str
    value: str

    def matches(self, recipe: RecipeFeatures, names: set[str]) -> bool:
        if self.facet == "ingredient":
            return any(_word_match(self.value, name) for name in names)
        field_value = {
            "family": recipe.family,
            "kind": recipe.kind,
            "cuisine": recipe.cuisine,
            "main": recipe.main_ingredient,
        }.get(self.facet)
        return field_value == self.value


@dataclass
class Reason:
    kind: str
    values: list[str] = field(default_factory=list)
    number: float | None = None


@dataclass
class PlannedNight:
    recipe: RecipeFeatures
    predicted_like: float
    score: float
    reasons: list[Reason]
    perishables: list[str]
    locked: bool = False


@dataclass
class PlanResult:
    nights: list[PlannedNight]
    shared: dict[str, list[int]]
    single_use: list[str]
    candidates: int


def _word_match(term: str, name: str) -> bool:
    term = term.strip().lower()
    return bool(term) and (re.search(rf"\b{re.escape(term)}s?\b", name) is not None or name == term)


def perishables_of(names: set[str]) -> set[str]:
    return {n for n in names if n not in STAPLES and flavor_of(n).perishable}


def _avoided(recipe: RecipeFeatures, names: set[str], avoid: list[Craving]) -> bool:
    return any(c.matches(recipe, names) for c in avoid)


def plan_week(
    recipes: list[RecipeFeatures],
    predictions: dict[str, float],
    nights: int,
    cravings: list[Craving],
    avoid: list[Craving],
    month: int,
    families: tuple[str, ...] = DEFAULT_FAMILIES,
    slots: list[str | None] | None = None,
    exclude: set[str] | None = None,
) -> PlanResult:
    """Pick `nights` dinners. `slots` keeps chosen recipes at their positions; empty slots are filled."""
    exclude = exclude or set()
    slots = list(slots or [])[:nights] + [None] * max(0, nights - len(slots or []))
    by_id = {r.recipe_id: r for r in recipes}
    names_of = {r.recipe_id: ingredient_set(r) for r in recipes}

    def base_score(recipe: RecipeFeatures) -> tuple[float, list[Reason]]:
        names = names_of[recipe.recipe_id]
        like = predictions.get(recipe.recipe_id, NEUTRAL)
        reasons = []
        if like >= 0.6:
            reasons.append(Reason("liked", number=round(like, 3)))
        matched = [c for c in cravings if c.matches(recipe, names)]
        bonus = min(CRAVING_CAP, CRAVING_BONUS * len(matched))
        if matched:
            reasons.append(Reason("craving", [f"{c.facet}:{c.value}" for c in matched]))
        produce = [n for n in names if flavor_of(n).category in {"vegetable", "fruit", "herb"}]
        seasonal = sorted(n for n in produce if month in flavor_of(n).season)
        season = SEASON_BONUS * len(seasonal) / len(produce) if produce else 0.0
        if seasonal:
            reasons.append(Reason("season", seasonal[:3]))
        return like + bonus + season, reasons

    pool = [
        r
        for r in recipes
        if r.family in families
        and r.recipe_id not in exclude
        and r.recipe_id not in slots
        and not _avoided(r, names_of[r.recipe_id], avoid)
    ]
    scored = {r.recipe_id: base_score(r) for r in pool}

    chosen: list[str | None] = list(slots)
    picked = [by_id[s] for s in chosen if s and s in by_id]
    for position, slot in enumerate(chosen):
        if slot is not None:
            continue
        used_perishables = set().union(*(perishables_of(names_of[p.recipe_id]) for p in picked)) if picked else set()
        best: tuple[float, str] | None = None
        for recipe in pool:
            if recipe.recipe_id in chosen or any(p.dish_key == recipe.dish_key for p in picked):
                continue
            score, _ = scored[recipe.recipe_id]
            score -= REPEAT_KIND * sum(1 for p in picked if p.kind == recipe.kind)
            score -= REPEAT_MAIN * sum(1 for p in picked if p.main_ingredient == recipe.main_ingredient)
            score -= REPEAT_CUISINE * sum(1 for p in picked if p.cuisine == recipe.cuisine)
            fresh = perishables_of(names_of[recipe.recipe_id])
            score += REUSE_BONUS * min(REUSE_CAP, len(fresh & used_perishables))
            score -= WASTE_COST * len(fresh - used_perishables)
            if best is None or (score, recipe.recipe_id) > best:
                best = (score, recipe.recipe_id)
        if best is None:
            break
        chosen[position] = best[1]
        picked.append(by_id[best[1]])

    filled = [c for c in chosen if c]
    if not any(slots):
        # Cook the most perishable ingredients first.
        filled.sort(
            key=lambda rid: (
                min((flavor_of(n).shelf_life_days for n in perishables_of(names_of[rid])), default=99),
                rid,
            )
        )
    usage: dict[str, list[int]] = {}
    for index, rid in enumerate(filled):
        for name in sorted(perishables_of(names_of[rid])):
            usage.setdefault(name, []).append(index)

    planned = []
    for index, rid in enumerate(filled):
        recipe = by_id[rid]
        score, reasons = scored.get(rid) or base_score(recipe)
        night_fresh = sorted(perishables_of(names_of[rid]))
        reused = [n for n in night_fresh if len(usage[n]) > 1]
        if reused:
            reasons = [*reasons, Reason("reuse", reused[:4])]
        quick = min(night_fresh, key=lambda n: (flavor_of(n).shelf_life_days, n), default=None)
        if quick and flavor_of(quick).shelf_life_days <= 3 and index == 0:
            reasons = [*reasons, Reason("use-first", [quick], number=flavor_of(quick).shelf_life_days)]
        planned.append(
            PlannedNight(
                recipe=recipe,
                predicted_like=round(predictions.get(rid, NEUTRAL), 4),
                score=round(score, 4),
                reasons=reasons,
                perishables=night_fresh,
                locked=rid in slots,
            )
        )
    return PlanResult(
        nights=planned,
        shared={name: nights_used for name, nights_used in sorted(usage.items()) if len(nights_used) > 1},
        single_use=sorted(name for name, nights_used in usage.items() if len(nights_used) == 1),
        candidates=len(pool),
    )
