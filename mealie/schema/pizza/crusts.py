from pydantic import UUID4, Field

from mealie.schema._mealie import MealieOutModel


class CrustParamRange(MealieOutModel):
    """A working range: `min` and `max` are the edges that published formulas use; `sweet` is the target band."""

    min: float
    sweet: list[float] = Field(min_length=2, max_length=2)
    max: float
    effect: str | None = None


class CrustFlexRange(CrustParamRange):
    """The range of one flexible process step, such as a cold ferment."""

    step: str


class CrustParamChoice(MealieOutModel):
    options: list[str]
    default: str


class CrustFamilyOut(MealieOutModel):
    key: str
    label: str
    reference: bool = False
    sources: int = 0
    low_confidence: bool = False
    house_recipe_keys: list[str] = []
    params: dict[str, CrustParamRange] = {}
    choices: dict[str, CrustParamChoice] = {}


class CrustOut(MealieOutModel):
    recipe_id: UUID4
    slug: str
    name: str
    description: str | None = None
    family: str
    style_keys: list[str] = []
    thickness_g_per_sqin: float | None = None
    form: str = "round"
    diameter_in: float | None = None
    length_in: float | None = None
    width_in: float | None = None
    size_label: str | None = None
    bakers_percent: dict[str, float] = {}
    bake_temp_f: float | None = None
    bake_minutes: float | None = None
    bake_container: str | None = None
    process: dict[str, float] = {}
    flex: dict[str, CrustFlexRange] = {}
    is_mine: bool = False
    based_on_recipe_id: UUID4 | None = None


class CrustSourceOut(MealieOutModel):
    """One published formula. The numbers are baker's percentages; `tf` is grams of dough per square inch."""

    n: str
    src: str
    url: str | None = None
    style: str
    family: str
    water: float | None = None
    salt: float | None = None
    fat: float | None = None
    yeast: float | None = None
    tf: float | None = None
    bake_f: float | None = None
    bake_min: float | None = None
    flag: str | None = None
    note: str | None = None


class CrustCatalogOut(MealieOutModel):
    families: list[CrustFamilyOut] = []
    crusts: list[CrustOut] = []
    sources: list[CrustSourceOut] = []
