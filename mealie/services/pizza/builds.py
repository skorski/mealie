"""Turns a saved pizza build into weights, build steps and a Mealie recipe draft (PRD sections 4.3–4.5 and 6)."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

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
ACCENT = "accent"
DEFAULT_PLACEMENT = "mixed"
ACCENT_SHARE = {"under": 0.25, "mixed": 0.25, "dollops": 0.25, "after": 0.1}
"""The accent cheese's weight as a share of the style's cheese load. The main cheese keeps the full load."""
PLACEMENT_NOTE = {
    "under": "accent cheese, under the main cheese",
    "mixed": "accent cheese, mixed with the main cheese",
    "dollops": "accent cheese, in dollops",
    "after": "accent cheese, after the bake",
}
CUT_TEXT = {"wedge": "Cut into wedges.", "square": "Cut into squares.", "whole": "Serve whole."}


class BuildError(ValueError):
    pass


class BuildPartLike(Protocol):
    component_id: UUID
    amount_g: float | None
    role: str | None
    placement: str | None


class BuildLike(Protocol):
    """A saved build, or an unsaved one for a plan."""

    id: UUID | None
    name: str
    pizza_count: int
    diameter_in: float | None
    length_in: float | None
    width_in: float | None
    dough_g_per_sqin: float | None

    @property
    def parts(self) -> Sequence[BuildPartLike]: ...


@dataclass
class BuildPartSpec:
    component_id: UUID
    amount_g: float | None = None
    role: str | None = None
    placement: str | None = None


@dataclass
class BuildSpec:
    """An unsaved build, used to plan a pizza before it is saved."""

    name: str
    pizza_count: int
    diameter_in: float | None
    length_in: float | None
    width_in: float | None
    dough_g_per_sqin: float | None
    parts: list[BuildPartSpec] = field(default_factory=list)
    id: UUID | None = None


@dataclass
class DoughLine:
    section: str
    label: str
    pct: float
    grams: float
    food: IngredientFoodOut | None = None


@dataclass
class PlanStep:
    summary: str
    text: str
    title: str = ""
    duration_seconds: int | None = None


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
    def pan_label(self) -> str:
        """Short side first, as pans are named."""
        short, long = sorted((self.length_in or 0, self.width_in or 0))
        return f"{short:g} × {long:g} in"

    @property
    def label(self) -> str:
        if self.form == "pan":
            return f"{self.pan_label} pan"
        return f"{self.diameter_in:g} in round"


def size_for(build: BuildLike, style: PizzaStyleModel) -> Size:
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
    role: str | None = None
    placement: str | None = None
    """Where the accent cheese goes; empty for other parts."""

    @property
    def is_accent(self) -> bool:
        return self.role == ACCENT


def _accent_ids(build: BuildLike, components: Sequence[PizzaComponentModel]) -> dict[UUID, str]:
    """The accent cheese with its placement. Only a cheese next to a main cheese is an accent."""
    by_id = {c.id: c for c in components}
    accents = {
        p.component_id: p.placement or by_id[p.component_id].accent_placement or DEFAULT_PLACEMENT
        for p in build.parts
        if getattr(p, "role", None) == ACCENT and p.component_id in by_id and by_id[p.component_id].slot == "cheese"
    }
    has_main = any(c.slot == "cheese" and c.id not in accents for c in components)
    return accents if has_main else {}


def part_amounts(
    build: BuildLike, style: PizzaStyleModel, components: Sequence[PizzaComponentModel], area: float
) -> list[PartAmount]:
    """Weights per pizza. Sauce and cheese loads come from the style and are shared when a slot has
    more than one part; an accent cheese adds a share of the cheese load on top. Toppings and finishes
    use their own load. A part's saved amount wins."""
    saved = {p.component_id: p.amount_g for p in build.parts}
    accents = _accent_ids(build, components)
    count = {slot: sum(1 for c in components if c.slot == slot and c.id not in accents) for slot in ("sauce", "cheese")}
    out = []
    for c in components:
        grams: float | None
        placement = accents.get(c.id)
        if saved.get(c.id) is not None:
            grams = saved[c.id]
        elif placement is not None:
            grams = style.cheese_g_per_sqin * area * ACCENT_SHARE.get(placement, ACCENT_SHARE[DEFAULT_PLACEMENT])
        elif c.slot == "sauce":
            grams = style.sauce_g_per_sqin * area / count["sauce"]
        elif c.slot == "cheese":
            grams = style.cheese_g_per_sqin * area / count["cheese"]
        elif c.slot == "topping":
            load = c.amount_g_per_sqin if c.amount_g_per_sqin is not None else DEFAULT_TOPPING_G_PER_SQIN
            grams = load * area
        else:
            grams = c.amount_g_per_sqin * area if c.amount_g_per_sqin is not None else None
        out.append(
            PartAmount(
                c,
                round_grams(grams) if grams is not None else None,
                ACCENT if placement is not None else None,
                placement,
            )
        )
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
        build: BuildLike | PizzaBuildModel,
        style: PizzaStyleModel,
        components: Sequence[PizzaComponentModel],
        dough_recipe: RecipeModel | None,
        gram: IngredientUnitOut | None = None,
        dough_foods: dict[str, IngredientFoodOut] | None = None,
        pizza_tag: TagOut | None = None,
    ) -> None:
        self.build = build
        self.style = style
        self.components = list(components)
        self.dough_recipe = dough_recipe
        self.gram = gram
        self.dough_foods = dough_foods or {}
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
        if self.gram is None:
            raise BuildError("The gram unit is needed to write a recipe.")
        return RecipeIngredient(quantity=round_grams(grams), unit=self.gram, food=food, note=note)

    # ------------------------------------------------------------------ dough

    def _recipe_dough(self) -> tuple[list[DoughLine], list[PlanStep]] | None:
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
        out: list[DoughLine] = []
        for original in sorted(recipe.recipe_ingredient, key=lambda i: i.position or 0):
            line = by_ref.get(str(original.reference_id))
            if line is None:
                continue
            food = IngredientFoodOut.model_validate(original.food) if original.food is not None else None
            pct = line.percent or 0
            section = "Levain" if line.stage == "preferment" else ("Final Dough" if has_preferment else "Dough")
            label = food.name if food else line.display_name
            out.append(DoughLine(section, label, pct, round_grams(flour_g * pct / 100), food))
        steps = [
            PlanStep(
                title=step.title or "",
                summary=step.summary or "",
                text=step.text or "",
                duration_seconds=step.duration_seconds or None,
            )
            for step in sorted(recipe.recipe_instructions, key=lambda s: s.position or 0)
            if step.text
        ]
        return out, steps

    def _generic_dough(self) -> tuple[list[DoughLine], list[PlanStep]]:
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
        for key, pct in pcts:
            food = self.dough_foods.get(key)
            label = food.name if food else key.replace("_", " ")
            out.append(DoughLine("Dough", label, pct, round_grams(flour_g * pct / 100), food))
        steps = [
            PlanStep(summary="Mix", text="Mix the flour, water, yeast, salt and any oil into a smooth dough."),
            PlanStep(
                summary="Rise",
                text="Cover and let the dough rise until about doubled: 1 to 2 hours at room temperature, "
                "or 1 to 3 days in the refrigerator for more flavor.",
            ),
        ]
        return out, steps

    # ------------------------------------------------------------------ plan

    def plan(self) -> Plan:
        area = self.size.area
        amounts = part_amounts(self.build, self.style, self.components, area)
        by_slot: dict[str, list[PartAmount]] = {"sauce": [], "cheese": [], "topping": [], "finish": []}
        accents: dict[str, list[PartAmount]] = {"under": [], "mixed": [], "dollops": [], "after": []}
        for a in amounts:
            if a.is_accent:
                accents.get(a.placement or DEFAULT_PLACEMENT, accents[DEFAULT_PLACEMENT]).append(a)
            else:
                by_slot[a.component.slot].append(a)

        from_recipe = self._recipe_dough()
        dough_lines, dough_steps = from_recipe or self._generic_dough()
        steps = list(dough_steps)

        layers = list(self.style.layer_order or ["sauce", "cheese", "toppings"])
        slot_of_layer = {"sauce": "sauce", "cheese": "cheese", "toppings": "topping"}
        parts: list[PlanPart] = []
        for layer in layers:
            if layer == "cheese":
                parts.extend(PlanPart(SECTION_FOR_LAYER[layer], a) for a in accents["under"])
            parts.extend(PlanPart(SECTION_FOR_LAYER[layer], a) for a in by_slot[slot_of_layer[layer]])
            if layer == "cheese":
                parts.extend(PlanPart(SECTION_FOR_LAYER[layer], a) for a in accents["mixed"] + accents["dollops"])
        parts.extend(PlanPart("Finish", a) for a in accents["after"] + by_slot["finish"])

        precooks = [a.component for a in amounts if a.component.precook]
        if precooks:
            text = " ".join(
                f"{c.name}: {c.precook_note}" if c.precook_note else f"Cook the {c.name.lower()} first."
                for c in precooks
            )
            steps.append(PlanStep(summary="Prepare", text=f"Before you build the pizza, prepare these. {text}"))

        if self.count == 1:
            divide, target = f"Use all {self.ball_g:g} g of the dough.", "it"
        else:
            divide, target = f"Divide the dough into {self.count} pieces of {self.ball_g:g} g.", "each piece"
        if self.size.form == "pan":
            shape = f"{divide} Press {target} into an oiled {self.size.pan_label} pan."
        else:
            shape = f"{divide} Stretch {target} into a {self.size.diameter_in:g} in round."
        steps.append(PlanStep(summary="Shape", text=shape))

        def named(items: Sequence[PartAmount]) -> list[str]:
            return [f"{_grams_text(a.grams)} {a.component.name.lower()}".strip() for a in items]

        each = "each pizza" if self.count > 1 else "the pizza"
        for position, layer in enumerate(layers):
            layer_parts = by_slot[slot_of_layer[layer]]
            if not layer_parts:
                continue
            names = named(layer_parts)
            if layer == "sauce":
                on_top = position == len(layers) - 1 and position > 0
                if on_top:
                    text = f"Spoon {_name_list(names)} in stripes over the top of {each}."
                else:
                    text = f"Spread {_name_list(names)} over {each}."
                summary = "Sauce"
            elif layer == "cheese":
                edge = ", all the way to the edges of the pan" if self.style.cheese_to_edge else ""
                text = f"Scatter {_name_list(names)} over {each}{edge}."
                if accents["mixed"]:
                    text = (
                        f"Toss {_name_list(names + named(accents['mixed']))} together, "
                        f"then scatter the mix over {each}{edge}."
                    )
                if accents["under"]:
                    text = (
                        f"Scatter {_name_list(named(accents['under']))} over {each} first, "
                        f"so it melts under the main cheese. {text[0].upper()}{text[1:]}"
                    )
                summary = "Cheese"
            else:
                text = f"Add {_name_list(names)} to {each}."
                summary = "Toppings"
            steps.append(PlanStep(summary=summary, text=text))
            if layer == "cheese" and accents["dollops"]:
                steps.append(
                    PlanStep(
                        summary="Accent cheese",
                        text=f"Spoon {_name_list(named(accents['dollops']))} in small dollops over {each}.",
                    )
                )

        bake = self.style.bake_note or "Bake until the crust is browned and the cheese bubbles."
        steps.append(PlanStep(summary="Bake", text=bake if bake.endswith(".") else f"Bake: {bake}."))
        if accents["after"] or by_slot["finish"]:
            names = named(accents["after"] + by_slot["finish"])
            steps.append(PlanStep(summary="Finish", text=f"After the bake, add {_name_list(names)} to {each}."))
        steps.append(PlanStep(summary="Serve", text=CUT_TEXT.get(self.style.cut, CUT_TEXT["wedge"])))

        return Plan(
            size=self.size,
            area=area,
            count=self.count,
            load=self.load,
            ball_g=self.ball_g,
            dough=dough_lines,
            parts=parts,
            steps=steps,
            uses_dough_recipe=from_recipe is not None,
        )

    # ------------------------------------------------------------------ draft

    def draft(self) -> RecipeDraft:
        plan = self.plan()

        ingredients: list[RecipeIngredient] = []
        titled: set[str] = set()
        for line in plan.dough:
            note = format_pct(line.pct) if line.food else f"{line.label}, {format_pct(line.pct)}"
            ingredient = self._ingredient(line.food, line.grams, note)
            if line.section not in titled:
                ingredient.title = line.section
                titled.add(line.section)
            ingredients.append(ingredient)
        last_title = None
        for part in plan.parts:
            grams = part.amount.grams * self.count if part.amount.grams is not None else None
            note = PLACEMENT_NOTE.get(part.amount.placement or "", "") if part.amount.is_accent else ""
            ingredient = self._ingredient(IngredientFoodOut.model_validate(part.amount.component.food), grams, note)
            if part.section != last_title:
                ingredient.title = part.section
                last_title = part.section
            ingredients.append(ingredient)

        steps = [
            RecipeStep(title=s.title, summary=s.summary, text=s.text, duration_seconds=s.duration_seconds)
            for s in plan.steps
        ]
        notes = [
            RecipeNote(title="Pizza", text=f"{self.style.name}, {self.size.label}, {self.load:g} g of dough per sq in.")
        ]
        extras = {"pizzaBuildId": str(self.build.id)} if self.build.id else {}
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


@dataclass
class PlanPart:
    section: str
    amount: PartAmount


@dataclass
class Plan:
    size: Size
    area: float
    count: int
    load: float
    ball_g: float
    dough: list[DoughLine]
    parts: list[PlanPart]
    steps: list[PlanStep]
    uses_dough_recipe: bool
