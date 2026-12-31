"""Save a bake as a new crust: a copy of the bake's recipe with the bake's formula, process and bake settings."""

from collections.abc import Sequence
from uuid import UUID, uuid4

from fastapi import HTTPException

from mealie.db.models.baking.bakes import BakeLogModel
from mealie.schema.baking.bakes import BakeCrustRecipeOut
from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.recipe_ingredient import RecipeIngredient
from mealie.schema.recipe.recipe_organizers import TagDraft, TagOut, TagSave
from mealie.schema.response.responses import ErrorResponse
from mealie.services.baking import catalog
from mealie.services.baking.baking_service import CRUST_EXTRAS_KEY
from mealie.services.pizza.crusts import CrustBake, CrustExtras
from mealie.services.recipe.recipe_service import RecipeService

CRUST_TAGS = ("Pizza", "Pizza Crust", "My Crust")


def _bad_request(message: str) -> HTTPException:
    return HTTPException(400, detail=ErrorResponse.respond(message=message))


def _dough_lines(ingredients: Sequence[RecipeIngredient]) -> list[RecipeIngredient]:
    """The lines of the first ingredient section. Later sections, such as oil for the pan, are not dough."""
    lines: list[RecipeIngredient] = []
    for i, line in enumerate(ingredients):
        if i > 0 and line.title:
            break
        lines.append(line)
    return lines


def _food_key(line: RecipeIngredient) -> str | None:
    match = catalog.match(line.food.name) if line.food else None
    return match.key if match else None


def scale_ingredients(ingredients: Sequence[RecipeIngredient], formula: dict[str, float]) -> list[RecipeIngredient]:
    """Copy the ingredients and set the dough lines to the formula's baker's percentages.
    The flour weight stays the same. A line whose food is not in the formula does not change."""
    dough = _dough_lines(ingredients)
    keyed = [(line, _food_key(line)) for line in dough]
    flour = sum(line.quantity or 0 for line, key in keyed if key and _is_flour(key))
    out = [line.model_copy(update={"reference_id": uuid4()}) for line in ingredients]
    if flour <= 0:
        return out
    for i, (_line, key) in enumerate(keyed):
        if key in formula:
            out[i].quantity = round(flour * formula[key] / 100, 1)
    return out


def _is_flour(key: str) -> bool:
    food = catalog.by_key(key)
    return food is not None and food.composition.role == "flour"


def crust_extras_for_bake(base: CrustExtras, bake: BakeLogModel, recipe_id: UUID) -> CrustExtras:
    """The source crust, changed by the bake's formula, process and bake settings."""
    process = {k: float(v) for k, v in (bake.process or {}).items() if isinstance(v, int | float)}
    return base.model_copy(
        update={
            "bakers_percent": bake.formula or base.bakers_percent,
            "process": {**base.process, **process},
            "bake": CrustBake(
                temperature_f=bake.oven_temp_f or base.bake.temperature_f,
                time_minutes=bake.bake_minutes or base.bake.time_minutes,
                container=base.bake.container,
            ),
            "based_on_recipe_id": recipe_id,
            "based_on_bake_id": bake.id,
        }
    )


class BakeCrustWriter:
    def __init__(self, recipe_service: RecipeService) -> None:
        self.recipes = recipe_service

    def _tag(self, name: str) -> TagOut:
        tags = self.recipes.repos.tags
        existing = tags.get_one(name, "name")
        if existing:
            return existing
        return tags.create(TagSave(name=name, group_id=self.recipes.user.group_id))

    def _draft(self, source: RecipeOut, name: str) -> RecipeDraft:
        data = source.model_dump(exclude={"id", "name", "slug", "image", "comments"}, round_trip=True)
        draft = RecipeDraft.model_validate(data)
        draft.name = name
        draft.recipe_instructions = [s.model_copy(update={"id": uuid4()}) for s in source.recipe_instructions]
        tag_names = {t.name for t in draft.tags}
        new_tags = [self._tag(t) for t in CRUST_TAGS if t not in tag_names]
        draft.tags = [*draft.tags, *(TagDraft.model_validate(t.model_dump()) for t in new_tags)]
        return draft

    def save(self, bake: BakeLogModel, name: str) -> BakeCrustRecipeOut:
        if bake.recipe_id is None:
            raise _bad_request("This bake has no recipe.")
        source = self.recipes.get_one(bake.recipe_id)
        base = CrustExtras.parse((source.extras or {}).get(CRUST_EXTRAS_KEY))
        if base is None:
            raise _bad_request("This bake's recipe is not a crust.")
        draft = self._draft(source, name)
        extras = crust_extras_for_bake(base, bake, source.id)
        draft.extras = {CRUST_EXTRAS_KEY: extras.to_json()}
        draft.recipe_ingredient = scale_ingredients(source.recipe_ingredient, bake.formula or {})
        recipe = self.recipes.create_one(draft)
        return BakeCrustRecipeOut(id=recipe.id, slug=recipe.slug, name=recipe.name)
