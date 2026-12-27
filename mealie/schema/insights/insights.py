from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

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
    weight: float = 1.0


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
    weighted_presence: float = 0.0
    required: bool = False
    avoided: bool = False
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


class NetworkNodeOut(MealieOutModel):
    canonical: str
    role: str
    presence: float
    recipe_count: int
    corpus_count: int
    cluster: int
    staple: bool = False


class NetworkEdgeOut(MealieOutModel):
    source: str
    target: str
    strength: float
    together: int
    in_dish: int


class IngredientGroupOut(MealieOutModel):
    name: str
    members: list[str]
    missing: list[str] = []
    named: bool = True
    strength: float = 0.0


class NetworkOut(MealieOutModel):
    dish: str = ""
    nodes: list[NetworkNodeOut] = []
    edges: list[NetworkEdgeOut] = []
    groups: list[IngredientGroupOut] = []
    clusters: list[list[str]] = []


class BlendDishOut(MealieOutModel):
    dish: str
    family: str
    kind: str
    recipe_count: int
    labeled_count: int
    recipe_slugs: list[str] = []


class RecipeWeightLineOut(MealieOutModel):
    reference_id: UUID4 | None = None
    index: int
    canonical: str | None = None
    grams: float | None = None
    percent: float | None = None
    role: str = ""
    is_base: bool = False


class RecipeWeightsOut(MealieOutModel):
    """Grams for each ingredient line and its percentage of the base, for the Modernist recipe layout."""

    available: bool = False
    base_ingredient: str | None = None
    base_role: str | None = None
    base_is_group: bool = False
    base_grams: float | None = None
    total_grams: float | None = None
    weighed_lines: int = 0
    lines: list[RecipeWeightLineOut] = []


# -------------------------------------------------------------- discover ---


class PlanTraitIn(MealieModel):
    facet: str = Field(pattern="^(family|kind|cuisine|main|ingredient)$")
    value: str = Field(min_length=1, max_length=80)


class DiscoverAsksUpdate(MealieModel):
    """This week's answers to "anything you're craving?" and "anything to leave out?"."""

    cravings: list[PlanTraitIn] = Field(default=[], max_length=30)
    avoid: list[PlanTraitIn] = Field(default=[], max_length=30)


class DiscoverAskOptionOut(MealieOutModel):
    facet: str
    value: str
    recipes: int


class DiscoverRatingUpdate(MealieModel):
    """Rate a trait of the taste profile: -2 really don't like it ... 2 really love it; null clears it."""

    facet: str = Field(pattern="^(family|kind|cuisine|main)$")
    value: str = Field(min_length=1, max_length=80)
    parent: str | None = Field(default=None, max_length=80)
    rating: int | None = Field(default=None, ge=-2, le=2)


class DiscoverRateableOut(MealieOutModel):
    facet: str
    value: str
    parent: str | None = None
    recipes: int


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
    craved: bool = False


class DiscoverTraitOut(MealieOutModel):
    facet: str
    value: str
    parent: str | None = None
    like_probability: float
    confidence: float
    swipes: int
    status: str
    rating: int | None = None


class DiscoverRecommendationOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    family: str
    kind: str
    cuisine: str
    predicted_like: float
    craved: bool = False
    favorite: bool = False


class DiscoverStateOut(MealieOutModel):
    session_started: datetime | None = None
    swipes: int = 0
    likes: int = 0
    dislikes: int = 0
    skips: int = 0
    progress: float = 0.0
    determined: bool = False
    traits: list[DiscoverTraitOut] = []
    recommendations: list[DiscoverRecommendationOut] = []
    next_cards: list[DiscoverCardOut] = []
    cravings: list[PlanTraitIn] = []
    avoid: list[PlanTraitIn] = []
    ask_options: list[DiscoverAskOptionOut] = []
    rateable: list[DiscoverRateableOut] = []
    excluded_recipes: int = 0


# ------------------------------------------------------------------ find ---


class FindSort(StrEnum):
    best = "best"
    newest = "newest"
    quick = "quick"
    name = "name"
    random = "random"


class FindQuery(MealieModel):
    cuisine: list[str] = []
    family: list[str] = []
    kind: list[str] = Field(default=[], description="Dish types as family/kind, e.g. dessert/cookie")
    main_ingredient: list[str] = []
    source: list[str] = Field(default=[], description="Source keys: a host name such as seriouseats.com, or none")
    liked: bool = False
    untried: bool = False
    quick: bool = False
    vegetarian: bool = False
    include_passed: bool = False
    q: str = ""
    sort: FindSort = FindSort.best
    seed: int = 0
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=48, ge=1, le=200)


class FindRecipeOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    favorite: bool = False
    passed: bool = False
    rating: float | None = None
    total_minutes: int | None = None
    last_made: datetime | None = None
    source: str
    source_name: str
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    vegetarian: bool = False


class FindFacetValueOut(MealieOutModel):
    value: str
    label: str
    count: int
    selected: bool = False


class FindFacetOut(MealieOutModel):
    name: str
    values: list[FindFacetValueOut] = []


class FindFlagsOut(MealieOutModel):
    """How many recipes each toggle gives, with the other filters applied. `passed` counts the hidden passes."""

    liked: int = 0
    untried: int = 0
    quick: int = 0
    vegetarian: int = 0
    passed: int = 0


class FindOut(MealieOutModel):
    total: int = 0
    page: int = 1
    per_page: int = 48
    total_pages: int = 0
    seed: int = 0
    items: list[FindRecipeOut] = []
    facets: list[FindFacetOut] = []
    flags: FindFlagsOut = FindFlagsOut()


# ---------------------------------------------------------------- elevate ---


class FlavorElementOut(MealieOutModel):
    element: str
    score: float
    typical: float
    percentile: float
    status: str


class ElevateSuggestionOut(MealieOutModel):
    ingredient: str
    kind: str
    score: float
    element: str | None = None
    partners: list[str] = []
    shared_compounds: int = 0
    compound_partner: str | None = None
    kind_share: float = 0.0
    tip: str = ""
    amount: str = ""
    category: str = "other"
    in_season: bool = False


class ElevateOut(MealieOutModel):
    available: bool = False
    family: str = ""
    kind: str = ""
    balance: list[FlavorElementOut] = []
    suggestions: list[ElevateSuggestionOut] = []


# ------------------------------------------------------------ chef notes ---

ChefCategory = Literal["texture", "sauce", "flavor"]


class ChefIngredient(MealieModel):
    name: str = Field(min_length=1, max_length=200)
    amount: str = Field(default="", max_length=100)


class ChefElevationCreate(MealieModel):
    category: ChefCategory
    title: str = Field(min_length=1, max_length=200)
    why: str = Field(min_length=1, max_length=2000)
    how: str = Field(min_length=1, max_length=4000)
    ingredients: list[ChefIngredient] = Field(default=[], max_length=10)
    step: str | None = Field(default=None, max_length=200)


class ChefStepCreate(MealieModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=4000)
    ingredients: list[int] = Field(default=[], max_length=200)


class ChefNotesCreate(MealieModel):
    recipe_id: UUID4
    fingerprint: str = Field(min_length=8, max_length=64)
    model: str
    summary: str = Field(min_length=1, max_length=2000)
    elevations: list[ChefElevationCreate] = Field(max_length=3)
    steps: list[ChefStepCreate] = Field(max_length=30)


class ChefNotesUpdate(MealieModel):
    notes: list[ChefNotesCreate] = Field(max_length=200)


class ChefElevationOut(MealieOutModel):
    category: ChefCategory
    title: str
    why: str
    how: str
    ingredients: list[ChefIngredient] = []
    step_index: int | None = None
    """Index of the chef's step where the cook does this, or None when it is made separately."""


class ChefStepOut(MealieOutModel):
    title: str
    text: str
    references: list[UUID4] = []
    """Reference IDs of the recipe ingredients that this step uses first."""


class ChefNotesOut(MealieOutModel):
    """Chef's elevations and refined steps for one recipe, written offline with an LLM."""

    available: bool = False
    stale: bool = False
    """True when the recipe changed after the notes were written. The steps are then left out."""
    model: str = ""
    summary: str = ""
    elevations: list[ChefElevationOut] = []
    steps: list[ChefStepOut] = []


class ChefNotesListItem(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    summary: str
    elevations: list[ChefElevationOut] = []


# ------------------------------------------------------------------- cook ---


class CookRequest(MealieModel):
    exclude: list[UUID4] = Field(default=[], max_length=500)
    require: list[str] = Field(default=[], max_length=100)
    avoid: list[str] = Field(default=[], max_length=100)
    base_grams: float | None = Field(default=None, gt=0, le=100_000)
    use_ai: bool = False


class CookIngredientOut(MealieOutModel):
    canonical: str
    grams: float | None = None
    percent: float | None = None
    is_base: bool = False


class CookTimerOut(MealieOutModel):
    label: str
    seconds: int


class CookStepOut(MealieOutModel):
    title: str = ""
    text: str
    ingredients: list[str] = []
    timers: list[CookTimerOut] = []
    temperatures: list[str] = []


class CookRecipeOut(MealieOutModel):
    id: UUID4
    slug: str
    name: str
    image: str | None = None


class CookOut(MealieOutModel):
    available: bool = False
    dish: str = ""
    base_label: str | None = None
    base_is_group: bool = False
    base_grams: float | None = None
    ingredients: list[CookIngredientOut] = []
    steps: list[CookStepOut] = []
    source: str = "version"
    lead: CookRecipeOut | None = None
    references: list[CookRecipeOut] = []
    leave_out: list[str] = []
    add: list[str] = []
    ai_available: bool = False
    ai_error: str | None = None


# ------------------------------------------------------------------- plan ---


class PlanRequest(MealieModel):
    nights: int = Field(default=5, ge=1, le=7)
    start_date: date | None = None
    cravings: list[PlanTraitIn] = Field(default=[], max_length=50)
    avoid: list[PlanTraitIn] = Field(default=[], max_length=50)
    use_profile: bool = True
    families: list[str] = Field(default=["main", "soup", "salad"], max_length=10)
    slots: list[UUID4 | None] = Field(default=[], max_length=7)
    exclude: list[UUID4] = Field(default=[], max_length=200)
    night_terms: list[list[Annotated[str, Field(max_length=40)]]] = Field(default=[], max_length=7)
    """Search terms for each night, for example [["vegetarian"], [], ["pizza"]]."""


class PlanReasonOut(MealieOutModel):
    kind: str
    values: list[str] = []
    number: float | None = None


class PlanNightOut(MealieOutModel):
    date: date
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    predicted_like: float
    reasons: list[PlanReasonOut] = []
    perishables: list[str] = []
    twist: ElevateSuggestionOut | None = None
    locked: bool = False


class PlanSharedOut(MealieOutModel):
    ingredient: str
    nights: list[int]


class PlanOut(MealieOutModel):
    nights: list[PlanNightOut] = []
    shared: list[PlanSharedOut] = []
    single_use: list[str] = []
    cravings: list[PlanTraitIn] = []
    avoid: list[PlanTraitIn] = []
    candidates: int = 0
