from functools import cached_property

from fastapi import APIRouter
from pydantic import UUID4

from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.schema.baking.batches import DoughBatchCreate, DoughBatchOut, DoughBatchUpdate
from mealie.services.baking.batches import DoughBatchService

router = APIRouter(prefix="/baking/batches", tags=["Bread and Pizza: Dough Batches"])


@controller(router)
class DoughBatchController(BaseUserController):
    @cached_property
    def service(self) -> DoughBatchService:
        return DoughBatchService(self.session, self.user)

    @router.get("", response_model=list[DoughBatchOut])
    def get_batches(self, recipe_id: UUID4 | None = None):
        """The household's newest dough batches, 50 at most."""
        return self.service.list_batches(recipe_id)

    @router.post("", response_model=DoughBatchOut, status_code=201)
    def create_batch(self, data: DoughBatchCreate):
        return self.service.create(data)

    @router.get("/{item_id}", response_model=DoughBatchOut)
    def get_batch(self, item_id: UUID4):
        return DoughBatchOut.model_validate(self.service.get(item_id), from_attributes=True)

    @router.put("/{item_id}", response_model=DoughBatchOut)
    def update_batch(self, item_id: UUID4, data: DoughBatchUpdate):
        return self.service.update(item_id, data)

    @router.delete("/{item_id}", response_model=DoughBatchOut)
    def delete_batch(self, item_id: UUID4):
        return self.service.delete(item_id)
