"""Baker's percentage math (PRD sections 3.1 to 3.8). Pure functions, no database."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .lines import COUNTED_STAGES, ParsedLine

ENRICHMENT_LEVELS = ("lean", "light", "moderate", "rich")
SHELVES = ("crusty_lean", "wet_open", "stiff_chewy", "soft_everyday", "sweet_rich", "whole_grain")
"""Display order, top to bottom."""
LEAVENINGS = ("commercial_yeast", "sourdough", "hybrid", "none")
SHAPES = ("loaf", "braid", "roll", "bun", "bagel", "flatbread", "pan")

SIMILAR_SCALES: dict[str, float] = {
    "hydration": 12.0,
    "fat": 12.0,
    "sugar": 6.0,
    "egg": 20.0,
    "dairy": 60.0,
    "whole_grain": 60.0,
    "sourdough": 1.4,
}
SIMILAR_DIRECTIONS: dict[str, tuple[str, float]] = {
    "wetter": ("hydration", 4.0),
    "stiffer": ("hydration", -4.0),
    "richer": ("fat", 3.0),
    "leaner": ("fat", -3.0),
}

DEFAULT_ITEM_WEIGHTS: dict[str, float] = {
    "sandwich_loaf": 850,
    "dutch_oven_loaf": 1150,
    "dinner_roll": 50,
    "parker_house_roll": 80,
    "bun": 125,
    "bagel": 140,
    "boule": 900,
    "challah_loaf": 600,
    "challah_roll": 60,
    "baguette": 350,
}
DEFAULT_STARTER_HYDRATION = 100.0


@dataclass
class FormulaLine:
    """One counted or uncounted line with resolved grams and composition fractions."""

    name: str
    role: str
    stage: str
    grams: float | None
    water_frac: float = 0.0
    fat_frac: float = 0.0
    sugar_frac: float = 0.0
    flour_class: str | None = None
    is_whole_grain: bool = False
    is_listed_liquid: bool = False
    is_dairy: bool = False
    preferment_kind: str | None = None
    is_estimated: bool = False
    reference_id: str | None = None
    position: int = 0
    percent: float | None = None

    @property
    def counted(self) -> bool:
        return self.stage in COUNTED_STAGES and self.grams is not None


@dataclass
class FormulaResult:
    lines: list[FormulaLine]
    flour_g: float = 0.0
    dough_g: float = 0.0
    total_pct: float = 0.0
    hydration_listed: float = 0.0
    hydration_effective: float = 0.0
    fat_pct: float = 0.0
    sugar_pct: float = 0.0
    egg_pct: float = 0.0
    dairy_pct: float = 0.0
    salt_pct: float = 0.0
    whole_grain_pct: float = 0.0
    prefermented_flour_pct: float = 0.0
    flour_mix: dict[str, float] = field(default_factory=dict)
    enrichment_level: str | None = None
    shelf: str | None = None
    leavening: str = "none"
    preferment_kind: str | None = None
    has_yeast: bool = False
    has_starter: bool = False
    is_estimated: bool = False


def from_parsed(parsed: Iterable[ParsedLine]) -> list[FormulaLine]:
    """Turn parsed lines into formula lines. A single starter line splits into flour and water."""
    out: list[FormulaLine] = []
    for line in parsed:
        comp = line.composition
        grams = None if line.as_needed else line.grams
        base = {
            "stage": line.stage,
            "preferment_kind": line.preferment_kind,
            "is_estimated": line.is_estimated,
            "reference_id": line.reference_id,
            "position": line.position,
        }
        if line.role == "starter" and grams is not None:
            hydration = line.starter_hydration if line.starter_hydration is not None else DEFAULT_STARTER_HYDRATION
            flour = grams * 100 / (100 + hydration)
            stage = line.stage if line.stage != "dough" else "preferment"
            base["stage"] = stage
            base["preferment_kind"] = line.preferment_kind or ("levain" if stage == "preferment" else None)
            out.append(FormulaLine(name=f"{line.display_name} (flour)", role="starter_flour", grams=flour, **base))  # type: ignore[arg-type]
            out.append(
                FormulaLine(
                    name=f"{line.display_name} (water)",
                    role="liquid",
                    grams=grams - flour,
                    water_frac=1.0,
                    is_listed_liquid=True,
                    **base,  # type: ignore[arg-type]
                )
            )
            continue
        out.append(
            FormulaLine(
                name=line.display_name,
                role=line.role,
                grams=grams,
                water_frac=comp.water_pct / 100,
                fat_frac=comp.fat_pct / 100,
                sugar_frac=comp.sugar_pct / 100,
                flour_class=comp.flour_class,
                is_whole_grain=comp.is_whole_grain,
                is_listed_liquid=comp.is_listed_liquid if line.role == "liquid" else False,
                is_dairy=comp.is_dairy,
                **base,  # type: ignore[arg-type]
            )
        )
    return out


def enrichment_level(fat: float, sugar: float, egg: float) -> str:
    if fat <= 3 and sugar <= 3 and egg <= 0:
        return "lean"
    if fat <= 10 and sugar <= 10 and egg <= 15:
        return "light"
    if fat <= 20 and sugar <= 16:
        return "moderate"
    return "rich"


def shelf_for(whole_grain: float, fat: float, sugar: float, hydration_effective: float) -> str:
    """Assign the first shelf that matches (PRD 3.1). The order here is the rule order, not display order."""
    if whole_grain >= 30:
        return "whole_grain"
    if fat + sugar >= 20:
        return "sweet_rich"
    if hydration_effective < 55:
        return "stiff_chewy"
    if hydration_effective >= 74:
        return "wet_open"
    if fat + sugar >= 4:
        return "soft_everyday"
    return "crusty_lean"


def _resolve_preferment_kind(lines: Sequence[FormulaLine]) -> str | None:
    kinds = [ln.preferment_kind for ln in lines if ln.stage == "preferment" and ln.preferment_kind]
    leavening_kinds = [k for k in kinds if k != "tangzhong"]
    if not kinds:
        return None
    if not leavening_kinds:
        return "tangzhong"
    named = [k for k in leavening_kinds if k != "preferment"]
    if named:
        return named[0]
    pre = [ln for ln in lines if ln.stage == "preferment" and ln.preferment_kind == "preferment" and ln.grams]
    if any(ln.role == "starter_flour" for ln in pre):
        return "levain"
    flour = sum(ln.grams or 0 for ln in pre if ln.role in ("flour", "starter_flour"))
    water = sum((ln.grams or 0) * ln.water_frac for ln in pre)
    if flour <= 0:
        return "sponge"
    ratio = water / flour * 100
    if ratio >= 90:
        return "poolish"
    if ratio <= 65:
        return "biga"
    return "sponge"


def compute(lines: Sequence[FormulaLine]) -> FormulaResult:
    result = FormulaResult(lines=list(lines))
    counted = [ln for ln in lines if ln.counted]
    flours = [ln for ln in counted if ln.role in ("flour", "starter_flour")]
    flour_g = sum(ln.grams or 0 for ln in flours)
    result.flour_g = flour_g
    result.dough_g = sum(ln.grams or 0 for ln in counted)
    result.is_estimated = any(ln.is_estimated for ln in counted)
    result.has_yeast = any(ln.role == "yeast" for ln in counted)
    pre_leaven = [ln for ln in counted if ln.stage == "preferment" and ln.preferment_kind != "tangzhong"]
    result.has_starter = any(ln.role in ("starter_flour",) for ln in counted) or any(
        ln.preferment_kind == "levain" for ln in pre_leaven
    )
    result.preferment_kind = _resolve_preferment_kind(lines)
    if result.has_yeast and result.has_starter:
        result.leavening = "hybrid"
    elif result.has_starter:
        result.leavening = "sourdough"
    elif result.has_yeast or pre_leaven:
        result.leavening = "commercial_yeast"
    else:
        result.leavening = "none"
    if flour_g <= 0:
        return result

    def pct(grams: float) -> float:
        return grams / flour_g * 100

    for ln in lines:
        ln.percent = pct(ln.grams) if ln.grams is not None else None
    result.total_pct = sum(ln.percent or 0 for ln in counted)
    result.hydration_listed = sum(ln.percent or 0 for ln in counted if ln.is_listed_liquid)
    result.hydration_effective = sum((ln.percent or 0) * ln.water_frac for ln in counted)
    result.fat_pct = sum((ln.percent or 0) * ln.fat_frac for ln in counted)
    result.sugar_pct = sum((ln.percent or 0) * ln.sugar_frac for ln in counted)
    result.egg_pct = sum(ln.percent or 0 for ln in counted if ln.role == "egg")
    result.dairy_pct = sum(ln.percent or 0 for ln in counted if ln.is_dairy)
    result.salt_pct = sum(ln.percent or 0 for ln in counted if ln.role == "salt")
    result.whole_grain_pct = sum(ln.percent or 0 for ln in flours if ln.is_whole_grain)
    result.prefermented_flour_pct = sum(
        ln.percent or 0 for ln in flours if ln.stage == "preferment" and ln.preferment_kind != "tangzhong"
    )
    mix: dict[str, float] = {}
    named_classes = [ln.flour_class for ln in flours if ln.flour_class]
    dominant = max(set(named_classes), key=named_classes.count) if named_classes else "bread"
    for ln in flours:
        key = ln.flour_class or dominant
        mix[key] = mix.get(key, 0.0) + (ln.percent or 0)
    result.flour_mix = mix
    result.enrichment_level = enrichment_level(result.fat_pct, result.sugar_pct, result.egg_pct)
    result.shelf = shelf_for(result.whole_grain_pct, result.fat_pct, result.sugar_pct, result.hydration_effective)
    return result


# ---------------------------------------------------------------- scaling (PRD 3.6)


@dataclass
class ScaleItem:
    count: float
    weight_g: float


def dough_target(items: Iterable[ScaleItem], waste_pct: float = 0.0) -> float:
    return sum(i.count * i.weight_g for i in items) * (1 + waste_pct / 100)


def flour_for(dough_g: float, total_pct: float) -> float:
    if total_pct <= 0:
        raise ValueError("total percentage must be positive")
    return dough_g * 100 / total_pct


def grams_for(flour_g: float, pct: float) -> float:
    return flour_g * pct / 100


def strand_weight(item_weight_g: float, strands: int) -> float:
    if strands <= 0:
        raise ValueError("strand count must be positive")
    return item_weight_g / strands


def display_grams(grams: float) -> str:
    """0.1 g under 10 g, whole grams from 10 g up."""
    if abs(grams) < 10:
        return f"{round(grams, 1):.1f}"
    return f"{round(grams):.0f}"


def piece_weight(dough_g: float, yield_quantity: float | None, fallback_g: float | None) -> float | None:
    """Dough weight divided by the recipe's own yield. The generic item weight is the fallback."""
    if yield_quantity and yield_quantity > 0 and dough_g > 0:
        return dough_g / yield_quantity
    return fallback_g


# ---------------------------------------------------------------- similar breads (PRD 3.1)


@dataclass
class Traits:
    hydration: float
    fat: float
    sugar: float
    egg: float
    dairy: float
    whole_grain: float
    sourdough: float

    def get(self, name: str) -> float:
        return float(getattr(self, name))


def sourdough_trait(leavening: str | None) -> float:
    return {"sourdough": 1.0, "hybrid": 0.5}.get(leavening or "", 0.0)


def nearest_in_direction(origin: Traits, others: Sequence[tuple[str, Traits]], direction: str) -> str | None:
    """Return the id of the closest bread at least the threshold away in the direction, or None."""
    trait, threshold = SIMILAR_DIRECTIONS[direction]
    best: tuple[float, str] | None = None
    for other_id, traits in others:
        delta = traits.get(trait) - origin.get(trait)
        if (threshold > 0 and delta < threshold) or (threshold < 0 and delta > threshold):
            continue
        distance = 0.0
        for name, scale in SIMILAR_SCALES.items():
            if name == trait:
                continue
            distance += ((traits.get(name) - origin.get(name)) / scale) ** 2
        if best is None or distance < best[0] or (distance == best[0] and other_id < best[1]):
            best = (distance, other_id)
    return best[1] if best else None
