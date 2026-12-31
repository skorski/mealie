"""
Pizza scoring, suggestions and wildcards (PRD sections 5.3 and 5.7).

The engine is pure Python and numpy. It knows nothing about the database: the pizza service loads
components, styles, food links and reference pizzas, builds one engine per group and keeps it until
the data changes. Text shown to people is not built here; reasons, tips and empty results carry a
code and the components involved, and the frontend turns them into sentences.
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import TypeVar
from uuid import UUID

import numpy as np

TASTES = ("salt", "sweet", "acid", "bitter", "umami", "fat", "heat")
JOBS = ("rich", "savory", "sharp", "sweet", "kick", "crunch")
TEXTURES = ("crisp", "creamy", "chewy", "juicy", "leafy")
SLOTS = ("sauce", "cheese", "topping", "finish")

LEVEL_VALUE = {3: 1.0, 2: 0.75, 1: 0.5}
UNLINKED_VALUE = 0.25
COOCCURRENCE_VALUE = 0.4
REFERENCE_FIT = 0.84
GARLIC_OIL = "garlic_oil"

FULL_SCORE_LIMIT = 200_000
"""Above this many candidates, only the best (style, sauce, cheese) trios are scored."""
SHORTLIST_TRIOS = 12
KEEP_BEST = 400
MAX_OPEN_TOPPINGS = 2
MIN_WILDCARD_JOBS = 4
MIN_NOVELTY = 0.5
DEFAULT_MELT = 2
"""How well a cheese melts when nobody said: 0 not at all, 3 fully."""
MIN_WILDCARD_MELT = 2
"""A wildcard's only cheese must melt into a real cheese layer; chèvre or feta alone never does."""
MAX_WILDCARD_SWEET = 6
"""Above this total sweetness a wildcard reads as dessert; the reviewers marked those down."""
ACCENT_MIN_GAIN = 1.0
"""An open accent cheese is offered only when it raises the score by this much and pairs well (level 2+) with
the main cheese or another part."""
ACCENT_MIN_LEVEL = 2
WILDCARD_WEIGHTS = {"affinity": 0.45, "melt": 0.25, "balance": 0.15, "texture": 0.1, "novelty": 0.05}
"""Fitted to a chef's grades of 1000 wildcards: how well the parts pair and how the cheese melts
matter most. The number of jobs and how many pairs reference pizzas share did not predict the grade."""

_S, _SW, _A, _B, _U, _F, _H = range(7)
_POPCOUNT = np.array([bin(i).count("1") for i in range(64)], dtype=np.int8)


@dataclass(frozen=True)
class EngineComponent:
    id: UUID
    key: str
    name: str
    slot: str
    food_id: UUID
    tastes: tuple[int, int, int, int, int, int, int]
    moisture: int = 0
    texture: str = "none"
    accent_only: bool = False
    melt: int = DEFAULT_MELT
    diet_flags: frozenset[str] = frozenset()


@dataclass(frozen=True)
class EngineStyle:
    id: UUID
    key: str
    name: str
    moisture_budget: int
    max_toppings: int
    preferred_sauces: frozenset[str] = frozenset()
    preferred_cheeses: frozenset[str] = frozenset()


@dataclass(frozen=True)
class FoodLink:
    """Everything known about one pair of foods. `level` and `is_clash` come from the user row when
    there is one, else from the curated row."""

    level: int | None = None
    is_clash: bool = False
    cooccurrence: bool = False
    reference: bool = False


@dataclass(frozen=True)
class EngineReference:
    recipe_id: UUID
    name: str
    slug: str
    component_ids: frozenset[UUID]


@dataclass(frozen=True)
class Reason:
    code: str
    component_ids: tuple[UUID, ...] = ()
    style_id: UUID | None = None
    slot: str | None = None
    taste: str | None = None


@dataclass
class Score:
    score: float | None
    affinity: float | None
    balance: float
    texture: float
    style_fit: float
    tastes: dict[str, int]
    rejected: Reason | None = None


@dataclass
class Suggestion:
    style_id: UUID
    sauce_id: UUID
    cheese_id: UUID | None
    topping_ids: list[UUID]
    finish_id: UUID | None
    score: float
    affinity: float
    balance: float
    texture: float
    style_fit: float
    tastes: dict[str, int]
    reasons: list[Reason]
    accent_id: UUID | None = None


@dataclass
class Wildcard(Suggestion):
    jobs: dict[str, list[UUID]] = field(default_factory=dict)
    new_pairs: list[tuple[UUID, UUID]] = field(default_factory=list)
    closest_reference_id: UUID | None = None


SuggestionT = TypeVar("SuggestionT", bound=Suggestion)


@dataclass
class Option:
    id: UUID
    label: str | None
    best_score: float | None
    blocked_reason: Reason | None = None
    excluded: bool = False


@dataclass
class Query:
    style_id: UUID | None = None
    sauce_id: UUID | None = None
    cheese_id: UUID | None = None
    no_cheese: bool = False
    accent_id: UUID | None = None
    """A second cheese, locked. It needs a main cheese."""
    no_accent: bool = False
    """Never add an accent cheese. Otherwise one is added to a pizza when it pairs well and lifts the score."""
    topping_ids: Sequence[UUID] = ()
    finish_id: UUID | None = None
    include_wildcards: bool = True
    use_cooccurrence: bool = True
    excluded_ids: frozenset[UUID] = frozenset()
    """Components the filters remove. They apply to open choices only; locked parts always stay."""
    visible_reference_ids: frozenset[UUID] | None = None
    """Reference recipes the person may see; None allows all. Only these are named as the closest pizza."""
    limit: int = 5


@dataclass
class Recommendation:
    builds: list[Suggestion]
    options: dict[str, list[Option]]
    wildcards: list[Wildcard]
    empty_reason: Reason | None
    candidates: int
    shortlisted: bool


class PizzaEngine:
    def __init__(
        self,
        components: Iterable[EngineComponent],
        styles: Iterable[EngineStyle],
        links: dict[tuple[UUID, UUID], FoodLink],
        references: Iterable[EngineReference] = (),
    ) -> None:
        self.components = sorted(components, key=lambda c: c.key)
        self.styles = sorted(styles, key=lambda s: s.key)
        self.references = sorted(references, key=lambda r: (r.name.lower(), str(r.recipe_id)))
        self.index = {c.id: i for i, c in enumerate(self.components)}
        self.style_index = {s.id: i for i, s in enumerate(self.styles)}
        self.keys = [c.key for c in self.components]
        n = len(self.components)
        self.n = n
        self.dummy = n

        self.slot_ids = {slot: [i for i, c in enumerate(self.components) if c.slot == slot] for slot in SLOTS}

        size = n + 1
        self.tastes: np.ndarray = np.zeros((size, 7), dtype=np.int32)
        self.moisture: np.ndarray = np.zeros(size, dtype=np.int32)
        self.texture_bits: np.ndarray = np.zeros(size, dtype=np.int64)
        self.job_bits: np.ndarray = np.zeros(size, dtype=np.int64)
        self.accent: np.ndarray = np.zeros(size, dtype=bool)
        self.melt: np.ndarray = np.zeros(size, dtype=np.int32)
        for i, c in enumerate(self.components):
            self.tastes[i] = c.tastes
            self.moisture[i] = c.moisture
            if c.texture in TEXTURES:
                self.texture_bits[i] = 1 << TEXTURES.index(c.texture)
            self.job_bits[i] = sum(1 << JOBS.index(j) for j in _jobs(c))
            self.accent[i] = c.accent_only
            self.melt[i] = c.melt
        foods = {f: k for k, f in enumerate(dict.fromkeys(c.food_id for c in self.components))}
        self.food: np.ndarray = np.array([foods[c.food_id] for c in self.components] + [-1], dtype=np.int64)
        self.garlic_oil = next((i for i, c in enumerate(self.components) if c.key == GARLIC_OIL), -1)

        self.level: np.ndarray = np.zeros((size, size), dtype=np.int8)
        self.clash: np.ndarray = np.zeros((size, size), dtype=bool)
        self.cooc: np.ndarray = np.zeros((size, size), dtype=bool)
        self.ref: np.ndarray = np.zeros((size, size), dtype=bool)
        for i, a in enumerate(self.components):
            for j in range(i + 1, n):
                b = self.components[j]
                if a.food_id == b.food_id:
                    continue
                link = links.get(_pair(a.food_id, b.food_id))
                if link is None:
                    continue
                for m, value in (
                    (self.clash, link.is_clash),
                    (self.cooc, link.cooccurrence),
                    (self.ref, link.reference),
                ):
                    m[i, j] = m[j, i] = value
                if link.level and not link.is_clash:
                    self.level[i, j] = self.level[j, i] = link.level

        linked = np.zeros((size, size))
        for level, level_value in LEVEL_VALUE.items():
            linked[self.level == level] = level_value
        self.link_value = {False: linked, True: np.where((linked == 0) & self.cooc, COOCCURRENCE_VALUE, linked)}
        real: np.ndarray = np.zeros((size, size), dtype=bool)
        real[:n, :n] = True
        np.fill_diagonal(real, False)
        self.pair_value = {
            use: np.where(real, np.where(lv > 0, lv, UNLINKED_VALUE), 0.0) for use, lv in self.link_value.items()
        }

        ns = len(self.styles)
        # one extra row stands for "no style": fixed fit and no limits, as for reference pizzas
        self.budget = np.array([s.moisture_budget for s in self.styles] + [1 << 30], dtype=np.int64)
        self.max_toppings = np.array([s.max_toppings for s in self.styles] + [1 << 30], dtype=np.int64)
        self.pref_sauce: np.ndarray = np.zeros((ns + 1, size), dtype=bool)
        self.pref_cheese: np.ndarray = np.zeros((ns + 1, size), dtype=bool)
        for si, s in enumerate(self.styles):
            for i, c in enumerate(self.components):
                self.pref_sauce[si, i] = c.key in s.preferred_sauces
                self.pref_cheese[si, i] = c.key in s.preferred_cheeses
        self.no_style = ns

        self.reference_sets = [
            frozenset(self.index[c] for c in r.component_ids if c in self.index) for r in self.references
        ]

    # ----------------------------------------------------------------- scoring

    def _batch(
        self, parts: np.ndarray, style: np.ndarray, use_cooc: bool, roles: Sequence[str] | None = None
    ) -> dict[str, np.ndarray]:
        """Scores many pizzas at once. By default the columns of `parts` are sauce, cheese,
        toppings..., finish; `roles` names the slot of each column for other layouts. Column 0 is
        the main sauce and column 1 the main cheese. Absent parts hold the dummy index."""
        rows, cols = parts.shape
        if roles is None:
            roles = ["sauce", "cheese", *["topping"] * (cols - 3), "finish"]
        pv = self.pair_value[use_cooc]
        lv = self.link_value[use_cooc]
        present = parts != self.dummy

        total = np.zeros(rows)
        count = np.zeros(rows, dtype=np.int32)
        clash = np.zeros(rows, dtype=bool)
        best = np.zeros((rows, cols))
        for i, j in itertools.combinations(range(cols), 2):
            a, b = parts[:, i], parts[:, j]
            total += pv[a, b]
            count += present[:, i] & present[:, j]
            clash |= self.clash[a, b]
            link = lv[a, b]
            np.maximum(best[:, i], link, out=best[:, i])
            np.maximum(best[:, j], link, out=best[:, j])
        weakest = np.full(rows, np.inf)
        for c in range(cols):
            np.minimum(weakest, np.where(present[:, c], best[:, c], np.inf), out=weakest)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = total / count
        affinity = 0.7 * mean + 0.3 * weakest

        t = self.tastes[parts[:, 0]].copy()
        tex_bits = self.texture_bits[parts[:, 0]].copy()
        for c in range(1, cols):
            t += self.tastes[parts[:, c]]
            tex_bits |= self.texture_bits[parts[:, c]]
        balance = _balance(t)
        texture = np.minimum(1.0, _POPCOUNT[tex_bits] / 3)

        cheese = parts[:, 1]
        sauce = parts[:, 0]
        fit = 0.6 * np.where(self.pref_cheese[style, cheese], 1.0, 0.6) + 0.4 * np.where(
            self.pref_sauce[style, sauce], 1.0, 0.6
        )
        fit = np.where(style == self.no_style, REFERENCE_FIT, fit)

        wet = np.zeros(rows, dtype=np.int64)
        toppings = np.zeros(rows, dtype=np.int64)
        accent_only = cheese != self.dummy
        for c, role in enumerate(roles):
            if role != "finish":
                wet += self.moisture[parts[:, c]]
            if role == "topping":
                toppings += present[:, c]
            if role == "cheese":
                accent_only &= ~present[:, c] | self.accent[parts[:, c]]
        too_wet = wet > self.budget[style]
        too_many = toppings > self.max_toppings[style]
        # a partial pizza with no sauce yet may still get garlic oil
        sauced = np.zeros(rows, dtype=bool)
        garlic = np.zeros(rows, dtype=bool)
        for c, role in enumerate(roles):
            if role == "sauce":
                sauced |= present[:, c]
                garlic |= parts[:, c] == self.garlic_oil
        accent = accent_only & sauced & ~garlic
        valid = ~clash & ~too_wet & ~too_many & ~accent

        score = 100 * (0.5 * affinity + 0.25 * balance + 0.1 * texture + 0.15 * fit)
        return {
            "score": score,
            "affinity": affinity,
            "balance": balance,
            "texture": texture,
            "fit": fit,
            "tastes": t,
            "valid": valid,
            "clash": clash,
            "too_wet": too_wet,
            "too_many": too_many,
            "accent": accent,
            "wet": wet,
            "tex_bits": tex_bits,
        }

    def score(
        self,
        style_id: UUID | None,
        sauce_id: UUID | None = None,
        cheese_id: UUID | None = None,
        topping_ids: Sequence[UUID] = (),
        finish_id: UUID | None = None,
        use_cooccurrence: bool = True,
        accent_id: UUID | None = None,
    ) -> Score:
        """Scores one pizza with at most one sauce, cheese, accent cheese and finish. See `score_parts`."""
        for component_id, slot in (
            (sauce_id, "sauce"),
            (cheese_id, "cheese"),
            (accent_id, "cheese"),
            (finish_id, "finish"),
        ):
            self._idx(component_id, slot)
        for t in topping_ids:
            self._idx(t, "topping")
        parts = [p for p in (sauce_id, cheese_id, accent_id, *topping_ids, finish_id) if p is not None]
        return self.score_parts(style_id, parts, use_cooccurrence)

    def score_parts(self, style_id: UUID | None, part_ids: Sequence[UUID], use_cooccurrence: bool = True) -> Score:
        """Scores one full or partial pizza with any number of parts in each slot, such as a real pizza
        with two finishes. The first sauce and the first cheese count for the style fit. Without a style
        it uses the fixed reference fit and no style limits. With fewer than two parts there are no
        pairs, so there is no score."""
        style = self.style_index[style_id] if style_id else self.no_style
        idx = [self.index[p] for p in part_ids]
        if len(set(idx)) != len(idx):
            raise ValueError("A part is listed twice")
        by_slot = {slot: [i for i in idx if self.components[i].slot == slot] for slot in SLOTS}
        sauces = by_slot["sauce"] or [self.dummy]
        cheeses = by_slot["cheese"] or [self.dummy]
        finishes = by_slot["finish"] or [self.dummy]
        cols = [sauces[0], cheeses[0], *sauces[1:], *cheeses[1:], *by_slot["topping"], *finishes]
        roles = [
            "sauce",
            "cheese",
            *["sauce"] * (len(sauces) - 1),
            *["cheese"] * (len(cheeses) - 1),
            *["topping"] * len(by_slot["topping"]),
            *["finish"] * len(finishes),
        ]
        row = np.array([cols], dtype=np.int64)
        r = self._batch(row, np.array([style]), use_cooccurrence, roles)
        tastes = {k: int(v) for k, v in zip(TASTES, r["tastes"][0], strict=True)}
        rejected = self._rejection(r, 0, row[0], style, roles)
        enough = len(idx) >= 2
        return Score(
            score=round(float(r["score"][0]), 1) if enough and rejected is None else None,
            affinity=float(r["affinity"][0]) if enough else None,
            balance=float(r["balance"][0]),
            texture=float(r["texture"][0]),
            style_fit=float(r["fit"][0]),
            tastes=tastes,
            rejected=rejected,
        )

    def _rejection(
        self, r: dict[str, np.ndarray], i: int, row: np.ndarray, style: int, roles: Sequence[str]
    ) -> Reason | None:
        parts = [int(p) for p in row if p != self.dummy]
        style_id = self.styles[style].id if style != self.no_style else None
        if r["clash"][i]:
            a, b = next((a, b) for a, b in itertools.combinations(parts, 2) if self.clash[a, b])
            return Reason("clash", self._ids([a, b]))
        if r["accent"][i]:
            return Reason("accent-only", self._ids([int(row[1])]))
        if r["too_wet"][i]:
            wet = [
                int(p)
                for p, role in zip(row, roles, strict=True)
                if role != "finish" and p != self.dummy and self.moisture[p] > 0
            ]
            return Reason("too-wet", self._ids(wet), style_id=style_id)
        if r["too_many"][i]:
            return Reason("too-many-toppings", style_id=style_id)
        return None

    def _idx(self, component_id: UUID | None, slot: str) -> int:
        if component_id is None:
            return self.dummy
        i = self.index.get(component_id)
        if i is None:
            raise KeyError(component_id)
        if self.components[i].slot != slot:
            raise ValueError(f"{self.components[i].name} is not a {slot}")
        return i

    def _ids(self, idx: Iterable[int]) -> tuple[UUID, ...]:
        return tuple(self.components[i].id for i in idx)

    # ------------------------------------------------------------ recommend

    def recommend(self, q: Query) -> Recommendation:
        locked_style = self.style_index[q.style_id] if q.style_id else None
        sauce = self._idx(q.sauce_id, "sauce") if q.sauce_id else None
        cheese = self._idx(q.cheese_id, "cheese") if q.cheese_id else None
        if q.no_cheese:
            cheese = self.dummy
        accent = self._idx(q.accent_id, "cheese") if q.accent_id and not q.no_cheese else None
        locked_tops = sorted({self._idx(t, "topping") for t in q.topping_ids}, key=lambda i: self.keys[i])
        finish = self._idx(q.finish_id, "finish") if q.finish_id else None
        excluded = {self.index[c] for c in q.excluded_ids if c in self.index}
        locked = [p for p in (sauce, cheese, accent, *locked_tops, finish) if p is not None and p != self.dummy]
        if accent is not None:
            # the accent cheese's own food is not used again, so ricotta cream is no sauce under ricotta
            excluded |= {i for i in range(self.n) if self.food[i] == self.food[accent] and i != accent}
            if cheese == accent:
                accent = None

        def pool(slot: str, lock: int | None) -> list[int]:
            if lock is not None:
                return [lock]
            return [i for i in self.slot_ids[slot] if i not in excluded and i != accent]

        styles = [locked_style] if locked_style is not None else list(range(len(self.styles)))
        sauces, cheeses, finishes = pool("sauce", sauce), pool("cheese", cheese), pool("finish", finish)
        open_tops = [i for i in self.slot_ids["topping"] if i not in excluded and i not in locked_tops]
        topsets = [tuple(locked_tops)]
        for k in range(1, max(0, MAX_OPEN_TOPPINGS - len(locked_tops)) + 1):
            for extra in itertools.combinations(open_tops, k):
                topsets.append(tuple(sorted((*locked_tops, *extra), key=lambda i: self.keys[i])))
        width = max(MAX_OPEN_TOPPINGS, len(locked_tops))
        ts: np.ndarray = np.full((len(topsets), width), self.dummy, dtype=np.int64)
        for row_no, t in enumerate(topsets):
            ts[row_no, : len(t)] = t

        trios = [(s, a, c) for s in styles for a in sauces for c in cheeses]
        candidates = len(trios) * len(topsets) * len(finishes)
        shortlisted = candidates > FULL_SCORE_LIMIT
        if shortlisted:
            trios = self._shortlist(trios, [*locked_tops, *([finish] if finish is not None else [])], cheese is None, q)

        options_slots = {
            "style": locked_style is None,
            "sauce": sauce is None,
            "cheese": cheese is None,
            "topping": True,
            "finish": finish is None,
            "accent": accent is None and not q.no_accent and cheese != self.dummy,
        }
        empty = self._locked_conflict(locked, cheese, sauce, locked_tops, styles)
        if empty is None:
            for slot, items in (("sauce", sauces), ("cheese", cheeses), ("finish", finishes)):
                if not items:
                    empty = Reason("filtered-out", slot=slot)
                    break
            if empty is None and not styles:
                empty = Reason("filtered-out", slot="style")

        builds: list[Suggestion] = []
        best_by: dict[str, dict[int, float]] = {slot: {} for slot in options_slots}
        if empty is None and trios:
            parts, style_of = self._grid(trios, ts, finishes)
            scored, roles = self._with_accent(parts, accent)
            r = self._batch(scored, style_of, q.use_cooccurrence, roles)
            valid = r["valid"]
            if not valid.any():
                empty = self._why_none(r)
            else:
                self._collect_best(best_by, parts, style_of, r)
                chosen = self._pick(parts, style_of, r, q.limit, 0.65, 0.35, with_style=True)
                builds = [self._suggestion(parts[i], int(style_of[i]), r, i, set(locked), accent) for i in chosen]
                if options_slots["accent"]:
                    best_by["accent"] = self._accent_scores(parts[chosen[0]], int(style_of[chosen[0]]), q)
                    builds = [self._open_accent(b, excluded, q) for b in builds]

        options = self._options(options_slots, best_by, locked, sauce, excluded)

        wildcards: list[Wildcard] = []
        if q.include_wildcards and empty is None and builds:
            shown = {frozenset([b.sauce_id, b.cheese_id, *b.topping_ids, b.finish_id]) - {None} for b in builds}
            wildcards = self._wildcards(
                locked_style, sauces, cheeses, open_tops, locked_tops, finishes, shown, set(locked), q, accent
            )
            if options_slots["accent"]:
                wildcards = [self._open_accent(w, excluded, q, wildcard=True) for w in wildcards]

        return Recommendation(builds, options, wildcards, empty, candidates, shortlisted)

    # ---------------------------------------------------------------- accent

    def _with_accent(self, parts: np.ndarray, accent: int | None) -> tuple[np.ndarray, Sequence[str] | None]:
        """The rows and roles to score: a locked accent cheese is one more cheese column at the end."""
        if accent is None:
            return parts, None
        cols = parts.shape[1]
        roles = ["sauce", "cheese", *["topping"] * (cols - 3), "finish", "cheese"]
        return np.column_stack([parts, np.full(len(parts), accent, dtype=np.int64)]), roles

    def _accent_candidates(self, row: list[int], excluded: set[int]) -> list[int]:
        """Cheeses that may join these parts as the accent: not a food already on the pizza, no clash."""
        foods = {int(self.food[p]) for p in row}
        return [
            c
            for c in self.slot_ids["cheese"]
            if c not in excluded and int(self.food[c]) not in foods and not any(self.clash[c, p] for p in row)
        ]

    def _accent_batch(self, row: list[int], style: int, candidates: list[int], q: Query) -> dict[str, np.ndarray]:
        cols = len(row)
        rows = np.array([[*row, c] for c in candidates], dtype=np.int64)
        roles = ["sauce", "cheese", *["topping"] * (cols - 3), "finish", "cheese"]
        return self._batch(rows, np.full(len(rows), style), q.use_cooccurrence, roles)

    def _accent_scores(self, row: np.ndarray, style: int, q: Query) -> dict[int, float]:
        """Each cheese's score as the accent on the best pizza, for the accent column."""
        parts = [int(p) for p in row]
        real = [p for p in parts if p != self.dummy]
        candidates = self._accent_candidates(real, set())
        if not candidates:
            return {}
        r = self._accent_batch(parts, style, candidates, q)
        return {c: float(r["score"][k]) for k, c in enumerate(candidates) if r["valid"][k]}

    def _open_accent(self, s: SuggestionT, excluded: set[int], q: Query, wildcard: bool = False) -> SuggestionT:
        """Add the accent cheese that lifts this pizza most, if one pairs well and lifts it enough."""
        if s.cheese_id is None or s.accent_id is not None:
            return s
        idx = self.index
        row = [
            idx[s.sauce_id],
            idx[s.cheese_id],
            *(idx[t] for t in s.topping_ids),
            *([self.dummy] * (max(MAX_OPEN_TOPPINGS, len(s.topping_ids)) - len(s.topping_ids))),
            idx[s.finish_id] if s.finish_id else self.dummy,
        ]
        real = [p for p in row if p != self.dummy]
        candidates = [
            c
            for c in self._accent_candidates(real, excluded)
            if max(int(self.level[c, p]) for p in real) >= ACCENT_MIN_LEVEL
        ]
        if wildcard:
            sweet = int(self.tastes[real, _SW].sum())
            candidates = [c for c in candidates if sweet + int(self.tastes[c, _SW]) <= MAX_WILDCARD_SWEET]
        if not candidates:
            return s
        style = self.style_index[s.style_id]
        r = self._accent_batch(row, style, candidates, q)
        base = s.score
        if wildcard:
            gains = []
            for k, c in enumerate(candidates):
                value, why = self.wildcard_check([*self._ids(real), self.components[c].id])
                gains.append(value - base if value is not None and r["valid"][k] else -np.inf)
            gain = np.array(gains)
        else:
            gain = np.where(r["valid"], r["score"] - base, -np.inf)
        k = int(np.argmax(gain))
        if gain[k] < ACCENT_MIN_GAIN:
            return s
        c = candidates[k]
        out = copy.copy(s)
        out.accent_id = self.components[c].id
        if wildcard:
            out.score = round(base + float(gain[k]), 1)
        else:
            out.score = round(float(r["score"][k]), 1)
            out.affinity = float(r["affinity"][k])
            out.balance = float(r["balance"][k])
            out.texture = float(r["texture"][k])
        out.tastes = {t: int(v) for t, v in zip(TASTES, r["tastes"][k], strict=True)}
        return out

    def _shortlist(
        self, trios: list[tuple[int, int, int]], fixed: list[int], cheese_open: bool, q: Query
    ) -> list[tuple[int, int, int]]:
        pv = self.pair_value[q.use_cooccurrence]
        ranked = []
        for s, a, c in trios:
            if cheese_open and c != self.dummy and self.accent[c]:
                continue
            group = [p for p in (a, c, *fixed) if p != self.dummy]
            pairs = list(itertools.combinations(group, 2))
            if any(self.clash[x, y] for x, y in pairs):
                continue
            mean = sum(pv[x, y] for x, y in pairs) / len(pairs) if pairs else 0.0
            fit = 0.6 * (1.0 if self.pref_cheese[s, c] else 0.6) + 0.4 * (1.0 if self.pref_sauce[s, a] else 0.6)
            value = 0.7 * mean + 0.3 * fit
            ranked.append((-round(value, 9), self.styles[s].key, self.keys[a], self._key(c), (s, a, c)))
        ranked.sort()
        return [t[-1] for t in ranked[:SHORTLIST_TRIOS]]

    def _grid(
        self, trios: list[tuple[int, int, int]], ts: np.ndarray, finishes: list[int]
    ) -> tuple[np.ndarray, np.ndarray]:
        tri = np.array(trios, dtype=np.int64)
        fin = np.array(finishes, dtype=np.int64)
        nt, nf = len(ts), len(fin)
        per = nt * nf
        r_idx: np.ndarray = np.repeat(np.arange(len(tri)), per)
        t_idx = np.tile(np.repeat(np.arange(nt), nf), len(tri))
        f_idx = np.tile(np.arange(nf), len(tri) * nt)
        parts = np.column_stack([tri[r_idx, 1], tri[r_idx, 2], ts[t_idx], fin[f_idx]])
        return parts, tri[r_idx, 0]

    def _key(self, i: int) -> str:
        return "" if i == self.dummy else self.keys[i]

    def _sort_key(self, row: np.ndarray, style: int | None) -> tuple:
        names = tuple(self.keys[int(p)] for p in row if p != self.dummy)
        return (self.styles[style].key if style is not None else "", names)

    def _top(self, score: np.ndarray, valid: np.ndarray, keep: int) -> np.ndarray:
        idx = np.flatnonzero(valid)
        if len(idx) <= keep:
            return idx
        rounded = np.round(score[idx], 9)
        cut = np.partition(rounded, len(rounded) - keep)[len(rounded) - keep]
        return idx[rounded >= cut]

    def _pick(
        self,
        parts: np.ndarray,
        style_of: np.ndarray | None,
        r: dict[str, np.ndarray],
        limit: int,
        w_score: float,
        w_overlap: float,
        with_style: bool,
        tie: np.ndarray | None = None,
        valid: np.ndarray | None = None,
        score: np.ndarray | None = None,
    ) -> list[int]:
        score = r["score"] if score is None else score
        valid = r["valid"] if valid is None else valid
        top = self._top(score, valid, KEEP_BEST)

        def order(i: int) -> tuple:
            style = int(style_of[i]) if style_of is not None else None
            extra = (-round(float(tie[i]), 9),) if tie is not None else ()
            return (-round(float(score[i]), 9), *extra, *self._sort_key(parts[i], style))

        ranked = sorted((int(i) for i in top), key=order)[:KEEP_BEST]
        sets = {}
        for i in ranked:
            s = {int(p) for p in parts[i] if p != self.dummy}
            if with_style and style_of is not None:
                s.add(-1 - int(style_of[i]))
            sets[i] = s
        chosen: list[int] = []
        for _ in range(min(limit, len(ranked))):
            if not chosen:
                chosen.append(ranked[0])
                continue
            best, best_value = None, None
            for i in ranked:
                if i in chosen:
                    continue
                overlap = max(len(sets[i] & sets[c]) / len(sets[i] | sets[c]) for c in chosen)
                value = w_score * float(score[i]) / 100 - w_overlap * overlap
                if best_value is None or value > best_value:
                    best, best_value = i, value
            if best is None:
                break
            chosen.append(best)
        return chosen

    def _collect_best(
        self, best_by: dict[str, dict[int, float]], parts: np.ndarray, style_of: np.ndarray, r: dict
    ) -> None:
        valid = r["valid"]
        score = np.where(valid, r["score"], -1.0)
        size = self.n + 1

        def best_of(index: np.ndarray, length: int) -> np.ndarray:
            out = np.full(length, -1.0)
            np.maximum.at(out, index, score)
            return out

        cols = {
            "sauce": [0],
            "cheese": [1],
            "topping": list(range(2, parts.shape[1] - 1)),
            "finish": [parts.shape[1] - 1],
        }
        for slot, cs in cols.items():
            out = np.full(size, -1.0)
            for c in cs:
                np.maximum(out, best_of(parts[:, c], size), out=out)
            best_by[slot] = {i: float(v) for i, v in enumerate(out[: self.n]) if v >= 0}
        sb = best_of(style_of, len(self.styles) + 1)
        best_by["style"] = {i: float(v) for i, v in enumerate(sb[: len(self.styles)]) if v >= 0}

    def _options(
        self,
        open_slots: dict[str, bool],
        best_by: dict[str, dict[int, float]],
        locked: list[int],
        sauce: int | None,
        excluded: set[int],
    ) -> dict[str, list[Option]]:
        out: dict[str, list[Option]] = {}
        if open_slots["style"]:
            items = []
            for i, s in enumerate(self.styles):
                best = best_by["style"].get(i)
                items.append(Option(s.id, None, round(best, 1) if best is not None else None))
            out["style"] = _sorted_options(items, {s.id: s.key for s in self.styles})
        names = {c.id: c.key for c in self.components}
        for slot in ("sauce", "cheese", "topping", "finish", "accent"):
            if not open_slots[slot]:
                continue
            items = []
            for i in self.slot_ids["cheese" if slot == "accent" else slot]:
                if i in locked:
                    continue
                label, blocked = self._label(i, locked)
                best = best_by.get(slot, {}).get(i)
                if blocked is None and slot == "cheese" and self.accent[i] and sauce is not None:
                    if sauce != self.garlic_oil:
                        blocked = Reason("accent-only", self._ids([i]))
                items.append(
                    Option(
                        self.components[i].id,
                        label,
                        round(best, 1) if best is not None else None,
                        blocked,
                        i in excluded,
                    )
                )
            out[slot] = _sorted_options(items, names)
        return out

    def _label(self, i: int, locked: list[int]) -> tuple[str | None, Reason | None]:
        others = [p for p in locked if p != i]
        if not others:
            return None, None
        for p in others:
            if self.clash[i, p]:
                return "clash", Reason("clash", self._ids([i, p]))
        level = max(int(self.level[i, p]) for p in others)
        if level == 3:
            return "classic", None
        if level > 0 or any(self.cooc[i, p] for p in others):
            return "works", None
        return "untested", None

    def _locked_conflict(
        self, locked: list[int], cheese: int | None, sauce: int | None, locked_tops: list[int], styles: list[int]
    ) -> Reason | None:
        for a, b in itertools.combinations(locked, 2):
            if self.clash[a, b]:
                return Reason("clash", self._ids([a, b]))
        if cheese is not None and cheese != self.dummy and self.accent[cheese]:
            if sauce is not None and sauce != self.garlic_oil:
                return Reason("accent-only", self._ids([cheese]))
            if sauce is None and self.garlic_oil < 0:
                return Reason("accent-only", self._ids([cheese]))
        if not styles:
            return None
        wet_parts = [p for p in locked if self.components[p].slot != "finish"]
        wet = sum(int(self.moisture[p]) for p in wet_parts)
        if all(wet > self.budget[s] for s in styles):
            style_id = self.styles[styles[0]].id if len(styles) == 1 else None
            return Reason("too-wet", self._ids([p for p in wet_parts if self.moisture[p] > 0]), style_id=style_id)
        if all(len(locked_tops) > self.max_toppings[s] for s in styles):
            style_id = self.styles[styles[0]].id if len(styles) == 1 else None
            return Reason("too-many-toppings", self._ids(locked_tops), style_id=style_id)
        return None

    def _why_none(self, r: dict[str, np.ndarray]) -> Reason:
        counts = {
            "clash": int(r["clash"].sum()),
            "too-wet": int(r["too_wet"].sum()),
            "too-many-toppings": int(r["too_many"].sum()),
            "accent-only": int(r["accent"].sum()),
        }
        return Reason(max(counts, key=lambda k: counts[k]))

    def _suggestion(
        self, row: np.ndarray, style: int, r: dict, i: int, locked: set[int], accent: int | None = None
    ) -> Suggestion:
        cheese = int(row[1])
        finish = int(row[-1])
        toppings = [int(p) for p in row[2:-1] if p != self.dummy]
        parts = [int(p) for p in row if p != self.dummy] + ([accent] if accent is not None else [])
        return Suggestion(
            style_id=self.styles[style].id,
            sauce_id=self.components[int(row[0])].id,
            cheese_id=self.components[cheese].id if cheese != self.dummy else None,
            topping_ids=[self.components[t].id for t in toppings],
            finish_id=self.components[finish].id if finish != self.dummy else None,
            score=round(float(r["score"][i]), 1),
            affinity=float(r["affinity"][i]),
            balance=float(r["balance"][i]),
            texture=float(r["texture"][i]),
            style_fit=float(r["fit"][i]),
            tastes={k: int(v) for k, v in zip(TASTES, r["tastes"][i], strict=True)},
            reasons=self.reasons(parts, locked, style),
            accent_id=self.components[accent].id if accent is not None else None,
        )

    # -------------------------------------------------------------- reasons

    def reasons(self, parts: list[int], locked: set[int], style: int | None = None) -> list[Reason]:
        """Up to two short explanations: the strongest pair, then what keeps the pizza in balance."""
        out: list[Reason] = []
        pair = self._best_pair(parts, locked)
        if pair is not None:
            out.append(pair)
        balance = self._balance_reason(parts, style)
        if balance is not None:
            out.append(balance)
        return out[:2]

    def _best_pair(self, parts: list[int], locked: set[int]) -> Reason | None:
        open_parts = [p for p in parts if p not in locked] or parts
        best = None
        for p in open_parts:
            for q in parts:
                if q == p:
                    continue
                level = int(self.level[p, q])
                value = LEVEL_VALUE.get(level, COOCCURRENCE_VALUE if self.cooc[p, q] else 0.0)
                if value == 0:
                    continue
                rank = (-value, 0 if q in locked else 1, self.keys[p], self.keys[q])
                if best is None or rank < best[0]:
                    best = (rank, p, q, level)
        if best is None:
            return None
        _, p, q, level = best
        code = {3: "classic-partner", 2: "good-partner", 1: "works-with"}.get(level, "seen-together")
        return Reason(code, self._ids([p, q]))

    def _balance_reason(self, parts: list[int], style: int | None) -> Reason | None:
        t = self.tastes[parts].sum(axis=0)
        sweet = [p for p in parts if self.tastes[p, _SW] >= 2]
        hot = [p for p in parts if self.tastes[p, _H] >= 2]
        cutters = [p for p in parts if self.tastes[p, _A] >= 2 or self.tastes[p, _H] >= 2 or self.tastes[p, _B] >= 2]
        rich = t[_F] >= 3 or t[_S] >= 5
        if rich and sweet and hot:
            return Reason("sweet-heat-balance", self._ids(_unique(sweet[:1] + hot[:1])))
        if rich and cutters:
            return Reason("cuts-richness", self._ids(cutters[:2]))
        crisp = [p for p in parts if self.components[p].texture == "crisp"]
        textures = {self.components[p].texture for p in parts} - {"none"}
        if crisp and len(textures) >= 3:
            return Reason("texture-contrast", self._ids(crisp[:1]))
        if style is not None and style != self.no_style:
            s = self.styles[style]
            if any(self.keys[p] in s.preferred_sauces for p in parts) and any(
                self.keys[p] in s.preferred_cheeses for p in parts
            ):
                return Reason("style-classic", style_id=s.id)
        return None

    def tip(
        self,
        style_id: UUID | None,
        part_ids: Sequence[UUID],
        excluded_ids: Iterable[UUID] = (),
        use_cooccurrence: bool = True,
    ) -> Reason | None:
        """One tip for the balance panel when something is off, with up to two components to try."""
        parts = [self.index[p] for p in part_ids if p in self.index]
        if not parts:
            return None
        excluded = {self.index[c] for c in excluded_ids if c in self.index}
        t = self.tastes[parts].sum(axis=0)
        cut = t[_A] + 0.75 * t[_B] + 0.5 * t[_H]
        style = self.style_index.get(style_id) if style_id else None
        max_tops = self.styles[style].max_toppings if style is not None else 3
        n_tops = sum(1 for p in parts if self.components[p].slot == "topping")
        slots = set()
        if n_tops < max_tops:
            slots.add("topping")
        if not any(self.components[p].slot == "finish" for p in parts):
            slots.add("finish")

        def suggest(test) -> tuple[UUID, ...]:
            pv = self.pair_value[use_cooccurrence]
            ranked = []
            for slot in sorted(slots):
                for i in self.slot_ids[slot]:
                    if i in parts or i in excluded or not test(i) or any(self.clash[i, p] for p in parts):
                        continue
                    mean = sum(pv[i, p] for p in parts) / len(parts)
                    ranked.append((-mean, self.keys[i], i))
            ranked.sort()
            return self._ids([i for *_, i in ranked[:2]])

        if t[_F] - 2.5 * cut - 1 > 0:
            return Reason(
                "needs-cut",
                suggest(lambda i: self.tastes[i, _A] >= 2 or self.tastes[i, _H] >= 2 or self.tastes[i, _B] >= 2),
            )
        if t[_S] > 7:
            salty = sorted(
                (p for p in parts if self.tastes[p, _S] >= 2), key=lambda p: (-self.tastes[p, _S], self.keys[p])
            )
            return Reason("too-salty", self._ids(salty[:2]))
        if t[_SW] > 6:
            return Reason("too-sweet", suggest(lambda i: self.tastes[i, _A] >= 2 or self.tastes[i, _H] >= 2))
        for k, name in ((_S, "salt"), (_SW, "sweet"), (_A, "acid"), (_U, "umami"), (_F, "fat")):
            if t[k] < 1:
                return Reason("missing-taste", suggest(lambda i, k=k: self.tastes[i, k] >= 2), taste=name)
        if t[_H] + t[_B] < 1:
            return Reason("add-accent", suggest(lambda i: self.tastes[i, _H] >= 2 or self.tastes[i, _B] >= 2))
        return None

    # ------------------------------------------------------------ wildcards

    def wildcard_check(self, part_ids: Sequence[UUID], style_id: UUID | None = None) -> tuple[float | None, str]:
        """Checks any list of parts against the wildcard rules. Returns the score, or None with the rule
        that failed: clash, melt, same-food, too-sweet, too-wet, familiar, jobs or foothold."""
        parts = [self.index[p] for p in part_ids]
        pairs = list(itertools.combinations(parts, 2))
        if any(self.clash[a, b] for a, b in pairs):
            return None, "clash"
        cheeses = [p for p in parts if self.components[p].slot == "cheese" and not self.accent[p]]
        if not cheeses or max(int(self.melt[c]) for c in cheeses) < MIN_WILDCARD_MELT:
            return None, "melt"
        if len({int(self.food[p]) for p in parts}) < len(parts):
            return None, "same-food"
        if int(self.tastes[parts, _SW].sum()) > MAX_WILDCARD_SWEET:
            return None, "too-sweet"
        if style_id is not None:
            style = self.styles[self.style_index[style_id]]
            wet = sum(int(self.moisture[p]) for p in parts if self.components[p].slot != "finish")
            if wet > style.moisture_budget:
                return None, "too-wet"
        novelty = sum(1 for a, b in pairs if self.level[a, b] == 0) / len(pairs)
        if novelty < MIN_NOVELTY:
            return None, "familiar"
        jobs = int(np.bitwise_or.reduce(self.job_bits[parts]))
        if _POPCOUNT[jobs] < MIN_WILDCARD_JOBS:
            return None, "jobs"
        if not any(self.level[a, b] >= 2 or self.ref[a, b] for a, b in pairs):
            return None, "foothold"
        pv, lv = self.pair_value[True], self.link_value[True]
        mean = sum(float(pv[a, b]) for a, b in pairs) / len(pairs)
        weakest = min(max(float(lv[a, b]) for b in parts if b != a) for a in parts)
        t = self.tastes[parts].sum(axis=0)[None, :]
        tex_bits = int(np.bitwise_or.reduce(self.texture_bits[parts]))
        value = _wildcard_value(
            np.array([0.7 * mean + 0.3 * weakest]),
            np.array([max(int(self.melt[c]) for c in cheeses)]),
            _balance(t),
            np.array([min(1.0, _POPCOUNT[tex_bits] / 3)]),
            np.array([novelty]),
        )
        return round(float(value[0]), 1), "ok"

    def _wildcards(
        self,
        locked_style: int | None,
        sauces: list[int],
        cheeses: list[int],
        open_tops: list[int],
        locked_tops: list[int],
        finishes: list[int],
        shown: set[frozenset],
        locked: set[int],
        q: Query,
        accent: int | None = None,
    ) -> list[Wildcard]:
        if len(locked_tops) > 2:
            return []
        cheeses = [c for c in cheeses if c != self.dummy and not self.accent[c] and self.melt[c] >= MIN_WILDCARD_MELT]
        if not cheeses or not sauces or not finishes:
            return []
        need = 2 - len(locked_tops)
        topsets = [
            tuple(sorted((*locked_tops, *extra), key=lambda i: self.keys[i]))
            for extra in itertools.combinations(open_tops, need)
        ]
        if not topsets:
            return []
        ts = np.array(topsets, dtype=np.int64)
        styles = (
            [locked_style]
            if locked_style is not None
            else [i for i, s in enumerate(self.styles) if s.max_toppings >= 2]
        )
        if not styles:
            return []

        keep_rows: list[np.ndarray] = []
        keep_style: list[np.ndarray] = []
        keep: dict[str, list[np.ndarray]] = {
            k: [] for k in ("score", "affinity", "balance", "texture", "fit", "tastes")
        }
        style_arr = np.array(styles, dtype=np.int64)
        cheese_arr = np.array(cheeses, dtype=np.int64)
        fin_arr = np.array(finishes, dtype=np.int64)
        ts_jobs = np.bitwise_or.reduce(self.job_bits[ts], axis=1)
        npairs = (ts.shape[1] + 3) * (ts.shape[1] + 2) / 2
        shown_sets = [frozenset(self.index[c] for c in k) for k in shown if len(k) == ts.shape[1] + 3]
        t1, t2 = ts[:, 0], ts[:, 1]
        not_linked = (self.level == 0).astype(np.int8)
        clash: np.ndarray = self.clash.astype(np.int8)
        strong = ((self.level >= 2) | self.ref).astype(np.int8)
        max_budget = int(self.budget[style_arr].max())

        def grid(m: np.ndarray, a: int) -> np.ndarray:
            """Sums one pair matrix over the 10 pairs of every (cheese, toppings, finish) row for sauce `a`."""
            mc = m[cheese_arr]
            return (
                m[a, cheese_arr][:, None, None]
                + (m[a, t1] + m[a, t2])[None, :, None]
                + m[a, fin_arr][None, None, :]
                + (mc[:, t1] + mc[:, t2])[:, :, None]
                + mc[:, fin_arr][:, None, :]
                + m[t1, t2][None, :, None]
                + (m[t1][:, fin_arr] + m[t2][:, fin_arr])[None, :, :]
            )

        for a in sauces:
            jobs = (
                self.job_bits[a]
                | self.job_bits[cheese_arr][:, None, None]
                | ts_jobs[None, :, None]
                | self.job_bits[fin_arr][None, None, :]
            )
            mask = _POPCOUNT[jobs] >= MIN_WILDCARD_JOBS
            mask &= grid(clash, a) == 0
            novel = grid(not_linked, a)
            mask &= novel / npairs >= MIN_NOVELTY
            mask &= grid(strong, a) > 0
            wet = (
                self.moisture[a] + self.moisture[cheese_arr][:, None] + (self.moisture[t1] + self.moisture[t2])[None, :]
            )
            mask &= (wet <= max_budget)[:, :, None]
            ci, ti, fi = np.nonzero(mask)
            if not len(ci):
                continue
            parts = np.column_stack([np.full(len(ci), a), cheese_arr[ci], ts[ti], fin_arr[fi]])
            novelty = novel[ci, ti, fi] / npairs
            wet_rows = wet[ci, ti] + (self.moisture[accent] if accent is not None else 0)
            holds = wet_rows[None, :] <= self.budget[style_arr][:, None]
            scored, roles = self._with_accent(parts, accent)
            # one food twice (barbecue sauce with a barbecue drizzle) is not a new pairing
            food = np.sort(self.food[scored], axis=1)
            ok: np.ndarray = (food[:, 1:] != food[:, :-1]).all(axis=1)
            ok &= self.tastes[scored, _SW].sum(axis=1) <= MAX_WILDCARD_SWEET
            if accent is not None:
                ok &= ~self.clash[parts, accent].any(axis=1)
            for k in shown_sets:
                same: np.ndarray = np.ones(len(parts), dtype=bool)
                for c in k:
                    same &= (parts == c).any(axis=1)
                ok &= ~same
            if not ok.any():
                continue
            parts, novelty, holds, scored = parts[ok], novelty[ok], holds[:, ok], scored[ok]
            r = self._batch(scored, np.full(len(parts), self.no_style), q.use_cooccurrence, roles)
            # the best-fitting style that can hold the water
            fits = 0.6 * np.where(self.pref_cheese[style_arr][:, parts[:, 1]], 1.0, 0.6) + 0.4 * np.where(
                self.pref_sauce[style_arr][:, parts[:, 0]], 1.0, 0.6
            )
            fits = np.where(holds, fits, -1.0)
            value = _wildcard_value(r["affinity"], self.melt[parts[:, 1]], r["balance"], r["texture"], novelty)
            keep_rows.append(parts)
            keep_style.append(style_arr[np.argmax(fits, axis=0)])
            keep["score"].append(value)
            keep["affinity"].append(r["affinity"])
            keep["balance"].append(r["balance"])
            keep["texture"].append(r["texture"])
            keep["fit"].append(np.max(fits, axis=0))
            keep["tastes"].append(r["tastes"])
        if not keep_rows:
            return []
        parts = np.concatenate(keep_rows)
        style_of = np.concatenate(keep_style)
        rr = {k: np.concatenate(v) for k, v in keep.items()}
        rr["valid"] = np.ones(len(parts), dtype=bool)
        chosen = self._pick(parts, None, rr, q.limit, 0.5, 0.5, with_style=False, tie=rr["affinity"])
        out = []
        for i in chosen:
            base = self._suggestion(parts[i], int(style_of[i]), rr, i, locked, accent)
            row = [int(p) for p in parts[i]] + ([accent] if accent is not None else [])
            part_jobs: dict[str, list[UUID]] = {}
            for p in row:
                for j in _jobs(self.components[p]):
                    part_jobs.setdefault(j, []).append(self.components[p].id)
            new_pairs = [
                (self.components[a].id, self.components[b].id)
                for a, b in itertools.combinations(row, 2)
                if self.level[a, b] == 0
            ]
            balance = self._balance_reason(row, None)
            out.append(
                Wildcard(
                    **{**base.__dict__, "reasons": [balance] if balance else []},
                    jobs={j: part_jobs[j] for j in JOBS if j in part_jobs},
                    new_pairs=new_pairs,
                    closest_reference_id=self._closest_reference(set(row), q.visible_reference_ids),
                )
            )
        return out

    def _closest_reference(self, parts: set[int], visible: frozenset[UUID] | None = None) -> UUID | None:
        best, best_value = None, 0.0
        for ref, s in zip(self.references, self.reference_sets, strict=True):
            if not s or (visible is not None and ref.recipe_id not in visible):
                continue
            value = len(parts & s) / len(parts | s)
            if value > best_value:
                best, best_value = ref.recipe_id, value
        return best


def _pair(a: UUID, b: UUID) -> tuple[UUID, UUID]:
    return (a, b) if a < b else (b, a)


def _unique(items: list[int]) -> list[int]:
    return list(dict.fromkeys(items))


def _jobs(c: EngineComponent) -> set[str]:
    return jobs_for(c.tastes, c.texture)


def jobs_for(tastes: Sequence[int], texture: str | None) -> set[str]:
    """The jobs (PRD 5.7) that a part with these tastes and this texture does."""
    salt, sweet, acid, bitter, umami, fat, heat = tastes
    jobs = set()
    if fat >= 2:
        jobs.add("rich")
    if umami >= 2 or salt >= 3:
        jobs.add("savory")
    if acid >= 2:
        jobs.add("sharp")
    if sweet >= 2:
        jobs.add("sweet")
    if heat >= 2 or bitter >= 2:
        jobs.add("kick")
    if texture == "crisp":
        jobs.add("crunch")
    return jobs


def _wildcard_value(
    affinity: np.ndarray, melt: np.ndarray, balance: np.ndarray, texture: np.ndarray, novelty: np.ndarray
) -> np.ndarray:
    """The wildcard score, 0-100. Affinity is 0.7 x the mean pair value + 0.3 x the weakest part's best
    link. With at least half of the pairs untested it runs from nothing linked (an orphan part) up to
    every other pair a classic; that range counts as 0 to 1."""
    w = WILDCARD_WEIGHTS
    low = 0.7 * UNLINKED_VALUE
    high = 0.7 * (MIN_NOVELTY * UNLINKED_VALUE + (1 - MIN_NOVELTY) * LEVEL_VALUE[3]) + 0.3 * LEVEL_VALUE[3]
    pairing = np.clip((affinity - low) / (high - low), 0, 1)
    return 100 * (
        w["affinity"] * pairing
        + w["melt"] * np.minimum(melt, 3) / 3
        + w["balance"] * balance
        + w["texture"] * texture
        + w["novelty"] * np.minimum(1.0, novelty / 0.6)
    )


def _balance(t: np.ndarray) -> np.ndarray:
    cut = t[:, _A] + 0.75 * t[:, _B] + 0.5 * t[:, _H]
    rich = 1 - np.clip((t[:, _F] - 2.5 * cut - 1) / 6, 0, 1)
    salt = 1 - np.clip((t[:, _S] - 7) / 5, 0, 1)
    sweet = 1 - np.clip((t[:, _SW] - 6) / 4, 0, 1)
    coverage = (t[:, [_S, _SW, _A, _U, _F]] >= 1).sum(axis=1) / 5
    accent = np.where(t[:, _H] + t[:, _B] >= 1, 1.0, 0.6)
    return 0.35 * rich + 0.2 * salt + 0.1 * sweet + 0.25 * coverage + 0.1 * accent


def _sorted_options(items: list[Option], keys: dict[UUID, str]) -> list[Option]:
    rank = {"classic": 0, "works": 1, "untested": 2, None: 2, "clash": 3}
    return sorted(
        items,
        key=lambda o: (
            o.excluded,
            o.label == "clash",
            -(o.best_score if o.best_score is not None else -1),
            rank[o.label],
            keys[o.id],
        ),
    )
