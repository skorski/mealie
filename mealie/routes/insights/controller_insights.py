from functools import cached_property

from fastapi import APIRouter, Query

from mealie.repos.all_repositories import get_repositories
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import Perm, not_found, require
from mealie.schema.insights.insights import (
    BlendDishOut,
    BlendOut,
    ChefNotesListItem,
    ChefNotesOut,
    ChefNotesUpdate,
    CookOut,
    CookRequest,
    DiscoverAsksUpdate,
    DiscoverRatingUpdate,
    DiscoverStateOut,
    DiscoverSwipeCreate,
    ElevateOut,
    FindOut,
    FindQuery,
    FindSort,
    InsightLabelsResultOut,
    InsightLabelsUpdate,
    InsightStatusOut,
    NetworkOut,
    PlanOut,
    PlanRequest,
    RecipeWeightsOut,
)
from mealie.services.insights.insights_service import InsightsService

router = APIRouter(prefix="/insights", tags=["Recipe Insights"])

BASE_GRAMS = Query(None, gt=0, le=100_000, alias="baseGrams")
EXCLUDE = Query(None)
REQUIRE = Query(None)
AVOID = Query(None)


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

    @router.put("/chef-notes", response_model=InsightLabelsResultOut, dependencies=[require(Perm.GROUP_MANAGE)])
    def update_chef_notes(self, data: ChefNotesUpdate):
        return self.service.store_chef_notes(data.notes)

    @router.get("/chef-notes", response_model=list[ChefNotesListItem])
    def get_chef_notes(self):
        return self.service.chef_notes_list()

    @router.get("/dishes", response_model=list[BlendDishOut])
    def get_dishes(self):
        return self.service.dishes()

    @router.get("/dishes/{dish}/blend", response_model=BlendOut)
    def get_dish_blend(
        self,
        dish: str,
        base_grams: float | None = BASE_GRAMS,
        exclude: list[str] | None = EXCLUDE,
        require: list[str] | None = REQUIRE,
        avoid: list[str] | None = AVOID,
    ):
        return self.service.blend_for_dish(dish, exclude, base_grams, require, avoid)

    @router.get("/dishes/{dish}/network", response_model=NetworkOut)
    def get_dish_network(self, dish: str):
        return self.service.network_for_dish(dish)

    @router.get("/dishes/{dish}/elevate", response_model=ElevateOut)
    def get_dish_elevate(
        self,
        dish: str,
        exclude: list[str] | None = EXCLUDE,
        require: list[str] | None = REQUIRE,
        avoid: list[str] | None = AVOID,
    ):
        return self.service.elevate_dish(dish, exclude, require, avoid)

    @router.post("/dishes/{dish}/cook", response_model=CookOut)
    async def create_dish_cook(self, dish: str, data: CookRequest):
        return await self.service.cook(dish, data)

    @router.get("/recipes/{slug}/blend", response_model=BlendOut)
    def get_recipe_blend(
        self,
        slug: str,
        base_grams: float | None = BASE_GRAMS,
        exclude: list[str] | None = EXCLUDE,
        require: list[str] | None = REQUIRE,
        avoid: list[str] | None = AVOID,
    ):
        return self.service.blend_for_recipe(slug, exclude, base_grams, require, avoid)

    @router.get("/recipes/{slug}/weights", response_model=RecipeWeightsOut)
    def get_recipe_weights(self, slug: str):
        return self.service.recipe_weights(slug)

    @router.get("/recipes/{slug}/chef-notes", response_model=ChefNotesOut)
    def get_recipe_chef_notes(self, slug: str):
        return self.service.chef_notes_for_recipe(slug)

    @router.get("/recipes/{slug}/elevate", response_model=ElevateOut)
    def get_recipe_elevate(self, slug: str, avoid: list[str] | None = AVOID):
        return self.service.elevate_recipe(slug, avoid)

    @router.post("/plan", response_model=PlanOut)
    def create_plan(self, data: PlanRequest):
        return self.service.plan(self.user.id, data)

    @router.get("/find", response_model=FindOut)
    def get_find(
        self,
        cuisine: list[str] | None = Query(None),
        family: list[str] | None = Query(None),
        kind: list[str] | None = Query(None),
        main_ingredient: list[str] | None = Query(None, alias="mainIngredient"),
        source: list[str] | None = Query(None),
        liked: bool = False,
        untried: bool = False,
        quick: bool = False,
        vegetarian: bool = False,
        include_passed: bool = Query(False, alias="includePassed"),
        q: str = Query("", max_length=200),
        sort: FindSort = FindSort.best,
        seed: int = Query(0, ge=0, le=2**31),
        page: int = Query(1, ge=1),
        per_page: int = Query(48, ge=1, le=200, alias="perPage"),
    ):
        query = FindQuery(
            cuisine=cuisine or [],
            family=family or [],
            kind=kind or [],
            main_ingredient=main_ingredient or [],
            source=source or [],
            liked=liked,
            untried=untried,
            quick=quick,
            vegetarian=vegetarian,
            include_passed=include_passed,
            q=q.strip(),
            sort=sort,
            seed=seed,
            page=page,
            per_page=per_page,
        )
        return self.service.find(self.user.id, self.household_id, query)

    @router.get("/discover", response_model=DiscoverStateOut)
    def get_discover(self):
        return self.service.discover_state(self.user.id)

    @router.post("/discover/swipes", response_model=DiscoverStateOut)
    def create_swipe(self, data: DiscoverSwipeCreate):
        try:
            return self.service.swipe(self.user.id, data.recipe_id, data.choice)
        except ValueError as e:
            raise not_found() from e

    @router.put("/discover/asks", response_model=DiscoverStateOut)
    def update_discover_asks(self, data: DiscoverAsksUpdate):
        return self.service.set_asks(self.user.id, data)

    @router.put("/discover/ratings", response_model=DiscoverStateOut)
    def update_discover_rating(self, data: DiscoverRatingUpdate):
        try:
            return self.service.set_rating(self.user.id, data)
        except ValueError as e:
            raise not_found() from e

    @router.post("/discover/undo", response_model=DiscoverStateOut)
    def undo_swipe(self):
        return self.service.undo(self.user.id)

    @router.post("/discover/reset", response_model=DiscoverStateOut)
    def reset_discover(self):
        return self.service.reset(self.user.id)
