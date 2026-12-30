from datetime import datetime
from enum import StrEnum

from pydantic import UUID4, ConfigDict, Field

from mealie.schema._mealie import MealieModel, MealieOutModel


class BakingKind(StrEnum):
    bread = "bread"
    pizza = "pizza"
    none = "none"


class BakingStatus(StrEnum):
    ready = "ready"
    needs_review = "needs_review"
    failed = "failed"
    not_dough = "not_dough"


class BakingStage(StrEnum):
    preferment = "preferment"
    dough = "dough"
    inclusion = "inclusion"
    finish = "finish"
    not_dough = "not_dough"


class BakingRole(StrEnum):
    flour = "flour"
    liquid = "liquid"
    egg = "egg"
    fat = "fat"
    sugar = "sugar"
    salt = "salt"
    yeast = "yeast"
    starter = "starter"
    improver = "improver"
    inclusion = "inclusion"
    other = "other"


class FlourClass(StrEnum):
    bread = "bread"
    all_purpose = "all_purpose"
    double_zero = "00"
    whole_wheat = "whole_wheat"
    rye = "rye"
    spelt = "spelt"
    semolina = "semolina"
    other = "other"


# ---------------------------------------------------------------- profiles and lines ---


class BakingLineOut(MealieOutModel):
    reference_id: UUID4 | None = None
    position: int = 0
    food_id: UUID4 | None = None
    display_name: str = ""
    section: str | None = None
    role: str = "other"
    stage: str = "dough"
    preferment_kind: str | None = None
    grams: float | None = None
    percent: float | None = None
    grams_source: str = "none"
    is_estimated: bool = False
    water_g: float | None = None
    fat_g: float | None = None
    sugar_g: float | None = None
    flour_class: str | None = None
    is_whole_grain: bool = False
    is_dairy: bool = False
    is_listed_liquid: bool = False
    extra_kind: str | None = None

    model_config = ConfigDict(from_attributes=True)


class BakingProfileOut(MealieOutModel):
    recipe_id: UUID4
    kind: str = "none"
    kind_override: str | None = None
    status: str = "not_dough"
    review_reasons: list[str] = []
    is_estimated: bool = False
    flour_g: float | None = None
    dough_g: float | None = None
    piece_g: float | None = None
    total_pct: float | None = None
    hydration_listed: float | None = None
    hydration_effective: float | None = None
    fat_pct: float | None = None
    sugar_pct: float | None = None
    egg_pct: float | None = None
    dairy_pct: float | None = None
    salt_pct: float | None = None
    whole_grain_pct: float | None = None
    prefermented_flour_pct: float | None = None
    flour_mix: dict[str, float] = {}
    enrichment_level: str | None = None
    shelf: str | None = None
    leavening: str | None = None
    preferment_kind: str | None = None
    shape_family: str | None = None
    total_minutes: int | None = None
    source_key: str | None = None
    derived_at: datetime | None = None
    rules_version: int = 0

    model_config = ConfigDict(from_attributes=True)


class BakingRecipeSummary(MealieOutModel):
    id: UUID4
    slug: str
    name: str
    description: str | None = None
    image: str | None = None
    recipe_yield: str | None = None
    recipe_yield_quantity: float = 0
    total_time: str | None = None
    org_url: str | None = None
    rating: float | None = None
    last_made: datetime | None = None
    date_added: datetime | None = None
    household_id: UUID4 | None = None
    tags: list[str] = []
    categories: list[str] = []


class BakingRecipeOut(MealieOutModel):
    recipe: BakingRecipeSummary
    profile: BakingProfileOut


class BakingRecipePagination(MealieOutModel):
    page: int = 1
    per_page: int = 50
    total: int = 0
    total_pages: int = 0
    pending: int = 0
    items: list[BakingRecipeOut] = []


class BakingLineOverrideOut(MealieOutModel):
    reference_id: UUID4
    grams: float | None = None
    role: str | None = None
    stage: str | None = None
    hydration: float | None = None

    model_config = ConfigDict(from_attributes=True)


class BakingSimilarOut(MealieOutModel):
    direction: str
    recipe: BakingRecipeSummary
    profile: BakingProfileOut


class BakingRecipeDetailOut(MealieOutModel):
    recipe: BakingRecipeSummary
    profile: BakingProfileOut
    lines: list[BakingLineOut] = []
    overrides: list[BakingLineOverrideOut] = []
    similar: list[BakingSimilarOut] = []
    can_edit: bool = False


class BakingLineOverrideIn(MealieModel):
    reference_id: UUID4
    grams: float | None = Field(default=None, ge=0, le=1_000_000)
    role: BakingRole | None = None
    stage: BakingStage | None = None
    hydration: float | None = Field(default=None, ge=0, le=1000)


class BakingOverridesUpdate(MealieModel):
    lines: list[BakingLineOverrideIn] = Field(default=[], max_length=500)
    clear_reference_ids: list[UUID4] = Field(default=[], max_length=500)
    kind: BakingKind | None = None
    clear_kind: bool = False


class BakingRescanOut(MealieOutModel):
    started: bool = True
    report_id: UUID4 | None = None


class BakingSyncReport(MealieOutModel):
    checked: int = 0
    derived: int = 0
    failed: int = 0
    by_status: dict[str, int] = {}


# ---------------------------------------------------------------- scaling ---


class BakingScaleItem(MealieModel):
    name: str = Field(min_length=1, max_length=100)
    plural_name: str | None = Field(default=None, max_length=100)
    count: float = Field(gt=0, le=10_000)
    weight_g: float = Field(gt=0, le=100_000)


class BakingScaleMode(StrEnum):
    update = "update"
    new = "new"


class BakingScaleRequest(MealieModel):
    items: list[BakingScaleItem] = Field(min_length=1, max_length=20)
    waste_pct: float = Field(default=0, ge=0, le=50)
    percent_edits: dict[UUID4, float] = {}
    flour_mix: dict[FlourClass, float] | None = None
    mode: BakingScaleMode = BakingScaleMode.new


# ---------------------------------------------------------------- sources ---


class BakingSourceMode(StrEnum):
    browser_capture = "browser_capture"
    single_url = "single_url"


class BakingSourceOut(MealieOutModel):
    key: str
    name: str
    home_url: str
    domains: list[str]
    mode: BakingSourceMode
    note: str = ""


class BakingImportRequest(MealieModel):
    url: str | None = Field(default=None, max_length=2048)
    text: str | None = Field(default=None, max_length=2_000_000)


class BakingImportOut(MealieOutModel):
    slug: str
    status: str
    profile: BakingProfileOut | None = None


# ---------------------------------------------------------------- item types ---


class DoughItemTypeCreate(MealieModel):
    key: str = Field(min_length=1, max_length=60, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=100)
    plural_name: str = Field(min_length=1, max_length=100)
    default_weight_g: float = Field(gt=0, le=100_000)
    shape: str = Field(default="loaf", max_length=30)
    strand_options: list[int] = Field(default=[], max_length=10)


class DoughItemTypeSave(DoughItemTypeCreate):
    group_id: UUID4


class DoughItemTypeOut(DoughItemTypeSave):
    id: UUID4

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- food profiles and affinities ---


class FoodProfileIn(MealieModel):
    water_pct: float | None = Field(default=None, ge=0, le=100)
    fat_pct: float | None = Field(default=None, ge=0, le=100)
    sugar_pct: float | None = Field(default=None, ge=0, le=100)
    protein_pct: float | None = Field(default=None, ge=0, le=100)
    density_g_per_ml: float | None = Field(default=None, gt=0, le=25)
    piece_g: float | None = Field(default=None, gt=0, le=100_000)
    flour_class: FlourClass | None = None
    is_whole_grain: bool = False
    role: BakingRole | None = None
    salt: int = Field(default=0, ge=0, le=3)
    sweet: int = Field(default=0, ge=0, le=3)
    acid: int = Field(default=0, ge=0, le=3)
    bitter: int = Field(default=0, ge=0, le=3)
    umami: int = Field(default=0, ge=0, le=3)
    fat: int = Field(default=0, ge=0, le=3)
    heat: int = Field(default=0, ge=0, le=3)
    intensity: int = Field(default=1, ge=1, le=3)
    moisture: int = Field(default=0, ge=0, le=3)
    texture: str = Field(default="none", pattern=r"^(crisp|creamy|chewy|juicy|leafy|none)$")
    melt: int | None = Field(default=None, ge=0, le=3)
    browning: int | None = Field(default=None, ge=0, le=3)
    season_months: list[int] | None = None
    diet_flags: list[str] = []


class FoodProfileOut(FoodProfileIn):
    food_id: UUID4
    is_customized: bool = False

    model_config = ConfigDict(from_attributes=True)


class FoodAffinityIn(MealieModel):
    level: int | None = Field(default=None, ge=1, le=3)
    is_clash: bool = False
    note: str = Field(default="", max_length=500)


class FoodAffinityOut(MealieOutModel):
    food_id: UUID4
    food_name: str
    source: str
    level: int | None = None
    strength: float | None = None
    is_clash: bool = False
    note: str = ""


class FoodAffinitiesOut(MealieOutModel):
    food_id: UUID4
    items: list[FoodAffinityOut] = []


class SeederOut(MealieOutModel):
    created: int = 0
    skipped: int = 0
    message: str = ""
