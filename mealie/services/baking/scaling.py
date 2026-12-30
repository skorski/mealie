"""Turn a scaled formula into an ordinary Mealie recipe draft (PRD 3.5, 3.6 and "Saving as a recipe")."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from mealie.db.models.baking import BakingLineModel
from mealie.schema.baking.baking import BakingScaleItem
from mealie.schema.recipe.recipe import RecipeOut
from mealie.schema.recipe.recipe_ingredient import IngredientFoodOut, IngredientUnitOut, RecipeIngredient

from . import formula
from .lines import COUNTED_STAGES

FLOUR_TOLERANCE = 0.1
FLOUR_CLASS_NAMES = {
    "bread": "bread flour",
    "all_purpose": "all-purpose flour",
    "00": "00 flour",
    "whole_wheat": "whole wheat flour",
    "rye": "rye flour",
    "spelt": "spelt flour",
    "semolina": "semolina flour",
    "other": "flour",
}


class ScaleError(ValueError):
    pass


def starter_flour_fraction(line: BakingLineModel) -> float:
    """Share of a starter line that is flour. Rebuilds store the water split per line."""
    if not line.grams:
        return 0.5
    water = line.water_g if line.water_g is not None else line.grams / 2
    return max(0.0, (line.grams - water) / line.grams)


@dataclass
class ScaledLine:
    reference_id: UUID | None
    name: str
    pct: float
    grams: float
    food: IngredientFoodOut | None
    title: str | None
    stage: str


def format_pct(pct: float, decimals: int = 2) -> str:
    text = f"{pct:.{decimals}f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _item_name(item: BakingScaleItem) -> str:
    return (item.plural_name or item.name) if item.count != 1 else item.name


def yield_text(items: Sequence[BakingScaleItem]) -> tuple[float, str]:
    total = sum(i.count for i in items)
    if len(items) == 1:
        return total, _item_name(items[0])
    return total, f"pieces ({batch_label(items)})"


def batch_label(items: Sequence[BakingScaleItem]) -> str:
    """What one batch makes, such as "2 loaves, 12 rolls"."""
    return ", ".join(f"{i.count:g} {_item_name(i)}" for i in items)


def round_grams(grams: float) -> float:
    return round(grams, 1) if abs(grams) < 10 else float(round(grams))


def round_line_grams(role: str, grams: float) -> float:
    """Yeast is weighed to 0.01 g, since long cold doughs use well under a gram."""
    if role == "yeast" and abs(grams) < 10:
        return round(grams, 2)
    return round_grams(grams)


def _flour_plan(
    counted: Sequence[BakingLineModel],
    flour_lines: Sequence[BakingLineModel],
    pct: dict[str, float],
    flour_mix: dict[str, float] | None,
) -> tuple[list[tuple[str, float]], float]:
    """Return the new final-dough flour lines (class, pct) for a flour mix, and the total flour percentage."""
    starter_flour = sum(
        pct[str(line.reference_id)] * starter_flour_fraction(line) for line in counted if line.role == "starter"
    )
    if not flour_mix:
        return [], sum(pct[str(line.reference_id)] for line in flour_lines) + starter_flour
    if abs(sum(flour_mix.values()) - 100) > FLOUR_TOLERANCE:
        raise ScaleError("The flour mix must add up to 100%.")
    pre_by_class: dict[str, float] = {}
    for line in flour_lines:
        if line.stage == "preferment":
            cls = line.flour_class or "bread"
            pre_by_class[cls] = pre_by_class.get(cls, 0.0) + pct[str(line.reference_id)]
    for cls in pre_by_class:
        if cls not in flour_mix:
            raise ScaleError(f"The preferment uses {FLOUR_CLASS_NAMES.get(cls, cls)}. Keep it in the mix.")
    replaced: list[tuple[str, float]] = []
    for cls, needed in flour_mix.items():
        remaining = needed - pre_by_class.get(cls, 0.0)
        if remaining < -FLOUR_TOLERANCE:
            raise ScaleError(f"The preferment holds more {FLOUR_CLASS_NAMES.get(cls, cls)} than the mix allows.")
        if remaining > FLOUR_TOLERANCE:
            replaced.append((cls, remaining))
    if starter_flour and replaced:
        # starter flour counts toward the first class in the mix
        cls, value = replaced[0]
        if value - starter_flour < -FLOUR_TOLERANCE:
            raise ScaleError("The starter holds more flour than the mix allows.")
        replaced[0] = (cls, value - starter_flour)
    return replaced, sum(flour_mix.values())


def scaled_ingredients(
    recipe: RecipeOut,
    lines: Sequence[BakingLineModel],
    items: Sequence[BakingScaleItem],
    *,
    waste_pct: float,
    percent_edits: dict[UUID, float],
    flour_mix: dict[str, float] | None,
    gram: IngredientUnitOut,
    foods_by_class: dict[str, IngredientFoodOut],
    keep_reference_ids: bool,
) -> tuple[list[RecipeIngredient], float]:
    """Return the new ingredient list and the total flour weight."""
    by_ref = {str(line.reference_id): line for line in lines if line.reference_id}
    counted = [
        line for line in lines if line.stage in COUNTED_STAGES and line.percent is not None and line.grams is not None
    ]
    if not counted:
        raise ScaleError("This recipe has no dough lines with weights.")
    pct = {str(line.reference_id): percent_edits.get(line.reference_id, line.percent or 0.0) for line in counted}  # type: ignore[arg-type]
    for ref, value in pct.items():
        if value < 0:
            raise ScaleError(f"A percentage cannot be negative ({by_ref[ref].display_name}).")

    flour_lines = [line for line in counted if line.role == "flour"]
    replaced_flour, flour_total = _flour_plan(counted, flour_lines, pct, flour_mix)
    if abs(flour_total - 100) > FLOUR_TOLERANCE and flour_lines:
        raise ScaleError("Flour lines must add up to 100%.")

    dough_flour_refs = {str(line.reference_id) for line in flour_lines if line.stage != "preferment"}
    total_pct = sum(v for ref, v in pct.items() if not (flour_mix and ref in dough_flour_refs)) + sum(
        v for _, v in replaced_flour
    )
    target = formula.dough_target([formula.ScaleItem(i.count, i.weight_g) for i in items], waste_pct)
    flour_g = formula.flour_for(target, total_pct)
    original_flour = sum(line.grams or 0 for line in counted if line.role == "flour") + sum(
        (line.grams or 0) * starter_flour_fraction(line) for line in counted if line.role == "starter"
    )
    ratio = flour_g / original_flour if original_flour > 0 else 1.0

    has_preferment = any(line.stage == "preferment" for line in counted)
    out: list[RecipeIngredient] = []
    flour_inserted = False
    pending_title: str | None = None
    dough_title_needed = has_preferment

    def push(ingredient: RecipeIngredient, stage: str | None) -> None:
        nonlocal pending_title, dough_title_needed
        if pending_title and not ingredient.title:
            ingredient.title = pending_title
        pending_title = None
        if stage in ("dough", "inclusion") and dough_title_needed and not ingredient.title:
            ingredient.title = "Final Dough"
        if ingredient.title and stage in ("dough", "inclusion"):
            dough_title_needed = False
        out.append(ingredient)

    for original in recipe.recipe_ingredient:
        ref = str(original.reference_id)
        matched: BakingLineModel | None = by_ref.get(ref)
        title = original.title or None
        reference_kwargs = {"reference_id": original.reference_id} if keep_reference_ids else {}
        if matched is not None and ref in pct:
            if flour_mix and ref in dough_flour_refs:
                if flour_inserted:
                    pending_title = pending_title or title
                    continue
                flour_inserted = True
                for i, (cls, value) in enumerate(replaced_flour):
                    food = foods_by_class.get(cls)
                    ingredient = RecipeIngredient(
                        quantity=round_grams(flour_g * value / 100),
                        unit=gram,
                        food=food,
                        note=format_pct(value) if food else f"{FLOUR_CLASS_NAMES.get(cls, cls)}, {format_pct(value)}",
                    )
                    if i == 0:
                        ingredient.title = title
                    push(ingredient, matched.stage)
                continue
            food = original.food if isinstance(original.food, IngredientFoodOut) else None
            pct_text = format_pct(pct[ref], 3 if matched.role == "yeast" else 2)
            note = pct_text if food else f"{matched.display_name}, {pct_text}"
            ingredient = RecipeIngredient(
                quantity=round_line_grams(matched.role, flour_g * pct[ref] / 100),
                unit=gram,
                food=food,
                note=note,
                **reference_kwargs,
            )
            ingredient.title = title
            push(ingredient, matched.stage)
            continue
        # finish, sauce and topping lines keep their own units and scale with the flour
        copy = original.model_copy(deep=True)
        if not keep_reference_ids:
            copy.reference_id = RecipeIngredient().reference_id
        if copy.quantity:
            copy.quantity = round(copy.quantity * ratio, 2)
        push(copy, matched.stage if matched is not None else None)
    return out, flour_g
