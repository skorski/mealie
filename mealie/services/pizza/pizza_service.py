"""
Pizza data for one group: the recommender engine, pizza recipe profiles and reference links.

Every pizza recipe in the library is a reference pizza. When one is saved, its foods are matched to
components and the pairs it contains are written to `food_affinities` with source `reference`; pairs
found in three or more pizza recipes, more often than chance, are also written with source
`cooccurrence`. Both are recomputed for the whole group, so a deleted or changed recipe takes its
pairs with it.
"""

from __future__ import annotations

import itertools
import re
import threading
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from mealie.core import root_logger
from mealie.db.models.baking import (
    BakingLineModel,
    BakingProfileModel,
    FoodAffinityGroupMemberModel,
    FoodAffinityGroupModel,
    FoodAffinityModel,
    FoodProfileModel,
)
from mealie.db.models.household.household import Household
from mealie.db.models.pizza import (
    PizzaBuildModel,
    PizzaComponentModel,
    PizzaProfileModel,
    PizzaProfilePartModel,
    PizzaStyleModel,
)
from mealie.db.models.recipe.category import Category, recipes_to_categories
from mealie.db.models.recipe.ingredient import IngredientFoodModel, RecipeIngredientModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.recipe.tag import Tag, recipes_to_tags
from mealie.schema.pizza.pizza import (
    PizzaComponentRef,
    PizzaExploreGapFiller,
    PizzaExploreGroup,
    PizzaExploreGroupMember,
    PizzaExploreLink,
    PizzaExploreOut,
    PizzaReferenceRef,
    PizzaSlot,
    PizzaTastes,
)
from mealie.services.baking.baking_service import _PIZZA_RE
from mealie.services.pizza.engine import (
    DEFAULT_MELT,
    JOBS,
    EngineComponent,
    EngineReference,
    EngineStyle,
    FoodLink,
    PizzaEngine,
    jobs_for,
)
from mealie.services.pizza.seed_data import load_seed

USER_SOURCE = "user"
CURATED_SOURCE = "curated"
REFERENCE_SOURCE = "reference"
COOCCURRENCE_SOURCE = "cooccurrence"
GAP_FILLER_LIMIT = 12
TASTE_NAMES = ("salt", "sweet", "acid", "bitter", "umami", "fat", "heat")
DERIVED_SOURCES = (REFERENCE_SOURCE, COOCCURRENCE_SOURCE)
MIN_COOCCURRENCE = 3

STATUS_READY = "ready"
STATUS_NO_PARTS = "no_parts"
STATUS_TOO_MANY = "too_many_parts"
MAX_REFERENCE_PARTS = 8
"""More parts than this is a list of toppings, not one pizza, so it is not used as a reference."""

_DOUGH_STAGES = ("preferment", "dough", "inclusion")
_SECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("dough", re.compile(r"\b(dough|crust|levain|poolish|biga|preferment|starter|sponge)\b", re.I)),
    ("finish", re.compile(r"\b(finish\w*|garnish\w*|after|serv\w*)\b", re.I)),
    ("sauce", re.compile(r"\bsauces?\b", re.I)),
    ("cheese", re.compile(r"\bchees\w*", re.I)),
    ("topping", re.compile(r"\b(toppings?|baked|fillings?)\b", re.I)),
)
_FINISH_TEXT = re.compile(r"\b(to finish|for finishing|garnish|after bak\w*|out of the oven|to serve)\b", re.I)
_SLOT_ORDER = ("sauce", "cheese", "topping", "finish")

# a name followed by one of these is a different product: olive oil, pickle juice, corn starch
_NOT_AFTER = frozenset(
    "oil oils juice brine vinegar powder flakes salt seasoning extract starch syrup flour meal stock broth "
    "water dressing rind fat grease drippings sauce paste".split()
)
_NOT_BEFORE = frozenset("dijon ground powdered dry".split())
_WORD = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)*")

_STAPLE_ROLES = frozenset({"flour", "starter", "liquid", "salt", "yeast", "sugar", "fat", "improver", "egg"})

_lock = threading.Lock()
_engines: dict[UUID, tuple[tuple, PizzaEngine]] = {}


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _pair(a: UUID, b: UUID) -> tuple[UUID, UUID]:
    return (a, b) if a < b else (b, a)


def normalize(text: str | None) -> str:
    """Lowercase words without accents or punctuation, for matching names."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return " ".join(_WORD.findall(plain))


def _variants(name: str) -> set[str]:
    out = {name}
    if name.endswith("es"):
        out.add(name[:-2])
    if name.endswith("s"):
        out.add(name[:-1])
    else:
        out |= {name + "s", name + "es"}
    return {v for v in out if v}


class NameMatcher:
    """Finds a component food by name, for ingredients whose food has no component or that have no food.

    Names come from the component, its food (name, plural and aliases) and, for seeded components, the
    seed's candidate names. A name shared by two foods is ambiguous and dropped.
    """

    def __init__(self, components: Sequence[PizzaComponentModel]) -> None:
        seed = load_seed().by_key
        owners: dict[str, set[UUID]] = {}
        for c in components:
            names = {c.name}
            if c.food is not None:
                names |= {c.food.name or "", c.food.plural_name or ""}
                names |= {a.name for a in c.food.aliases}
            seeded = seed.get(c.key)
            if seeded is not None and seeded["slot"] == c.slot:
                names |= set(seeded.get("foods", []))
            for name in names:
                for variant in _variants(normalize(name)):
                    owners.setdefault(variant, set()).add(c.food_id)
        self.names = {name: next(iter(foods)) for name, foods in owners.items() if len(foods) == 1}
        ordered = sorted(self.names, key=lambda n: (-len(n), n))
        self.pattern = (
            re.compile(r"(?<![a-z0-9'-])(" + "|".join(re.escape(n) for n in ordered) + r")(?![a-z0-9'-])")
            if ordered
            else None
        )

    def exact(self, name: str | None) -> UUID | None:
        return self.names.get(normalize(name))

    def search(self, text: str | None) -> UUID | None:
        if self.pattern is None:
            return None
        plain = normalize(text)
        for match in self.pattern.finditer(plain):
            before = plain[: match.start()].split()
            after = plain[match.end() :].split()
            if (after and after[0] in _NOT_AFTER) or (before and before[-1] in _NOT_BEFORE):
                continue
            return self.names[match.group(1)]
        return None


def section_slot(title: str | None) -> str | None:
    if not title:
        return None
    for slot, rule in _SECTION_RULES:
        if rule.search(title):
            return slot
    return None


@dataclass
class ProfileResult:
    profile: PizzaProfileModel | None
    changed: bool


class PizzaService:
    def __init__(self, session: Session, group_id: UUID) -> None:
        self.session = session
        self.group_id = group_id
        self.logger = root_logger.get_logger()

    # ------------------------------------------------------------- engine

    def _stamp(self) -> tuple:
        out: list = []
        for model in (
            PizzaComponentModel,
            PizzaStyleModel,
            FoodAffinityModel,
            FoodProfileModel,
            PizzaProfileModel,
            PizzaProfilePartModel,
        ):
            count, latest = self.session.execute(
                sa.select(sa.func.count(model.id), sa.func.max(model.update_at)).where(model.group_id == self.group_id)
            ).one()
            out.append((count, latest))
        return tuple(out)

    def engine(self) -> PizzaEngine:
        """The group's engine, rebuilt only when components, styles, links, profiles or references change."""
        stamp = self._stamp()
        with _lock:
            cached = _engines.get(self.group_id)
            if cached is not None and cached[0] == stamp:
                return cached[1]
        engine = self._build_engine()
        with _lock:
            _engines[self.group_id] = (stamp, engine)
        return engine

    def components(self) -> list[PizzaComponentModel]:
        return list(
            self.session.scalars(
                sa.select(PizzaComponentModel)
                .options(
                    selectinload(PizzaComponentModel.food).selectinload(IngredientFoodModel.food_profile),
                    selectinload(PizzaComponentModel.food).selectinload(IngredientFoodModel.aliases),
                )
                .where(PizzaComponentModel.group_id == self.group_id)
                .order_by(PizzaComponentModel.key)
            )
        )

    def styles(self) -> list[PizzaStyleModel]:
        return list(
            self.session.scalars(
                sa.select(PizzaStyleModel)
                .where(PizzaStyleModel.group_id == self.group_id)
                .order_by(PizzaStyleModel.position, PizzaStyleModel.key)
            )
        )

    @staticmethod
    def engine_component(c: PizzaComponentModel) -> EngineComponent:
        p = c.food.food_profile if c.food else None
        tastes = (p.salt, p.sweet, p.acid, p.bitter, p.umami, p.fat, p.heat) if p else (0, 0, 0, 0, 0, 0, 0)
        moisture = c.moisture if c.moisture is not None else (p.moisture if p else 0)
        texture = c.texture if c.texture is not None else (p.texture if p else "none")
        return EngineComponent(
            id=c.id,
            key=c.key,
            name=c.name,
            slot=c.slot,
            food_id=c.food_id,
            tastes=tuple(int(t or 0) for t in tastes),  # type: ignore[arg-type]
            moisture=int(moisture or 0),
            texture=texture or "none",
            accent_only=bool(c.accent_only),
            melt=DEFAULT_MELT if c.melt is None else int(c.melt),
            diet_flags=frozenset(p.diet_flags or []) if p else frozenset(),
        )

    def links(self) -> dict[tuple[UUID, UUID], FoodLink]:
        rows = self.session.execute(
            sa.select(
                FoodAffinityModel.food_a_id,
                FoodAffinityModel.food_b_id,
                FoodAffinityModel.source,
                FoodAffinityModel.level,
                FoodAffinityModel.is_clash,
            ).where(FoodAffinityModel.group_id == self.group_id)
        ).all()
        by_pair: dict[tuple[UUID, UUID], dict[str, tuple[int | None, bool]]] = {}
        for a, b, source, level, is_clash in rows:
            by_pair.setdefault(_pair(a, b), {})[source] = (level, bool(is_clash))
        links = {}
        for key, sources in by_pair.items():
            rated = sources.get(USER_SOURCE) or sources.get(CURATED_SOURCE)
            level, is_clash = rated if rated else (None, False)
            links[key] = FoodLink(
                level=None if is_clash else level,
                is_clash=is_clash,
                cooccurrence=COOCCURRENCE_SOURCE in sources,
                reference=REFERENCE_SOURCE in sources,
            )
        return links

    def reference_profiles(self) -> list[PizzaProfileModel]:
        return list(
            self.session.scalars(
                sa.select(PizzaProfileModel)
                .options(
                    selectinload(PizzaProfileModel.recipe).selectinload(RecipeModel.pizza_profile_parts),
                )
                .where(PizzaProfileModel.group_id == self.group_id)
                .where(PizzaProfileModel.status == STATUS_READY)
                .where(PizzaProfileModel.use_as_reference.is_(True))
            )
        )

    def _build_engine(self) -> PizzaEngine:
        components = [self.engine_component(c) for c in self.components()]
        styles = [
            EngineStyle(
                id=s.id,
                key=s.key,
                name=s.name,
                moisture_budget=s.moisture_budget,
                max_toppings=s.max_toppings,
                preferred_sauces=frozenset(s.preferred_sauces or []),
                preferred_cheeses=frozenset(s.preferred_cheeses or []),
            )
            for s in self.styles()
        ]
        references = [
            EngineReference(
                recipe_id=p.recipe_id,
                name=p.recipe.name or "",
                slug=p.recipe.slug or "",
                component_ids=frozenset(part.component_id for part in p.recipe.pizza_profile_parts),
            )
            for p in self.reference_profiles()
        ]
        return PizzaEngine(components, styles, self.links(), references)

    # ----------------------------------------------------------- explorer

    def explore(self, food: IngredientFoodModel, visible_recipe_ids: Iterable[UUID]) -> PizzaExploreOut:
        """Linked foods, clashes, groups, untested foods that fill a gap, and reference pizzas for one food."""
        engine = self.engine()
        components = [c for c in engine.components if c.food_id == food.id]
        component_foods = {c.food_id for c in engine.components}
        profile = food.food_profile
        tastes = (
            (profile.salt, profile.sweet, profile.acid, profile.bitter, profile.umami, profile.fat, profile.heat)
            if profile
            else None
        )
        jobs: set[str] = set()
        for c in components:
            jobs |= jobs_for(c.tastes, c.texture)
        if not components and tastes is not None and profile is not None:
            jobs = jobs_for([int(t or 0) for t in tastes], profile.texture)

        rows = self.session.scalars(
            sa.select(FoodAffinityModel)
            .options(selectinload(FoodAffinityModel.food_a), selectinload(FoodAffinityModel.food_b))
            .where(FoodAffinityModel.group_id == self.group_id)
            .where(sa.or_(FoodAffinityModel.food_a_id == food.id, FoodAffinityModel.food_b_id == food.id))
        ).all()
        by_other: dict[UUID, dict[str, FoodAffinityModel]] = {}
        names: dict[UUID, str] = {}
        for row in rows:
            other = row.food_b if row.food_a_id == food.id else row.food_a
            by_other.setdefault(other.id, {})[row.source] = row
            names[other.id] = other.name
        links = []
        for other_id, sources in by_other.items():
            user, curated = sources.get(USER_SOURCE), sources.get(CURATED_SOURCE)
            rated = user or curated
            links.append(
                PizzaExploreLink(
                    food_id=other_id,
                    food_name=names[other_id],
                    level=None if rated is None or rated.is_clash else rated.level,
                    is_clash=bool(rated and rated.is_clash),
                    source=rated.source if rated else None,
                    curated_level=curated.level if curated and not curated.is_clash else None,
                    curated_clash=bool(curated and curated.is_clash),
                    cooccurrence=COOCCURRENCE_SOURCE in sources,
                    reference=REFERENCE_SOURCE in sources,
                    is_component=other_id in component_foods,
                )
            )
        links.sort(key=lambda link: (link.is_clash, -(link.level or 0), link.food_name.lower()))

        rated_ids = {link.food_id for link in links if link.level or link.is_clash}
        lacking = set(JOBS) - jobs
        fillers: dict[UUID, tuple[str, set[str]]] = {}
        for c in engine.components:
            if c.food_id == food.id or c.food_id in rated_ids:
                continue
            gained = jobs_for(c.tastes, c.texture) & lacking
            name, known = fillers.get(c.food_id, (c.name, set()))
            fillers[c.food_id] = (name, known | gained)
        gap_fillers = sorted(
            (
                PizzaExploreGapFiller(food_id=fid, food_name=name, jobs=[j for j in JOBS if j in gained])
                for fid, (name, gained) in fillers.items()
                if len(gained) >= 2
            ),
            key=lambda g: (-len(g.jobs), g.food_name.lower()),
        )[:GAP_FILLER_LIMIT]

        groups = self.session.scalars(
            sa.select(FoodAffinityGroupModel)
            .options(selectinload(FoodAffinityGroupModel.members).selectinload(FoodAffinityGroupMemberModel.food))
            .where(FoodAffinityGroupModel.group_id == self.group_id)
            .where(
                FoodAffinityGroupModel.members.any(FoodAffinityGroupMemberModel.food_id == food.id),
            )
            .order_by(FoodAffinityGroupModel.name)
        ).all()

        visible = set(visible_recipe_ids)
        component_ids = {c.id for c in components}
        references = [
            PizzaReferenceRef(recipe_id=r.recipe_id, name=r.name, slug=r.slug)
            for r in engine.references
            if r.recipe_id in visible and r.component_ids & component_ids
        ]

        return PizzaExploreOut(
            food_id=food.id,
            food_name=food.name,
            tastes=PizzaTastes(**dict(zip(TASTE_NAMES, (int(t or 0) for t in tastes), strict=True)))
            if tastes is not None
            else PizzaTastes(),
            has_profile=tastes is not None,
            jobs=[j for j in JOBS if j in jobs],
            components=[PizzaComponentRef(id=c.id, key=c.key, name=c.name, slot=PizzaSlot(c.slot)) for c in components],
            links=links,
            groups=[
                PizzaExploreGroup(
                    id=g.id,
                    name=g.name,
                    level=g.level,
                    members=[
                        PizzaExploreGroupMember(food_id=m.food_id, food_name=m.food.name)
                        for m in sorted(g.members, key=lambda m: m.food.name.lower())
                    ],
                )
                for g in groups
            ],
            gap_fillers=gap_fillers,
            references=references,
        )

    # ------------------------------------------------------------ filters

    def on_hand_food_ids(self, household_id: UUID) -> set[UUID]:
        household = self.session.get(Household, household_id)
        if household is None:
            return set()
        return {f.id for f in household.ingredient_foods_on_hand}

    def excluded_component_ids(
        self,
        engine: PizzaEngine,
        diet_flags: Iterable[str] = (),
        food_ids: Iterable[UUID] = (),
        on_hand_only: bool = False,
        household_id: UUID | None = None,
    ) -> frozenset[UUID]:
        flags = set(diet_flags)
        foods = set(food_ids)
        on_hand = self.on_hand_food_ids(household_id) if on_hand_only and household_id else None
        out = set()
        for c in engine.components:
            if flags & c.diet_flags or c.food_id in foods or (on_hand is not None and c.food_id not in on_hand):
                out.add(c.id)
        return frozenset(out)

    # ------------------------------------------------------ recipe profiles

    def is_pizza_recipe(self, recipe: RecipeModel) -> bool:
        if recipe.baking_profile is not None and recipe.baking_profile.kind == "pizza":
            return True
        words = [recipe.name, *(t.name for t in recipe.tags), *(c.name for c in recipe.recipe_category)]
        return any(_PIZZA_RE.search(w or "") for w in words)

    def _style_for(self, recipe: RecipeModel, styles: Sequence[PizzaStyleModel]) -> UUID | None:
        words = " ".join([recipe.name or "", *(t.name for t in recipe.tags)]).lower()
        for s in sorted(styles, key=lambda s: (-len(s.name), s.key)):
            names = {s.name.lower(), s.key.replace("_", " ")}
            if any(re.search(rf"\b{re.escape(n)}\b", words) for n in names if n):
                return s.id
        return None

    def derive(
        self,
        recipe: RecipeModel,
        components: Sequence[PizzaComponentModel] | None = None,
        styles: Sequence[PizzaStyleModel] | None = None,
        matcher: NameMatcher | None = None,
    ) -> ProfileResult:
        """Rebuild the pizza profile of one recipe. Recipes that are not pizzas lose their profile.
        The caller commits."""
        profile = recipe.pizza_profile
        if not self.is_pizza_recipe(recipe):
            if profile is None and not recipe.pizza_profile_parts:
                return ProfileResult(None, False)
            if profile is not None:
                self.session.delete(profile)
                recipe.pizza_profile = None
            for part in list(recipe.pizza_profile_parts):
                self.session.delete(part)
            recipe.pizza_profile_parts = []
            return ProfileResult(None, True)

        components = self.components() if components is None else components
        styles = self.styles() if styles is None else styles
        matcher = NameMatcher(components) if matcher is None else matcher
        by_food: dict[UUID, list[PizzaComponentModel]] = {}
        for c in components:
            by_food.setdefault(c.food_id, []).append(c)
        stages = {str(line.reference_id): line for line in recipe.baking_lines if line.reference_id}

        found: dict[UUID, tuple[PizzaComponentModel, float | None, UUID | None]] = {}
        unmatched: dict[UUID, str] = {}
        section: str | None = None
        for ingredient in sorted(recipe.recipe_ingredient, key=lambda i: i.position or 0):
            if ingredient.title:
                section = section_slot(ingredient.title) or "other"
            line = stages.get(str(ingredient.reference_id))
            # unsectioned pizzas read as one flat dough list, so only the staples are skipped there
            if section == "dough" or (
                section in (None, "other")
                and line is not None
                and line.stage in _DOUGH_STAGES
                and line.role in _STAPLE_ROLES
            ):
                continue
            if ingredient.food_id is not None:
                food_id = ingredient.food_id if ingredient.food_id in by_food else None
                if food_id is None and ingredient.food is not None:
                    food_id = matcher.exact(ingredient.food.name) or matcher.exact(ingredient.food.plural_name)
                if food_id is None:
                    if ingredient.food is not None and not _is_staple(ingredient.food, line):
                        unmatched[ingredient.food_id] = ingredient.food.name
                    continue
            else:
                food_id = matcher.search(ingredient.note or ingredient.original_text)
                if food_id is None:
                    continue
            candidates = by_food[food_id]
            text = " ".join(filter(None, [ingredient.note, ingredient.original_text]))
            component = _choose(candidates, section, bool(_FINISH_TEXT.search(text)))
            grams = line.grams if line is not None else None
            if component.id in found:
                _, before, ref = found[component.id]
                grams = (before or 0) + (grams or 0) if before is not None or grams is not None else None
                found[component.id] = (component, grams, ref)
            else:
                found[component.id] = (component, grams, ingredient.reference_id)

        if profile is None:
            profile = PizzaProfileModel(session=self.session, group_id=recipe.group_id, recipe_id=recipe.id)
            self.session.add(profile)
            recipe.pizza_profile = profile

        new_parts = sorted(
            ((c.id, c.slot, round(g, 1) if g is not None else None) for c, g, _ in found.values()),
            key=lambda x: str(x[0]),
        )
        old_parts = sorted(
            ((p.component_id, p.slot, p.grams) for p in recipe.pizza_profile_parts), key=lambda x: str(x[0])
        )
        unmatched_list = [{"foodId": str(k), "name": v} for k, v in sorted(unmatched.items(), key=lambda x: x[1])]
        style_id = self._style_for(recipe, styles)
        status = (
            STATUS_NO_PARTS if len(found) < 2 else STATUS_TOO_MANY if len(found) > MAX_REFERENCE_PARTS else STATUS_READY
        )
        changed = (
            new_parts != old_parts
            or profile.status != status
            or profile.style_id != style_id
            or (profile.unmatched_foods or []) != unmatched_list
        )
        if new_parts != old_parts:
            for part in list(recipe.pizza_profile_parts):
                self.session.delete(part)
            recipe.pizza_profile_parts = [
                PizzaProfilePartModel(
                    session=self.session,
                    group_id=recipe.group_id,
                    recipe_id=recipe.id,
                    component_id=c.id,
                    slot=c.slot,
                    grams=round(g, 1) if g is not None else None,
                    reference_id=ref,
                )
                for c, g, ref in found.values()
            ]
        profile.style_id = style_id
        profile.status = status
        profile.unmatched_foods = unmatched_list
        profile.derived_at = _now()
        return ProfileResult(profile, changed)

    def _load_recipes(self, ids: Iterable[UUID] | None = None) -> list[RecipeModel]:
        stmt = (
            sa.select(RecipeModel)
            .options(
                selectinload(RecipeModel.recipe_ingredient)
                .selectinload(RecipeIngredientModel.food)
                .selectinload(IngredientFoodModel.food_profile),
                selectinload(RecipeModel.tags),
                selectinload(RecipeModel.recipe_category),
                selectinload(RecipeModel.baking_profile),
                selectinload(RecipeModel.baking_lines),
                selectinload(RecipeModel.pizza_profile),
                selectinload(RecipeModel.pizza_profile_parts),
            )
            .where(RecipeModel.group_id == self.group_id)
        )
        if ids is not None:
            stmt = stmt.where(RecipeModel.id.in_(list(ids)))
        return list(self.session.scalars(stmt))

    def candidate_recipe_ids(self) -> list[UUID]:
        """Recipes that are or were pizzas: a cheap first pass before deriving."""
        ids = set(
            self.session.scalars(
                sa.select(BakingProfileModel.recipe_id)
                .where(BakingProfileModel.group_id == self.group_id)
                .where(BakingProfileModel.kind == "pizza")
            )
        )
        ids |= set(
            self.session.scalars(
                sa.select(PizzaProfileModel.recipe_id).where(PizzaProfileModel.group_id == self.group_id)
            )
        )
        rows = self.session.execute(
            sa.select(RecipeModel.id, RecipeModel.name).where(RecipeModel.group_id == self.group_id)
        ).all()
        ids |= {rid for rid, name in rows if _PIZZA_RE.search(name or "")}
        for table, model, column in (
            (recipes_to_tags, Tag, "tag_id"),
            (recipes_to_categories, Category, "category_id"),
        ):
            pairs = self.session.execute(
                sa.select(table.c.recipe_id, model.name)
                .join(model, model.id == getattr(table.c, column))
                .where(model.group_id == self.group_id)
            ).all()
            ids |= {rid for rid, name in pairs if _PIZZA_RE.search(name or "")}
        return sorted(ids, key=str)

    def missing_profile_ids(self) -> list[UUID]:
        """Likely pizza recipes that have never been derived, such as recipes saved before this feature."""
        have = set(
            self.session.scalars(
                sa.select(PizzaProfileModel.recipe_id).where(PizzaProfileModel.group_id == self.group_id)
            )
        )
        return [i for i in self.candidate_recipe_ids() if i not in have]

    def has_components(self) -> bool:
        return (
            self.session.scalar(
                sa.select(PizzaComponentModel.id).where(PizzaComponentModel.group_id == self.group_id).limit(1)
            )
            is not None
        )

    def sync(self, recipe_ids: Iterable[UUID] | None = None) -> dict[str, int]:
        """Derive the given recipes, or every likely pizza recipe in the group, then refresh links."""
        ids = list(recipe_ids) if recipe_ids is not None else self.candidate_recipe_ids()
        report = {"checked": 0, "changed": 0, "failed": 0}
        components = self.components()
        styles = self.styles()
        matcher = NameMatcher(components)
        for start in range(0, len(ids), 100):
            for recipe in self._load_recipes(ids[start : start + 100]):
                report["checked"] += 1
                try:
                    report["changed"] += int(self.derive(recipe, components, styles, matcher).changed)
                    self.session.commit()
                except Exception as e:
                    self.session.rollback()
                    report["failed"] += 1
                    self.logger.exception(f"Pizza profile failed for recipe {recipe.id}: {e}")
        self.refresh_links()
        return report

    def refresh_recipe(self, recipe_id: UUID) -> None:
        """Rebuild one recipe's pizza profile and the group's reference links. Never raises."""
        try:
            recipes = self._load_recipes([recipe_id])
            if not recipes:
                return
            if self.derive(recipes[0]).changed:
                self.session.commit()
                self.refresh_links()
            else:
                self.session.commit()
        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Pizza profile failed for recipe {recipe_id}: {e}")

    def forget_recipes(self, recipe_ids: Iterable[UUID]) -> None:
        """Clear links to deleted recipes, then refresh links. SQLite does not apply ON DELETE rules."""
        ids = list(recipe_ids)
        if not ids:
            return
        try:
            for model, column in (
                (PizzaStyleModel, PizzaStyleModel.dough_recipe_id),
                (PizzaComponentModel, PizzaComponentModel.recipe_id),
                (PizzaBuildModel, PizzaBuildModel.recipe_id),
            ):
                self.session.execute(
                    sa.update(model)
                    .where(model.group_id == self.group_id)
                    .where(column.in_(ids))
                    .values({column: None})
                )
            for model in (PizzaProfilePartModel, PizzaProfileModel):
                self.session.execute(sa.delete(model).where(model.recipe_id.in_(ids)))
            self.session.commit()
            self.refresh_links()
        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Could not clear pizza data for deleted recipes: {e}")

    def refresh_links(self) -> dict[str, int]:
        """Rewrite the group's reference and co-occurrence pairs from the current pizza profiles."""
        rows = self.session.execute(
            sa.select(PizzaProfilePartModel.recipe_id, PizzaComponentModel.food_id)
            .join(PizzaComponentModel, PizzaComponentModel.id == PizzaProfilePartModel.component_id)
            .join(PizzaProfileModel, PizzaProfileModel.recipe_id == PizzaProfilePartModel.recipe_id)
            .where(PizzaProfilePartModel.group_id == self.group_id)
            .where(PizzaProfileModel.status == STATUS_READY)
            .where(PizzaProfileModel.use_as_reference.is_(True))
        ).all()
        foods_by_recipe: dict[UUID, set[UUID]] = {}
        for recipe_id, food_id in rows:
            foods_by_recipe.setdefault(recipe_id, set()).add(food_id)
        pair_count: dict[tuple[UUID, UUID], int] = {}
        food_count: dict[UUID, int] = {}
        for foods in foods_by_recipe.values():
            for f in foods:
                food_count[f] = food_count.get(f, 0) + 1
            for a, b in itertools.combinations(sorted(foods), 2):
                pair_count[(a, b)] = pair_count.get((a, b), 0) + 1
        total = len(foods_by_recipe)
        wanted: dict[tuple[UUID, UUID, str], float] = {}
        for (a, b), n in pair_count.items():
            wanted[(a, b, REFERENCE_SOURCE)] = float(n)
            lift = n * total / (food_count[a] * food_count[b])
            if n >= MIN_COOCCURRENCE and lift > 1:
                wanted[(a, b, COOCCURRENCE_SOURCE)] = round(lift, 4)

        existing = {
            (row.food_a_id, row.food_b_id, row.source): row
            for row in self.session.scalars(
                sa.select(FoodAffinityModel)
                .where(FoodAffinityModel.group_id == self.group_id)
                .where(FoodAffinityModel.source.in_(DERIVED_SOURCES))
            )
        }
        report = {"added": 0, "updated": 0, "removed": 0}
        for key, row in existing.items():
            if key not in wanted:
                self.session.delete(row)
                report["removed"] += 1
            elif row.strength != wanted[key]:
                row.strength = wanted[key]
                report["updated"] += 1
        for key, strength in wanted.items():
            if key in existing:
                continue
            a, b, source = key
            self.session.add(
                FoodAffinityModel(
                    session=self.session,
                    group_id=self.group_id,
                    food_a_id=a,
                    food_b_id=b,
                    source=source,
                    strength=strength,
                )
            )
            report["added"] += 1
        self.session.commit()
        return report


def _is_staple(food: IngredientFoodModel, line: BakingLineModel | None) -> bool:
    """Oil, salt, flour, water, yeast and sugar are not pizza components, so they never need a taste profile."""
    roles = {line.role if line is not None else None, food.food_profile.role if food.food_profile else None}
    return bool(roles & _STAPLE_ROLES)


def _choose(candidates: Sequence[PizzaComponentModel], section: str | None, finish_text: bool) -> PizzaComponentModel:
    """Pick the component for a food that fills more than one role, using the section and the line text."""
    by_slot = {c.slot: c for c in sorted(candidates, key=lambda c: c.key)}
    if section in _SLOT_ORDER and section in by_slot:
        return by_slot[section]
    if section == "topping" and "cheese" in by_slot:
        return by_slot["cheese"]
    if finish_text and "finish" in by_slot:
        return by_slot["finish"]
    for slot in _SLOT_ORDER:
        if slot in by_slot:
            return by_slot[slot]
    return candidates[0]
