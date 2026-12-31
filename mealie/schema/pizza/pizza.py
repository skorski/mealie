from datetime import datetime
from enum import StrEnum

from pydantic import UUID4, ConfigDict, Field, field_validator

from mealie.schema._mealie import MealieModel, MealieOutModel

KEY_PATTERN = r"^[a-z0-9_]{1,60}$"


class PizzaSlot(StrEnum):
    sauce = "sauce"
    cheese = "cheese"
    topping = "topping"
    finish = "finish"


class PizzaForm(StrEnum):
    round = "round"
    pan = "pan"


class PizzaCut(StrEnum):
    wedge = "wedge"
    square = "square"
    whole = "whole"


class PizzaLayer(StrEnum):
    sauce = "sauce"
    cheese = "cheese"
    toppings = "toppings"


class PizzaPlacement(StrEnum):
    """Where the accent cheese goes: under the main cheese, mixed with it, in dollops on top, or after the bake."""

    under = "under"
    mixed = "mixed"
    dollops = "dollops"
    after = "after"


class PizzaPartRole(StrEnum):
    accent = "accent"


class PizzaTexture(StrEnum):
    crisp = "crisp"
    creamy = "creamy"
    chewy = "chewy"
    juicy = "juicy"
    leafy = "leafy"
    none = "none"


# ------------------------------------------------------------------ styles ---


class PizzaStyleIn(MealieModel):
    key: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    position: int = 0
    dough_recipe_id: UUID4 | None = None
    form: PizzaForm = PizzaForm.round
    diameter_in: float | None = Field(default=None, gt=0, le=60)
    length_in: float | None = Field(default=None, gt=0, le=60)
    width_in: float | None = Field(default=None, gt=0, le=60)
    hydration_pct: float | None = Field(default=None, ge=0, le=150)
    salt_pct: float | None = Field(default=None, ge=0, le=10)
    oil_pct: float | None = Field(default=None, ge=0, le=40)
    dough_g_per_sqin: float = Field(gt=0, le=20)
    sauce_g_per_sqin: float = Field(ge=0, le=20)
    cheese_g_per_sqin: float = Field(ge=0, le=20)
    layer_order: list[PizzaLayer] = [PizzaLayer.sauce, PizzaLayer.cheese, PizzaLayer.toppings]
    cheese_to_edge: bool = False
    cut: PizzaCut = PizzaCut.wedge
    bake_note: str | None = Field(default=None, max_length=200)
    moisture_budget: int = Field(ge=0, le=30)
    max_toppings: int = Field(ge=0, le=10)
    preferred_sauces: list[str] = []
    preferred_cheeses: list[str] = []

    @field_validator("layer_order")
    @classmethod
    def _layers_once(cls, value: list[PizzaLayer]) -> list[PizzaLayer]:
        if sorted(value) != sorted(PizzaLayer):
            raise ValueError("The layer order must list sauce, cheese and toppings once each")
        return value


class PizzaStyleOut(PizzaStyleIn):
    id: UUID4
    group_id: UUID4
    dough_recipe_slug: str | None = None
    dough_recipe_name: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PizzaStyleRef(MealieOutModel):
    id: UUID4
    key: str
    name: str


# -------------------------------------------------------------- components ---


class PizzaTastes(MealieOutModel):
    salt: int = 0
    sweet: int = 0
    acid: int = 0
    bitter: int = 0
    umami: int = 0
    fat: int = 0
    heat: int = 0


class PizzaComponentIn(MealieModel):
    key: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=1, max_length=100)
    slot: PizzaSlot
    food_id: UUID4
    recipe_id: UUID4 | None = None
    amount_g_per_sqin: float | None = Field(default=None, ge=0, le=20)
    precook: bool = False
    precook_note: str | None = Field(default=None, max_length=300)
    accent_only: bool = False
    moisture: int | None = Field(default=None, ge=0, le=3)
    """Set only when this role differs from the food's own moisture."""
    texture: PizzaTexture | None = None
    """Set only when this role differs from the food's own texture."""
    melt: int | None = Field(default=None, ge=0, le=3)
    """Cheese only: how well it melts as the whole cheese layer, from 0 (not at all) to 3 (fully).
    Empty counts as 2. Wildcards use only cheeses that melt (2 or more)."""
    accent_placement: PizzaPlacement | None = None
    """Cheese only: where it goes when used as the accent cheese. Empty counts as mixed."""


class PizzaComponentOut(PizzaComponentIn):
    id: UUID4
    group_id: UUID4
    food_name: str = ""
    recipe_slug: str | None = None
    tastes: PizzaTastes = PizzaTastes()
    intensity: int = 1
    effective_moisture: int = 0
    effective_texture: str = "none"
    diet_flags: list[str] = []
    has_profile: bool = False
    on_hand: bool = False


class PizzaComponentRef(MealieOutModel):
    id: UUID4
    key: str
    name: str
    slot: PizzaSlot


# ---------------------------------------------------------------- recommend ---


class PizzaReasonOut(MealieOutModel):
    """A machine-readable explanation. The frontend turns the code and parts into a sentence."""

    code: str
    component_ids: list[UUID4] = []
    style_id: UUID4 | None = None
    slot: str | None = None
    taste: str | None = None


class PizzaScoreDetail(MealieOutModel):
    affinity: float | None = None
    balance: float = 0
    texture: float = 0
    style_fit: float = 0


class PizzaSuggestionOut(MealieOutModel):
    style: PizzaStyleRef
    sauce: PizzaComponentRef
    cheese: PizzaComponentRef | None = None
    accent_cheese: PizzaComponentRef | None = None
    accent_placement: PizzaPlacement | None = None
    toppings: list[PizzaComponentRef] = []
    finish: PizzaComponentRef | None = None
    score: float
    detail: PizzaScoreDetail
    tastes: PizzaTastes
    reasons: list[PizzaReasonOut] = []


class PizzaReferenceRef(MealieOutModel):
    recipe_id: UUID4
    name: str
    slug: str


class PizzaWildcardOut(PizzaSuggestionOut):
    parts: list[PizzaComponentRef] = []
    jobs: dict[str, list[UUID4]] = {}
    new_pairs: list[list[UUID4]] = []
    closest_reference_id: UUID4 | None = None
    closest_reference: PizzaReferenceRef | None = None


class PizzaOptionOut(MealieOutModel):
    component_id: UUID4 | None = None
    style_id: UUID4 | None = None
    label: str | None = None
    """classic, works, untested or clash, relative to the locked parts; empty when nothing is locked."""
    best_score: float | None = None
    blocked_reason: PizzaReasonOut | None = None
    excluded: bool = False


class PizzaRecommendRequest(MealieModel):
    style_id: UUID4 | None = None
    sauce_id: UUID4 | None = None
    cheese_id: UUID4 | None = None
    no_cheese: bool = False
    accent_cheese_id: UUID4 | None = None
    no_accent: bool = False
    """Leave the accent cheese out of the suggestions."""
    topping_ids: list[UUID4] = Field(default=[], max_length=6)
    finish_id: UUID4 | None = None
    include_wildcards: bool = True
    on_hand_only: bool = False
    exclude_diet_flags: list[str] = []
    exclude_food_ids: list[UUID4] = []
    use_cooccurrence: bool = True
    limit: int = Field(default=5, ge=1, le=10)


class PizzaRecommendOut(MealieOutModel):
    builds: list[PizzaSuggestionOut] = []
    options: dict[str, list[PizzaOptionOut]] = {}
    wildcards: list[PizzaWildcardOut] = []
    empty_reason: PizzaReasonOut | None = None
    candidates: int = 0
    shortlisted: bool = False


class PizzaScoreRequest(MealieModel):
    style_id: UUID4 | None = None
    sauce_id: UUID4 | None = None
    cheese_id: UUID4 | None = None
    accent_cheese_id: UUID4 | None = None
    topping_ids: list[UUID4] = Field(default=[], max_length=6)
    finish_id: UUID4 | None = None
    exclude_diet_flags: list[str] = []
    exclude_food_ids: list[UUID4] = []
    use_cooccurrence: bool = True


class PizzaScoreOut(MealieOutModel):
    score: float | None = None
    detail: PizzaScoreDetail
    tastes: PizzaTastes
    rejected: PizzaReasonOut | None = None
    tip: PizzaReasonOut | None = None
    reasons: list[PizzaReasonOut] = []


# ------------------------------------------------------------------ recipes ---


class PizzaProfilePartOut(MealieOutModel):
    component: PizzaComponentRef
    slot: PizzaSlot
    grams: float | None = None


class PizzaUnmatchedFood(MealieOutModel):
    food_id: UUID4
    name: str


class PizzaRecipeOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    image: str | None = None
    org_url: str | None = None
    household_id: UUID4 | None = None
    style_id: UUID4 | None = None
    style_override_id: UUID4 | None = None
    status: str = "ready"
    use_as_reference: bool = True
    parts: list[PizzaProfilePartOut] = []
    unmatched_foods: list[PizzaUnmatchedFood] = []
    score: float | None = None
    """Scored like a reference pizza: a fixed style fit and no style limits."""
    rejected: PizzaReasonOut | None = None


class PizzaLibraryRecipe(MealieOutModel):
    id: UUID4
    slug: str
    name: str
    image: str | None = None


class PizzaLibraryOut(MealieOutModel):
    dough_recipes: list[PizzaLibraryRecipe] = []
    sauce_recipes: list[PizzaLibraryRecipe] = []


class PizzaRecipeUpdate(MealieModel):
    style_override_id: UUID4 | None = None
    use_as_reference: bool = True


# ------------------------------------------------------------------- builds ---


class PizzaBuildPartIn(MealieModel):
    component_id: UUID4
    was_locked: bool = False
    amount_g: float | None = Field(default=None, ge=0, le=100_000)
    role: PizzaPartRole | None = None
    placement: PizzaPlacement | None = None


class PizzaBuildIn(MealieModel):
    name: str = Field(min_length=1, max_length=150)
    style_id: UUID4
    pizza_count: int = Field(default=1, ge=1, le=100)
    diameter_in: float | None = Field(default=None, gt=0, le=60)
    length_in: float | None = Field(default=None, gt=0, le=60)
    width_in: float | None = Field(default=None, gt=0, le=60)
    dough_g_per_sqin: float | None = Field(default=None, gt=0, le=20)
    parts: list[PizzaBuildPartIn] = Field(default=[], max_length=12)
    rating: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=2000)


class PizzaBuildPartOut(MealieOutModel):
    component: PizzaComponentRef
    position: int = 0
    was_locked: bool = False
    amount_g: float | None = None
    role: PizzaPartRole | None = None
    placement: PizzaPlacement | None = None


class PizzaBuildOut(MealieOutModel):
    id: UUID4
    group_id: UUID4
    household_id: UUID4
    user_id: UUID4 | None = None
    name: str
    style: PizzaStyleRef | None = None
    pizza_count: int = 1
    diameter_in: float | None = None
    length_in: float | None = None
    width_in: float | None = None
    dough_g_per_sqin: float | None = None
    recipe_id: UUID4 | None = None
    recipe_slug: str | None = None
    rating: int | None = None
    notes: str | None = None
    best_rating: int | None = None
    """The rating of the user's starred bake of this build, else the highest rating of its bakes."""
    bake_count: int = 0
    score: float | None = None
    score_detail: dict = {}
    parts: list[PizzaBuildPartOut] = []
    created_at: datetime | None = None
    update_at: datetime | None = None


class PizzaSeedRequest(MealieModel):
    include_references: bool = True


# ------------------------------------------------------------------ plan


class PizzaPlanPartIn(MealieModel):
    component_id: UUID4
    amount_g: float | None = Field(default=None, ge=0, le=100_000)
    role: PizzaPartRole | None = None
    placement: PizzaPlacement | None = None


class PizzaPlanRequest(MealieModel):
    style_id: UUID4
    pizza_count: int = Field(default=1, ge=1, le=100)
    diameter_in: float | None = Field(default=None, gt=0, le=60)
    length_in: float | None = Field(default=None, gt=0, le=60)
    width_in: float | None = Field(default=None, gt=0, le=60)
    dough_g_per_sqin: float | None = Field(default=None, gt=0, le=20)
    parts: list[PizzaPlanPartIn] = Field(default=[], max_length=12)


class PizzaPlanDoughLine(MealieOutModel):
    section: str
    name: str
    pct: float
    grams: float


class PizzaPlanPart(MealieOutModel):
    section: str
    component: PizzaComponentRef
    grams_each: float | None = None
    grams_total: float | None = None
    precook: bool = False
    role: PizzaPartRole | None = None
    placement: PizzaPlacement | None = None


class PizzaPlanStep(MealieOutModel):
    summary: str
    text: str
    title: str = ""


class PizzaPlanOut(MealieOutModel):
    form: PizzaForm
    size_label: str
    diameter_in: float | None = None
    length_in: float | None = None
    width_in: float | None = None
    area_sqin: float
    pizza_count: int
    dough_g_per_sqin: float
    ball_g: float
    dough_total_g: float
    dough_recipe: PizzaLibraryRecipe | None = None
    dough: list[PizzaPlanDoughLine] = []
    parts: list[PizzaPlanPart] = []
    steps: list[PizzaPlanStep] = []


# --------------------------------------------------------------- explorer


class PizzaExploreLink(MealieOutModel):
    food_id: UUID4
    food_name: str
    level: int | None = None
    """The level used in scoring: the user's when set, else the curated one."""
    is_clash: bool = False
    source: str | None = None
    """user or curated when a level or clash is set; empty for a pair that is only seen in recipes."""
    curated_level: int | None = None
    curated_clash: bool = False
    cooccurrence: bool = False
    reference: bool = False
    is_component: bool = False


class PizzaExploreGapFiller(MealieOutModel):
    food_id: UUID4
    food_name: str
    jobs: list[str] = []


class PizzaExploreGroupMember(MealieOutModel):
    food_id: UUID4
    food_name: str


class PizzaExploreGroup(MealieOutModel):
    id: UUID4
    name: str
    level: int | None = None
    members: list[PizzaExploreGroupMember] = []


class PizzaExploreOut(MealieOutModel):
    food_id: UUID4
    food_name: str
    tastes: PizzaTastes = PizzaTastes()
    has_profile: bool = False
    """False when the food has no taste profile; the tastes are then all 0."""
    jobs: list[str] = []
    components: list[PizzaComponentRef] = []
    links: list[PizzaExploreLink] = []
    groups: list[PizzaExploreGroup] = []
    gap_fillers: list[PizzaExploreGapFiller] = []
    """Component foods with no link to this food that do two or more jobs it lacks (PRD 5.7)."""
    references: list[PizzaReferenceRef] = []
