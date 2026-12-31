"""Seed Baker formulas, baking food profiles and dough item types into a group.

Seeding is idempotent. A seeded recipe the user edits is never overwritten, and one the user
deletes is never added back.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.orm import Session

from mealie.db.models.baking import BakingSeedRecordModel, DoughItemTypeModel, FoodProfileModel
from mealie.db.models.recipe.api_extras import ApiExtras
from mealie.db.models.recipe.ingredient import IngredientFoodAliasModel, IngredientFoodModel, IngredientUnitModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.recipe.recipe import RecipeDraft
from mealie.schema.recipe.recipe_ingredient import (
    IngredientFoodOut,
    IngredientFoodSave,
    IngredientUnitOut,
    IngredientUnitSave,
    RecipeIngredient,
)
from mealie.schema.recipe.recipe_notes import RecipeNote
from mealie.schema.recipe.recipe_organizers import TagOut, TagSave
from mealie.schema.recipe.recipe_settings import RecipeSettings
from mealie.schema.recipe.recipe_step import RecipeStep
from mealie.services.pizza.crusts import CRUST_EXTRAS_KEY, crust_extras_from_seed

from . import catalog

RESOURCES = Path(__file__).parents[2] / "repos" / "seed" / "resources" / "baking"
BAKER_RECIPES = RESOURCES / "baker_recipes.json"

# catalog keys that become Mealie foods; generic groups such as "nuts" stay catalog-only
SEED_FOOD_KEYS = (
    "bread_flour",
    "all_purpose_flour",
    "00_flour",
    "whole_wheat_flour",
    "rye_flour",
    "spelt_flour",
    "semolina_flour",
    "cornmeal",
    "water",
    "whole_milk",
    "buttermilk",
    "heavy_cream",
    "egg",
    "egg_yolk",
    "egg_white",
    "butter",
    "oil",
    "sugar",
    "brown_sugar",
    "honey",
    "malt_syrup",
    "corn_syrup",
    "milk_powder",
    "nonfat_dry_milk",
    "salt",
    "baking_powder",
    "instant_yeast",
    "active_dry_yeast",
    "fresh_yeast",
    "sourdough_starter",
    "vital_wheat_gluten",
    "diastatic_malt",
    "potato_flakes",
    "wheat_bran",
)

# (key, name, plural name, default weight in grams, shape, strand options)
ITEM_TYPES: tuple[tuple[str, str, str, float, str, list[int]], ...] = (
    ("sandwich_loaf", "Sandwich Loaf", "Sandwich Loaves", 850, "loaf", []),
    ("dutch_oven_loaf", "Dutch Oven Loaf", "Dutch Oven Loaves", 1150, "loaf", []),
    ("boule", "Boule", "Boules", 900, "loaf", []),
    ("baguette", "Baguette", "Baguettes", 350, "loaf", []),
    ("dinner_roll", "Dinner Roll", "Dinner Rolls", 50, "roll", []),
    ("parker_house_roll", "Parker House Roll", "Parker House Rolls", 80, "roll", []),
    ("bun", "Hamburger or Hoagie Bun", "Buns", 125, "bun", []),
    ("bagel", "Bagel", "Bagels", 140, "bagel", []),
    ("challah_loaf", "Challah Loaf", "Challah Loaves", 600, "braid", [3, 4, 6]),
    ("challah_roll", "Challah Roll", "Challah Rolls", 60, "braid", [3]),
)


@dataclass
class SeedReport:
    created: int = 0
    skipped: int = 0


def _display_name(names: tuple[str, ...]) -> str:
    return names[0]


class BakingSeeder:
    def __init__(self, session: Session, repos: AllRepositories, group_id) -> None:
        self.session = session
        self.repos = repos
        self.group_id = group_id

    # ------------------------------------------------------------ units

    def ensure_gram_unit(self) -> IngredientUnitOut:
        """Find or create the gram unit and make sure it shows decimals, never fractions."""
        model = self.session.scalar(
            sa.select(IngredientUnitModel)
            .where(IngredientUnitModel.group_id == self.group_id)
            .where(
                sa.or_(
                    sa.func.lower(IngredientUnitModel.name).in_(("gram", "grams")),
                    sa.func.lower(IngredientUnitModel.abbreviation) == "g",
                )
            )
            .order_by(IngredientUnitModel.created_at)
        )
        if model is None:
            return self.repos.ingredient_units.create(
                IngredientUnitSave(
                    group_id=self.group_id,
                    name="gram",
                    plural_name="grams",
                    abbreviation="g",
                    plural_abbreviation="g",
                    use_abbreviation=True,
                    fraction=False,
                    standard_quantity=1,
                    standard_unit="gram",
                )
            )
        changed = False
        if model.fraction:
            model.fraction = False
            changed = True
        if not model.standard_unit:
            model.standard_unit = "gram"
            model.standard_quantity = 1
            changed = True
        if changed:
            self.session.commit()
        return IngredientUnitOut.model_validate(model)

    # ------------------------------------------------------------ foods

    def _find_food(self, names: tuple[str, ...]) -> IngredientFoodModel | None:
        lowered = [n.lower() for n in names]
        found = self.session.scalar(
            sa.select(IngredientFoodModel)
            .where(IngredientFoodModel.group_id == self.group_id)
            .where(
                sa.or_(
                    sa.func.lower(IngredientFoodModel.name).in_(lowered),
                    sa.func.lower(IngredientFoodModel.plural_name).in_(lowered),
                )
            )
            .order_by(IngredientFoodModel.created_at)
        )
        if found:
            return found
        alias = self.session.scalar(
            sa.select(IngredientFoodAliasModel)
            .join(IngredientFoodModel, IngredientFoodModel.id == IngredientFoodAliasModel.food_id)
            .where(IngredientFoodModel.group_id == self.group_id)
            .where(sa.func.lower(IngredientFoodAliasModel.name).in_(lowered))
        )
        return alias.food if alias else None

    def seed_foods(self) -> tuple[dict[str, IngredientFoodOut], SeedReport]:
        report = SeedReport()
        out: dict[str, IngredientFoodOut] = {}
        for key in SEED_FOOD_KEYS:
            food_entry = catalog.by_key(key)
            if food_entry is None:
                continue
            model = self._find_food(food_entry.names)
            if model is None:
                created = self.repos.ingredient_foods.create(
                    IngredientFoodSave(group_id=self.group_id, name=_display_name(food_entry.names))
                )
                model = self.session.get(IngredientFoodModel, created.id)
                report.created += 1
            assert model is not None
            comp = food_entry.composition
            profile = model.food_profile
            if profile is None:
                profile = FoodProfileModel(session=self.session, group_id=self.group_id, food_id=model.id)
                self.session.add(profile)
                model.food_profile = profile
            if profile.is_customized:
                report.skipped += 1
            else:
                profile.role = comp.role
                profile.water_pct = comp.water_pct
                profile.fat_pct = comp.fat_pct
                profile.sugar_pct = comp.sugar_pct
                profile.density_g_per_ml = comp.density_g_per_ml
                profile.piece_g = comp.piece_g
                profile.flour_class = comp.flour_class
                profile.is_whole_grain = comp.is_whole_grain
                profile.diet_flags = list(comp.diet_flags)
                if comp.role == "salt":
                    profile.salt = 3
                if comp.role == "sugar":
                    profile.sweet = 3
                if comp.role == "fat":
                    profile.fat = 3
            self.session.commit()
            out[key] = IngredientFoodOut.model_validate(model)
        return out, report

    # ------------------------------------------------------------ item types

    def seed_item_types(self) -> SeedReport:
        report = SeedReport()
        existing = set(
            self.session.scalars(sa.select(DoughItemTypeModel.key).where(DoughItemTypeModel.group_id == self.group_id))
        )
        for key, name, plural, weight, shape, strands in ITEM_TYPES:
            if key in existing:
                report.skipped += 1
                continue
            self.session.add(
                DoughItemTypeModel(
                    session=self.session,
                    group_id=self.group_id,
                    key=key,
                    name=name,
                    plural_name=plural,
                    default_weight_g=weight,
                    shape=shape,
                    strand_options=list(strands),
                )
            )
            report.created += 1
        self.session.commit()
        return report

    # ------------------------------------------------------------ recipes

    def _has_record(self, key: str) -> bool:
        return (
            self.session.scalar(
                sa.select(BakingSeedRecordModel.id)
                .where(BakingSeedRecordModel.group_id == self.group_id)
                .where(BakingSeedRecordModel.seed_key == key)
            )
            is not None
        )

    def _record(self, key: str) -> None:
        self.session.add(BakingSeedRecordModel(session=self.session, group_id=self.group_id, seed_key=key))
        self.session.commit()

    def _recipe_with_seed_key(self, key: str) -> bool:
        return (
            self.session.scalar(
                sa.select(RecipeModel.id)
                .join(ApiExtras, ApiExtras.recipee_id == RecipeModel.id)
                .where(RecipeModel.group_id == self.group_id)
                .where(ApiExtras.key_name == "seedKey")
                .where(ApiExtras.value == key)
            )
            is not None
        )

    def _tag(self, name: str) -> TagOut:
        tags = self.repos.tags
        existing = tags.get_one(name.lower(), "slug") or tags.get_one(name, "name")
        if existing:
            return existing
        return tags.create(TagSave(name=name, group_id=self.group_id))

    def build_draft(self, data: dict, foods: dict[str, IngredientFoodOut], gram: IngredientUnitOut) -> RecipeDraft:
        ingredients: list[RecipeIngredient] = []
        for section in data["sections"]:
            first = True
            for line in section["lines"]:
                food = foods.get(line["food"]) if line.get("food") else None
                if line.get("grams") is not None and food is not None:
                    ingredient = RecipeIngredient(
                        quantity=line["grams"], unit=gram, food=food, note=line.get("note") or "", original_text=None
                    )
                elif line.get("grams") is not None:
                    ingredient = RecipeIngredient(quantity=line["grams"], unit=gram, note=line["name"])
                else:
                    note = line["name"] + (f", {line['note']}" if line.get("note") else "")
                    ingredient = RecipeIngredient(quantity=0, note=note[:1].upper() + note[1:])
                if first and section.get("title"):
                    ingredient.title = section["title"]
                first = False
                ingredients.append(ingredient)
        steps = [
            RecipeStep(summary=s["title"], text=s["text"], duration_seconds=s["seconds"] or None) for s in data["steps"]
        ]
        notes = [RecipeNote(title="Source", text=data["credit"])]
        if bake := data.get("bake"):
            where = (bake.get("container") or "").replace("-", " ")
            text = f"Bake at {bake.get('temperatureF')}°F for about {bake.get('timeMinutes')} minutes"
            notes.append(RecipeNote(title="Bake", text=text + (f" in a {where}." if where else ".")))
        notes.extend(RecipeNote(title="Notes", text=n) for n in data.get("notes", []))
        return RecipeDraft(
            name=data["name"],
            description=data.get("description", ""),
            recipe_yield=data["yield"],
            recipe_yield_quantity=data["yieldQuantity"],
            recipe_ingredient=ingredients,
            recipe_instructions=steps,
            notes=notes,
            total_time_seconds=data.get("totalSeconds") or None,
            tags=[self._tag(t) for t in data.get("tags", [])],
            extras=self.seed_extras(data),
            settings=RecipeSettings(public=False),
        )

    @staticmethod
    def seed_extras(data: dict) -> dict[str, str]:
        extras = {"seedKey": data["seedKey"]}
        if data.get("crust"):
            extras[CRUST_EXTRAS_KEY] = crust_extras_from_seed(data).to_json()
        return extras

    def pending_recipe_keys(self) -> list[str]:
        """Seed recipes added after a group was seeded (marked `since`) that this group has never received."""
        data = json.loads(BAKER_RECIPES.read_text(encoding="utf-8"))
        have = set(
            self.session.scalars(
                sa.select(BakingSeedRecordModel.seed_key).where(BakingSeedRecordModel.group_id == self.group_id)
            )
        )
        return [r["seedKey"] for r in data["recipes"] if r.get("since") and r["seedKey"] not in have]

    def seed_recipes(self, recipe_service, only: set[str] | None = None) -> SeedReport:
        """Create the Baker formulas through RecipeService.create_one, as ordinary recipes."""
        report = SeedReport()
        gram = self.ensure_gram_unit()
        foods, _ = self.seed_foods()
        data = json.loads(BAKER_RECIPES.read_text(encoding="utf-8"))
        for recipe in data["recipes"]:
            key = recipe["seedKey"]
            if only is not None and key not in only:
                continue
            if self._has_record(key):
                report.skipped += 1
                continue
            if self._recipe_with_seed_key(key):
                self._record(key)
                report.skipped += 1
                continue
            recipe_service.create_one(self.build_draft(recipe, foods, gram))
            self._record(key)
            report.created += 1
        return report

    def seed_all(self, recipe_service) -> SeedReport:
        report = SeedReport()
        _, foods = self.seed_foods()
        items = self.seed_item_types()
        recipes = self.seed_recipes(recipe_service)
        report.created = foods.created + items.created + recipes.created
        report.skipped = foods.skipped + items.skipped + recipes.skipped
        return report
