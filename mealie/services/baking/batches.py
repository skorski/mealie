"""Dough batches: one record for each batch of dough that a household mixes."""

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from mealie.db.models.baking.bakes import DoughBatchModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.routes._base.permissions import not_found
from mealie.schema.baking.batches import DoughBatchCreate, DoughBatchOut, DoughBatchUpdate
from mealie.schema.user.user import PrivateUser
from mealie.services.baking.baking_service import BakingService

LIST_LIMIT = 50


class DoughBatchService:
    def __init__(self, session: Session, user: PrivateUser) -> None:
        self.session = session
        self.user = user

    def check_recipe(self, recipe_id: UUID | None) -> None:
        """Make sure that the user can see the recipe."""
        if recipe_id is None:
            return
        found = self.session.scalar(
            sa.select(RecipeModel.id)
            .where(RecipeModel.id == recipe_id)
            .where(RecipeModel.group_id == self.user.group_id)
            .where(BakingService.visible_clause(self.user.household_id))
        )
        if found is None:
            raise not_found("Recipe not found")

    def get(self, batch_id: UUID) -> DoughBatchModel:
        batch = self.session.get(DoughBatchModel, batch_id)
        if batch is None or batch.group_id != self.user.group_id or batch.household_id != self.user.household_id:
            raise not_found("Dough batch not found")
        return batch

    def list_batches(self, recipe_id: UUID | None) -> list[DoughBatchOut]:
        query = (
            sa.select(DoughBatchModel)
            .where(DoughBatchModel.group_id == self.user.group_id)
            .where(DoughBatchModel.household_id == self.user.household_id)
            .order_by(DoughBatchModel.created_at.desc())
            .limit(LIST_LIMIT)
        )
        if recipe_id is not None:
            query = query.where(DoughBatchModel.recipe_id == recipe_id)
        return [DoughBatchOut.model_validate(b, from_attributes=True) for b in self.session.scalars(query)]

    def create(self, data: DoughBatchCreate) -> DoughBatchOut:
        self.check_recipe(data.recipe_id)
        batch = DoughBatchModel(
            session=self.session,
            group_id=self.user.group_id,
            household_id=self.user.household_id,
            user_id=self.user.id,
            name=data.name,
        )
        self._apply(batch, data)
        self.session.add(batch)
        self.session.commit()
        return DoughBatchOut.model_validate(batch, from_attributes=True)

    def update(self, batch_id: UUID, data: DoughBatchUpdate) -> DoughBatchOut:
        batch = self.get(batch_id)
        self.check_recipe(data.recipe_id)
        self._apply(batch, data)
        self.session.commit()
        return DoughBatchOut.model_validate(batch, from_attributes=True)

    def delete(self, batch_id: UUID) -> DoughBatchOut:
        batch = self.get(batch_id)
        out = DoughBatchOut.model_validate(batch, from_attributes=True)
        self.session.delete(batch)
        self.session.commit()
        return out

    @staticmethod
    def _apply(batch: DoughBatchModel, data: DoughBatchCreate) -> None:
        for key, value in data.model_dump(mode="json", exclude={"recipe_id", "ready_by", "started_at"}).items():
            setattr(batch, key, value)
        batch.recipe_id = data.recipe_id
        batch.ready_by = data.ready_by
        batch.started_at = data.started_at
