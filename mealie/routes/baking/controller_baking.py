from functools import cached_property

import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import UUID4

from mealie.db.db_setup import session_context
from mealie.db.models.baking import BakingProfileModel, DoughItemTypeModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.repos.all_repositories import get_repositories
from mealie.repos.repository_generic import GroupRepositoryGeneric
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.mixins import HttpRepo
from mealie.routes._base.permissions import Perm, forbidden, not_found, require
from mealie.schema.baking.baking import (
    BakingImportOut,
    BakingImportRequest,
    BakingLineOut,
    BakingLineOverrideOut,
    BakingOverridesUpdate,
    BakingProfileOut,
    BakingRecipeDetailOut,
    BakingRecipeOut,
    BakingRecipePagination,
    BakingRecipeSummary,
    BakingRescanOut,
    BakingScaleMode,
    BakingScaleRequest,
    BakingSimilarOut,
    BakingSourceOut,
    DoughItemTypeCreate,
    DoughItemTypeOut,
    DoughItemTypeSave,
)
from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.request_helpers import RecipeDuplicate
from mealie.schema.reports.reports import (
    ReportCategory,
    ReportCreate,
    ReportEntryCreate,
    ReportSummaryStatus,
)
from mealie.schema.response.responses import ErrorResponse
from mealie.services.baking import sources
from mealie.services.baking.baking_service import BakingService
from mealie.services.baking.scaling import ScaleError, batch_label, scaled_ingredients, yield_text
from mealie.services.baking.seeder import BakingSeeder
from mealie.services.recipe.recipe_service import RecipeService
from mealie.services.scraper.scraper import finalize_scraped_recipe

router = APIRouter(prefix="/baking", tags=["Bread and Pizza: Baking"])

KIND_QUERY = Query("dough", pattern="^(bread|pizza|dough|any)$")
STATUS_QUERY = Query("ready", pattern="^(ready|needs_review|listed|failed|not_dough|any)$")
# "listed" is what the Bread page shows: ready profiles and profiles with estimated values that need a check
STATUSES = {"any": (), "listed": ("ready", "needs_review")}


def summary_for(recipe: RecipeModel) -> BakingRecipeSummary:
    return BakingRecipeSummary(
        id=recipe.id,
        slug=recipe.slug or "",
        name=recipe.name,
        description=recipe.description,
        image=recipe.image,
        recipe_yield=recipe.recipe_yield,
        recipe_yield_quantity=recipe.recipe_yield_quantity or 0,
        total_time=recipe.total_time,
        org_url=recipe.org_url,
        rating=recipe.rating,
        last_made=recipe.last_made,
        date_added=recipe.date_added,
        household_id=recipe.user.household_id if recipe.user else None,
        tags=[t.name for t in recipe.tags],
        categories=[c.name for c in recipe.recipe_category],
    )


def recipe_out(profile: BakingProfileModel) -> BakingRecipeOut:
    return BakingRecipeOut(recipe=summary_for(profile.recipe), profile=BakingProfileOut.model_validate(profile))


def _error(status_code: int, message: str) -> HTTPException:
    return HTTPException(status_code, detail=ErrorResponse.respond(message=message))


@controller(router)
class BakingController(BaseUserController):
    @cached_property
    def service(self) -> BakingService:
        return BakingService(self.session, self.group_id)

    @cached_property
    def recipe_service(self) -> RecipeService:
        return RecipeService(self.repos, self.user, self.household, translator=self.translator)

    @cached_property
    def item_types_repo(self):
        return GroupRepositoryGeneric(self.session, "id", DoughItemTypeModel, DoughItemTypeOut, group_id=self.group_id)

    @cached_property
    def item_types(self):
        return HttpRepo[DoughItemTypeSave, DoughItemTypeOut, DoughItemTypeSave](self.item_types_repo, self.logger)

    def _recipe_or_404(self, slug: str) -> RecipeModel:
        recipe = self.service.get_visible_recipe(slug, self.household_id)
        if recipe is None:
            raise not_found("Recipe not found")
        return recipe

    def _can_edit(self, recipe: RecipeModel) -> bool:
        try:
            return self.recipe_service.can_update([recipe.slug or ""])
        except Exception:
            return False

    def _detail(self, recipe: RecipeModel, *, include_similar: bool = True) -> BakingRecipeDetailOut:
        profile = self.service.ensure_fresh(recipe)
        self.session.refresh(recipe)
        profile = recipe.baking_profile
        if profile is None:
            raise _error(500, "The baking profile could not be built.")
        similar = []
        if include_similar:
            similar = [
                BakingSimilarOut(
                    direction=direction,
                    recipe=summary_for(other.recipe),
                    profile=BakingProfileOut.model_validate(other),
                )
                for direction, other in self.service.similar(profile, self.household_id)
            ]
        return BakingRecipeDetailOut(
            recipe=summary_for(recipe),
            profile=BakingProfileOut.model_validate(profile),
            lines=[
                BakingLineOut.model_validate(line) for line in sorted(recipe.baking_lines, key=lambda x: x.position)
            ],
            overrides=[BakingLineOverrideOut.model_validate(o) for o in recipe.baking_line_overrides],
            similar=similar,
            can_edit=self._can_edit(recipe),
        )

    # ------------------------------------------------------------ recipes

    @router.get("/recipes", response_model=BakingRecipePagination)
    def get_recipes(
        self,
        kind: str = KIND_QUERY,
        status: str = STATUS_QUERY,
        query_filter: str | None = Query(None, alias="queryFilter"),
        page: int = Query(1, ge=1),
        per_page: int = Query(-1, alias="perPage", ge=-1, le=1000),
    ):
        pending = self.service.sync_small()
        kinds = {"bread": ("bread",), "pizza": ("pizza",), "dough": ("bread", "pizza"), "any": ()}[kind]
        statuses = STATUSES.get(status, (status,))
        try:
            profiles, total = self.service.list_profiles(
                self.household_id,
                kinds=kinds,
                statuses=statuses,
                query_filter=query_filter,
                page=page,
                per_page=per_page,
            )
        except ValueError as e:
            raise _error(400, str(e)) from e
        size = per_page if per_page > 0 else max(total, 1)
        return BakingRecipePagination(
            page=page,
            per_page=per_page,
            total=total,
            total_pages=(total + size - 1) // size if total else 0,
            pending=pending,
            items=[recipe_out(p) for p in profiles],
        )

    @router.get("/recipes/{slug}", response_model=BakingRecipeDetailOut)
    def get_recipe(self, slug: str):
        return self._detail(self._recipe_or_404(slug))

    @router.get("/recipes/{slug}/similar", response_model=list[BakingSimilarOut])
    def get_similar(self, slug: str):
        return self._detail(self._recipe_or_404(slug)).similar

    @router.put("/recipes/{slug}/overrides", response_model=BakingRecipeDetailOut)
    def update_overrides(self, slug: str, data: BakingOverridesUpdate):
        recipe = self._recipe_or_404(slug)
        if not self._can_edit(recipe):
            raise forbidden("You do not have permission to edit this recipe.")
        try:
            self.service.set_overrides(
                recipe,
                [line.model_dump() for line in data.lines],
                data.clear_reference_ids,
                kind=data.kind.value if data.kind else None,
                clear_kind=data.clear_kind,
            )
        except ValueError as e:
            self.session.rollback()
            raise _error(400, str(e)) from e
        return self._detail(recipe)

    @router.post("/recipes/{slug}/scale", response_model=RecipeOut)
    def scale_recipe(self, slug: str, data: BakingScaleRequest):
        recipe_model = self._recipe_or_404(slug)
        detail = self._detail(recipe_model, include_similar=False)
        if detail.profile.kind == "none":
            raise _error(400, "This recipe is not a dough.")
        if data.mode == BakingScaleMode.update and not detail.can_edit:
            raise forbidden("You do not have permission to edit this recipe.")

        seeder = BakingSeeder(self.session, self.repos, self.group_id)
        gram = seeder.ensure_gram_unit()
        foods_by_class = {}
        if data.flour_mix:
            foods, _ = seeder.seed_foods()
            class_keys = {
                "bread": "bread_flour",
                "all_purpose": "all_purpose_flour",
                "00": "00_flour",
                "whole_wheat": "whole_wheat_flour",
                "rye": "rye_flour",
                "spelt": "spelt_flour",
                "semolina": "semolina_flour",
            }
            foods_by_class = {cls: foods[key] for cls, key in class_keys.items() if key in foods}

        original = self.recipe_service.get_one(recipe_model.id)
        try:
            ingredients, _ = scaled_ingredients(
                original,
                sorted(recipe_model.baking_lines, key=lambda x: x.position),
                data.items,
                waste_pct=data.waste_pct,
                percent_edits=data.percent_edits,
                flour_mix={k.value: v for k, v in data.flour_mix.items()} if data.flour_mix else None,
                gram=gram,
                foods_by_class=foods_by_class,
                keep_reference_ids=data.mode == BakingScaleMode.update,
            )
        except ScaleError as e:
            raise _error(400, str(e)) from e

        quantity, text = yield_text(data.items)
        if data.mode == BakingScaleMode.update:
            update = original.model_copy(deep=True)
            update.recipe_ingredient = ingredients
            update.recipe_yield_quantity = quantity
            update.recipe_yield = text
            return self.recipe_service.update_one(original.id, RecipeDraft.model_validate(update.model_dump()))

        new_name = f"{original.name} ({batch_label(data.items)})"
        duplicate = self.recipe_service.duplicate_one(original.id, RecipeDuplicate(name=new_name))
        update = duplicate.model_copy(deep=True)
        update.recipe_ingredient = ingredients
        update.recipe_yield_quantity = quantity
        update.recipe_yield = text
        update.extras = {**(duplicate.extras or {}), "sourceDoughRecipeId": str(original.id)}
        update.extras.pop("seedKey", None)
        return self.recipe_service.update_one(duplicate.id, RecipeDraft.model_validate(update.model_dump()))

    @router.get("/review", response_model=list[BakingRecipeDetailOut])
    def get_review_queue(self):
        self.service.sync_small()
        profiles, _ = self.service.list_profiles(
            self.household_id, kinds=("bread", "pizza"), statuses=("needs_review",)
        )
        return [self._detail(p.recipe, include_similar=False) for p in profiles]

    @router.post("/rescan", response_model=BakingRescanOut, status_code=202)
    def rescan(self, background_tasks: BackgroundTasks):
        if not self.user.admin:
            raise forbidden("Only an administrator can rescan the library.")
        report = self.repos.group_reports.create(
            ReportCreate(
                category=ReportCategory.bulk_import,
                group_id=self.group_id,
                name="Bread and Pizza: Rescan Library",
                status=ReportSummaryStatus.in_progress,
            )
        )
        background_tasks.add_task(run_rescan, self.group_id, report.id)
        return BakingRescanOut(started=True, report_id=report.id)

    # ------------------------------------------------------------ sources

    @router.get("/sources", response_model=list[BakingSourceOut])
    def get_sources(self):
        return [
            BakingSourceOut(
                key=s.key, name=s.name, home_url=s.home_url, domains=list(s.domains), mode=s.mode, note=s.note
            )
            for s in sources.SOURCES
        ]

    @router.post("/sources/{key}/import", response_model=BakingImportOut, status_code=201)
    async def import_from_source(self, key: str, data: BakingImportRequest):
        source = sources.get_source(key)
        if source is None:
            raise not_found("Source not found")
        try:
            draft = await sources.build_draft(source, data.url, data.text, self.repos, self.translator)
        except sources.SourceImportError as e:
            raise _error(e.status_code, e.message) from e
        draft = await finalize_scraped_recipe(draft, self.translator)
        recipe = self.recipe_service.create_one(draft)
        profile = self.session.query(BakingProfileModel).filter_by(recipe_id=recipe.id).one_or_none()
        return BakingImportOut(
            slug=recipe.slug,
            status=profile.status if profile else "failed",
            profile=BakingProfileOut.model_validate(profile) if profile else None,
        )

    # ------------------------------------------------------------ item types

    @router.get("/item-types", response_model=list[DoughItemTypeOut])
    def get_item_types(self):
        items = self.item_types_repo.get_all()
        if not items:
            # a new group gets the default item weights (PRD 3.8) the first time it asks
            BakingSeeder(self.session, self.repos, self.group_id).seed_item_types()
            self.session.commit()
            items = self.item_types_repo.get_all()
        return sorted(items, key=lambda i: (i.shape, i.default_weight_g))

    @router.post(
        "/item-types", response_model=DoughItemTypeOut, status_code=201, dependencies=[require(Perm.GROUP_ORGANIZE)]
    )
    def create_item_type(self, data: DoughItemTypeCreate):
        return self.item_types.create_one(DoughItemTypeSave(group_id=self.group_id, **data.model_dump()))

    @router.get("/item-types/{item_id}", response_model=DoughItemTypeOut)
    def get_item_type(self, item_id: UUID4):
        return self.item_types.get_one(item_id)

    @router.put("/item-types/{item_id}", response_model=DoughItemTypeOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def update_item_type(self, item_id: UUID4, data: DoughItemTypeCreate):
        return self.item_types.update_one(DoughItemTypeSave(group_id=self.group_id, **data.model_dump()), item_id)

    @router.delete(
        "/item-types/{item_id}", response_model=DoughItemTypeOut, dependencies=[require(Perm.GROUP_ORGANIZE)]
    )
    def delete_item_type(self, item_id: UUID4):
        return self.item_types.delete_one(item_id)


def run_rescan(group_id: UUID4, report_id: UUID4) -> None:
    """Rebuild every profile in the group and write the result to the report."""
    with session_context() as session:
        repos = get_repositories(session, group_id=group_id, household_id=None)
        service = BakingService(session, group_id)
        try:
            result = service.sync(service.all_recipe_ids(), force=True)
            rows = session.execute(
                sa.select(BakingProfileModel.status, sa.func.count())
                .where(BakingProfileModel.group_id == group_id)
                .group_by(BakingProfileModel.status)
            ).all()
            counts = dict(rows)
            message = (
                f"Checked {result['checked']} recipes. Rebuilt {result['derived']}. Failed {result['failed']}. "
                + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
            )
            repos.group_report_entries.create(ReportEntryCreate(report_id=report_id, success=True, message=message))
            report = repos.group_reports.get_one(report_id)
            if report:
                report.status = ReportSummaryStatus.success if not result["failed"] else ReportSummaryStatus.partial
                repos.group_reports.update(report_id, report)
        except Exception as e:
            repos.group_report_entries.create(
                ReportEntryCreate(report_id=report_id, success=False, message="Rescan failed", exception=str(e))
            )
            report = repos.group_reports.get_one(report_id)
            if report:
                report.status = ReportSummaryStatus.failure
                repos.group_reports.update(report_id, report)
