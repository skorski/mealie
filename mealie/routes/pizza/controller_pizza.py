from collections.abc import Sequence
from functools import cached_property
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query
from pydantic import UUID4
from sqlalchemy.orm import selectinload

from mealie.db.models.baking import BakingProfileModel
from mealie.db.models.pizza import (
    PizzaBuildModel,
    PizzaBuildPartModel,
    PizzaComponentModel,
    PizzaProfileModel,
    PizzaStyleModel,
)
from mealie.db.models.recipe.ingredient import IngredientFoodModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.recipe.tag import Tag
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import Perm, not_found, require
from mealie.schema.pizza.crusts import CrustCatalogOut
from mealie.schema.pizza.pizza import (
    PizzaBuildIn,
    PizzaBuildOut,
    PizzaBuildPartIn,
    PizzaBuildPartOut,
    PizzaComponentIn,
    PizzaComponentOut,
    PizzaComponentRef,
    PizzaExploreOut,
    PizzaForm,
    PizzaLibraryOut,
    PizzaLibraryRecipe,
    PizzaOptionOut,
    PizzaPartRole,
    PizzaPlacement,
    PizzaPlanDoughLine,
    PizzaPlanOut,
    PizzaPlanPart,
    PizzaPlanPartIn,
    PizzaPlanRequest,
    PizzaPlanStep,
    PizzaProfilePartOut,
    PizzaReasonOut,
    PizzaRecipeOut,
    PizzaRecipeUpdate,
    PizzaRecommendOut,
    PizzaRecommendRequest,
    PizzaReferenceRef,
    PizzaScoreDetail,
    PizzaScoreOut,
    PizzaScoreRequest,
    PizzaSlot,
    PizzaStyleIn,
    PizzaStyleOut,
    PizzaStyleRef,
    PizzaSuggestionOut,
    PizzaTastes,
    PizzaUnmatchedFood,
    PizzaWildcardOut,
)
from mealie.schema.recipe.recipe import RecipeOut
from mealie.schema.response.responses import ErrorResponse
from mealie.services.baking.bakes import BakeLogService
from mealie.services.baking.baking_service import BakingService
from mealie.services.baking.seeder import BakingSeeder
from mealie.services.pizza import engine as eng
from mealie.services.pizza.builds import BuildError, BuildPartSpec, BuildRecipeComposer, BuildSpec
from mealie.services.pizza.crusts import CrustCatalogService
from mealie.services.pizza.pizza_service import PizzaService
from mealie.services.recipe.recipe_service import RecipeService

router = APIRouter(prefix="/pizza", tags=["Bread and Pizza: Pizza"])

SAUCE_TAG = "sauce"


def _error(status_code: int, message: str) -> HTTPException:
    return HTTPException(status_code, detail=ErrorResponse.respond(message=message))


def _reason(r: eng.Reason | None) -> PizzaReasonOut | None:
    if r is None:
        return None
    return PizzaReasonOut(
        code=r.code, component_ids=list(r.component_ids), style_id=r.style_id, slot=r.slot, taste=r.taste
    )


@controller(router)
class PizzaController(BaseUserController):
    @cached_property
    def service(self) -> PizzaService:
        return PizzaService(self.session, self.group_id)

    @cached_property
    def recipe_service(self) -> RecipeService:
        return RecipeService(self.repos, self.user, self.household, translator=self.translator)

    # ------------------------------------------------------------- helpers

    def _visible_recipe_ids(self, ids: list[UUID]) -> set[UUID]:
        if not ids:
            return set()
        return set(
            self.session.scalars(
                sa.select(RecipeModel.id)
                .where(RecipeModel.group_id == self.group_id)
                .where(RecipeModel.id.in_(ids))
                .where(BakingService.visible_clause(self.household_id))
            )
        )

    def _recipe_in_group(self, recipe_id: UUID | None) -> RecipeModel | None:
        if recipe_id is None:
            return None
        recipe = self.session.get(RecipeModel, recipe_id)
        if recipe is None or recipe.group_id != self.group_id:
            raise not_found("Recipe not found")
        return recipe

    def _style(self, style_id: UUID) -> PizzaStyleModel:
        style = self.session.get(PizzaStyleModel, style_id)
        if style is None or style.group_id != self.group_id:
            raise not_found("Pizza style not found")
        return style

    def _component(self, component_id: UUID) -> PizzaComponentModel:
        component = self.session.get(PizzaComponentModel, component_id)
        if component is None or component.group_id != self.group_id:
            raise not_found("Pizza component not found")
        return component

    def _style_out(self, style: PizzaStyleModel) -> PizzaStyleOut:
        out = PizzaStyleOut.model_validate(style)
        if style.dough_recipe_id:
            recipe = self.session.get(RecipeModel, style.dough_recipe_id)
            if recipe is not None and style.dough_recipe_id in self._visible_recipe_ids([style.dough_recipe_id]):
                out.dough_recipe_slug = recipe.slug
                out.dough_recipe_name = recipe.name
        return out

    def _component_out(self, c: PizzaComponentModel, on_hand: set[UUID]) -> PizzaComponentOut:
        e = self.service.engine_component(c)
        profile = c.food.food_profile if c.food else None
        out = PizzaComponentOut(
            id=c.id,
            group_id=c.group_id,
            key=c.key,
            name=c.name,
            slot=PizzaSlot(c.slot),
            food_id=c.food_id,
            recipe_id=c.recipe_id,
            amount_g_per_sqin=c.amount_g_per_sqin,
            precook=c.precook,
            precook_note=c.precook_note,
            accent_only=c.accent_only,
            moisture=c.moisture,
            texture=c.texture,  # type: ignore[arg-type]
            melt=c.melt,
            accent_placement=c.accent_placement,  # type: ignore[arg-type]
            food_name=c.food.name if c.food else "",
            tastes=PizzaTastes(**dict(zip(eng.TASTES, e.tastes, strict=True))),
            intensity=profile.intensity if profile else 1,
            effective_moisture=e.moisture,
            effective_texture=e.texture,
            diet_flags=sorted(e.diet_flags),
            has_profile=profile is not None,
            on_hand=c.food_id in on_hand,
        )
        if c.recipe_id and c.recipe_id in self._visible_recipe_ids([c.recipe_id]):
            recipe = self.session.get(RecipeModel, c.recipe_id)
            out.recipe_slug = recipe.slug if recipe else None
        return out

    def _refs(self, engine: eng.PizzaEngine):
        components = {
            c.id: PizzaComponentRef(id=c.id, key=c.key, name=c.name, slot=PizzaSlot(c.slot)) for c in engine.components
        }
        styles = {s.id: PizzaStyleRef(id=s.id, key=s.key, name=s.name) for s in engine.styles}
        return components, styles

    def _placement(self, component_id: UUID | None) -> PizzaPlacement | None:
        """The accent cheese's own placement, else mixed."""
        if component_id is None:
            return None
        component = self.session.get(PizzaComponentModel, component_id)
        placement = component.accent_placement if component else None
        return (
            PizzaPlacement(placement) if placement and placement in PizzaPlacement.__members__ else PizzaPlacement.mixed
        )

    def _suggestion(self, s: eng.Suggestion, components: dict, styles: dict) -> dict:
        return {
            "style": styles[s.style_id],
            "sauce": components[s.sauce_id],
            "cheese": components[s.cheese_id] if s.cheese_id else None,
            "accent_cheese": components[s.accent_id] if s.accent_id else None,
            "accent_placement": self._placement(s.accent_id),
            "toppings": [components[t] for t in s.topping_ids],
            "finish": components[s.finish_id] if s.finish_id else None,
            "score": s.score,
            "detail": PizzaScoreDetail(
                affinity=s.affinity, balance=s.balance, texture=s.texture, style_fit=s.style_fit
            ),
            "tastes": PizzaTastes(**s.tastes),
            "reasons": [_reason(r) for r in s.reasons],
        }

    def _resync(self) -> None:
        """Components changed, so pizza recipes may now match differently."""
        self.service.sync()

    # -------------------------------------------------------------- styles

    @router.get("/crusts", response_model=CrustCatalogOut)
    def get_crusts(self):
        """The crust families, the published formulas behind them, and the crust recipes the user can see."""
        return CrustCatalogService(self.session, self.group_id, self.household_id, self.user.id).catalog()

    @router.get("/styles", response_model=list[PizzaStyleOut])
    def get_styles(self):
        return [self._style_out(s) for s in self.service.styles()]

    @router.get("/styles/{item_id}", response_model=PizzaStyleOut)
    def get_style(self, item_id: UUID4):
        return self._style_out(self._style(item_id))

    def _check_style_key(self, key: str, item_id: UUID | None = None) -> None:
        clash = self.session.scalar(
            sa.select(PizzaStyleModel.id)
            .where(PizzaStyleModel.group_id == self.group_id)
            .where(PizzaStyleModel.key == key)
        )
        if clash is not None and clash != item_id:
            raise _error(409, f"A style with the key {key} already exists.")

    @staticmethod
    def _style_values(data: PizzaStyleIn) -> dict:
        values = data.model_dump(mode="json")
        values["dough_recipe_id"] = data.dough_recipe_id
        return values

    @router.post("/styles", response_model=PizzaStyleOut, status_code=201, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def create_style(self, data: PizzaStyleIn):
        self._check_style_key(data.key)
        self._recipe_in_group(data.dough_recipe_id)
        style = PizzaStyleModel(session=self.session, group_id=self.group_id, **self._style_values(data))
        self.session.add(style)
        self.session.commit()
        return self._style_out(style)

    @router.put("/styles/{item_id}", response_model=PizzaStyleOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def update_style(self, item_id: UUID4, data: PizzaStyleIn):
        style = self._style(item_id)
        self._check_style_key(data.key, style.id)
        self._recipe_in_group(data.dough_recipe_id)
        for key, value in self._style_values(data).items():
            setattr(style, key, value)
        self.session.commit()
        self.service.sync()
        return self._style_out(style)

    @router.delete("/styles/{item_id}", response_model=PizzaStyleOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def delete_style(self, item_id: UUID4):
        style = self._style(item_id)
        out = self._style_out(style)
        for model, column in (
            (PizzaProfileModel, PizzaProfileModel.style_id),
            (PizzaProfileModel, PizzaProfileModel.style_override_id),
            (PizzaBuildModel, PizzaBuildModel.style_id),
        ):
            self.session.execute(sa.update(model).where(column == style.id).values({column: None}))
        self.session.delete(style)
        self.session.commit()
        return out

    # ---------------------------------------------------------- components

    @router.get("/components", response_model=list[PizzaComponentOut])
    def get_components(self, slot: PizzaSlot | None = Query(None)):
        on_hand = self.service.on_hand_food_ids(self.household_id)
        return [
            self._component_out(c, on_hand) for c in self.service.components() if slot is None or c.slot == slot.value
        ]

    @router.get("/components/{item_id}", response_model=PizzaComponentOut)
    def get_component(self, item_id: UUID4):
        return self._component_out(self._component(item_id), self.service.on_hand_food_ids(self.household_id))

    def _check_component(self, data: PizzaComponentIn, item_id: UUID | None = None) -> None:
        clash = self.session.scalar(
            sa.select(PizzaComponentModel.id)
            .where(PizzaComponentModel.group_id == self.group_id)
            .where(PizzaComponentModel.key == data.key)
        )
        if clash is not None and clash != item_id:
            raise _error(409, f"A component with the key {data.key} already exists.")
        food = self.session.get(IngredientFoodModel, data.food_id)
        if food is None or food.group_id != self.group_id:
            raise not_found("Food not found")
        self._recipe_in_group(data.recipe_id)

    @router.post(
        "/components", response_model=PizzaComponentOut, status_code=201, dependencies=[require(Perm.GROUP_ORGANIZE)]
    )
    def create_component(self, data: PizzaComponentIn):
        self._check_component(data)
        component = PizzaComponentModel(
            session=self.session, group_id=self.group_id, **data.model_dump(exclude={"food_id", "recipe_id"})
        )
        component.food_id = data.food_id
        component.recipe_id = data.recipe_id
        component.slot = data.slot.value
        component.texture = data.texture.value if data.texture else None
        self.session.add(component)
        self.session.commit()
        self._resync()
        return self.get_component(component.id)

    @router.put("/components/{item_id}", response_model=PizzaComponentOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def update_component(self, item_id: UUID4, data: PizzaComponentIn):
        component = self._component(item_id)
        self._check_component(data, component.id)
        for key, value in data.model_dump().items():
            setattr(component, key, value.value if hasattr(value, "value") else value)
        self.session.commit()
        self._resync()
        return self.get_component(component.id)

    @router.delete(
        "/components/{item_id}", response_model=PizzaComponentOut, dependencies=[require(Perm.GROUP_ORGANIZE)]
    )
    def delete_component(self, item_id: UUID4):
        component = self._component(item_id)
        out = self._component_out(component, set())
        self.session.delete(component)
        self.session.commit()
        self._resync()
        return out

    # ------------------------------------------------------------- recipes

    def _recipe_out(self, profile: PizzaProfileModel, engine: eng.PizzaEngine, components: dict) -> PizzaRecipeOut:
        recipe = profile.recipe
        parts = sorted(
            recipe.pizza_profile_parts,
            key=lambda p: (("sauce", "cheese", "topping", "finish").index(p.slot), p.component.key),
        )
        # real pizzas are scored like the reference pizzas: fixed style fit and no style limits
        score = None
        rejected = None
        if profile.status != "no_parts":
            try:
                result = engine.score_parts(None, [p.component_id for p in parts])
                score, rejected = result.score, _reason(result.rejected)
            except KeyError, ValueError:
                score = None
        return PizzaRecipeOut(
            recipe_id=recipe.id,
            slug=recipe.slug or "",
            name=recipe.name or "",
            image=recipe.image,
            org_url=recipe.org_url,
            household_id=recipe.user.household_id if recipe.user else None,
            style_id=profile.style_id,
            style_override_id=profile.style_override_id,
            status=profile.status,
            use_as_reference=profile.use_as_reference,
            parts=[
                PizzaProfilePartOut(component=components[p.component_id], slot=PizzaSlot(p.slot), grams=p.grams)
                for p in parts
                if p.component_id in components
            ],
            unmatched_foods=[
                PizzaUnmatchedFood(food_id=u["foodId"], name=u["name"]) for u in profile.unmatched_foods or []
            ],
            score=score,
            rejected=rejected,
        )

    def _profiles_query(self):
        return (
            sa.select(PizzaProfileModel)
            .join(RecipeModel, RecipeModel.id == PizzaProfileModel.recipe_id)
            .where(PizzaProfileModel.group_id == self.group_id)
            .where(RecipeModel.group_id == self.group_id)
            .where(BakingService.visible_clause(self.household_id))
            .options(
                selectinload(PizzaProfileModel.recipe).selectinload(RecipeModel.pizza_profile_parts),
                selectinload(PizzaProfileModel.recipe).selectinload(RecipeModel.user),
            )
            .order_by(RecipeModel.name)
        )

    @router.get("/recipes", response_model=list[PizzaRecipeOut])
    def get_recipes(self, status: str = Query("ready", pattern="^(ready|no_parts|too_many_parts|any)$")):
        """Pizza recipes in the library that the user may see, with the components found in each."""
        stmt = self._profiles_query()
        if status != "any":
            stmt = stmt.where(PizzaProfileModel.status == status)
        engine = self.service.engine()
        components, _ = self._refs(engine)
        return [self._recipe_out(p, engine, components) for p in self.session.scalars(stmt)]

    @router.put("/recipes/{slug}", response_model=PizzaRecipeOut, dependencies=[require(Perm.GROUP_ORGANIZE)])
    def update_recipe(self, slug: str, data: PizzaRecipeUpdate):
        profile = self.session.scalar(self._profiles_query().where(RecipeModel.slug == slug))
        if profile is None:
            raise not_found("Pizza recipe not found")
        if data.style_override_id is not None:
            self._style(data.style_override_id)
        profile.style_override_id = data.style_override_id
        profile.use_as_reference = data.use_as_reference
        self.session.commit()
        self.service.refresh_links()
        engine = self.service.engine()
        components, _ = self._refs(engine)
        return self._recipe_out(profile, engine, components)

    @router.get("/library", response_model=PizzaLibraryOut)
    def get_library(self):
        """Dough recipes that can be a base, and recipes tagged Sauce that can stand behind a sauce."""
        dough = self.session.scalars(
            sa.select(RecipeModel)
            .join(BakingProfileModel, BakingProfileModel.recipe_id == RecipeModel.id)
            .where(RecipeModel.group_id == self.group_id)
            .where(BakingProfileModel.kind == "pizza")
            .where(BakingProfileModel.status == "ready")
            .where(BakingService.visible_clause(self.household_id))
            .order_by(RecipeModel.name)
        ).all()
        sauces = self.session.scalars(
            sa.select(RecipeModel)
            .where(RecipeModel.group_id == self.group_id)
            .where(RecipeModel.tags.any(sa.func.lower(Tag.name) == SAUCE_TAG))
            .where(BakingService.visible_clause(self.household_id))
            .order_by(RecipeModel.name)
        ).all()

        def item(r: RecipeModel) -> PizzaLibraryRecipe:
            return PizzaLibraryRecipe(id=r.id, slug=r.slug or "", name=r.name or "", image=r.image)

        return PizzaLibraryOut(dough_recipes=[item(r) for r in dough], sauce_recipes=[item(r) for r in sauces])

    # ----------------------------------------------------------- recommend

    def _visible_reference_ids(self, engine: eng.PizzaEngine) -> frozenset[UUID]:
        return frozenset(self._visible_recipe_ids([r.recipe_id for r in engine.references]))

    @router.post("/recommend", response_model=PizzaRecommendOut)
    def recommend(self, data: PizzaRecommendRequest):
        engine = self.service.engine()
        excluded = self.service.excluded_component_ids(
            engine, data.exclude_diet_flags, data.exclude_food_ids, data.on_hand_only, self.household_id
        )
        visible = self._visible_reference_ids(engine)
        query = eng.Query(
            style_id=data.style_id,
            sauce_id=data.sauce_id,
            cheese_id=data.cheese_id,
            no_cheese=data.no_cheese,
            accent_id=data.accent_cheese_id,
            no_accent=data.no_accent,
            topping_ids=data.topping_ids,
            finish_id=data.finish_id,
            include_wildcards=data.include_wildcards,
            use_cooccurrence=data.use_cooccurrence,
            excluded_ids=excluded,
            visible_reference_ids=visible,
            limit=data.limit,
        )
        try:
            result = engine.recommend(query)
        except KeyError as e:
            raise not_found("A locked part was not found") from e
        except ValueError as e:
            raise _error(400, str(e)) from e
        components, styles = self._refs(engine)
        names = {r.recipe_id: r for r in engine.references}
        wildcards = []
        for w in result.wildcards:
            ref = names.get(w.closest_reference_id) if w.closest_reference_id else None
            parts = [p for p in (w.sauce_id, w.cheese_id, w.accent_id, *w.topping_ids, w.finish_id) if p]
            wildcards.append(
                PizzaWildcardOut(
                    **self._suggestion(w, components, styles),
                    parts=[components[p] for p in parts],
                    jobs=w.jobs,
                    new_pairs=[list(p) for p in w.new_pairs],
                    closest_reference_id=w.closest_reference_id,
                    closest_reference=PizzaReferenceRef(recipe_id=ref.recipe_id, name=ref.name, slug=ref.slug)
                    if ref
                    else None,
                )
            )
        return PizzaRecommendOut(
            builds=[PizzaSuggestionOut(**self._suggestion(b, components, styles)) for b in result.builds],
            options={
                slot: [
                    PizzaOptionOut(
                        component_id=o.id if slot != "style" else None,
                        style_id=o.id if slot == "style" else None,
                        label=o.label,
                        best_score=o.best_score,
                        blocked_reason=_reason(o.blocked_reason),
                        excluded=o.excluded,
                    )
                    for o in options
                ]
                for slot, options in result.options.items()
            },
            wildcards=wildcards,
            empty_reason=_reason(result.empty_reason),
            candidates=result.candidates,
            shortlisted=result.shortlisted,
        )

    @router.post("/score", response_model=PizzaScoreOut)
    def score(self, data: PizzaScoreRequest):
        engine = self.service.engine()
        try:
            result = engine.score(
                data.style_id,
                data.sauce_id,
                data.cheese_id,
                data.topping_ids,
                data.finish_id,
                data.use_cooccurrence,
                data.accent_cheese_id,
            )
        except KeyError as e:
            raise not_found("A part was not found") from e
        except ValueError as e:
            raise _error(400, str(e)) from e
        parts = [
            p for p in (data.sauce_id, data.cheese_id, data.accent_cheese_id, *data.topping_ids, data.finish_id) if p
        ]
        excluded = self.service.excluded_component_ids(engine, data.exclude_diet_flags, data.exclude_food_ids)
        style_index = engine.style_index.get(data.style_id) if data.style_id else None
        reasons = engine.reasons([engine.index[p] for p in parts], set(), style_index) if len(parts) >= 2 else []
        return PizzaScoreOut(
            score=result.score,
            detail=PizzaScoreDetail(
                affinity=result.affinity, balance=result.balance, texture=result.texture, style_fit=result.style_fit
            ),
            tastes=PizzaTastes(**result.tastes),
            rejected=_reason(result.rejected),
            tip=_reason(engine.tip(data.style_id, parts, excluded, data.use_cooccurrence)),
            reasons=[r for r in (_reason(x) for x in reasons) if r],
        )

    # -------------------------------------------------------------- builds

    def _build(self, item_id: UUID) -> PizzaBuildModel:
        build = self.session.get(PizzaBuildModel, item_id)
        if build is None or build.group_id != self.group_id or build.household_id != self.household_id:
            raise not_found("Pizza build not found")
        return build

    def _build_outs(self, builds: list[PizzaBuildModel]) -> list[PizzaBuildOut]:
        bakes = BakeLogService(self.session, RecipeService(self.repos, self.user, self.household, self.translator))
        stats = bakes.build_stats([b.id for b in builds])
        return [self._build_out(b, *stats.get(b.id, (None, 0))) for b in builds]

    def _build_out(self, build: PizzaBuildModel, best_rating: int | None = None, bake_count: int = 0) -> PizzaBuildOut:
        style = self.session.get(PizzaStyleModel, build.style_id) if build.style_id else None
        recipe_slug = None
        if build.recipe_id:
            recipe = self.session.get(RecipeModel, build.recipe_id)
            recipe_slug = recipe.slug if recipe else None
        return PizzaBuildOut(
            id=build.id,
            group_id=build.group_id,
            household_id=build.household_id,
            user_id=build.user_id,
            name=build.name,
            style=PizzaStyleRef(id=style.id, key=style.key, name=style.name) if style else None,
            pizza_count=build.pizza_count,
            diameter_in=build.diameter_in,
            length_in=build.length_in,
            width_in=build.width_in,
            dough_g_per_sqin=build.dough_g_per_sqin,
            recipe_id=build.recipe_id,
            recipe_slug=recipe_slug,
            rating=build.rating,
            notes=build.notes,
            best_rating=best_rating,
            bake_count=bake_count,
            score=build.score,
            score_detail=build.score_detail or {},
            parts=[
                PizzaBuildPartOut(
                    component=PizzaComponentRef(
                        id=p.component.id, key=p.component.key, name=p.component.name, slot=PizzaSlot(p.component.slot)
                    ),
                    position=p.position,
                    was_locked=p.was_locked,
                    amount_g=p.amount_g,
                    role=p.role,  # type: ignore[arg-type]
                    placement=p.placement,  # type: ignore[arg-type]
                )
                for p in build.parts
            ],
            created_at=build.created_at,
            update_at=build.update_at,
        )

    def _check_accent(self, parts: Sequence[PizzaBuildPartIn | PizzaPlanPartIn]) -> list[PizzaComponentModel]:
        """The parts' components. An accent part must be a cheese, one at most, next to a main cheese."""
        components = [self._component(p.component_id) for p in parts]
        accents = [c for p, c in zip(parts, components, strict=True) if p.role == PizzaPartRole.accent]
        if len(accents) > 1:
            raise _error(400, "A pizza has one accent cheese at most.")
        if accents:
            if accents[0].slot != "cheese":
                raise _error(400, "The accent must be a cheese.")
            if not any(c.slot == "cheese" for c in components if c is not accents[0]):
                raise _error(400, "Choose a main cheese before an accent cheese.")
        return components

    def _apply_build(self, build: PizzaBuildModel, data: PizzaBuildIn) -> None:
        self._style(data.style_id)
        ids = [p.component_id for p in data.parts]
        if len(set(ids)) != len(ids):
            raise _error(400, "A part is listed twice.")
        self._check_accent(data.parts)
        build.name = data.name
        build.style_id = data.style_id
        build.pizza_count = data.pizza_count
        build.diameter_in = data.diameter_in
        build.length_in = data.length_in
        build.width_in = data.width_in
        build.dough_g_per_sqin = data.dough_g_per_sqin
        build.rating = data.rating
        build.notes = data.notes
        for part in list(build.parts):
            self.session.delete(part)
        build.parts = [
            PizzaBuildPartModel(
                session=self.session,
                component_id=p.component_id,
                position=i,
                was_locked=p.was_locked,
                amount_g=p.amount_g,
                role=p.role.value if p.role else None,
                placement=p.placement.value if p.placement else None,
            )
            for i, p in enumerate(data.parts)
        ]
        try:
            result = self.service.engine().score_parts(data.style_id, ids)
        except (KeyError, ValueError) as e:
            raise _error(400, str(e)) from e
        build.score = result.score
        build.score_detail = {
            "affinity": result.affinity,
            "balance": result.balance,
            "texture": result.texture,
            "styleFit": result.style_fit,
            "tastes": result.tastes,
            "rejected": result.rejected.code if result.rejected else None,
        }

    @router.get("/builds", response_model=list[PizzaBuildOut])
    def get_builds(self):
        builds = self.session.scalars(
            sa.select(PizzaBuildModel)
            .where(PizzaBuildModel.group_id == self.group_id)
            .where(PizzaBuildModel.household_id == self.household_id)
            .order_by(PizzaBuildModel.created_at.desc())
        )
        return self._build_outs(list(builds))

    @router.get("/builds/{item_id}", response_model=PizzaBuildOut)
    def get_build(self, item_id: UUID4):
        return self._build_outs([self._build(item_id)])[0]

    @router.post("/builds", response_model=PizzaBuildOut, status_code=201)
    def create_build(self, data: PizzaBuildIn):
        build = PizzaBuildModel(
            session=self.session,
            group_id=self.group_id,
            household_id=self.household_id,
            user_id=self.user.id,
            name=data.name,
        )
        self.session.add(build)
        self._apply_build(build, data)
        self.session.commit()
        return self._build_out(build)

    @router.put("/builds/{item_id}", response_model=PizzaBuildOut)
    def update_build(self, item_id: UUID4, data: PizzaBuildIn):
        build = self._build(item_id)
        self._apply_build(build, data)
        self.session.commit()
        return self._build_outs([build])[0]

    @router.delete("/builds/{item_id}", response_model=PizzaBuildOut)
    def delete_build(self, item_id: UUID4):
        build = self._build(item_id)
        out = self._build_out(build)
        self.session.delete(build)
        self.session.commit()
        return out

    def _dough_recipe(self, style: PizzaStyleModel) -> RecipeModel | None:
        if not style.dough_recipe_id or style.dough_recipe_id not in self._visible_recipe_ids([style.dough_recipe_id]):
            return None
        return self.session.scalar(
            sa.select(RecipeModel)
            .options(
                selectinload(RecipeModel.baking_lines),
                selectinload(RecipeModel.recipe_ingredient),
                selectinload(RecipeModel.recipe_instructions),
                selectinload(RecipeModel.notes),
            )
            .where(RecipeModel.id == style.dough_recipe_id)
        )

    @router.post("/plan", response_model=PizzaPlanOut)
    def plan(self, data: PizzaPlanRequest):
        """Weights and build steps for an unsaved pizza. Reads only; the saved recipe uses the same plan."""
        style = self._style(data.style_id)
        ids = [p.component_id for p in data.parts]
        if len(set(ids)) != len(ids):
            raise _error(400, "A part is listed twice.")
        components = self._check_accent(data.parts)
        spec = BuildSpec(
            name=style.name,
            pizza_count=data.pizza_count,
            diameter_in=data.diameter_in,
            length_in=data.length_in,
            width_in=data.width_in,
            dough_g_per_sqin=data.dough_g_per_sqin,
            parts=[
                BuildPartSpec(
                    p.component_id,
                    p.amount_g,
                    p.role.value if p.role else None,
                    p.placement.value if p.placement else None,
                )
                for p in data.parts
            ],
        )
        dough_recipe = self._dough_recipe(style)
        try:
            plan = BuildRecipeComposer(spec, style, components, dough_recipe).plan()
        except BuildError as e:
            raise _error(400, str(e)) from e
        return PizzaPlanOut(
            form=PizzaForm(plan.size.form),
            size_label=plan.size.label,
            diameter_in=plan.size.diameter_in,
            length_in=plan.size.length_in,
            width_in=plan.size.width_in,
            area_sqin=round(plan.area, 1),
            pizza_count=plan.count,
            dough_g_per_sqin=plan.load,
            ball_g=plan.ball_g,
            dough_total_g=round(sum(line.grams for line in plan.dough), 1),
            dough_recipe=PizzaLibraryRecipe(
                id=dough_recipe.id, slug=dough_recipe.slug or "", name=dough_recipe.name or "", image=dough_recipe.image
            )
            if dough_recipe is not None and plan.uses_dough_recipe
            else None,
            dough=[
                PizzaPlanDoughLine(section=line.section, name=line.label, pct=round(line.pct, 2), grams=line.grams)
                for line in plan.dough
            ],
            parts=[
                PizzaPlanPart(
                    section=part.section,
                    component=PizzaComponentRef(
                        id=part.amount.component.id,
                        key=part.amount.component.key,
                        name=part.amount.component.name,
                        slot=PizzaSlot(part.amount.component.slot),
                    ),
                    grams_each=part.amount.grams,
                    grams_total=round(part.amount.grams * plan.count, 1) if part.amount.grams is not None else None,
                    precook=bool(part.amount.component.precook),
                    role=part.amount.role,  # type: ignore[arg-type]
                    placement=part.amount.placement,  # type: ignore[arg-type]
                )
                for part in plan.parts
            ],
            steps=[PizzaPlanStep(summary=st.summary, text=st.text, title=st.title) for st in plan.steps],
        )

    @router.get("/explore/{food_id}", response_model=PizzaExploreOut)
    def explore(self, food_id: UUID4):
        """The affinity explorer for one food (PRD 5.5 and 5.7)."""
        food = self.session.get(IngredientFoodModel, food_id)
        if food is None or food.group_id != self.group_id:
            raise not_found("Food not found")
        engine = self.service.engine()
        visible = self._visible_recipe_ids([r.recipe_id for r in engine.references])
        return self.service.explore(food, visible)

    @router.post("/builds/{item_id}/recipe", response_model=RecipeOut, status_code=201)
    def build_recipe(self, item_id: UUID4):
        """Save the build as a Mealie recipe, through the normal recipe service."""
        build = self._build(item_id)
        if build.style_id is None:
            raise _error(400, "This build has no base. Choose a style first.")
        style = self._style(build.style_id)
        if build.recipe_id is not None and self._visible_recipe_ids([build.recipe_id]):
            raise _error(409, "This build is already saved as a recipe.")
        components = [p.component for p in build.parts]
        if not any(c.slot == "sauce" for c in components) and not any(c.slot == "cheese" for c in components):
            raise _error(400, "Add a sauce or a cheese before you save the pizza as a recipe.")
        dough_recipe = self._dough_recipe(style)
        seeder = BakingSeeder(self.session, self.repos, self.group_id)
        gram = seeder.ensure_gram_unit()
        dough_foods, _ = seeder.seed_foods() if dough_recipe is None else ({}, None)
        composer = BuildRecipeComposer(build, style, components, dough_recipe, gram, dough_foods, seeder._tag("Pizza"))
        try:
            draft = composer.draft()
        except BuildError as e:
            raise _error(400, str(e)) from e
        recipe = self.recipe_service.create_one(draft)
        build = self._build(item_id)
        build.recipe_id = recipe.id
        self.session.commit()
        return recipe
