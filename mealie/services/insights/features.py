"""Per-recipe features used by blends and Discover."""

from dataclasses import asdict, dataclass, field


@dataclass
class IngredientFeature:
    index: int
    line: str
    canonical: str | None
    grams: float | None
    optional: bool
    role: str


@dataclass
class RecipeFeatures:
    recipe_id: str
    slug: str
    name: str
    image: str | None
    recipe_updated: str
    fingerprint: str
    source: str
    dish: str
    dish_key: str
    variant: str
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    vegetarian: bool
    ingredients: list[IngredientFeature] = field(default_factory=list)
    prior_information: float = 0.0

    def ingredients_json(self) -> list[dict]:
        return [asdict(i) for i in self.ingredients]

    @property
    def labeled(self) -> bool:
        return self.source == "llm"
