"""Discover: learn which recipes a person likes from like/dislike swipes.

Preference model
    Bayesian probit regression with one Gaussian weight for each trait of a
    recipe: a bias, its family (course), its kind inside that family, its
    cuisine, and its main ingredient. The posterior over the weights is the
    Laplace approximation at the MAP estimate, found with Newton's method over
    all swipes, so the order of the swipes does not change the result.
    The like probability of a recipe is Phi(sum(mu) / sqrt(beta^2 + sum(sigma^2))).

Next card
    Each candidate gets its expected information gain: for each of its traits,
    the expected drop in the entropy of that trait's weight, over both answers.
    A trait counts in proportion to how many recipes it covers, so the cards
    first settle the traits that change the most predictions. Kind traits also
    count in proportion to how much the person likes the parent family. When
    someone keeps liking desserts, the most informative cards become those that
    separate cookies from pies from cakes; a disliked family stops getting kind
    questions. Families and kinds without swipes get a bonus, so that no part of
    the corpus stays unexplored.

Ratings
    The cook can also rate a trait directly on a 5-step scale (really don't
    like it ... really love it). A rating is a Gaussian observation of that
    trait's weight (mean RATING_WEIGHTS[rating], variance RATING_VARIANCE), so
    it settles the trait at once, and later swipes can still move it.
"""

import hashlib
import math
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from mealie.services.insights.features import RecipeFeatures

BETA2 = 1.0
PRIOR_VARIANCE = {"bias": 1.0, "family": 1.0, "kind": 0.6, "cuisine": 0.35, "main": 0.35}
FACET_RELEVANCE = {"bias": 0.0, "family": 1.0, "cuisine": 0.6, "main": 0.6}
KIND_RELEVANCE = 1.25
# Families with few swipes get a bonus: 1 + COVERAGE_BONUS / (1 + swipes)^2. Without it, a run of
# early dislikes makes every unexplored family look like a sure dislike, so it never gets shown.
COVERAGE_BONUS = 3.0
# The same for dish types, smaller, so that small dish types (curries, noodles) still get a first card.
KIND_BONUS = 1.0
RECENT_WINDOW = 15
RECENT_PENALTY = 0.3
# A trait is decided when its weight is this many standard deviations away from zero.
DECIDED_Z = 1.25
DETERMINED_PROGRESS = 0.25
# Progress is the drop in uncertainty for each facet, weighted by how many recipes a trait covers.
PROGRESS_WEIGHTS = {"family": 0.4, "kind": 0.3, "cuisine": 0.15, "main": 0.15}
RECOMMENDATIONS = 12
RECOMMEND_MIN = 0.55
# Stated cravings: a card that matches one is this much more likely to be shown, and a matching
# recommendation gets this much added to its predicted like (enough to pass RECOMMEND_MIN before any swipes).
CRAVING_CARD_BONUS = 1.5
CRAVING_RANK_BONUS = 0.15
CRAVING_MATCH_CAP = 2
EXPLORE_EVERY = 3
PER_KIND = 3
MIN_FACET_SHARE = 0.01
# A rating from -2 (really don't like it) to 2 (really love it) observes the trait weight directly.
RATING_WEIGHTS = {-2: -2.0, -1: -0.8, 0: 0.0, 1: 0.8, 2: 2.0}
RATING_VARIANCE = 0.05
# Learning about a trait that covers many recipes improves more predictions. Bounds of that weight:
COVERAGE_RANGE = (0.2, 3.0)


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _v_w(t: float) -> tuple[float, float]:
    cdf = _cdf(t)
    if cdf < 1e-12:
        v = -t
    else:
        v = _phi(t) / cdf
    return v, v * (v + t)


class HasTraits(Protocol):
    """What the model reads of a recipe. RecipeFeatures and the lighter Find rows both have it."""

    @property
    def family(self) -> str: ...
    @property
    def kind(self) -> str: ...
    @property
    def cuisine(self) -> str: ...
    @property
    def main_ingredient(self) -> str: ...


def traits(recipe: HasTraits) -> list[str]:
    return [
        "bias",
        f"family:{recipe.family}",
        f"kind:{recipe.family}/{recipe.kind}",
        f"cuisine:{recipe.cuisine}",
        f"main:{recipe.main_ingredient}",
    ]


def facet(trait: str) -> str:
    return trait.split(":", 1)[0]


@dataclass
class Model:
    mean: dict[str, float] = field(default_factory=dict)
    variance: dict[str, float] = field(default_factory=dict)
    # How many recipes a trait covers, relative to the average trait of its facet.
    coverage: dict[str, float] = field(default_factory=dict)

    def mu(self, trait: str) -> float:
        return self.mean.get(trait, 0.0)

    def var(self, trait: str) -> float:
        return self.variance.get(trait, PRIOR_VARIANCE[facet(trait)])

    def score(self, keys: list[str]) -> tuple[float, float]:
        """(mean, total variance) of the latent preference for a set of traits."""
        return sum(self.mu(k) for k in keys), BETA2 + sum(self.var(k) for k in keys)

    def probability(self, keys: list[str]) -> float:
        mean, total = self.score(keys)
        return _cdf(mean / math.sqrt(total))

    def posterior_variances(self, keys: list[str], liked: bool) -> dict[str, float]:
        mean, total = self.score(keys)
        y = 1.0 if liked else -1.0
        _, w = _v_w(y * mean / math.sqrt(total))
        return {k: self.var(k) * max(1e-6, 1 - self.var(k) / total * w) for k in keys}

    def family_probability(self, family: str) -> float:
        return self.probability(["bias", f"family:{family}"])

    def family_upper_probability(self, family: str) -> float:
        """Optimistic like probability of a family: its weight one standard deviation higher.

        Kind questions keep some weight while a family is still uncertain, so a few early
        dislikes do not hide a liked kind (for example cookies among disliked desserts).
        """
        key = f"family:{family}"
        mean, total = self.score(["bias", key])
        return _cdf((mean + math.sqrt(self.var(key))) / math.sqrt(total))

    def relevance(self, trait: str) -> float:
        kind = facet(trait)
        if kind == "kind":
            family = trait.split(":", 1)[1].split("/", 1)[0]
            return KIND_RELEVANCE * self.family_upper_probability(family)
        return FACET_RELEVANCE[kind]

    def information(self, keys: list[str]) -> tuple[float, str]:
        """Expected weighted entropy reduction of a swipe on these traits, and the trait it informs most."""
        p = self.probability(keys)
        after_like = self.posterior_variances(keys, True)
        after_dislike = self.posterior_variances(keys, False)
        total, best, best_value = 0.0, "", -1.0
        for k in keys:
            gain = p * 0.5 * math.log(self.var(k) / after_like[k]) + (1 - p) * 0.5 * math.log(
                self.var(k) / after_dislike[k]
            )
            value = self.relevance(k) * self.coverage.get(k, 1.0) * gain
            total += value
            if value > best_value and facet(k) != "bias":
                best, best_value = k, value
        return total, best


NEWTON_STEPS = 25
NEWTON_TOLERANCE = 1e-7


def _cholesky(matrix: list[list[float]]) -> list[list[float]]:
    n = len(matrix)
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            total = matrix[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = math.sqrt(max(total, 1e-12)) if i == j else total / lower[j][j]
    return lower


def _cholesky_solve(lower: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    y = [0.0] * n
    for i in range(n):
        y[i] = (b[i] - sum(lower[i][k] * y[k] for k in range(i))) / lower[i][i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (y[i] - sum(lower[k][i] * x[k] for k in range(i + 1, n))) / lower[i][i]
    return x


def build_model(
    recipes: Mapping[str, HasTraits], swipes: list[tuple[str, str]], ratings: dict[str, int] | None = None
) -> Model:
    """Laplace approximation of the posterior over trait weights, given the swipes and the ratings."""
    rows: list[tuple[list[int], float]] = []
    index: dict[str, int] = {}
    for recipe_id, choice in swipes:
        recipe = recipes.get(recipe_id)
        if recipe is None or choice == "skip":
            continue
        rows.append(([index.setdefault(k, len(index)) for k in traits(recipe)], 1.0 if choice == "like" else -1.0))
    rated = {
        index.setdefault(trait, len(index)): RATING_WEIGHTS[rating]
        for trait, rating in (ratings or {}).items()
        if rating in RATING_WEIGHTS and facet(trait) in PRIOR_VARIANCE
    }
    if not rows and not rated:
        return Model()

    names = list(index)
    prior = [PRIOR_VARIANCE[facet(k)] for k in names]
    scale = math.sqrt(BETA2)
    weights = [0.0] * len(names)

    def curvature(with_gradient: bool) -> tuple[list[list[float]], list[float]]:
        hessian = [[0.0] * len(names) for _ in names]
        gradient = [-weights[i] / prior[i] for i in range(len(names))]
        for i in range(len(names)):
            hessian[i][i] = 1 / prior[i]
        for i, target in rated.items():
            hessian[i][i] += 1 / RATING_VARIANCE
            gradient[i] -= (weights[i] - target) / RATING_VARIANCE
        for keys, y in rows:
            v, w = _v_w(y * sum(weights[k] for k in keys) / scale)
            for a in keys:
                if with_gradient:
                    gradient[a] += y * v / scale
                for b in keys:
                    hessian[a][b] += w / BETA2
        return hessian, gradient

    for _ in range(NEWTON_STEPS):
        hessian, gradient = curvature(with_gradient=True)
        step = _cholesky_solve(_cholesky(hessian), gradient)
        weights = [w + d for w, d in zip(weights, step, strict=True)]
        if max(abs(d) for d in step) < NEWTON_TOLERANCE:
            break

    lower = _cholesky(curvature(with_gradient=False)[0])
    variance = []
    for i in range(len(names)):
        unit = [0.0] * len(names)
        unit[i] = 1.0
        variance.append(max(_cholesky_solve(lower, unit)[i], 1e-6))
    return Model(mean=dict(zip(names, weights, strict=True)), variance=dict(zip(names, variance, strict=True)))


def trait_coverage(recipes: list[RecipeFeatures]) -> dict[str, float]:
    counts = Counter(k for r in recipes for k in traits(r))
    totals: Counter[str] = Counter()
    sizes: Counter[str] = Counter()
    for trait, n in counts.items():
        totals[facet(trait)] += n
        sizes[facet(trait)] += 1
    low, high = COVERAGE_RANGE
    return {trait: min(high, max(low, n / (totals[facet(trait)] / sizes[facet(trait)]))) for trait, n in counts.items()}


def trait_label(trait: str) -> tuple[str, str, str | None]:
    """(facet, value, parent) for display."""
    kind, value = trait.split(":", 1)
    if kind == "kind":
        parent, child = value.split("/", 1)
        return kind, child, parent
    return kind, value, None


def trait_key(facet_name: str, value: str, parent: str | None = None) -> str | None:
    """The model key of a displayed trait; None when it is not a trait of the model."""
    if facet_name == "kind":
        return f"kind:{parent}/{value}" if parent else None
    if facet_name in {"family", "cuisine", "main"}:
        return f"{facet_name}:{value}"
    return None


def _tiebreak(session_id: str, recipe_id: str) -> float:
    digest = hashlib.sha256(f"{session_id}:{recipe_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big") / 2**32


@dataclass
class Candidate:
    recipe: RecipeFeatures
    probability: float
    information: float
    learning: str
    craved: bool = False


@dataclass
class TraitState:
    facet: str
    value: str
    parent: str | None
    like_probability: float
    confidence: float
    swipes: int
    status: str
    rating: int | None = None


@dataclass
class DiscoverResult:
    model: Model
    candidates: list[Candidate]
    predictions: dict[str, tuple[float, float]]
    traits: list[TraitState]
    progress: float
    determined: bool
    recommendations: list[tuple[RecipeFeatures, float]]
    craved: set[str] = field(default_factory=set)
    # Traits that can be rated: (facet, value, parent, recipes).
    rateable: list[tuple[str, str, str | None, int]] = field(default_factory=list)


def evaluate(
    session_id: str,
    recipes: list[RecipeFeatures],
    swipes: list[tuple[str, str]],
    count: int = 3,
    craved: dict[str, int] | None = None,
    avoided: set[str] | None = None,
    ratings: dict[str, int] | None = None,
) -> DiscoverResult:
    """Model the cook's taste from the swipes and pick the next cards.

    `craved` maps recipe ids to how many of this week's stated cravings they match; those recipes come up
    more often as cards and rank higher as recommendations. Recipes in `avoided` (things to leave out this
    week) are never shown. `ratings` maps traits (as in `traits()`) to a rating from -2 to 2. The
    preference model uses the swipes and the ratings; cravings only change what is shown.
    """
    craved = craved or {}
    avoided = avoided or set()
    by_id = {r.recipe_id: r for r in recipes}
    ratings = ratings or {}
    model = build_model(by_id, swipes, ratings)
    model.coverage = trait_coverage(recipes)
    seen = {recipe_id for recipe_id, _ in swipes}
    recent = Counter(by_id[r].dish_key for r, _ in swipes[-RECENT_WINDOW:] if r in by_id)
    family_swipes = Counter(by_id[r].family for r, choice in swipes if r in by_id and choice != "skip")
    kind_swipes = Counter(
        f"{by_id[r].family}/{by_id[r].kind}" for r, choice in swipes if r in by_id and choice != "skip"
    )

    predictions: dict[str, tuple[float, float]] = {}
    candidates: list[Candidate] = []
    for recipe in recipes:
        keys = traits(recipe)
        probability = model.probability(keys)
        information, learning = model.information(keys)
        predictions[recipe.recipe_id] = (round(probability, 4), round(information, 5))
        if recipe.recipe_id in seen or recipe.recipe_id in avoided:
            continue
        score = information * (RECENT_PENALTY if recent.get(recipe.dish_key) else 1.0)
        score *= 1 + COVERAGE_BONUS / (1 + family_swipes.get(recipe.family, 0)) ** 2
        score *= 1 + KIND_BONUS / (1 + kind_swipes.get(f"{recipe.family}/{recipe.kind}", 0)) ** 2
        if recipe.labeled:
            score *= 1.05
        matches = min(craved.get(recipe.recipe_id, 0), CRAVING_MATCH_CAP)
        candidates.append(Candidate(recipe, probability, score, learning, matches > 0))

    def by_information(c: Candidate) -> tuple[float, float]:
        return (-round(c.information, 6), _tiebreak(session_id, c.recipe.recipe_id))

    def by_craving(c: Candidate) -> tuple[float, float]:
        bonus = 1 + CRAVING_CARD_BONUS * min(craved.get(c.recipe.recipe_id, 0), CRAVING_MATCH_CAP)
        return (-round(c.information * bonus, 6), _tiebreak(session_id, c.recipe.recipe_id))

    # Cravings lead the deck, but every EXPLORE_EVERY-th card is picked on information alone, so the
    # model still learns about the rest of the corpus while the cook works through what they crave.
    plain = sorted(candidates, key=by_information)
    steered = sorted(candidates, key=by_craving) if craved else plain
    picked: list[Candidate] = []
    dishes: set[str] = set()
    taken: set[str] = set()
    for slot in range(count):
        explore = bool(craved) and (len(swipes) + slot) % EXPLORE_EVERY == EXPLORE_EVERY - 1
        for c in plain if explore else steered:
            if c.recipe.recipe_id in taken or c.recipe.dish_key in dishes:
                continue
            picked.append(c)
            taken.add(c.recipe.recipe_id)
            dishes.add(c.recipe.dish_key)
            break

    shares = Counter(k for r in recipes for k in traits(r) if facet(k) != "bias")
    swiped = Counter(k for r, choice in swipes if r in by_id and choice != "skip" for k in traits(by_id[r]))
    trait_states: list[TraitState] = []
    facet_prior: defaultdict[str, float] = defaultdict(float)
    facet_now: defaultdict[str, float] = defaultdict(float)
    rateable: list[tuple[str, str, str | None, int]] = []
    for trait, n in shares.items():
        if n / max(len(recipes), 1) < MIN_FACET_SHARE:
            continue
        rateable.append((*trait_label(trait), n))
        prior = PRIOR_VARIANCE[facet(trait)]
        relevance = model.relevance(trait)
        weight = relevance * n / max(len(recipes), 1)
        facet_prior[facet(trait)] += weight * prior
        facet_now[facet(trait)] += weight * model.var(trait)
        if not swiped.get(trait) and trait not in ratings:
            continue
        name, value, parent = trait_label(trait)
        keys = ["bias", trait] if name != "kind" else ["bias", f"family:{parent}", trait]
        probability = model.probability(keys)
        confidence = max(0.0, 1 - model.var(trait) / prior)
        z = model.mu(trait) / math.sqrt(model.var(trait))
        status = "likes" if z >= DECIDED_Z else "dislikes" if z <= -DECIDED_Z else "learning"
        trait_states.append(
            TraitState(
                name,
                value,
                parent,
                round(probability, 4),
                round(confidence, 4),
                swiped[trait],
                status,
                ratings.get(trait),
            )
        )
    trait_states.sort(key=lambda t: (t.facet, -t.like_probability))
    active = {name: share for name, share in PROGRESS_WEIGHTS.items() if facet_prior[name]}
    progress = (
        sum(share * (1 - facet_now[name] / facet_prior[name]) for name, share in active.items()) / sum(active.values())
        if active
        else 0.0
    )

    def rank(recipe: RecipeFeatures) -> float:
        bonus = CRAVING_RANK_BONUS * min(craved.get(recipe.recipe_id, 0), CRAVING_MATCH_CAP)
        return predictions[recipe.recipe_id][0] + bonus

    ranked = sorted(
        ((r, rank(r)) for r in recipes if r.recipe_id not in seen and r.recipe_id not in avoided),
        key=lambda item: (-item[1], _tiebreak(session_id, item[0].recipe_id)),
    )
    recommendations: list[tuple[RecipeFeatures, float]] = []
    per_kind: Counter[str] = Counter()
    for recipe, ranking in ranked:
        key = f"{recipe.family}/{recipe.kind}"
        probability = predictions[recipe.recipe_id][0]
        if ranking < RECOMMEND_MIN:
            break
        if per_kind[key] >= PER_KIND:
            continue
        per_kind[key] += 1
        recommendations.append((recipe, probability))
        if len(recommendations) >= RECOMMENDATIONS:
            break
    return DiscoverResult(
        model=model,
        candidates=picked,
        predictions=predictions,
        traits=trait_states,
        progress=round(max(0.0, min(1.0, progress)), 4),
        determined=progress >= DETERMINED_PROGRESS and any(t.status == "likes" for t in trait_states),
        recommendations=recommendations,
        craved={recipe_id for recipe_id, n in craved.items() if n > 0},
        rateable=sorted(rateable, key=lambda t: (t[0], -t[3], t[1])),
    )


def predict(
    recipes: Mapping[str, HasTraits], swipes: list[tuple[str, str]], ratings: dict[str, int] | None = None
) -> dict[str, float]:
    """The like probability of each recipe, as `evaluate` gives it, without picking cards."""
    model = build_model(recipes, swipes, ratings)
    return {recipe_id: model.probability(traits(recipe)) for recipe_id, recipe in recipes.items()}


def prior_information(recipes: list[RecipeFeatures]) -> dict[str, float]:
    """Information a first swipe on each recipe gives, under the prior."""
    model = Model()
    return {r.recipe_id: round(model.information(traits(r))[0], 5) for r in recipes}
