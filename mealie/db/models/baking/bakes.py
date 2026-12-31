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
    from ..users.users import User


class DoughBatchModel(SqlAlchemyBase, BaseMixins):
    """One batch of dough: the formula, the grams to weigh, and the plan to have it ready."""

    __tablename__ = "dough_batches"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    household_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    recipe_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    ball_count: Mapped[int] = mapped_column(Integer, default=1)
    form: Mapped[str] = mapped_column(String, default="round")
    diameter_in: Mapped[float | None] = mapped_column(Float)
    length_in: Mapped[float | None] = mapped_column(Float)
    width_in: Mapped[float | None] = mapped_column(Float)
    ball_g: Mapped[float] = mapped_column(Float, default=0)
    thickness_g_per_sqin: Mapped[float | None] = mapped_column(Float)
    formula: Mapped[dict] = mapped_column(sa.JSON, default=dict)
    process: Mapped[dict] = mapped_column(sa.JSON, default=dict)
    grams: Mapped[list] = mapped_column(sa.JSON, default=list)
    timeline: Mapped[list] = mapped_column(sa.JSON, default=list)
    mode: Mapped[str] = mapped_column(String, default="now")
    ready_by: Mapped[datetime | None] = mapped_column(NaiveDateTime)
    started_at: Mapped[datetime | None] = mapped_column(NaiveDateTime)
    status: FilterableColumn[str] = mapped_column(String, default="planned")
    notes: Mapped[str | None] = mapped_column(String)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BakeLogModel(SqlAlchemyBase, BaseMixins):
    """One bake: what went in the oven, how it was baked, and how it came out."""

    __tablename__ = "bake_logs"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    group_id: FilterableColumn[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    household_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    user: Mapped[User | None] = orm.relationship("User")
    recipe_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("recipes.id", ondelete="SET NULL"), index=True
    )
    batch_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("dough_batches.id", ondelete="SET NULL"), index=True
    )
    pizza_build_id: FilterableColumn[GUID | None] = mapped_column(
        GUID, ForeignKey("pizza_builds.id", ondelete="SET NULL"), index=True
    )
    based_on_id: FilterableColumn[GUID | None] = mapped_column(GUID, ForeignKey("bake_logs.id", ondelete="SET NULL"))
    title: Mapped[str | None] = mapped_column(String)
    baked_at: Mapped[datetime] = mapped_column(NaiveDateTime, nullable=False)
    oven_temp_f: Mapped[float | None] = mapped_column(Float)
    bake_minutes: Mapped[float | None] = mapped_column(Float)
    surface: Mapped[str | None] = mapped_column(String)
    rack: Mapped[str | None] = mapped_column(String)
    preheat_minutes: Mapped[float | None] = mapped_column(Float)
    formula: Mapped[dict | None] = mapped_column(sa.JSON)
    process: Mapped[dict | None] = mapped_column(sa.JSON)
    experiment: Mapped[str | None] = mapped_column(String)
    rating: Mapped[int | None] = mapped_column(Integer)
    tags: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    is_best: Mapped[bool] = mapped_column(Boolean, default=False)

    photos: Mapped[list[BakeLogPhotoModel]] = orm.relationship(
        "BakeLogPhotoModel",
        back_populates="bake_log",
        cascade="all, delete-orphan",
        order_by="BakeLogPhotoModel.position",
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BakeLogPhotoModel(SqlAlchemyBase, BaseMixins):
    __tablename__ = "bake_log_photos"
    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    bake_log_id: FilterableColumn[GUID] = mapped_column(
        GUID, ForeignKey("bake_logs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bake_log: Mapped[BakeLogModel] = orm.relationship("BakeLogModel", back_populates="photos")
    position: Mapped[int] = mapped_column(Integer, default=0)
    tag: Mapped[str] = mapped_column(String, default="other")
    file_name: Mapped[str] = mapped_column(String, nullable=False)

    @auto_init()
    def __init__(self, **_) -> None:
        pass
