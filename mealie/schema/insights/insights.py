from enum import StrEnum

from pydantic import UUID4, Field

from mealie.schema._mealie import MealieModel, MealieOutModel

# ---------------------------------------------------------------- labels ---


class InsightIngredientCreate(MealieModel):
    index: int = Field(ge=0)
    line: str
    canonical: str | None = None
    grams: float | None = Field(default=None, ge=0)
    optional: bool = False
    role: str = "other"


class InsightLabelCreate(MealieModel):
    recipe_id: UUID4
    fingerprint: str = Field(min_length=8, max_length=64)
    model: str
    dish: str = Field(min_length=1)
    variant: str = ""
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    vegetarian: bool = False
    ingredients: list[InsightIngredientCreate]


class InsightLabelsUpdate(MealieModel):
    labels: list[InsightLabelCreate] = Field(max_length=1000)


class InsightLabelsResultOut(MealieOutModel):
    stored: int = 0
    stale: int = 0
    unknown: int = 0
    invalid: int = 0


class InsightStatusOut(MealieOutModel):
    recipes: int = 0
    labeled: int = 0
    rule_based: int = 0
    dishes_with_versions: int = 0
    syncing: bool = False


# ----------------------------------------------------------------- blend ---


class BlendRecipeOut(MealieOutModel):
    id: UUID4
    slug: str
    name: str
    variant: str = ""
    image: str | None = None
    base_grams: float | None = None
    included: bool = True
    labeled: bool = False


class BlendAmountOut(MealieOutModel):
    recipe_id: UUID4
    grams: float | None = None
    percent: float | None = None
    lines: list[str] = []


class BlendIngredientOut(MealieOutModel):
    canonical: str
    role: str
    recipe_count: int
    presence: float
    tier: str
    is_base: bool = False
    percent_min: float | None = None
    percent_q1: float | None = None
    percent_median: float | None = None
    percent_q3: float | None = None
    percent_max: float | None = None
    combined_grams: float | None = None
    in_combined: bool = False
    amounts: list[BlendAmountOut] = []


class BlendOut(MealieOutModel):
    available: bool = False
    dish: str = ""
    family: str = ""
    kind: str = ""
    base_ingredient: str | None = None
    base_role: str | None = None
    base_is_group: bool = False
    standard_base_grams: float | None = None
    median_base_grams: float | None = None
    recipes: list[BlendRecipeOut] = []
    ingredients: list[BlendIngredientOut] = []


class BlendDishOut(MealieOutModel):
    dish: str
    family: str
    kind: str
    recipe_count: int
    labeled_count: int
    recipe_slugs: list[str] = []


# -------------------------------------------------------------- discover ---


class DiscoverChoice(StrEnum):
    like = "like"
    dislike = "dislike"
    skip = "skip"


class DiscoverSwipeCreate(MealieModel):
    recipe_id: UUID4
    choice: DiscoverChoice


class DiscoverCardOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    dish: str
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    predicted_like: float
    information: float
    learning: str = ""


class DiscoverTraitOut(MealieOutModel):
    facet: str
    value: str
    parent: str | None = None
    like_probability: float
    confidence: float
    swipes: int
    status: str


class DiscoverRecommendationOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    family: str
    kind: str
    cuisine: str
    predicted_like: float


class DiscoverStateOut(MealieOutModel):
    swipes: int = 0
    likes: int = 0
    dislikes: int = 0
    skips: int = 0
    progress: float = 0.0
    determined: bool = False
    traits: list[DiscoverTraitOut] = []
    recommendations: list[DiscoverRecommendationOut] = []
    next_cards: list[DiscoverCardOut] = []
