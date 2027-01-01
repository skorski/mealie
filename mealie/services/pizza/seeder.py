"""Seeds pizza styles, components, curated pairs and clashes, and the reference pizzas (PRD section 9)."""

import math
import re
from dataclasses import dataclass

import sqlalchemy as sa
from sqlalchemy.orm import Session

from mealie.db.models.baking import FoodAffinityModel, FoodProfileModel
from mealie.db.models.pizza import PizzaComponentModel, PizzaStyleModel
from mealie.db.models.recipe.api_extras import ApiExtras
from mealie.db.models.recipe.ingredient import IngredientFoodModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.recipe.recipe import RecipeDraft
from mealie.schema.recipe.recipe_ingredient import IngredientFoodOut, IngredientFoodSave, RecipeIngredient
from mealie.schema.recipe.recipe_notes import RecipeNote
from mealie.schema.recipe.recipe_settings import RecipeSettings
from mealie.services.baking.seeder import BakingSeeder, SeedReport
from mealie.services.pizza.engine import TASTES
from mealie.services.pizza.pizza_service import CURATED_SOURCE, PizzaService
from mealie.services.pizza.seed_data import PizzaSeed, load_seed

REFERENCE_TAGS = ("Pizza", "Pizza Idea")
SECTION_TITLES = {"sauce": "Sauce", "cheese": "Baked Toppings", "topping": "Baked Toppings", "finish": "Finish"}
STYLE_FIELDS = (
    "name",
    "description",
    "form",
    "diameter_in",
    "length_in",
    "width_in",
    "hydration_pct",
    "salt_pct",
    "oil_pct",
    "dough_g_per_sqin",
    "sauce_g_per_sqin",
    "cheese_g_per_sqin",
    "layer_order",
    "cheese_to_edge",
    "cut",
    "bake_note",
    "moisture_budget",
    "max_toppings",
    "preferred_sauces",
    "preferred_cheeses",
)


ACCENT_PAIRS_SEED_KEY = "pizza-pairs:accent"


def component_seed_key(key: str) -> str:
    return f"pizza-component:{key}"


def style_seed_key(key: str) -> str:
    return f"pizza-style:{key}"


def style_revision_seed_key(key: str, since: str) -> str:
    return f"pizza-style-revision:{since}:{key}"


def _same_value(current: object, old: object) -> bool:
    if isinstance(current, int | float) and isinstance(old, int | float):
        return math.isclose(current, old, abs_tol=1e-6)
    return current == old


def _revise_style(style: PizzaStyleModel, seeded: dict, old_values: dict) -> int:
    """Set each field that still holds its old seed value to the seed's value now. Return the fields changed."""
    changed = 0
    for field, old in old_values.items():
        if _same_value(getattr(style, field), old):
            setattr(style, field, seeded[field])
            changed += 1
    return changed


def reference_seed_key(name: str) -> str:
    return "pizza-reference:" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@dataclass
class PizzaSeedReport(SeedReport):
    components: int = 0
    pairs: int = 0
    clashes: int = 0
    styles: int = 0
    references: int = 0


class PizzaSeeder:
    def __init__(self, session: Session, repos: AllRepositories, group_id) -> None:
        self.session = session
        self.repos = repos
        self.group_id = group_id
        self.baking = BakingSeeder(session, repos, group_id)
        self.seed: PizzaSeed = load_seed()

    # ---------------------------------------------------------- components

    def _existing_components(self) -> dict[str, PizzaComponentModel]:
        return {
            c.key: c
            for c in self.session.scalars(
                sa.select(PizzaComponentModel).where(PizzaComponentModel.group_id == self.group_id)
            )
        }

    def _food_for(self, data: dict, claimed: dict) -> IngredientFoodModel:
        """Find the component's food by its candidate names, or create it. A food that another
        component already owns is not claimed twice; a new food is made instead."""
        names = tuple(data["foods"])
        food = self.baking._find_food(names)
        if food is not None and claimed.get(food.id, data["key"]) == data["key"]:
            return food
        for name in (names[0], data["name"], f"{data['name']} (Pizza)"):
            if self.baking._find_food((name,)) is None:
                break
        else:
            name = f"{data['name']} ({data['key']})"
        created = self.repos.ingredient_foods.create(IngredientFoodSave(group_id=self.group_id, name=name))
        model = self.session.get(IngredientFoodModel, created.id)
        assert model is not None
        return model

    def _set_profile(self, food: IngredientFoodModel, data: dict) -> None:
        profile = food.food_profile
        if profile is None:
            profile = FoodProfileModel(session=self.session, group_id=self.group_id, food_id=food.id)
            self.session.add(profile)
            food.food_profile = profile
        if profile.is_customized:
            return
        for taste in TASTES:
            setattr(profile, taste, int(data["tastes"][taste]))
        profile.intensity = data["intensity"]
        profile.moisture = data["moisture"]
        profile.texture = data["texture"]
        profile.diet_flags = sorted(set(profile.diet_flags or []) | set(data["diet_flags"]))

    def seed_components(self, only: set[str] | None = None) -> SeedReport:
        report = SeedReport()
        existing = self._existing_components()
        claimed = {c.food_id: c.key for c in existing.values()}
        wanted = [c for c in self.seed.components if only is None or c["key"] in only]
        owners = [c for c in wanted if not c.get("same_food_as")]
        sharers = [c for c in wanted if c.get("same_food_as")]
        for data in [*owners, *sharers]:
            if data["key"] in existing:
                report.skipped += 1
                continue
            owner_key = data.get("same_food_as")
            if owner_key:
                if owner_key not in existing:
                    report.skipped += 1
                    continue
                owner = existing[owner_key]
                food = owner.food
                owner_data = self.seed.by_key[owner_key]
                moisture = data["moisture"] if data["moisture"] != owner_data["moisture"] else None
                texture = data["texture"] if data["texture"] != owner_data["texture"] else None
            else:
                food = self._food_for(data, claimed)
                self._set_profile(food, data)
                moisture = texture = None
            component = PizzaComponentModel(
                session=self.session,
                group_id=self.group_id,
                key=data["key"],
                name=data["name"],
                slot=data["slot"],
                food_id=food.id,
                amount_g_per_sqin=data.get("amount_g_per_sqin"),
                precook=data["precook"],
                precook_note=data.get("precook_note"),
                accent_only=data["accent_only"],
                moisture=moisture,
                texture=texture,
                melt=data.get("melt"),
                accent_placement=data.get("accent_placement"),
            )
            self.session.add(component)
            self.session.flush()
            existing[data["key"]] = component
            claimed.setdefault(food.id, data["key"])
            report.created += 1
        self.session.commit()
        return report

    # --------------------------------------------------------------- pairs

    def seed_pairs(
        self, pairs: list[tuple[str, str, int]] | None = None, clashes: list[tuple[str, str]] | None = None
    ) -> tuple[SeedReport, int, int]:
        """Write curated pairs and clashes on foods, all of the seed's unless given. Rows that already exist
        are left alone."""
        seed_pairs = self.seed.pairs if pairs is None else pairs
        seed_clashes = self.seed.clashes if clashes is None else clashes
        report = SeedReport()
        components = self._existing_components()
        food_of = {key: c.food_id for key, c in components.items()}

        def key(a: str, b: str):
            if a not in food_of or b not in food_of or food_of[a] == food_of[b]:
                return None
            x, y = food_of[a], food_of[b]
            return (x, y) if x < y else (y, x)

        levels: dict = {}
        for a, b, level in seed_pairs:
            if k := key(a, b):
                levels[k] = max(levels.get(k, 0), level)
        clash_keys = {k for a, b in seed_clashes if (k := key(a, b))}
        existing = set(
            self.session.execute(
                sa.select(FoodAffinityModel.food_a_id, FoodAffinityModel.food_b_id)
                .where(FoodAffinityModel.group_id == self.group_id)
                .where(FoodAffinityModel.source == CURATED_SOURCE)
            ).all()
        )
        pair_count = clash_count = 0
        for k in sorted(set(levels) | clash_keys, key=lambda p: (str(p[0]), str(p[1]))):
            is_clash = k in clash_keys
            pair_count += int(not is_clash)
            clash_count += int(is_clash)
            if k in existing:
                report.skipped += 1
                continue
            self.session.add(
                FoodAffinityModel(
                    session=self.session,
                    group_id=self.group_id,
                    food_a_id=k[0],
                    food_b_id=k[1],
                    source=CURATED_SOURCE,
                    level=None if is_clash else levels[k],
                    is_clash=is_clash,
                )
            )
            report.created += 1
        self.session.commit()
        return report, pair_count, clash_count

    # -------------------------------------------------------------- top-up

    def _pending_additions(self) -> tuple[list[str], bool]:
        """Components added to the seed after a group was seeded (marked `since`) that this group has not
        had yet, and whether it still needs the pairs of the "accent" section."""
        keys = [
            c["key"]
            for c in self.seed.components
            if c.get("since") and not self.baking._has_record(component_seed_key(c["key"]))
        ]
        return keys, not self.baking._has_record(ACCENT_PAIRS_SEED_KEY)

    def _record_additions(self, keys: list[str], pairs: bool) -> None:
        for key in keys:
            self.baking._record(component_seed_key(key))
        if pairs:
            self.baking._record(ACCENT_PAIRS_SEED_KEY)

    def _pending_styles(self) -> list[str]:
        """Styles added to the seed after a group was seeded (marked `since`) that this group has not had yet."""
        return [
            s["key"]
            for s in self.seed.styles
            if s.get("since") and not self.baking._has_record(style_seed_key(s["key"]))
        ]

    def _top_up_styles(self) -> int:
        keys = self._pending_styles()
        if not keys:
            return 0
        created = self.seed_styles(only=set(keys)).created
        for key in keys:
            self.baking._record(style_seed_key(key))
        return created

    def _revise_styles(self) -> int:
        """Apply the seed's corrected style values to a group seeded before them, one time each. A value changes
        only while it still holds the old seed value, so a value the user changed stays. Return the values changed."""
        pending = [
            r
            for r in self.seed.style_revisions
            if not self.baking._has_record(style_revision_seed_key(r["key"], r["since"]))
        ]
        if not pending:
            return 0
        seeded = {s["key"]: s for s in self.seed.styles}
        styles = {
            s.key: s
            for s in self.session.scalars(sa.select(PizzaStyleModel).where(PizzaStyleModel.group_id == self.group_id))
        }
        changed = 0
        for revision in pending:
            if style := styles.get(revision["key"]):
                changed += _revise_style(style, seeded[revision["key"]], revision["from"])
            self.baking._record(style_revision_seed_key(revision["key"], revision["since"]))
        self.session.commit()
        return changed

    def top_up(self) -> int:
        """Add the seed's later components, accent pairs and styles to a group seeded before them, one time each,
        and apply corrected style values. A component or style the user deletes afterwards is not added again.
        Return the number of rows created."""
        self._revise_styles()
        styles = self._top_up_styles()
        keys, pairs = self._pending_additions()
        if not keys and not pairs:
            return styles
        created = styles + self.seed_components(only=set(keys)).created
        fresh = set(keys)
        added_pairs = [p for p in self.seed.pairs if fresh & {p[0], p[1]}]
        added_clashes = [c for c in self.seed.clashes if fresh & set(c)]
        if pairs:
            added_pairs += self.seed.added_pairs
            added_clashes += self.seed.added_clashes
        created += self.seed_pairs(added_pairs, added_clashes)[0].created
        self._record_additions(keys, pairs)
        if created:
            PizzaService(self.session, self.group_id).sync()
        return created

    # -------------------------------------------------------------- styles

    def _recipe_id_for_seed_key(self, seed_key: str):
        return self.session.scalar(
            sa.select(RecipeModel.id)
            .join(ApiExtras, ApiExtras.recipee_id == RecipeModel.id)
            .where(RecipeModel.group_id == self.group_id)
            .where(ApiExtras.key_name == "seedKey")
            .where(ApiExtras.value == seed_key)
        )

    def seed_styles(self, only: set[str] | None = None) -> SeedReport:
        """Add the styles, plus a base for each Baker pizza dough that is in the library. A style links to its
        house crust when that recipe is in the library."""
        report = SeedReport()
        existing = {
            s.key: s
            for s in self.session.scalars(sa.select(PizzaStyleModel).where(PizzaStyleModel.group_id == self.group_id))
        }
        position = len(existing)
        needs_recipe = {s["key"] for s in self.seed.dough_recipe_styles}
        for data in [*self.seed.styles, *self.seed.dough_recipe_styles]:
            if only is not None and data["key"] not in only:
                continue
            dough_recipe_id = None
            if seed_key := data.get("dough_seed_key"):
                dough_recipe_id = self._recipe_id_for_seed_key(seed_key)
                if dough_recipe_id is None and data["key"] in needs_recipe:
                    continue
            if data["key"] in existing:
                style = existing[data["key"]]
                if dough_recipe_id and style.dough_recipe_id is None:
                    style.dough_recipe_id = dough_recipe_id
                report.skipped += 1
                continue
            style = PizzaStyleModel(
                session=self.session,
                group_id=self.group_id,
                key=data["key"],
                position=position,
                dough_recipe_id=dough_recipe_id,
                **{f: data.get(f) for f in STYLE_FIELDS},
            )
            position += 1
            self.session.add(style)
            existing[data["key"]] = style
            report.created += 1
        self.session.commit()
        return report

    # ---------------------------------------------------------- references

    def reference_draft(self, data: dict, foods: dict[str, IngredientFoodOut]) -> RecipeDraft:
        by_key = self.seed.by_key
        parts = sorted(
            data["components"], key=lambda k: ("sauce", "cheese", "topping", "finish").index(by_key[k]["slot"])
        )
        ingredients: list[RecipeIngredient] = []
        last_title = None
        for key in parts:
            title = SECTION_TITLES[by_key[key]["slot"]]
            ingredient = RecipeIngredient(quantity=0, food=foods[key], note="")
            if title != last_title:
                ingredient.title = title
                last_title = title
            ingredients.append(ingredient)
        credit = (
            f"Combination from {data['maker']}. Only the list of parts is recorded here, "
            "not their recipe. See the source for the real pizza."
        )
        return RecipeDraft(
            name=data["name"],
            description=f"A pizza from {data['maker']}.",
            org_url=data["org_url"],
            recipe_ingredient=ingredients,
            recipe_yield="pizza",
            recipe_yield_quantity=1,
            notes=[RecipeNote(title="Source", text=credit)],
            tags=[self.baking._tag(t) for t in REFERENCE_TAGS],
            extras={"seedKey": reference_seed_key(data["name"])},
            settings=RecipeSettings(public=False),
        )

    def seed_references(self, recipe_service) -> SeedReport:
        report = SeedReport()
        components = self._existing_components()
        foods = {
            key: IngredientFoodOut.model_validate(c.food)
            for key, c in components.items()
            if key in {k for r in self.seed.references for k in r["components"]}
        }
        for data in self.seed.references:
            seed_key = reference_seed_key(data["name"])
            if self.baking._has_record(seed_key):
                report.skipped += 1
                continue
            if self._recipe_id_for_seed_key(seed_key) is not None or any(k not in foods for k in data["components"]):
                self.baking._record(seed_key)
                report.skipped += 1
                continue
            recipe_service.create_one(self.reference_draft(data, foods))
            self.baking._record(seed_key)
            report.created += 1
        return report

    # ----------------------------------------------------------------- all

    def seed_all(self, recipe_service, include_references: bool = True) -> PizzaSeedReport:
        out = PizzaSeedReport()
        additions = self._pending_additions()
        new_styles = self._pending_styles()
        components = self.seed_components()
        pair_report, out.pairs, out.clashes = self.seed_pairs()
        self._record_additions(*additions)
        styles = self.seed_styles()
        for key in new_styles:
            self.baking._record(style_seed_key(key))
        reports = [components, pair_report, styles]
        if include_references:
            references = self.seed_references(recipe_service)
            reports.append(references)
            out.references = references.created
        out.components = components.created
        out.styles = styles.created
        out.created = sum(r.created for r in reports)
        out.skipped = sum(r.skipped for r in reports)
        PizzaService(self.session, self.group_id).sync()
        return out
