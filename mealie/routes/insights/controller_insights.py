from functools import cached_property

from fastapi import APIRouter, Query

from mealie.repos.all_repositories import get_repositories
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import Perm, not_found, require
from mealie.schema.insights.insights import (
    BlendDishOut,
    BlendOut,
    DiscoverStateOut,
    DiscoverSwipeCreate,
    InsightLabelsResultOut,
    InsightLabelsUpdate,
    InsightStatusOut,
)
from mealie.services.insights.insights_service import InsightsService

router = APIRouter(prefix="/insights", tags=["Recipe Insights"])

BASE_GRAMS = Query(None, gt=0, le=100_000, alias="baseGrams")
EXCLUDE = Query(None)


@controller(router)
class InsightsController(BaseUserController):
    @cached_property
    def service(self) -> InsightsService:
        group_repos = get_repositories(self.session, group_id=self.group_id, household_id=None)
        return InsightsService(self.repos, group_repos, self.group_id)

    @router.get("/status", response_model=InsightStatusOut)
    def get_status(self):
        return self.service.status()

    @router.put("/labels", response_model=InsightLabelsResultOut, dependencies=[require(Perm.GROUP_MANAGE)])
    def update_labels(self, data: InsightLabelsUpdate):
        return self.service.store_labels(data.labels)

    @router.get("/dishes", response_model=list[BlendDishOut])
    def get_dishes(self):
        return self.service.dishes()

    @router.get("/dishes/{dish}/blend", response_model=BlendOut)
    def get_dish_blend(self, dish: str, base_grams: float | None = BASE_GRAMS, exclude: list[str] | None = EXCLUDE):
        return self.service.blend_for_dish(dish, exclude, base_grams)

    @router.get("/recipes/{slug}/blend", response_model=BlendOut)
    def get_recipe_blend(self, slug: str, base_grams: float | None = BASE_GRAMS, exclude: list[str] | None = EXCLUDE):
        return self.service.blend_for_recipe(slug, exclude, base_grams)

    @router.get("/discover", response_model=DiscoverStateOut)
    def get_discover(self):
        return self.service.discover_state(self.user.id)

    @router.post("/discover/swipes", response_model=DiscoverStateOut)
    def create_swipe(self, data: DiscoverSwipeCreate):
        try:
            return self.service.swipe(self.user.id, data.recipe_id, data.choice)
        except ValueError as e:
            raise not_found() from e

    @router.post("/discover/undo", response_model=DiscoverStateOut)
    def undo_swipe(self):
        return self.service.undo(self.user.id)

    @router.post("/discover/reset", response_model=DiscoverStateOut)
    def reset_discover(self):
        return self.service.reset(self.user.id)
