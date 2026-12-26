"""Turns a saved pizza build into weights, build steps and a Mealie recipe draft (PRD sections 4.3–4.5 and 6)."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from mealie.db.models.pizza import PizzaBuildModel, PizzaComponentModel, PizzaStyleModel
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.schema.recipe.recipe import RecipeDraft
from mealie.schema.recipe.recipe_ingredient import IngredientFoodOut, IngredientUnitOut, RecipeIngredient
from mealie.schema.recipe.recipe_notes import RecipeNote
from mealie.schema.recipe.recipe_organizers import TagOut
from mealie.schema.recipe.recipe_step import RecipeStep
from mealie.services.baking.lines import COUNTED_STAGES
from mealie.services.baking.scaling import format_pct, round_grams

DEFAULT_TOPPING_G_PER_SQIN = 0.8
GENERIC_YEAST_PCT = 0.4
SECTION_FOR_LAYER = {"sauce": "Sauce", "cheese": "Baked Toppings", "toppings": "Baked Toppings"}
CUT_TEXT = {"wedge": "Cut into wedges.", "square": "Cut into squares.", "whole": "Serve whole."}


class BuildError(ValueError):
    pass


@dataclass
class Size:
    form: str
    diameter_in: float | None
    length_in: float | None
    width_in: float | None

    @property
    def area(self) -> float:
        if self.form == "pan":
            if not self.length_in or not self.width_in:
                raise BuildError("A pan pizza needs a length and a width.")
            return self.length_in * self.width_in
        if not self.diameter_in:
            raise BuildError("A round pizza needs a diameter.")
        return math.pi * (self.diameter_in / 2) ** 2

    @property
    def label(self) -> str:
        if self.form == "pan":
            return f"{self.length_in:g} × {self.width_in:g} in pan"
        return f"{self.diameter_in:g} in round"


def size_for(build: PizzaBuildModel, style: PizzaStyleModel) -> Size:
    """The build's own size when it sets one, else the style's."""
    if build.diameter_in or build.length_in or build.width_in:
        form = "pan" if build.length_in and build.width_in else "round"
        return Size(form, build.diameter_in, build.length_in, build.width_in)
    return Size(style.form, style.diameter_in, style.length_in, style.width_in)


@dataclass
class PartAmount:
    component: PizzaComponentModel
    grams: float | None
    """Per pizza."""


def part_amounts(
    build: PizzaBuildModel, style: PizzaStyleModel, components: Sequence[PizzaComponentModel], area: float
) -> list[PartAmount]:
    """Weights per pizza. Sauce and cheese loads come from the style and are shared when a slot has
    more than one part; toppings and finishes use their own load. A part's saved amount wins."""
    saved = {p.component_id: p.amount_g for p in build.parts}
    count = {slot: sum(1 for c in components if c.slot == slot) for slot in ("sauce", "cheese")}
    out = []
    for c in components:
        grams: float | None
        if saved.get(c.id) is not None:
            grams = saved[c.id]
        elif c.slot == "sauce":
            grams = style.sauce_g_per_sqin * area / count["sauce"]
        elif c.slot == "cheese":
            grams = style.cheese_g_per_sqin * area / count["cheese"]
        elif c.slot == "topping":
            load = c.amount_g_per_sqin if c.amount_g_per_sqin is not None else DEFAULT_TOPPING_G_PER_SQIN
            grams = load * area
        else:
            grams = c.amount_g_per_sqin * area if c.amount_g_per_sqin is not None else None
        out.append(PartAmount(c, round_grams(grams) if grams is not None else None))
    return out


def _grams_text(grams: float | None) -> str:
    return f"{grams:g} g" if grams is not None else ""


def _name_list(names: Sequence[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


class BuildRecipeComposer:
    def __init__(
        self,
        build: PizzaBuildModel,
        style: PizzaStyleModel,
        components: Sequence[PizzaComponentModel],
        dough_recipe: RecipeModel | None,
        gram: IngredientUnitOut,
        dough_foods: dict[str, IngredientFoodOut],
        pizza_tag: TagOut | None,
    ) -> None:
        self.build = build
        self.style = style
        self.components = list(components)
        self.dough_recipe = dough_recipe
        self.gram = gram
        self.dough_foods = dough_foods
        self.pizza_tag = pizza_tag
        self.size = size_for(build, style)
        self.count = build.pizza_count or 1
        self.load = build.dough_g_per_sqin or style.dough_g_per_sqin

    @property
    def ball_g(self) -> float:
        return round_grams(self.size.area * self.load)

    def _ingredient(self, food: IngredientFoodOut | None, grams: float | None, note: str = "") -> RecipeIngredient:
        if grams is None:
            return RecipeIngredient(quantity=0, food=food, note=note)
        return RecipeIngredient(quantity=round_grams(grams), unit=self.gram, food=food, note=note)

    # ------------------------------------------------------------------ dough

    def _recipe_dough(self) -> tuple[list[RecipeIngredient], list[RecipeStep]] | None:
        recipe = self.dough_recipe
        if recipe is None:
            return None
        counted = [
            line
            for line in recipe.baking_lines
            if line.stage in COUNTED_STAGES and line.percent is not None and line.grams is not None
        ]
        if not counted:
            return None
        total_pct = sum(line.percent or 0 for line in counted)
        if total_pct <= 0:
            return None
        flour_g = self.ball_g * self.count * 100 / total_pct
        by_ref = {str(line.reference_id): line for line in counted}
        has_preferment = any(line.stage == "preferment" for line in counted)
        out: list[RecipeIngredient] = []
        titled: set[str] = set()
        for original in sorted(recipe.recipe_ingredient, key=lambda i: i.position or 0):
            line = by_ref.get(str(original.reference_id))
            if line is None:
                continue
            food = IngredientFoodOut.model_validate(original.food) if original.food is not None else None
            pct = line.percent or 0
            note = format_pct(pct) if food else f"{line.display_name}, {format_pct(pct)}"
            ingredient = self._ingredient(food, flour_g * pct / 100, note)
            title = "Levain" if line.stage == "preferment" else ("Final Dough" if has_preferment else "Dough")
            if title not in titled:
                ingredient.title = title
                titled.add(title)
            out.append(ingredient)
        steps = [
            RecipeStep(
                title=step.title or "",
                summary=step.summary or "",
                text=step.text or "",
                duration_seconds=step.duration_seconds or None,
            )
            for step in sorted(recipe.recipe_instructions, key=lambda s: s.position or 0)
            if step.text
        ]
        return out, steps

    def _generic_dough(self) -> tuple[list[RecipeIngredient], list[RecipeStep]]:
        flour_key = "00_flour" if self.style.key == "neapolitan" and "00_flour" in self.dough_foods else "bread_flour"
        pcts = [
            (flour_key, 100.0),
            ("water", self.style.hydration_pct if self.style.hydration_pct is not None else 65.0),
            ("salt", self.style.salt_pct if self.style.salt_pct is not None else 2.5),
            ("oil", self.style.oil_pct or 0.0),
            ("instant_yeast", GENERIC_YEAST_PCT),
        ]
        pcts = [(k, v) for k, v in pcts if v > 0]
        flour_g = self.ball_g * self.count * 100 / sum(v for _, v in pcts)
        out = []
        for i, (key, pct) in enumerate(pcts):
            food = self.dough_foods.get(key)
            note = format_pct(pct) if food else f"{key.replace('_', ' ')}, {format_pct(pct)}"
            ingredient = self._ingredient(food, flour_g * pct / 100, note)
            if i == 0:
                ingredient.title = "Dough"
            out.append(ingredient)
        steps = [
            RecipeStep(summary="Mix", text="Mix the flour, water, yeast, salt and any oil into a smooth dough."),
            RecipeStep(
                summary="Rise",
                text="Cover and let the dough rise until about doubled: 1 to 2 hours at room temperature, "
                "or 1 to 3 days in the refrigerator for more flavor.",
            ),
        ]
        return out, steps

    # ------------------------------------------------------------------ draft

    def draft(self) -> RecipeDraft:
        area = self.size.area
        amounts = part_amounts(self.build, self.style, self.components, area)
        by_slot: dict[str, list[PartAmount]] = {"sauce": [], "cheese": [], "topping": [], "finish": []}
        for a in amounts:
            by_slot[a.component.slot].append(a)

        dough = self._recipe_dough() or self._generic_dough()
        ingredients, steps = list(dough[0]), list(dough[1])

        def food_of(c: PizzaComponentModel) -> IngredientFoodOut:
            return IngredientFoodOut.model_validate(c.food)

        def total(grams: float | None) -> float | None:
            return grams * self.count if grams is not None else None

        layers = list(self.style.layer_order or ["sauce", "cheese", "toppings"])
        slot_of_layer = {"sauce": "sauce", "cheese": "cheese", "toppings": "topping"}
        last_title = None
        for layer in layers:
            for a in by_slot[slot_of_layer[layer]]:
                ingredient = self._ingredient(food_of(a.component), total(a.grams))
                title = SECTION_FOR_LAYER[layer]
                if title != last_title:
                    ingredient.title = title
                    last_title = title
                ingredients.append(ingredient)
        for i, a in enumerate(by_slot["finish"]):
            ingredient = self._ingredient(food_of(a.component), total(a.grams))
            if i == 0:
                ingredient.title = "Finish"
            ingredients.append(ingredient)

        precooks = [a.component for a in amounts if a.component.precook]
        if precooks:
            text = " ".join(
                f"{c.name}: {c.precook_note}" if c.precook_note else f"Cook the {c.name.lower()} first."
                for c in precooks
            )
            steps.append(RecipeStep(summary="Prepare", text=f"Before you build the pizza, prepare these. {text}"))

        if self.count == 1:
            divide, target = f"Use all {self.ball_g:g} g of the dough.", "it"
        else:
            divide, target = f"Divide the dough into {self.count} pieces of {self.ball_g:g} g.", "each piece"
        if self.size.form == "pan":
            pan = f"{self.size.length_in:g} × {self.size.width_in:g} in"
            shape = f"{divide} Press {target} into an oiled {pan} pan."
        else:
            shape = f"{divide} Stretch {target} into a {self.size.diameter_in:g} in round."
        steps.append(RecipeStep(summary="Shape", text=shape))

        for position, layer in enumerate(layers):
            parts = by_slot[slot_of_layer[layer]]
            if not parts:
                continue
            each = "each pizza" if self.count > 1 else "the pizza"
            names = [f"{_grams_text(a.grams)} {a.component.name.lower()}".strip() for a in parts]
            if layer == "sauce":
                on_top = position == len(layers) - 1 and position > 0
                verb = "Spoon" if on_top else "Spread"
                where = " on top, in stripes" if on_top else ""
                text = f"{verb} {_name_list(names)} over {each}{where}."
                summary = "Sauce"
            elif layer == "cheese":
                edge = ", all the way to the edges of the pan" if self.style.cheese_to_edge else ""
                text = f"Scatter {_name_list(names)} over {each}{edge}."
                summary = "Cheese"
            else:
                text = f"Add {_name_list(names)} to {each}."
                summary = "Toppings"
            steps.append(RecipeStep(summary=summary, text=text))

        bake = self.style.bake_note or "Bake until the crust is browned and the cheese bubbles."
        steps.append(RecipeStep(summary="Bake", text=bake if bake.endswith(".") else f"Bake: {bake}."))
        if by_slot["finish"]:
            names = [f"{_grams_text(a.grams)} {a.component.name.lower()}".strip() for a in by_slot["finish"]]
            each = "each pizza" if self.count > 1 else "the pizza"
            steps.append(RecipeStep(summary="Finish", text=f"After the bake, add {_name_list(names)} to {each}."))
        steps.append(RecipeStep(summary="Serve", text=CUT_TEXT.get(self.style.cut, CUT_TEXT["wedge"])))

        notes = [
            RecipeNote(title="Pizza", text=f"{self.style.name}, {self.size.label}, {self.load:g} g of dough per sq in.")
        ]
        extras = {"pizzaBuildId": str(self.build.id)}
        org_url = None
        if self.dough_recipe is not None:
            extras["sourceDoughRecipeId"] = str(self.dough_recipe.id)
            org_url = self.dough_recipe.org_url
            notes.extend(
                RecipeNote(title=n.title or "Source", text=n.text)
                for n in self.dough_recipe.notes
                if (n.title or "").lower() == "source" and n.text
            )
        return RecipeDraft(
            name=self.build.name,
            description=f"{self.style.name} pizza from the Pizza Builder.",
            recipe_yield="pizza" if self.count == 1 else "pizzas",
            recipe_yield_quantity=self.count,
            recipe_ingredient=ingredients,
            recipe_instructions=steps,
            notes=notes,
            org_url=org_url,
            tags=[self.pizza_tag] if self.pizza_tag else [],
            extras=extras,
        )
