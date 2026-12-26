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
from collections import Counter
from dataclasses import dataclass, field

from mealie.services.insights.features import RecipeFeatures
from mealie.services.insights.flavor import STAPLES, flavor_of
from mealie.services.insights.network import ingredient_set

DEFAULT_FAMILIES = ("main", "soup", "salad")
NEUTRAL = 0.5
CRAVING_BONUS = 0.3
CRAVING_CAP = 0.6
# Once a night already answers a craving, the next night gets only this share of that craving's bonus,
# so one craving shapes a night or two instead of the whole week.
CRAVING_REPEAT = 0.2
# A night with search terms ("vegetarian", "pizza", "italian") ranks first by how many terms a recipe meets.
VEGETARIAN_TERMS = {"vegetarian", "veggie", "meatless", "meat-free", "no meat"}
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
    position: int = 0


@dataclass
class PlanResult:
    nights: list[PlannedNight]
    shared: dict[str, list[int]]
    single_use: list[str]
    candidates: int


def _word_match(term: str, name: str) -> bool:
    term = term.strip().lower()
    return bool(term) and (re.search(rf"\b{re.escape(term)}s?\b", name) is not None or name == term)


def _words(value: str) -> str:
    return value.replace("-", " ").replace("/", " ").lower()


def term_strength(term: str, recipe: RecipeFeatures, names: set[str]) -> float:
    """How well a recipe meets a search term for a night: 1 for a diet, course, dish type, cuisine or main
    ingredient; 0.75 for a word of the dish; 0.5 for a word of the name or an ingredient; else 0.
    So "pizza" prefers a pizza to a pizza sandwich."""
    term = term.strip().lower()
    if not term:
        return 0.0
    if term in VEGETARIAN_TERMS:
        return 1.0 if recipe.vegetarian else 0.0
    # "salads" and "tomatoes" also find "salad" and "tomato".
    forms = {term} | ({term[:-1]} if term.endswith("s") else set()) | ({term[:-2]} if term.endswith("es") else set())

    def found(values: list[str]) -> bool:
        return any(_word_match(form, value) or value == form for form in forms for value in values)

    tiers = (
        (1.0, [_words(v) for v in (recipe.family, recipe.kind, recipe.cuisine, recipe.main_ingredient) if v]),
        (0.75, [_words(recipe.dish)] if recipe.dish else []),
        (0.5, [*([_words(recipe.name)] if recipe.name else []), *names]),
    )
    return next((strength for strength, values in tiers if found(values)), 0.0)


def term_matches_recipe(term: str, recipe: RecipeFeatures, names: set[str]) -> bool:
    """A search term for a night: a diet, a course, dish type, cuisine, main ingredient, or a word of the
    name, the dish, or an ingredient."""
    return term_strength(term, recipe, names) > 0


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
    terms: list[list[str]] | None = None,
) -> PlanResult:
    """Pick `nights` dinners. `slots` keeps chosen recipes at their positions; empty slots are filled.

    `terms` gives search terms for each night (for example ["vegetarian", "italian"]); that night picks the
    recipe that meets the most terms, and only recipes that meet at least one.
    """
    exclude = exclude or set()
    slots = list(slots or [])[:nights] + [None] * max(0, nights - len(slots or []))
    night_terms = [[t.strip().lower() for t in night if t.strip()] for night in (terms or [])[:nights]]
    night_terms += [[] for _ in range(nights - len(night_terms))]
    by_id = {r.recipe_id: r for r in recipes}
    # A fixed night must be a known recipe; an unknown id leaves the night free.
    slots = [s if s in by_id else None for s in slots]
    names_of = {r.recipe_id: ingredient_set(r) for r in recipes}

    craving_keys = {id(c): f"{c.facet}:{c.value}" for c in cravings}

    def base_score(recipe: RecipeFeatures) -> tuple[float, list[Reason], list[str]]:
        """Like estimate plus season, the reasons, and the cravings the recipe answers."""
        names = names_of[recipe.recipe_id]
        like = predictions.get(recipe.recipe_id, NEUTRAL)
        reasons = []
        if like >= 0.6:
            reasons.append(Reason("liked", number=round(like, 3)))
        matched = [craving_keys[id(c)] for c in cravings if c.matches(recipe, names)]
        if matched:
            reasons.append(Reason("craving", matched))
        produce = [n for n in names if flavor_of(n).category in {"vegetable", "fruit", "herb"}]
        seasonal = sorted(n for n in produce if month in flavor_of(n).season)
        season = SEASON_BONUS * len(seasonal) / len(produce) if produce else 0.0
        if seasonal:
            reasons.append(Reason("season", seasonal[:3]))
        return like + season, reasons, matched

    def craving_bonus(matched: list[str], answered: Counter[str]) -> float:
        return min(CRAVING_CAP, sum(CRAVING_BONUS * (CRAVING_REPEAT if answered[k] else 1.0) for k in matched))

    def allowed(recipe: RecipeFeatures) -> bool:
        return (
            recipe.recipe_id not in exclude
            and recipe.recipe_id not in slots
            and not _avoided(recipe, names_of[recipe.recipe_id], avoid)
        )

    pool = [r for r in recipes if r.family in families and allowed(r)]
    # A night with search terms may pick any course ("breakfast", "pizza"), not only the planned families.
    wide = [r for r in recipes if allowed(r)] if any(night_terms) else pool
    scored = {r.recipe_id: base_score(r) for r in wide}

    chosen: list[str | None] = list(slots)
    picked = [by_id[s] for s in chosen if s and s in by_id]
    answered: Counter[str] = Counter(k for p in picked for k in base_score(p)[2])
    term_matches: dict[int, list[str]] = {}

    def best_for(wanted: list[str]) -> tuple[float, float, str] | None:
        used_perishables = set().union(*(perishables_of(names_of[p.recipe_id]) for p in picked)) if picked else set()
        best: tuple[float, float, str] | None = None
        for recipe in wide if wanted else pool:
            if recipe.recipe_id in chosen or any(p.dish_key == recipe.dish_key for p in picked):
                continue
            hits = sum(term_strength(t, recipe, names_of[recipe.recipe_id]) for t in wanted)
            if wanted and not hits:
                continue
            score, _, matched = scored[recipe.recipe_id]
            score += craving_bonus(matched, answered)
            score -= REPEAT_KIND * sum(1 for p in picked if p.kind == recipe.kind)
            score -= REPEAT_MAIN * sum(1 for p in picked if p.main_ingredient == recipe.main_ingredient)
            score -= REPEAT_CUISINE * sum(1 for p in picked if p.cuisine == recipe.cuisine)
            fresh = perishables_of(names_of[recipe.recipe_id])
            score += REUSE_BONUS * min(REUSE_CAP, len(fresh & used_perishables))
            score -= WASTE_COST * len(fresh - used_perishables)
            if best is None or (hits, score, recipe.recipe_id) > best:
                best = (hits, score, recipe.recipe_id)
        return best

    for position, slot in enumerate(chosen):
        if slot is not None:
            continue
        wanted = night_terms[position]
        # When nothing meets a night's terms, the night still gets a dinner (without the "night" reason).
        best = best_for(wanted) or (best_for([]) if wanted else None)
        if best is None:
            continue
        winner = by_id[best[2]]
        chosen[position] = winner.recipe_id
        picked.append(winner)
        answered.update(scored[winner.recipe_id][2])

    # A fixed night also shows which of its terms it meets.
    for position, rid in enumerate(chosen):
        if rid and night_terms[position]:
            term_matches[position] = [
                t for t in night_terms[position] if term_matches_recipe(t, by_id[rid], names_of[rid])
            ]

    filled_positions = [i for i, c in enumerate(chosen) if c]
    filled: list[str] = [c for c in chosen if c]
    # Without fixed nights or night terms, the order is free: cook the most perishable ingredients first.
    reorder = not any(slots) and not any(night_terms)
    if reorder:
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
        base, reasons, _ = scored.get(rid) or base_score(recipe)
        score = base
        position = index if reorder else filled_positions[index]
        if term_matches.get(position):
            reasons = [Reason("night", term_matches[position]), *reasons]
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
                position=position,
            )
        )
    return PlanResult(
        nights=planned,
        shared={name: nights_used for name, nights_used in sorted(usage.items()) if len(nights_used) > 1},
        single_use=sorted(name for name, nights_used in usage.items() if len(nights_used) == 1),
        candidates=len(pool),
    )
