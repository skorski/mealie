"""The bake log: each bake of a recipe or a pizza build, how it was baked, how it came out, and the best bake."""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from mealie.db.models.baking.bakes import BakeLogModel, BakeLogPhotoModel
from mealie.db.models.pizza import PizzaBuildModel
from mealie.routes._base.permissions import forbidden, not_found
from mealie.schema.baking.bakes import BakeLogCreate, BakeLogOut, BakeLogUpdate, BakePhotoOut, BakeSummaryOut
from mealie.schema.recipe.recipe_timeline_events import RecipeTimelineEventCreate, TimelineEventType
from mealie.schema.response.responses import ErrorResponse
from mealie.services.baking.batches import DoughBatchService
from mealie.services.household_services.household_service import HouseholdService
from mealie.services.recipe.recipe_service import RecipeService

LIST_LIMIT = 100
TIMELINE_SUBJECT = "recipe.baked-this"


def photo_url(bake_id: UUID, file_name: str) -> str:
    return f"/api/media/bakes/{bake_id}/{file_name}"


def photo_out(photo: BakeLogPhotoModel) -> BakePhotoOut:
    return BakePhotoOut(
        id=photo.id, tag=photo.tag, position=photo.position, url=photo_url(photo.bake_log_id, photo.file_name)
    )


def bake_out(bake: BakeLogModel) -> BakeLogOut:
    fields = {name: getattr(bake, name) for name in BakeLogCreate.model_fields}
    return BakeLogOut(
        **fields,
        id=bake.id,
        group_id=bake.group_id,
        household_id=bake.household_id,
        user_id=bake.user_id,
        user_name=bake.user.full_name if bake.user else None,
        is_best=bake.is_best,
        photos=[photo_out(p) for p in bake.photos],
        created_at=bake.created_at,
        update_at=bake.update_at,
    )


def best_rating(bakes: Sequence[BakeLogModel], user_id: UUID) -> int | None:
    """The rating of the user's starred bake. If it has no rating, the highest rating of all the bakes."""
    starred = next((b.rating for b in bakes if b.is_best and b.user_id == user_id and b.rating), None)
    if starred is not None:
        return starred
    return max((b.rating for b in bakes if b.rating), default=None)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class BakeLogService:
    def __init__(self, session: Session, recipe_service: RecipeService) -> None:
        self.session = session
        self.recipes = recipe_service
        self.user = recipe_service.user

    def _household_query(self) -> sa.Select[tuple[BakeLogModel]]:
        return (
            sa.select(BakeLogModel)
            .options(selectinload(BakeLogModel.photos), selectinload(BakeLogModel.user))
            .where(BakeLogModel.group_id == self.user.group_id)
            .where(BakeLogModel.household_id == self.user.household_id)
        )

    def get(self, bake_id: UUID) -> BakeLogModel:
        bake = self.session.get(BakeLogModel, bake_id)
        if bake is None or bake.group_id != self.user.group_id or bake.household_id != self.user.household_id:
            raise not_found("Bake not found")
        return bake

    def get_own(self, bake_id: UUID) -> BakeLogModel:
        bake = self.get(bake_id)
        if bake.user_id != self.user.id:
            raise forbidden("This bake belongs to a different user")
        return bake

    def _check_build(self, build_id: UUID | None) -> None:
        if build_id is None:
            return
        build = self.session.get(PizzaBuildModel, build_id)
        if build is None or build.group_id != self.user.group_id or build.household_id != self.user.household_id:
            raise not_found("Pizza build not found")

    def _check_refs(self, data: BakeLogCreate, current: BakeLogModel | None = None) -> None:
        """Checks the references that are new or changed. SQLite does not enforce the
        SET NULL foreign keys, so an unchanged reference can point at a deleted row."""

        def changed(field: str) -> UUID | None:
            value = getattr(data, field)
            if current is not None and value == getattr(current, field):
                return None
            return value

        batches = DoughBatchService(self.session, self.user)
        batches.check_recipe(changed("recipe_id"))
        if (batch_id := changed("batch_id")) is not None:
            batches.get(batch_id)
        self._check_build(changed("pizza_build_id"))
        if (based_on_id := changed("based_on_id")) is not None:
            self.get(based_on_id)

    def list_bakes(
        self, recipe_id: UUID | None, batch_id: UUID | None, pizza_build_id: UUID | None
    ) -> list[BakeLogOut]:
        query = self._household_query().order_by(BakeLogModel.baked_at.desc()).limit(LIST_LIMIT)
        filters = {
            BakeLogModel.recipe_id: recipe_id,
            BakeLogModel.batch_id: batch_id,
            BakeLogModel.pizza_build_id: pizza_build_id,
        }
        for column, value in filters.items():
            if value is not None:
                query = query.where(column == value)
        return [bake_out(b) for b in self.session.scalars(query)]

    def create(self, data: BakeLogCreate) -> BakeLogOut:
        self._check_refs(data)
        bake = BakeLogModel(
            session=self.session,
            group_id=self.user.group_id,
            household_id=self.user.household_id,
            user_id=self.user.id,
            baked_at=data.baked_at or datetime.now(UTC),
        )
        self._apply(bake, data)
        self.session.add(bake)
        self.session.commit()
        if bake.recipe_id is not None:
            self._record_on_timeline(bake.recipe_id, _utc(bake.baked_at))
        return bake_out(self.get(bake.id))

    def update(self, bake_id: UUID, data: BakeLogUpdate) -> BakeLogOut:
        bake = self.get(bake_id)
        if data.based_on_id == bake.id:
            raise HTTPException(400, detail=ErrorResponse.respond(message="A bake cannot be based on itself."))
        self._check_refs(data, current=bake)
        self._apply(bake, data)
        self.session.commit()
        return bake_out(bake)

    def delete(self, bake_id: UUID) -> BakeLogOut:
        bake = self.get(bake_id)
        out = bake_out(bake)
        self.session.delete(bake)
        self.session.commit()
        return out

    @staticmethod
    def _apply(bake: BakeLogModel, data: BakeLogCreate) -> None:
        for name in BakeLogCreate.model_fields:
            value = getattr(data, name)
            if name != "baked_at" or value is not None:
                setattr(bake, name, value)

    def _record_on_timeline(self, recipe_id: UUID, baked_at: datetime) -> None:
        """Add a "baked this" event to the recipe timeline, and move the recipe's last made date forward."""
        repos = self.recipes.repos
        repos.recipe_timeline_events.create(
            RecipeTimelineEventCreate(
                recipe_id=recipe_id,
                user_id=self.user.id,
                subject=f"{TIMELINE_SUBJECT}|{self.user.full_name}",
                event_type=TimelineEventType.info,
                timestamp=baked_at,
            )
        )
        household = HouseholdService(self.user.group_id, self.user.household_id, repos)
        current = household.get_household_recipe(str(recipe_id))
        last_made = current.last_made if current else None
        if last_made is None or _utc(last_made) < baked_at:
            self.recipes.update_last_made(recipe_id, baked_at)

    @staticmethod
    def _best_scope(bake: BakeLogModel) -> sa.ColumnElement[bool]:
        """The bakes that share a star with this bake: the same recipe, else the same pizza build."""
        if bake.recipe_id is not None:
            return BakeLogModel.recipe_id == bake.recipe_id
        return sa.and_(BakeLogModel.recipe_id.is_(None), BakeLogModel.pizza_build_id == bake.pizza_build_id)

    def summary(self, recipe_id: UUID | None, pizza_build_id: UUID | None) -> BakeSummaryOut:
        """The user's newest bake and starred bake of a recipe or a pizza build, and the household's bake count."""
        if recipe_id is not None:
            query = self._household_query().where(BakeLogModel.recipe_id == recipe_id)
        elif pizza_build_id is not None:
            query = self._household_query().where(BakeLogModel.pizza_build_id == pizza_build_id)
        else:
            raise HTTPException(400, detail=ErrorResponse.respond(message="Give a recipe or a pizza build."))
        mine = query.where(BakeLogModel.user_id == self.user.id)
        last = self.session.scalar(mine.order_by(BakeLogModel.baked_at.desc()).limit(1))
        best = self.session.scalar(mine.where(BakeLogModel.is_best.is_(True)).limit(1))
        count = self.session.scalar(sa.select(sa.func.count()).select_from(query.subquery())) or 0
        return BakeSummaryOut(last=bake_out(last) if last else None, best=bake_out(best) if best else None, count=count)

    def set_best(self, bake_id: UUID, best: bool) -> BakeLogOut:
        """Star or unstar a bake. A user has one starred bake for each recipe, else for each pizza build."""
        bake = self.get_own(bake_id)
        if best and (bake.recipe_id is not None or bake.pizza_build_id is not None):
            self.session.execute(
                sa.update(BakeLogModel)
                .where(BakeLogModel.user_id == self.user.id)
                .where(BakeLogModel.household_id == self.user.household_id)
                .where(self._best_scope(bake))
                .values(is_best=False)
            )
        bake.is_best = best
        self.session.commit()
        self.session.refresh(bake)
        return bake_out(bake)

    def build_stats(self, build_ids: Sequence[UUID]) -> dict[UUID, tuple[int | None, int]]:
        """The best rating and the bake count of each pizza build."""
        bakes = self.session.scalars(
            sa.select(BakeLogModel)
            .where(BakeLogModel.household_id == self.user.household_id)
            .where(BakeLogModel.pizza_build_id.in_(build_ids))
        ).all()
        by_build: dict[UUID, list[BakeLogModel]] = {}
        for bake in bakes:
            by_build.setdefault(bake.pizza_build_id, []).append(bake)  # type: ignore[arg-type]
        return {key: (best_rating(rows, self.user.id), len(rows)) for key, rows in by_build.items()}
