from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, orm
from sqlalchemy.orm import Mapped, mapped_column

from mealie.db.models._model_base import BaseMixins, FilterableColumn, SqlAlchemyBase

from .._model_utils.auto_init import auto_init
from .._model_utils.datetime import NaiveDateTime
from .._model_utils.guid import GUID

if TYPE_CHECKING:
    from ..recipe.recipe import RecipeModel


class BakingProfileModel(SqlAlchemyBase, BaseMixins):
    """Baker's percentages and traits derived from one recipe. The service can rebuild it at any time."""

    __tablename__ = "baking_profiles"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    recipe_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    recipe: Mapped[RecipeModel] = orm.relationship("RecipeModel", back_populates="baking_profile")

    kind: FilterableColumn[str] = mapped_column(String, nullable=False, default="none", index=True)
    kind_override: Mapped[str | None] = mapped_column(String)
    status: FilterableColumn[str] = mapped_column(String, nullable=False, default="not_dough", index=True)
    review_reasons: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False)

    flour_g: Mapped[float | None] = mapped_column(Float)
    dough_g: Mapped[float | None] = mapped_column(Float)
    piece_g: Mapped[float | None] = mapped_column(Float)
    total_pct: Mapped[float | None] = mapped_column(Float)
    hydration_listed: Mapped[float | None] = mapped_column(Float)
    hydration_effective: FilterableColumn[float | None] = mapped_column(Float, index=True)
    fat_pct: Mapped[float | None] = mapped_column(Float)
    sugar_pct: Mapped[float | None] = mapped_column(Float)
    egg_pct: Mapped[float | None] = mapped_column(Float)
    dairy_pct: Mapped[float | None] = mapped_column(Float)
    salt_pct: Mapped[float | None] = mapped_column(Float)
    whole_grain_pct: Mapped[float | None] = mapped_column(Float)
    prefermented_flour_pct: Mapped[float | None] = mapped_column(Float)
    flour_mix: Mapped[dict[str, float]] = mapped_column(sa.JSON, default=dict)

    enrichment_level: FilterableColumn[str | None] = mapped_column(String)
    shelf: FilterableColumn[str | None] = mapped_column(String, index=True)
    leavening: FilterableColumn[str | None] = mapped_column(String)
    preferment_kind: FilterableColumn[str | None] = mapped_column(String)
    shape_family: FilterableColumn[str | None] = mapped_column(String)
    total_minutes: Mapped[int | None] = mapped_column(Integer)
    source_key: FilterableColumn[str | None] = mapped_column(String)

    input_hash: Mapped[str | None] = mapped_column(String)
    derived_at: Mapped[datetime | None] = mapped_column(NaiveDateTime)
    rules_version: Mapped[int] = mapped_column(Integer, default=0)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BakingLineModel(SqlAlchemyBase, BaseMixins):
    """One ingredient line of a recipe, read as dough. Replaced on every rebuild."""

    __tablename__ = "baking_lines"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    recipe_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipe: Mapped[RecipeModel] = orm.relationship("RecipeModel", back_populates="baking_lines")
    reference_id: Mapped[GUID | None] = mapped_column(GUID)
    position: Mapped[int] = mapped_column(Integer, default=0)
    food_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="SET NULL"), index=True
    )
    display_name: Mapped[str] = mapped_column(String, default="")
    section: Mapped[str | None] = mapped_column(String)
    role: Mapped[str] = mapped_column(String, default="other")
    stage: Mapped[str] = mapped_column(String, default="dough")
    preferment_kind: Mapped[str | None] = mapped_column(String)
    grams: Mapped[float | None] = mapped_column(Float)
    percent: Mapped[float | None] = mapped_column(Float)
    grams_source: Mapped[str] = mapped_column(String, default="none")
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    water_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)
    sugar_g: Mapped[float | None] = mapped_column(Float)
    flour_class: Mapped[str | None] = mapped_column(String)
    is_whole_grain: Mapped[bool] = mapped_column(Boolean, default=False)
    is_dairy: Mapped[bool] = mapped_column(Boolean, default=False)
    is_listed_liquid: Mapped[bool] = mapped_column(Boolean, default=False)
    extra_kind: Mapped[str | None] = mapped_column(String)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BakingLineOverrideModel(SqlAlchemyBase, BaseMixins):
    """A user correction for one ingredient line. Rebuilds never change it."""

    __tablename__ = "baking_line_overrides"
    __table_args__ = (sa.UniqueConstraint("recipe_id", "reference_id", name="baking_line_overrides_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    recipe_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipe: Mapped[RecipeModel] = orm.relationship("RecipeModel", back_populates="baking_line_overrides")
    reference_id: Mapped[GUID] = mapped_column(GUID, nullable=False)
    grams: Mapped[float | None] = mapped_column(Float)
    role: Mapped[str | None] = mapped_column(String)
    stage: Mapped[str | None] = mapped_column(String)
    hydration: Mapped[float | None] = mapped_column(Float)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class DoughItemTypeModel(SqlAlchemyBase, BaseMixins):
    """A kind of piece to make from dough, such as a loaf, roll or bagel, with its default weight."""

    __tablename__ = "dough_item_types"
    __table_args__ = (sa.UniqueConstraint("group_id", "key", name="dough_item_types_group_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    key: FilterableColumn[str] = mapped_column(String, nullable=False)
    name: FilterableColumn[str] = mapped_column(String, nullable=False)
    plural_name: Mapped[str] = mapped_column(String, nullable=False)
    default_weight_g: Mapped[float] = mapped_column(Float, nullable=False)
    shape: Mapped[str] = mapped_column(String, nullable=False, default="loaf")
    strand_options: Mapped[list[int]] = mapped_column(sa.JSON, default=list)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BakingSeedRecordModel(SqlAlchemyBase, BaseMixins):
    """Remembers which seed items a group has received, so a deleted seed recipe does not come back."""

    __tablename__ = "baking_seed_records"
    __table_args__ = (sa.UniqueConstraint("group_id", "seed_key", name="baking_seed_records_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    seed_key: FilterableColumn[str] = mapped_column(String, nullable=False)

    @auto_init()
    def __init__(self, **_) -> None:
        pass
