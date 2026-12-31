"""Crust families, the published formulas behind them, and the crust recipes of a group.

A crust is a recipe whose extras hold a `crust` key: a JSON object with the crust family, the styles it
serves, its size, baker's percentages, bake settings and process defaults.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel
from sqlalchemy.orm import Session

from mealie.db.models.recipe.api_extras import ApiExtras
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.schema.pizza.crusts import (
    CrustCatalogOut,
    CrustFamilyOut,
    CrustOut,
    CrustParamChoice,
    CrustParamRange,
    CrustSourceOut,
)
from mealie.services.baking.baking_service import CRUST_EXTRAS_KEY, BakingService

RESOURCES = Path(__file__).parents[2] / "repos" / "seed" / "resources" / "pizza"
LOW_CONFIDENCE_SOURCES = 3


class CrustBake(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    temperature_f: float | None = None
    time_minutes: float | None = None
    container: str | None = None


class CrustExtras(BaseModel):
    """The `crust` recipe extra, stored as a JSON string with camelCase keys."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    family: str
    styles: list[str] = []
    thickness_g_per_sqin: float | None = Field(default=None, alias="thicknessGPerSqIn")
    form: str = "round"
    diameter_in: float | None = None
    length_in: float | None = None
    width_in: float | None = None
    size_label: str | None = None
    bakers_percent: dict[str, float] = {}
    bake: CrustBake = CrustBake()
    process: dict[str, float] = {}
    flex: dict[str, dict[str, Any]] = {}
    based_on_recipe_id: UUID | None = None
    based_on_bake_id: UUID | None = None

    def to_json(self) -> str:
        return self.model_dump_json(by_alias=True, exclude_none=True)

    @classmethod
    def parse(cls, value: str | None) -> CrustExtras | None:
        if not value:
            return None
        try:
            return cls.model_validate_json(value)
        except ValidationError:
            return None


def crust_extras_from_seed(data: dict[str, Any]) -> CrustExtras:
    """The crust extra of a seed recipe: its `crust` block plus its `bake` block."""
    return CrustExtras.model_validate({**data["crust"], "bake": data.get("bake") or {}})


def _family_out(key: str, raw: dict[str, Any]) -> CrustFamilyOut:
    params = raw.get("params", {})
    sources = int(raw.get("sources") or 0)
    return CrustFamilyOut(
        key=key,
        label=raw["label"],
        reference=bool(raw.get("reference")),
        sources=sources,
        low_confidence=sources < LOW_CONFIDENCE_SOURCES,
        house_recipe_keys=list(raw.get("houseRecipe") or []),
        params={k: CrustParamRange.model_validate(v) for k, v in params.items() if "min" in v},
        choices={k: CrustParamChoice.model_validate(v) for k, v in params.items() if "options" in v},
    )


@cache
def crust_families() -> tuple[CrustFamilyOut, ...]:
    raw = json.loads((RESOURCES / "crust_ranges.json").read_text(encoding="utf-8"))
    return tuple(_family_out(key, family) for key, family in raw["families"].items())


@cache
def crust_sources() -> tuple[CrustSourceOut, ...]:
    raw = json.loads((RESOURCES / "crust_sources.json").read_text(encoding="utf-8"))
    return tuple(CrustSourceOut.model_validate(s) for s in raw["sources"])


def crust_out(recipe: RecipeModel, extras: CrustExtras, user_id: UUID) -> CrustOut:
    return CrustOut(
        recipe_id=recipe.id,
        slug=recipe.slug or "",
        name=recipe.name or "",
        description=recipe.description,
        family=extras.family,
        style_keys=extras.styles,
        thickness_g_per_sqin=extras.thickness_g_per_sqin,
        form=extras.form,
        diameter_in=extras.diameter_in,
        length_in=extras.length_in,
        width_in=extras.width_in,
        size_label=extras.size_label,
        bakers_percent=extras.bakers_percent,
        bake_temp_f=extras.bake.temperature_f,
        bake_minutes=extras.bake.time_minutes,
        bake_container=extras.bake.container,
        process=extras.process,
        flex=extras.flex,
        is_mine=extras.based_on_recipe_id is not None and recipe.user_id == user_id,
        based_on_recipe_id=extras.based_on_recipe_id,
    )


class CrustCatalogService:
    def __init__(self, session: Session, group_id: UUID, household_id: UUID, user_id: UUID) -> None:
        self.session = session
        self.group_id = group_id
        self.household_id = household_id
        self.user_id = user_id

    def crust_rows(self) -> list[tuple[RecipeModel, CrustExtras]]:
        """The crust recipes that the user can see, by name."""
        rows = self.session.execute(
            sa.select(RecipeModel, ApiExtras.value)
            .join(ApiExtras, ApiExtras.recipee_id == RecipeModel.id)
            .where(RecipeModel.group_id == self.group_id)
            .where(ApiExtras.key_name == CRUST_EXTRAS_KEY)
            .where(BakingService.visible_clause(self.household_id))
            .order_by(RecipeModel.name)
        ).all()
        parsed = [(recipe, CrustExtras.parse(value)) for recipe, value in rows]
        return [(recipe, extras) for recipe, extras in parsed if extras is not None]

    def catalog(self) -> CrustCatalogOut:
        return CrustCatalogOut(
            families=list(crust_families()),
            crusts=[crust_out(recipe, extras, self.user_id) for recipe, extras in self.crust_rows()],
            sources=list(crust_sources()),
        )
