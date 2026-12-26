from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, orm
from sqlalchemy.orm import Mapped, mapped_column

from mealie.db.models._model_base import BaseMixins, FilterableColumn, SqlAlchemyBase

from .._model_utils.auto_init import auto_init
from .._model_utils.guid import GUID

if TYPE_CHECKING:
    from ..recipe.ingredient import IngredientFoodModel


class FoodProfileModel(SqlAlchemyBase, BaseMixins):
    """Composition, taste and texture of one food, for dough math and flavor pairing."""

    __tablename__ = "food_profiles"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    food_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    food: Mapped[IngredientFoodModel] = orm.relationship("IngredientFoodModel", back_populates="food_profile")

    water_pct: Mapped[float | None] = mapped_column(Float)
    fat_pct: Mapped[float | None] = mapped_column(Float)
    sugar_pct: Mapped[float | None] = mapped_column(Float)
    protein_pct: Mapped[float | None] = mapped_column(Float)
    density_g_per_ml: Mapped[float | None] = mapped_column(Float)
    piece_g: Mapped[float | None] = mapped_column(Float)
    flour_class: FilterableColumn[str | None] = mapped_column(String)
    is_whole_grain: Mapped[bool] = mapped_column(Boolean, default=False)
    role: FilterableColumn[str | None] = mapped_column(String)

    salt: Mapped[int] = mapped_column(Integer, default=0)
    sweet: Mapped[int] = mapped_column(Integer, default=0)
    acid: Mapped[int] = mapped_column(Integer, default=0)
    bitter: Mapped[int] = mapped_column(Integer, default=0)
    umami: Mapped[int] = mapped_column(Integer, default=0)
    fat: Mapped[int] = mapped_column(Integer, default=0)
    heat: Mapped[int] = mapped_column(Integer, default=0)
    intensity: Mapped[int] = mapped_column(Integer, default=1)
    moisture: Mapped[int] = mapped_column(Integer, default=0)
    texture: Mapped[str] = mapped_column(String, default="none")
    melt: Mapped[int | None] = mapped_column(Integer)
    browning: Mapped[int | None] = mapped_column(Integer)
    season_months: Mapped[list[int] | None] = mapped_column(sa.JSON)
    diet_flags: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    is_customized: Mapped[bool] = mapped_column(Boolean, default=False)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class FoodAffinityModel(SqlAlchemyBase, BaseMixins):
    """A pairing between two foods. food_a_id is always the smaller id."""

    __tablename__ = "food_affinities"
    __table_args__ = (
        sa.UniqueConstraint("group_id", "food_a_id", "food_b_id", "source", name="food_affinities_pair_source_key"),
        sa.CheckConstraint("food_a_id != food_b_id", name="food_affinities_no_self_pair"),
    )
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    food_a_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_b_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_a: Mapped[IngredientFoodModel] = orm.relationship(
        "IngredientFoodModel", foreign_keys=[food_a_id], back_populates="affinities_as_a"
    )
    food_b: Mapped[IngredientFoodModel] = orm.relationship(
        "IngredientFoodModel", foreign_keys=[food_b_id], back_populates="affinities_as_b"
    )
    source: FilterableColumn[str] = mapped_column(String, nullable=False, index=True)
    level: Mapped[int | None] = mapped_column(Integer)
    strength: Mapped[float | None] = mapped_column(Float)
    is_clash: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(String)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class FoodAffinityGroupMemberModel(SqlAlchemyBase, BaseMixins):
    __tablename__ = "food_affinity_group_members"
    __table_args__ = (sa.UniqueConstraint("affinity_group_id", "food_id", name="food_affinity_group_members_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    affinity_group_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("food_affinity_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    affinity_group: Mapped[FoodAffinityGroupModel] = orm.relationship(
        "FoodAffinityGroupModel", back_populates="members"
    )
    food: Mapped[IngredientFoodModel] = orm.relationship(
        "IngredientFoodModel", back_populates="affinity_group_memberships"
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class FoodAffinityGroupModel(SqlAlchemyBase, BaseMixins):
    """Three or more foods that belong together, such as tomato, mozzarella and basil."""

    __tablename__ = "food_affinity_groups"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    level: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String)
    members: Mapped[list[FoodAffinityGroupMemberModel]] = orm.relationship(
        FoodAffinityGroupMemberModel, back_populates="affinity_group", cascade="all, delete-orphan"
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass
