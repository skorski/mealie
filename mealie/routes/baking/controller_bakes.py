from functools import cached_property

from fastapi import APIRouter, File, Form
from pydantic import UUID4

from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.schema.baking.bakes import (
    BakeCrustRecipeOut,
    BakeLogCreate,
    BakeLogOut,
    BakeLogUpdate,
    BakePhotoOut,
    BakePhotoTag,
    BakeSaveAsCrustCreate,
    BakeSummaryOut,
)
from mealie.services.baking.bake_crusts import BakeCrustWriter
from mealie.services.baking.bake_photos import BakePhotoService
from mealie.services.baking.bakes import BakeLogService, bake_out
from mealie.services.recipe.recipe_service import RecipeService

router = APIRouter(prefix="/baking/bakes", tags=["Bread and Pizza: Bake Log"])


@controller(router)
class BakeLogController(BaseUserController):
    @cached_property
    def recipe_service(self) -> RecipeService:
        return RecipeService(self.repos, self.user, self.household, translator=self.translator)

    @cached_property
    def service(self) -> BakeLogService:
        return BakeLogService(self.session, self.recipe_service)

    @cached_property
    def photos(self) -> BakePhotoService:
        return BakePhotoService(self.session)

    @router.get("", response_model=list[BakeLogOut])
    def get_bakes(
        self, recipe_id: UUID4 | None = None, batch_id: UUID4 | None = None, pizza_build_id: UUID4 | None = None
    ):
        """The household's bakes, newest first."""
        return self.service.list_bakes(recipe_id, batch_id, pizza_build_id)

    @router.get("/summary", response_model=BakeSummaryOut)
    def get_summary(self, recipe_id: UUID4 | None = None, pizza_build_id: UUID4 | None = None):
        """The user's newest bake and starred bake of a recipe or a pizza build, and the household's bake count."""
        return self.service.summary(recipe_id, pizza_build_id)

    @router.post("", response_model=BakeLogOut, status_code=201)
    def create_bake(self, data: BakeLogCreate):
        return self.service.create(data)

    @router.get("/{item_id}", response_model=BakeLogOut)
    def get_bake(self, item_id: UUID4):
        return bake_out(self.service.get(item_id))

    @router.put("/{item_id}", response_model=BakeLogOut)
    def update_bake(self, item_id: UUID4, data: BakeLogUpdate):
        return self.service.update(item_id, data)

    @router.delete("/{item_id}", response_model=BakeLogOut)
    def delete_bake(self, item_id: UUID4):
        out = self.service.delete(item_id)
        self.photos.delete_all(item_id)
        return out

    @router.post("/{item_id}/best", response_model=BakeLogOut)
    def star_bake(self, item_id: UUID4):
        return self.service.set_best(item_id, True)

    @router.delete("/{item_id}/best", response_model=BakeLogOut)
    def unstar_bake(self, item_id: UUID4):
        return self.service.set_best(item_id, False)

    @router.post("/{item_id}/photos", response_model=BakePhotoOut, status_code=201)
    def add_photo(self, item_id: UUID4, image: bytes = File(...), tag: BakePhotoTag = Form(BakePhotoTag.other)):
        return self.photos.add(self.service.get(item_id), image, tag)

    @router.delete("/{item_id}/photos/{photo_id}", response_model=BakePhotoOut)
    def delete_photo(self, item_id: UUID4, photo_id: UUID4):
        return self.photos.delete(self.service.get(item_id), photo_id)

    @router.post("/{item_id}/save-as-crust", response_model=BakeCrustRecipeOut, status_code=201)
    def save_as_crust(self, item_id: UUID4, data: BakeSaveAsCrustCreate):
        """Make a new crust recipe from the bake's recipe, with the bake's formula, process and bake settings."""
        return BakeCrustWriter(self.recipe_service).save(self.service.get(item_id), data.name)
