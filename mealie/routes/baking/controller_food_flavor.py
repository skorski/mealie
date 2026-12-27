import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import UUID4

from mealie.db.models.baking import FoodAffinityModel, FoodProfileModel
from mealie.db.models.recipe.ingredient import IngredientFoodModel
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import Perm, not_found, require
from mealie.schema.baking.baking import (
    FoodAffinitiesOut,
    FoodAffinityIn,
    FoodAffinityOut,
    FoodProfileIn,
    FoodProfileOut,
)
from mealie.services.baking.baking_service import BakingService

router = APIRouter(prefix="/foods", tags=["Recipes: Foods"])

USER_SOURCE = "user"


@controller(router)
class FoodFlavorController(BaseUserController):
    def _food(self, food_id: UUID4) -> IngredientFoodModel:
        food = self.session.get(IngredientFoodModel, food_id)
        if food is None or food.group_id != self.group_id:
            raise not_found("Food not found")
        return food

    @router.get("/{item_id}/profile", response_model=FoodProfileOut | None)
    def get_profile(self, item_id: UUID4):
        food = self._food(item_id)
        return FoodProfileOut.model_validate(food.food_profile) if food.food_profile else None

    @router.put("/{item_id}/profile", response_model=FoodProfileOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def update_profile(self, item_id: UUID4, data: FoodProfileIn):
        food = self._food(item_id)
        profile = food.food_profile
        if profile is None:
            profile = FoodProfileModel(session=self.session, group_id=self.group_id, food_id=food.id)
            self.session.add(profile)
            food.food_profile = profile
        for key, value in data.model_dump().items():
            setattr(profile, key, value.value if hasattr(value, "value") else value)
        profile.is_customized = True
        self.session.commit()
        BakingService(self.session, self.group_id).mark_stale_for_foods([food.id])
        return FoodProfileOut.model_validate(profile)

    @router.get("/{item_id}/affinities", response_model=FoodAffinitiesOut)
    def get_affinities(self, item_id: UUID4):
        food = self._food(item_id)
        rows = self.session.scalars(
            sa.select(FoodAffinityModel)
            .where(FoodAffinityModel.group_id == self.group_id)
            .where(sa.or_(FoodAffinityModel.food_a_id == food.id, FoodAffinityModel.food_b_id == food.id))
        ).all()
        items = []
        for row in rows:
            other = row.food_b if row.food_a_id == food.id else row.food_a
            items.append(
                FoodAffinityOut(
                    food_id=other.id,
                    food_name=other.name,
                    source=row.source,
                    level=row.level,
                    strength=row.strength,
                    is_clash=row.is_clash,
                    note=row.note or "",
                )
            )
        items.sort(key=lambda i: (i.food_name.lower(), i.source))
        return FoodAffinitiesOut(food_id=food.id, items=items)

    def _user_row(self, a: UUID4, b: UUID4) -> FoodAffinityModel | None:
        first, second = sorted((a, b))
        return self.session.scalar(
            sa.select(FoodAffinityModel)
            .where(FoodAffinityModel.group_id == self.group_id)
            .where(FoodAffinityModel.food_a_id == first)
            .where(FoodAffinityModel.food_b_id == second)
            .where(FoodAffinityModel.source == USER_SOURCE)
        )

    @router.put(
        "/{item_id}/affinities/{other_id}",
        response_model=FoodAffinitiesOut,
        dependencies=[require(Perm.GROUP_ORGANIZE)],
    )
    def set_affinity(self, item_id: UUID4, other_id: UUID4, data: FoodAffinityIn):
        food = self._food(item_id)
        other = self._food(other_id)
        if food.id == other.id:
            raise not_found("A food cannot pair with itself")
        if not data.is_clash and data.level is None:
            data.level = 2
        row = self._user_row(food.id, other.id)
        if row is None:
            first, second = sorted((food.id, other.id))
            row = FoodAffinityModel(
                session=self.session, group_id=self.group_id, food_a_id=first, food_b_id=second, source=USER_SOURCE
            )
            self.session.add(row)
        row.level = None if data.is_clash else data.level
        row.is_clash = data.is_clash
        row.note = data.note
        self.session.commit()
        return self.get_affinities(item_id)

    @router.delete(
        "/{item_id}/affinities/{other_id}",
        response_model=FoodAffinitiesOut,
        dependencies=[require(Perm.GROUP_ORGANIZE)],
    )
    def delete_affinity(self, item_id: UUID4, other_id: UUID4):
        food = self._food(item_id)
        other = self._food(other_id)
        row = self._user_row(food.id, other.id)
        if row is not None:
            self.session.delete(row)
            self.session.commit()
        return self.get_affinities(item_id)
