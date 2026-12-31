from datetime import datetime
from enum import StrEnum

from pydantic import UUID4, Field

from mealie.schema._mealie import MealieModel, MealieOutModel


class BakePhotoTag(StrEnum):
    top = "top"
    underside = "underside"
    crumb = "crumb"
    slice = "slice"
    dough = "dough"
    other = "other"


class BakeLogCreate(MealieModel):
    recipe_id: UUID4 | None = None
    batch_id: UUID4 | None = None
    pizza_build_id: UUID4 | None = None
    based_on_id: UUID4 | None = None
    title: str | None = None
    baked_at: datetime | None = None
    """The time of the bake. Empty means now."""
    oven_temp_f: float | None = Field(default=None, gt=0)
    bake_minutes: float | None = Field(default=None, ge=0)
    surface: str | None = None
    rack: str | None = None
    preheat_minutes: float | None = Field(default=None, ge=0)
    formula: dict[str, float] | None = None
    process: dict[str, float | str] | None = None
    experiment: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = []
    notes: str | None = None


class BakeLogUpdate(BakeLogCreate):
    """A full update. It replaces each field of the bake. An empty `baked_at` keeps the time of the bake."""


class BakePhotoOut(MealieOutModel):
    id: UUID4
    tag: BakePhotoTag
    position: int
    url: str


class BakeLogOut(BakeLogCreate, MealieOutModel):
    id: UUID4
    group_id: UUID4
    household_id: UUID4
    user_id: UUID4 | None = None
    user_name: str | None = None
    baked_at: datetime
    is_best: bool = False
    photos: list[BakePhotoOut] = []
    created_at: datetime | None = None
    update_at: datetime | None = None


class BakeSummaryOut(MealieOutModel):
    """The current user's newest bake and starred bake of one recipe or pizza build, and the household's bake
    count for it."""

    last: BakeLogOut | None = None
    best: BakeLogOut | None = None
    count: int = 0


class BakeSaveAsCrustCreate(MealieModel):
    name: str = Field(min_length=1)


class BakeCrustRecipeOut(MealieOutModel):
    id: UUID4
    slug: str
    name: str
