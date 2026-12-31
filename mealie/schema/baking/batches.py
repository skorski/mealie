from datetime import datetime
from enum import StrEnum

from pydantic import UUID4, Field

from mealie.schema._mealie import MealieModel, MealieOutModel


class DoughBatchForm(StrEnum):
    round = "round"
    pan = "pan"


class DoughBatchMode(StrEnum):
    now = "now"
    ready_by = "ready_by"


class DoughBatchStatus(StrEnum):
    planned = "planned"
    in_progress = "in_progress"
    ready = "ready"
    done = "done"


class DoughBatchGrams(MealieModel):
    """One line of the batch to weigh."""

    name: str
    grams: float


class DoughBatchStep(MealieModel):
    """One step of the batch plan. `start_at` is set when the plan has a clock time."""

    title: str
    minutes: float
    start_at: datetime | None = None


class DoughBatchCreate(MealieModel):
    recipe_id: UUID4 | None = None
    name: str = Field(min_length=1)
    ball_count: int = Field(default=1, ge=1)
    form: DoughBatchForm = DoughBatchForm.round
    diameter_in: float | None = Field(default=None, gt=0)
    length_in: float | None = Field(default=None, gt=0)
    width_in: float | None = Field(default=None, gt=0)
    ball_g: float = Field(default=0, ge=0)
    thickness_g_per_sqin: float | None = Field(default=None, gt=0)
    formula: dict[str, float] = {}
    process: dict[str, float | str] = {}
    grams: list[DoughBatchGrams] = []
    timeline: list[DoughBatchStep] = []
    mode: DoughBatchMode = DoughBatchMode.now
    ready_by: datetime | None = None
    started_at: datetime | None = None
    status: DoughBatchStatus = DoughBatchStatus.planned
    notes: str | None = None


class DoughBatchUpdate(DoughBatchCreate):
    """A full update. It replaces each field of the batch."""


class DoughBatchOut(DoughBatchCreate, MealieOutModel):
    id: UUID4
    group_id: UUID4
    household_id: UUID4
    user_id: UUID4 | None = None
    created_at: datetime | None = None
    update_at: datetime | None = None
