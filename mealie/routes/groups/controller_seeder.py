from functools import cached_property

from fastapi import APIRouter, HTTPException

from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import Perm, require
from mealie.schema.baking.baking import SeederOut
from mealie.schema.group.group_seeder import SeederConfig
from mealie.schema.response.responses import ErrorResponse, SuccessResponse
from mealie.services.baking.seeder import BakingSeeder
from mealie.services.recipe.recipe_service import RecipeService
from mealie.services.seeder.seeder_service import SeederService

router = APIRouter(prefix="/groups/seeders", tags=["Groups: Seeders"])


@controller(router)
class DataSeederController(BaseUserController):
    @cached_property
    def service(self) -> SeederService:
        return SeederService(self.repos)

    def _wrap(self, func):
        try:
            func()
        except Exception as e:
            raise HTTPException(status_code=500, detail=ErrorResponse.respond("Seeding Failed")) from e

        return SuccessResponse.respond("Seeding Successful")

    @router.post("/foods", response_model=SuccessResponse, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def seed_foods(self, data: SeederConfig) -> dict:
        return self._wrap(lambda: self.service.seed_foods(data.locale))

    @router.post("/units", response_model=SuccessResponse, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def seed_units(self, data: SeederConfig) -> dict:
        return self._wrap(lambda: self.service.seed_units(data.locale))

    @router.post("/baking", response_model=SeederOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def seed_baking(self) -> SeederOut:
        """Add the Baker formulas, baking food profiles and dough item types. Repeat runs add nothing new."""
        try:
            recipe_service = RecipeService(self.repos, self.user, self.household, translator=self.translator)
            report = BakingSeeder(self.session, self.repos, self.group_id).seed_all(recipe_service)
        except Exception as e:
            self.logger.exception(e)
            raise HTTPException(status_code=500, detail=ErrorResponse.respond("Seeding Failed")) from e
        return SeederOut(created=report.created, skipped=report.skipped, message="Seeding Successful")
