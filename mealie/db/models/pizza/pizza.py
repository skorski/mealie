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
    from ..recipe.ingredient import IngredientFoodModel
    from ..recipe.recipe import RecipeModel


class PizzaStyleModel(SqlAlchemyBase, BaseMixins):
    """A pizza base: its size, dough load, layer order and the rules the recommender uses."""

    __tablename__ = "pizza_styles"
    __table_args__ = (sa.UniqueConstraint("group_id", "key", name="pizza_styles_group_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    key: FilterableColumn[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String)
    position: Mapped[int] = mapped_column(Integer, default=0)
    dough_recipe_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="SET NULL"), index=True
    )

    form: Mapped[str] = mapped_column(String, nullable=False, default="round")
    diameter_in: Mapped[float | None] = mapped_column(Float)
    length_in: Mapped[float | None] = mapped_column(Float)
    width_in: Mapped[float | None] = mapped_column(Float)
    hydration_pct: Mapped[float | None] = mapped_column(Float)
    salt_pct: Mapped[float | None] = mapped_column(Float)
    oil_pct: Mapped[float | None] = mapped_column(Float)
    dough_g_per_sqin: Mapped[float] = mapped_column(Float, nullable=False)
    sauce_g_per_sqin: Mapped[float] = mapped_column(Float, nullable=False)
    cheese_g_per_sqin: Mapped[float] = mapped_column(Float, nullable=False)
    layer_order: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    cheese_to_edge: Mapped[bool] = mapped_column(Boolean, default=False)
    cut: Mapped[str] = mapped_column(String, default="wedge")
    bake_note: Mapped[str | None] = mapped_column(String)

    moisture_budget: Mapped[int] = mapped_column(Integer, nullable=False)
    max_toppings: Mapped[int] = mapped_column(Integer, nullable=False)
    preferred_sauces: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    preferred_cheeses: Mapped[list[str]] = mapped_column(sa.JSON, default=list)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class PizzaComponentModel(SqlAlchemyBase, BaseMixins):
    """A food in a pizza role. The food carries the taste profile and the affinities."""

    __tablename__ = "pizza_components"
    __table_args__ = (sa.UniqueConstraint("group_id", "key", name="pizza_components_group_key"),)
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    key: FilterableColumn[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    slot: FilterableColumn[str] = mapped_column(String, nullable=False, index=True)
    food_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("ingredient_foods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food: Mapped[IngredientFoodModel] = orm.relationship("IngredientFoodModel", back_populates="pizza_components")
    recipe_id: FilterableColumn[GUID | None] = mapped_column(GUID, ForeignKey("recipes.id", ondelete="SET NULL"))

    amount_g_per_sqin: Mapped[float | None] = mapped_column(Float)
    precook: Mapped[bool] = mapped_column(Boolean, default=False)
    precook_note: Mapped[str | None] = mapped_column(String)
    accent_only: Mapped[bool] = mapped_column(Boolean, default=False)
    # set when this role differs from the food profile, such as a sauce used as a dry drizzle
    moisture: Mapped[int | None] = mapped_column(Integer)
    texture: Mapped[str | None] = mapped_column(String)
    # cheese only: how well it melts as the whole cheese layer, 0 not at all to 3 fully
    melt: Mapped[int | None] = mapped_column(Integer)
    # cheese only: where it goes as the second, accent cheese: under, mixed, dollops or after
    accent_placement: Mapped[str | None] = mapped_column(String)

    profile_parts: Mapped[list[PizzaProfilePartModel]] = orm.relationship(
        "PizzaProfilePartModel", back_populates="component", cascade="all, delete-orphan"
    )
    build_parts: Mapped[list[PizzaBuildPartModel]] = orm.relationship(
        "PizzaBuildPartModel", back_populates="component", cascade="all, delete-orphan"
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class PizzaProfileModel(SqlAlchemyBase, BaseMixins):
    """The components found in one pizza recipe. Rebuilt by the service when the recipe changes."""

    __tablename__ = "pizza_profiles"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    recipe_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    recipe: Mapped[RecipeModel] = orm.relationship("RecipeModel", back_populates="pizza_profile")
    style_id: FilterableColumn[GUID | None] = mapped_column(GUID, ForeignKey("pizza_styles.id", ondelete="SET NULL"))
    style_override_id: Mapped[GUID | None] = mapped_column(GUID, ForeignKey("pizza_styles.id", ondelete="SET NULL"))
    status: FilterableColumn[str] = mapped_column(String, nullable=False, default="ready", index=True)
    unmatched_foods: Mapped[list[dict]] = mapped_column(sa.JSON, default=list)
    use_as_reference: Mapped[bool] = mapped_column(Boolean, default=True)
    input_hash: Mapped[str | None] = mapped_column(String)
    derived_at: Mapped[datetime | None] = mapped_column(NaiveDateTime)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class PizzaProfilePartModel(SqlAlchemyBase, BaseMixins):
    """One component found in a pizza recipe."""

    __tablename__ = "pizza_profile_parts"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    recipe_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipe: Mapped[RecipeModel] = orm.relationship("RecipeModel", back_populates="pizza_profile_parts")
    component_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("pizza_components.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component: Mapped[PizzaComponentModel] = orm.relationship("PizzaComponentModel", back_populates="profile_parts")
    slot: Mapped[str] = mapped_column(String, nullable=False)
    grams: Mapped[float | None] = mapped_column(Float)
    reference_id: Mapped[GUID | None] = mapped_column(GUID)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class PizzaBuildModel(SqlAlchemyBase, BaseMixins):
    """A pizza a user put together, with its size, count, score and rating."""

    __tablename__ = "pizza_builds"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    household_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    style_id: FilterableColumn[GUID | None] = mapped_column(GUID, ForeignKey("pizza_styles.id", ondelete="SET NULL"))
    pizza_count: Mapped[int] = mapped_column(Integer, default=1)
    diameter_in: Mapped[float | None] = mapped_column(Float)
    length_in: Mapped[float | None] = mapped_column(Float)
    width_in: Mapped[float | None] = mapped_column(Float)
    dough_g_per_sqin: Mapped[float | None] = mapped_column(Float)
    recipe_id: FilterableColumn[GUID | None] = mapped_column(GUID, ForeignKey("recipes.id", ondelete="SET NULL"))
    rating: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(String)
    score: Mapped[float | None] = mapped_column(Float)
    score_detail: Mapped[dict] = mapped_column(sa.JSON, default=dict)

    parts: Mapped[list[PizzaBuildPartModel]] = orm.relationship(
        "PizzaBuildPartModel",
        back_populates="build",
        cascade="all, delete-orphan",
        order_by="PizzaBuildPartModel.position",
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class PizzaBuildPartModel(SqlAlchemyBase, BaseMixins):
    __tablename__ = "pizza_build_parts"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    build_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("pizza_builds.id", ondelete="CASCADE"), nullable=False, index=True
    )
    build: Mapped[PizzaBuildModel] = orm.relationship("PizzaBuildModel", back_populates="parts")
    component_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("pizza_components.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component: Mapped[PizzaComponentModel] = orm.relationship("PizzaComponentModel", back_populates="build_parts")
    position: Mapped[int] = mapped_column(Integer, default=0)
    was_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    amount_g: Mapped[float | None] = mapped_column(Float)
    # "accent" for the second cheese, else empty; placement says where the accent cheese goes
    role: Mapped[str | None] = mapped_column(String)
    placement: Mapped[str | None] = mapped_column(String)

    @auto_init()
    def __init__(self, **_) -> None:
        pass
