"""Derive and store baking profiles for recipes. The recipe stays the source of truth."""

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from urllib.parse import urlparse

import sqlalchemy as sa
from pydantic import UUID4
from sqlalchemy.orm import Session, aliased, contains_eager, selectinload

from mealie.core.root_logger import get_logger
from mealie.db.models.baking import (
    BakingLineModel,
    BakingLineOverrideModel,
    BakingProfileModel,
    FoodProfileModel,
)
from mealie.db.models.recipe.ingredient import IngredientFoodModel, RecipeIngredientModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.recipe.settings import RecipeSettings
from mealie.db.models.users.users import User

from . import catalog, formula
from .catalog import Composition
from .lines import LineInput, LineOverride, ParsedLine, parse_line, section_stage

RULES_VERSION = 1
BATCH_SIZE = 100

_PIZZA_RE = re.compile(r"\bpizzas?\b|\bsfincione\b|\bcalzones?\b", re.I)
_SHAPE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("bagel", re.compile(r"\bbagels?\b|\bbialys?\b", re.I)),
    ("braid", re.compile(r"\bchallah\b|\bbraid(?:ed|s)?\b|\bplait(?:ed)?\b", re.I)),
    ("pan", re.compile(r"\bsfincione\b|\bdetroit\b|\bsicilian\b|\bgrandma\b|\bsheet[- ]pan\b|\bpan pizza\b", re.I)),
    (
        "flatbread",
        re.compile(r"\bfocaccia\b|\bflatbreads?\b|\bpitas?\b|\bnaan\b|\bfougasse\b|\blavash\b|\bpizzas?\b", re.I),
    ),
    ("roll", re.compile(r"\brolls?\b|\bknots?\b|\bparker house\b|\bcrescents?\b", re.I)),
    ("bun", re.compile(r"\bbuns?\b|\bhoagies?\b|\bbrioche\b", re.I)),
)
_SHAPE_WEIGHTS = {"bagel": 140.0, "roll": 50.0, "bun": 125.0, "braid": 600.0, "loaf": 850.0}
# yeasted batters are not doughs
_BATTER_RE = re.compile(r"\b(waffles?|pancakes?|crepes?|cr\u00eapes?|crumpets?|blinis?|blintz(?:es)?)\b", re.I)
# roles that a filling, frosting or topping repeats after the main flour line
_REPEATED_EXTRA_ROLES = ("sugar", "fat", "salt", "egg")
_ALWAYS_EXTRA_AFTER_FLOUR = ("powdered_sugar", "cream_cheese")
_UNSECTIONED_EXTRA_RE = re.compile(
    r"\b(sauce|tomato(?:es)?|mozzarella|cheese|pepperoni|sausage|pesto|topping|filling|frosting|icing|glaze|streusel)\b",
    re.I,
)

SOURCE_DOMAINS = {"kingarthurbaking.com": "king_arthur", "thefreshloaf.com": "fresh_loaf"}


def _flat_list_extras(parsed: Sequence[ParsedLine], overrides: Mapping[str, BakingLineOverrideModel]) -> list[str]:
    """Names of lines that look like a second component (filling, topping, bath) in a list without sections.

    These only send the recipe to review. The user decides which lines are dough.
    """
    counted = [p for p in parsed if p.stage in ("preferment", "dough", "inclusion")]
    flours = [p for p in counted if p.role == "flour" and p.grams]
    flour_g = sum(p.grams or 0 for p in flours)
    main_flour = max(flours, key=lambda p: p.grams or 0) if flours else None
    waters = [p for p in counted if p.composition.key == "water" and p.grams]

    found: list[ParsedLine] = []
    seen_roles: set[str] = set()
    previous_role: str | None = None
    bath = False
    for p in counted:
        after_flour = main_flour is not None and p.position > main_flour.position
        # dough pairs such as "eggs, egg yolks" or "butter, oil" are listed together; a filling is a separate group
        repeated = p.role in seen_roles and p.role != previous_role
        if p.stage != "preferment" and not p.is_known_food and _UNSECTIONED_EXTRA_RE.search(p.text or p.display_name):
            found.append(p)
        elif after_flour and p.composition.key in _ALWAYS_EXTRA_AFTER_FLOUR:
            found.append(p)
        elif after_flour and p.role in _REPEATED_EXTRA_ROLES and repeated:
            found.append(p)
        elif flour_g and p.role == "fat" and (p.grams or 0) > flour_g:
            # frying oil
            found.append(p)
        elif flour_g and len(waters) > 1 and p in waters and (p.grams or 0) > flour_g:
            # a boiling bath for bagels or pretzels
            found.append(p)
            bath = True
        seen_roles.add(p.role)
        previous_role = p.role
    if bath:
        found.extend(p for p in counted if p.composition.key == "baking_soda" and p not in found)
    found.sort(key=lambda p: p.position)
    # a line the user has already sorted needs no review
    return [p.display_name for p in found if not (p.reference_id and p.reference_id in overrides)]


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def source_key_for(org_url: str | None, extras: dict[str, str]) -> str:
    if (extras.get("seedKey") or "").startswith("baker_app"):
        return "baker_app"
    if not org_url:
        return "own"
    host = (urlparse(org_url).hostname or "").lower()
    for domain, key in SOURCE_DOMAINS.items():
        if host == domain or host.endswith("." + domain):
            return key
    return "other"


def shape_for(name: str) -> str:
    for shape, pattern in _SHAPE_RULES:
        if pattern.search(name):
            return shape
    return "loaf"


def composition_from_profile(profile: FoodProfileModel, food_name: str | None) -> Composition:
    found = catalog.match(food_name)
    role = profile.role or (found.composition.role if found else "other")
    return Composition(
        key=found.key if found else None,
        role=role,
        water_pct=profile.water_pct or 0.0,
        fat_pct=profile.fat_pct or 0.0,
        sugar_pct=profile.sugar_pct or 0.0,
        density_g_per_ml=profile.density_g_per_ml,
        piece_g=profile.piece_g,
        flour_class=profile.flour_class,
        is_whole_grain=bool(profile.is_whole_grain),
        diet_flags=tuple(profile.diet_flags or ()),
    )


class BakingService:
    def __init__(self, session: Session, group_id: UUID4) -> None:
        self.session = session
        self.group_id = group_id
        self.logger = get_logger()
        self._profiles: dict[str, tuple[FoodProfileModel, str | None]] | None = None

    # ------------------------------------------------------------ inputs

    def _food_profiles(self) -> dict[str, tuple[FoodProfileModel, str | None]]:
        if self._profiles is None:
            rows = self.session.execute(
                sa.select(FoodProfileModel, IngredientFoodModel.name)
                .join(IngredientFoodModel, IngredientFoodModel.id == FoodProfileModel.food_id)
                .where(FoodProfileModel.group_id == self.group_id)
            ).all()
            self._profiles = {str(p.food_id): (p, name) for p, name in rows}
        return self._profiles

    def _resolve(self, food_id: str | None, food_name: str | None) -> Composition | None:
        if not food_id:
            return None
        found = self._food_profiles().get(str(food_id))
        if not found:
            return None
        profile, stored_name = found
        return composition_from_profile(profile, food_name or stored_name)

    def _line_inputs(self, recipe: RecipeModel) -> list[LineInput]:
        inputs: list[LineInput] = []
        section: str | None = None
        for position, ing in enumerate(sorted(recipe.recipe_ingredient, key=lambda i: i.position or 0)):
            section = ing.title or section
            unit = ing.unit
            food = ing.food
            note = ing.note
            if ing.referenced_recipe_id and not (note or ing.original_text):
                note = getattr(ing.referenced_recipe, "name", None)
            inputs.append(
                LineInput(
                    reference_id=str(ing.reference_id) if ing.reference_id else None,
                    position=position,
                    section=section,
                    quantity=ing.quantity,
                    unit_name=unit.name if unit else None,
                    unit_abbreviation=unit.abbreviation if unit else None,
                    unit_standard_quantity=unit.standard_quantity if unit else None,
                    unit_standard_unit=unit.standard_unit if unit else None,
                    food_id=str(food.id) if food else None,
                    food_name=food.name if food else None,
                    note=note,
                    original_text=ing.original_text,
                )
            )
        return inputs

    def _overrides(self, recipe: RecipeModel) -> dict[str, BakingLineOverrideModel]:
        return {str(o.reference_id): o for o in recipe.baking_line_overrides}

    def _input_hash(
        self,
        recipe: RecipeModel,
        inputs: Sequence[LineInput],
        overrides: dict[str, BakingLineOverrideModel],
        kind_override: str | None,
    ) -> str:
        profiles = self._food_profiles()
        used = sorted({i.food_id for i in inputs if i.food_id and i.food_id in profiles})
        payload = {
            "v": RULES_VERSION,
            "name": recipe.name,
            "tags": sorted(t.name for t in recipe.tags),
            "cats": sorted(c.name for c in recipe.recipe_category),
            "yield": recipe.recipe_yield_quantity,
            "time": [recipe.total_time_seconds, recipe.prep_time_seconds, recipe.perform_time_seconds],
            "org": recipe.org_url,
            "extras": sorted((e.key_name, e.value) for e in recipe.extras),
            "kind": kind_override,
            "lines": [i.__dict__ for i in inputs],
            "over": sorted((k, o.grams, o.role, o.stage, o.hydration) for k, o in overrides.items() if k is not None),
            "foods": [
                [
                    f,
                    profiles[f][0].water_pct,
                    profiles[f][0].fat_pct,
                    profiles[f][0].sugar_pct,
                    profiles[f][0].density_g_per_ml,
                    profiles[f][0].piece_g,
                    profiles[f][0].flour_class,
                    profiles[f][0].is_whole_grain,
                    profiles[f][0].role,
                    profiles[f][0].diet_flags,
                ]
                for f in used
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

    # ------------------------------------------------------------ derivation

    def parse_recipe(self, recipe: RecipeModel) -> list[ParsedLine]:
        overrides = self._overrides(recipe)
        parsed: list[ParsedLine] = []
        for line in self._line_inputs(recipe):
            o = overrides.get(line.reference_id or "")
            override = LineOverride(grams=o.grams, role=o.role, stage=o.stage, hydration=o.hydration) if o else None
            parsed.append(
                parse_line(
                    line, section_stage_kind=section_stage(line.section), resolve=self._resolve, override=override
                )
            )
        return parsed

    @staticmethod
    def _apply_written_percents(parsed: list[ParsedLine]) -> None:
        """If no counted line has grams but every line gives a percentage and the flours add up to 100, use them."""
        dough = [p for p in parsed if p.stage in ("preferment", "dough", "inclusion") and not p.as_needed]
        if not dough or any(p.grams is not None for p in dough):
            return
        if any(p.written_percent is None for p in dough):
            return
        flour = sum(p.written_percent or 0 for p in dough if p.role in ("flour", "starter"))
        if abs(flour - 100) > 0.1:
            return
        for p in dough:
            p.grams, p.grams_source = p.written_percent, "percent"

    def _kind(self, recipe: RecipeModel, parsed: Sequence[ParsedLine]) -> str:
        dough = [p for p in parsed if p.stage in ("preferment", "dough", "inclusion")]
        has_flour = any(p.role in ("flour", "starter") for p in dough)
        # sourdough discard adds flavor, not lift
        leavened = any(
            p.role == "yeast" or (p.role == "starter" and "discard" not in p.text.lower()) for p in dough
        ) or any(p.stage == "preferment" and p.preferment_kind != "tangzhong" for p in dough)
        if not (has_flour and leavened):
            return "none"
        if _BATTER_RE.search(recipe.name or ""):
            return "none"
        words = [recipe.name, *(t.name for t in recipe.tags), *(c.name for c in recipe.recipe_category)]
        if any(_PIZZA_RE.search(w or "") for w in words):
            return "pizza"
        return "bread"

    def derive(self, recipe: RecipeModel, *, force: bool = False) -> BakingProfileModel:
        """Rebuild the profile and lines for one recipe. The caller commits."""
        profile = recipe.baking_profile
        kind_override = profile.kind_override if profile else None
        overrides = self._overrides(recipe)
        inputs = self._line_inputs(recipe)
        input_hash = self._input_hash(recipe, inputs, overrides, kind_override)
        if (
            profile is not None
            and not force
            and profile.input_hash == input_hash
            and profile.rules_version == RULES_VERSION
            and profile.status != "failed"
        ):
            profile.derived_at = _now()
            return profile

        if profile is None:
            profile = BakingProfileModel(session=self.session, group_id=recipe.group_id, recipe_id=recipe.id)
            self.session.add(profile)
            recipe.baking_profile = profile

        parsed = self.parse_recipe(recipe)
        self._apply_written_percents(parsed)
        detected = self._kind(recipe, parsed)
        kind = kind_override or detected
        extras = {e.key_name: e.value for e in recipe.extras}

        result = formula.compute(formula.from_parsed(parsed))
        reasons: list[str] = []
        status = "ready"
        if kind == "none":
            status = "not_dough"
        else:
            missing = [p.display_name for p in parsed if p.needs_attention]
            reasons.extend(f"missing_grams:{name}" for name in missing)
            if result.flour_g <= 0:
                reasons.append("no_flour_weight")
            has_sections = any(p.section for p in parsed)
            if not has_sections:
                reasons.extend(f"not_dough_line:{name}" for name in _flat_list_extras(parsed, overrides))
            if reasons:
                status = "needs_review"

        flour_g = result.flour_g
        dough_g = result.dough_g
        shape = shape_for(recipe.name or "")
        fallback_piece = _SHAPE_WEIGHTS.get(shape)
        estimated = any(p.is_counted and (p.is_estimated or p.grams_source in ("volume", "piece")) for p in parsed)

        profile.kind = kind
        profile.status = status
        profile.review_reasons = reasons
        profile.is_estimated = estimated
        profile.flour_g = flour_g or None
        profile.dough_g = dough_g or None
        profile.piece_g = (
            formula.piece_weight(dough_g, recipe.recipe_yield_quantity, fallback_piece) if dough_g else None
        )
        has_metrics = flour_g > 0
        profile.total_pct = result.total_pct if has_metrics else None
        profile.hydration_listed = result.hydration_listed if has_metrics else None
        profile.hydration_effective = result.hydration_effective if has_metrics else None
        profile.fat_pct = result.fat_pct if has_metrics else None
        profile.sugar_pct = result.sugar_pct if has_metrics else None
        profile.egg_pct = result.egg_pct if has_metrics else None
        profile.dairy_pct = result.dairy_pct if has_metrics else None
        profile.salt_pct = result.salt_pct if has_metrics else None
        profile.whole_grain_pct = result.whole_grain_pct if has_metrics else None
        profile.prefermented_flour_pct = result.prefermented_flour_pct if has_metrics else None
        profile.flour_mix = result.flour_mix if has_metrics else {}
        profile.enrichment_level = result.enrichment_level if has_metrics and kind != "none" else None
        profile.shelf = result.shelf if has_metrics and kind == "bread" else None
        profile.leavening = result.leavening if kind != "none" else None
        profile.preferment_kind = result.preferment_kind if kind != "none" else None
        profile.shape_family = shape if kind != "none" else None
        profile.total_minutes = self._total_minutes(recipe)
        profile.source_key = source_key_for(recipe.org_url, extras)
        profile.input_hash = input_hash
        profile.derived_at = _now()
        profile.rules_version = RULES_VERSION

        self._replace_lines(recipe, parsed, flour_g)
        return profile

    def _replace_lines(self, recipe: RecipeModel, parsed: Sequence[ParsedLine], flour_g: float) -> None:
        recipe.baking_lines.clear()
        self.session.flush()
        for p in parsed:
            grams = None if p.as_needed else p.grams
            comp = p.composition
            water_g = fat_g = sugar_g = None
            if grams is not None:
                if p.role == "starter":
                    h = p.starter_hydration if p.starter_hydration is not None else formula.DEFAULT_STARTER_HYDRATION
                    water_g = grams * h / (100 + h)
                    fat_g = sugar_g = 0.0
                else:
                    water_g = grams * comp.water_pct / 100
                    fat_g = grams * comp.fat_pct / 100
                    sugar_g = grams * comp.sugar_pct / 100
            stage = p.stage
            if p.role == "starter" and stage == "dough":
                stage = "preferment"
            recipe.baking_lines.append(
                BakingLineModel(
                    session=self.session,
                    group_id=recipe.group_id,
                    recipe_id=recipe.id,
                    reference_id=p.reference_id,
                    position=p.position,
                    food_id=p.food_id,
                    display_name=p.display_name[:200],
                    section=p.section,
                    role=p.role,
                    stage=stage,
                    preferment_kind=p.preferment_kind or ("levain" if p.role == "starter" else None),
                    grams=grams,
                    percent=(grams / flour_g * 100) if grams is not None and flour_g > 0 else None,
                    grams_source=p.grams_source if grams is not None else "none",
                    is_estimated=p.is_estimated,
                    water_g=water_g,
                    fat_g=fat_g,
                    sugar_g=sugar_g,
                    flour_class=comp.flour_class,
                    is_whole_grain=comp.is_whole_grain,
                    is_dairy=comp.is_dairy,
                    is_listed_liquid=p.role == "liquid" and comp.is_listed_liquid,
                )
            )

    @staticmethod
    def _total_minutes(recipe: RecipeModel) -> int | None:
        if recipe.total_time_seconds:
            return round(recipe.total_time_seconds / 60)
        parts = [s for s in (recipe.prep_time_seconds, recipe.perform_time_seconds) if s]
        if parts:
            return round(sum(parts) / 60)
        durations = [getattr(i, "duration_seconds", None) or 0 for i in recipe.recipe_instructions]
        return round(sum(durations) / 60) if any(durations) else None

    def derive_safely(self, recipe_id: UUID4, *, force: bool = False) -> BakingProfileModel | None:
        """Derive and commit. Never raises: a failure writes status `failed` and logs the error."""
        try:
            recipe = self.session.get(RecipeModel, recipe_id)
            if recipe is None or recipe.group_id != self.group_id:
                return None
            profile = self.derive(recipe, force=force)
            self.session.commit()
            return profile
        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Baking profile failed for recipe {recipe_id}: {e}")
            return self._mark_failed(recipe_id, str(e))

    def _mark_failed(self, recipe_id: UUID4, message: str) -> BakingProfileModel | None:
        try:
            profile = self.session.scalar(
                sa.select(BakingProfileModel).where(BakingProfileModel.recipe_id == recipe_id)
            )
            if profile is None:
                if self.session.get(RecipeModel, recipe_id) is None:
                    return None
                profile = BakingProfileModel(session=self.session, group_id=self.group_id, recipe_id=recipe_id)
                self.session.add(profile)
            profile.status = "failed"
            profile.review_reasons = [f"error:{message[:200]}"]
            profile.derived_at = _now()
            profile.rules_version = RULES_VERSION
            profile.input_hash = None
            self.session.commit()
            return profile
        except Exception:
            self.session.rollback()
            self.logger.exception(f"Could not mark baking profile failed for recipe {recipe_id}")
            return None

    # ------------------------------------------------------------ sync

    def _load_query(self):
        return (
            sa.select(RecipeModel)
            .options(
                selectinload(RecipeModel.recipe_ingredient).selectinload(RecipeIngredientModel.unit),
                selectinload(RecipeModel.recipe_ingredient).selectinload(RecipeIngredientModel.food),
                selectinload(RecipeModel.tags),
                selectinload(RecipeModel.recipe_category),
                selectinload(RecipeModel.extras),
                selectinload(RecipeModel.baking_profile),
                selectinload(RecipeModel.baking_line_overrides),
                selectinload(RecipeModel.baking_lines),
            )
            .where(RecipeModel.group_id == self.group_id)
        )

    def stale_recipe_ids(self) -> list[UUID4]:
        profile = aliased(BakingProfileModel)
        changed_at = sa.func.coalesce(RecipeModel.date_updated, RecipeModel.update_at)
        stmt = (
            sa.select(RecipeModel.id)
            .outerjoin(profile, profile.recipe_id == RecipeModel.id)
            .where(RecipeModel.group_id == self.group_id)
            .where(
                sa.or_(
                    profile.id.is_(None),
                    profile.derived_at.is_(None),
                    profile.rules_version != RULES_VERSION,
                    profile.derived_at < changed_at,
                    profile.derived_at < RecipeModel.update_at,
                )
            )
        )
        return list(self.session.scalars(stmt))

    def sync(self, recipe_ids: Iterable[UUID4] | None = None, *, force: bool = False) -> dict[str, int]:
        """Derive the given recipes, or every stale recipe in the group, in batches."""
        ids = list(recipe_ids) if recipe_ids is not None else self.stale_recipe_ids()
        report = {"checked": 0, "derived": 0, "failed": 0}
        for start in range(0, len(ids), BATCH_SIZE):
            batch = ids[start : start + BATCH_SIZE]
            recipes = self.session.scalars(self._load_query().where(RecipeModel.id.in_(batch))).all()
            for recipe in recipes:
                report["checked"] += 1
                recipe_id = recipe.id
                try:
                    before = recipe.baking_profile.input_hash if recipe.baking_profile else None
                    profile = self.derive(recipe, force=force)
                    changed = profile.input_hash != before or force
                    self.session.commit()
                    report["derived"] += int(changed)
                except Exception as e:
                    self.session.rollback()
                    self.logger.exception(f"Baking profile failed for recipe {recipe_id}: {e}")
                    report["failed"] += 1
                    self._mark_failed(recipe_id, "derivation error")
        return report

    def all_recipe_ids(self) -> list[UUID4]:
        return list(self.session.scalars(sa.select(RecipeModel.id).where(RecipeModel.group_id == self.group_id)))

    def mark_stale_for_foods(self, food_ids: Iterable[UUID4]) -> int:
        ids = list(food_ids)
        if not ids:
            return 0
        recipe_ids = sa.select(RecipeIngredientModel.recipe_id).where(RecipeIngredientModel.food_id.in_(ids))
        return self._mark_stale(recipe_ids)

    def mark_stale_for_unit(self, unit_id: UUID4) -> int:
        recipe_ids = sa.select(RecipeIngredientModel.recipe_id).where(RecipeIngredientModel.unit_id == unit_id)
        return self._mark_stale(recipe_ids)

    def _mark_stale(self, recipe_ids_select) -> int:
        result = self.session.execute(
            sa.update(BakingProfileModel)
            .where(BakingProfileModel.group_id == self.group_id)
            .where(BakingProfileModel.recipe_id.in_(recipe_ids_select))
            .values(derived_at=None, input_hash=None)
            .execution_options(synchronize_session=False)
        )
        self.session.commit()
        return int(getattr(result, "rowcount", 0) or 0)

    # ------------------------------------------------------------ overrides

    def set_overrides(
        self,
        recipe: RecipeModel,
        lines: Sequence[dict],
        clear_reference_ids: Sequence[UUID4] = (),
        kind: str | None = None,
        clear_kind: bool = False,
    ) -> BakingProfileModel:
        existing = self._overrides(recipe)
        valid_refs = {str(i.reference_id) for i in recipe.recipe_ingredient if i.reference_id}
        for clear_ref in clear_reference_ids:
            if (row := existing.pop(str(clear_ref), None)) is not None:
                recipe.baking_line_overrides.remove(row)
        for item in lines:
            ref = str(item["reference_id"])
            if ref not in valid_refs:
                raise ValueError(f"unknown ingredient reference {ref}")
            row = existing.get(ref)
            if row is None:
                row = BakingLineOverrideModel(
                    session=self.session,
                    group_id=recipe.group_id,
                    recipe_id=recipe.id,
                    reference_id=item["reference_id"],
                )
                recipe.baking_line_overrides.append(row)
                existing[ref] = row
            row.grams = item.get("grams")
            row.role = item.get("role")
            row.stage = item.get("stage")
            row.hydration = item.get("hydration")
        self.session.flush()
        if recipe.baking_profile is None:
            self.derive(recipe, force=True)
        if clear_kind:
            recipe.baking_profile.kind_override = None  # type: ignore[union-attr]
        elif kind:
            recipe.baking_profile.kind_override = kind  # type: ignore[union-attr]
        profile = self.derive(recipe, force=True)
        self.session.commit()
        return profile

    # ------------------------------------------------------------ visibility

    @staticmethod
    def visible_clause(household_id: UUID4 | None) -> sa.ColumnElement[bool]:
        """Recipes from the user's own household, plus recipes another household marked public."""
        public = RecipeModel.settings.has(RecipeSettings.public.is_(True))
        if household_id is None:
            return public
        return sa.or_(RecipeModel.user.has(User.household_id == household_id), public)

    # ------------------------------------------------------------ reads

    LAZY_SYNC_LIMIT = 25

    def _read_query(self, household_id: UUID4 | None):
        return (
            sa.select(BakingProfileModel)
            .join(RecipeModel, RecipeModel.id == BakingProfileModel.recipe_id)
            .where(BakingProfileModel.group_id == self.group_id)
            .where(RecipeModel.group_id == self.group_id)
            .where(self.visible_clause(household_id))
            .options(
                contains_eager(BakingProfileModel.recipe).selectinload(RecipeModel.tags),
                contains_eager(BakingProfileModel.recipe).selectinload(RecipeModel.recipe_category),
                contains_eager(BakingProfileModel.recipe).selectinload(RecipeModel.user),
            )
        )

    def pending_count(self) -> int:
        return len(self.stale_recipe_ids())

    def sync_small(self) -> int:
        """Derive stale recipes before a read when only a few are waiting. The backfill task handles the rest."""
        stale = self.stale_recipe_ids()
        if stale and len(stale) <= self.LAZY_SYNC_LIMIT:
            self.sync(stale)
            return 0
        return len(stale)

    def list_profiles(
        self,
        household_id: UUID4 | None,
        *,
        kinds: Sequence[str] = ("bread", "pizza"),
        statuses: Sequence[str] = ("ready",),
        query_filter: str | None = None,
        page: int = 1,
        per_page: int = -1,
    ) -> tuple[list[BakingProfileModel], int]:
        from mealie.services.query_filter.builder import QueryFilterBuilder

        stmt = self._read_query(household_id)
        if kinds:
            stmt = stmt.where(BakingProfileModel.kind.in_(list(kinds)))
        if statuses:
            stmt = stmt.where(BakingProfileModel.status.in_(list(statuses)))
        if query_filter:
            stmt = QueryFilterBuilder(query_filter).filter_query(stmt, model=BakingProfileModel)
        count = self.session.scalar(
            sa.select(sa.func.count()).select_from(
                stmt.order_by(None).with_only_columns(BakingProfileModel.id).distinct().subquery()
            )
        )
        stmt = stmt.order_by(RecipeModel.name)
        if per_page > 0:
            stmt = stmt.offset((max(page, 1) - 1) * per_page).limit(per_page)
        return list(self.session.scalars(stmt).unique()), int(count or 0)

    def get_visible_recipe(self, slug: str, household_id: UUID4 | None) -> RecipeModel | None:
        return self.session.scalar(
            sa.select(RecipeModel)
            .where(RecipeModel.group_id == self.group_id)
            .where(RecipeModel.slug == slug)
            .where(self.visible_clause(household_id))
        )

    def ensure_fresh(self, recipe: RecipeModel) -> BakingProfileModel | None:
        """Lazy sync on read: rebuild when the recipe changed after the last derivation."""
        profile = recipe.baking_profile
        changes = [d for d in (recipe.date_updated, recipe.update_at) if d is not None]
        if (
            profile is None
            or profile.derived_at is None
            or profile.rules_version != RULES_VERSION
            or (changes and profile.derived_at < max(changes))
        ):
            return self.derive_safely(recipe.id)
        return profile

    def similar(self, profile: BakingProfileModel, household_id: UUID4 | None) -> list[tuple[str, BakingProfileModel]]:
        if profile.status != "ready" or profile.hydration_effective is None:
            return []
        others, _ = self.list_profiles(household_id, kinds=(profile.kind,), statuses=("ready",))
        by_id = {str(p.recipe_id): p for p in others if p.recipe_id != profile.recipe_id}
        candidates = [(rid, traits_for(p)) for rid, p in by_id.items() if p.hydration_effective is not None]
        origin = traits_for(profile)
        out: list[tuple[str, BakingProfileModel]] = []
        for direction in formula.SIMILAR_DIRECTIONS:
            found = formula.nearest_in_direction(origin, candidates, direction)
            if found:
                out.append((direction, by_id[found]))
        return out


def traits_for(profile: BakingProfileModel) -> formula.Traits:
    return formula.Traits(
        hydration=profile.hydration_effective or 0.0,
        fat=profile.fat_pct or 0.0,
        sugar=profile.sugar_pct or 0.0,
        egg=profile.egg_pct or 0.0,
        dairy=profile.dairy_pct or 0.0,
        whole_grain=profile.whole_grain_pct or 0.0,
        sourdough=formula.sourdough_trait(profile.leavening),
    )
