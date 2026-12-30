"""Read one recipe ingredient line as dough: grams, role and stage (PRD section 3.9).

The module is pure. It never touches the database, so tests can call it directly.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import catalog
from .catalog import Composition

# grams in one unit
WEIGHT_UNITS: dict[str, float] = {
    "g": 1.0,
    "gr": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "gm": 1.0,
    "gms": 1.0,
    "kg": 1000.0,
    "kgs": 1000.0,
    "kilogram": 1000.0,
    "kilograms": 1000.0,
    "oz": 28.3495,
    "ounce": 28.3495,
    "ounces": 28.3495,
    "lb": 453.592,
    "lbs": 453.592,
    "pound": 453.592,
    "pounds": 453.592,
}
# milliliters in one unit
VOLUME_UNITS: dict[str, float] = {
    "cup": 236.588,
    "cups": 236.588,
    "c": 236.588,
    "tablespoon": 14.787,
    "tablespoons": 14.787,
    "tbsp": 14.787,
    "tbsps": 14.787,
    "tbs": 14.787,
    "tbl": 14.787,
    "teaspoon": 4.929,
    "teaspoons": 4.929,
    "tsp": 4.929,
    "tsps": 4.929,
    "ml": 1.0,
    "milliliter": 1.0,
    "milliliters": 1.0,
    "millilitre": 1.0,
    "millilitres": 1.0,
    "l": 1000.0,
    "liter": 1000.0,
    "liters": 1000.0,
    "litre": 1000.0,
    "litres": 1000.0,
    "pint": 473.176,
    "pints": 473.176,
    "quart": 946.353,
    "quarts": 946.353,
    "qt": 946.353,
    "gallon": 3785.41,
    "gallons": 3785.41,
    "fl oz": 29.574,
    "fluid ounce": 29.574,
    "fluid ounces": 29.574,
    "pinch": 0.308,
    "pinches": 0.308,
    "dash": 0.616,
}
PACKET_UNITS = ("packet", "packets", "envelope", "envelopes", "package", "packages", "sachet", "sachets")
YEAST_PACKET_G = 7.0
PIECE_UNITS = ("clove", "cloves", "large", "medium", "small", "whole", "piece", "pieces", "each")
SMALL_VOLUME_ML = 30.0
SMALL_VOLUME_DENSITY = 0.6
STANDARD_UNIT_GRAMS = {"gram": 1.0, "kilogram": 1000.0, "ounce": 28.3495, "pound": 453.592}
STANDARD_UNIT_ML = {"milliliter": 1.0, "liter": 1000.0, "cup": 236.588, "fluid_ounce": 29.574}

STAGES = ("preferment", "dough", "inclusion", "finish", "not_dough")
COUNTED_STAGES = ("preferment", "dough", "inclusion")
PREFERMENT_KINDS = ("levain", "poolish", "biga", "sponge", "pate_fermentee", "tangzhong", "preferment")

_FRACTIONS = {
    "½": "1/2",
    "⅓": "1/3",
    "⅔": "2/3",
    "¼": "1/4",
    "¾": "3/4",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
}
_NUM = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?)"
_RANGE_SEP = r"\s*(?:-|to|–)\s*"
_WEIGHT_WORDS = "|".join(sorted((re.escape(u) for u in WEIGHT_UNITS), key=len, reverse=True))
_VOLUME_WORDS = "|".join(sorted((re.escape(u) for u in VOLUME_UNITS), key=len, reverse=True))
_WEIGHT_RANGE_RE = re.compile(
    rf"(?<![\w.])({_NUM})\s*(?:{_WEIGHT_WORDS})?{_RANGE_SEP}({_NUM})\s*({_WEIGHT_WORDS})(?![a-z])", re.I
)
_WEIGHT_RE = re.compile(rf"(?<![\w./])({_NUM})\s*({_WEIGHT_WORDS})(?![a-z])", re.I)
_VOLUME_RANGE_RE = re.compile(
    rf"(?<![\w./])({_NUM})(?:\s*(?:{_VOLUME_WORDS}))?{_RANGE_SEP}({_NUM})\s*({_VOLUME_WORDS})\.?(?![a-z])", re.I
)
_VOLUME_RE = re.compile(rf"(?<![\w./])({_NUM})\s*({_VOLUME_WORDS})\.?(?![a-z])", re.I)
_MIXED_NUMBER_RE = re.compile(r"(?<![\w./])(\d+)(?:\s+and\s+|-)(\d+/\d+)", re.I)
_PERCENT_RE = re.compile(rf"(?<![\w./])({_NUM})\s*%")
_LEAD_COUNT_RE = re.compile(rf"^\s*({_NUM})(?:{_RANGE_SEP}({_NUM}))?(?!\s*(?:%|/))\b")
_PACKET_RE = re.compile(rf"(?<![\w./])({_NUM})?\s*(?:{'|'.join(PACKET_UNITS)})\b", re.I)
_PAREN_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_SIDE_REMARK_RE = re.compile(
    r",?\s*\b(?:plus|and)\s+(?:more|extra|additional)\b.*$|,?\s*\b(?:divided|at room temperature|room temperature)\b",
    re.I,
)
_SKIP_RE = re.compile(
    r"\b(?:for\s+(?:the\s+)?)?(?:dusting|dust|sprinkl\w*|brush\w*|greas\w*|egg wash|topping|garnish\w*|finish\w*)\b"
    r"|\bfor\s+(?:the\s+)?(?:bowl|pan|frying|deep[- ]frying|cooking)\b",
    re.I,
)
# "(for bowl)" or "(neutral oil // for greasing pan)" state the purpose of the whole line;
# "(white reserved for the topping)" is only a side remark.
_PAREN_PURPOSE_RE = re.compile(
    r"[(\[]\s*(?:[^()\[\]]*?(?://|,|;)\s*)?for\s+(?:the\s+)?"
    r"(?:bowl|pan|tray|sheet|fry\w*|cooking|dusting|dust|sprinkl\w*|brush\w*|greas\w*|egg wash|topping|"
    r"garnish\w*|finish\w*)\b"
    # "(room temp for greasing the pan)": a purpose verb anywhere in the parentheses
    r"|[(\[][^()\[\]]*?\bfor\s+(?:greasing|frying|deep[- ]frying|dusting|brushing|sprinkling)\b",
    re.I,
)
# "All of the poolish" adds the preferment section to the final dough; the section already counts it.
_PREFERMENT_REF_RE = re.compile(
    r"^\W*(?:all\s+(?:of\s+)?(?:the\s+)?|the\s+)(?:\w+\s+)?"
    r"(?:levain|leaven|poolish|biga|sponge|pre-?ferment|pre ferment|starter|tangzhong|yudane|water roux|old dough|"
    r"pate fermentee|p\u00e2te ferment\u00e9e)\b",
    re.I,
)
_AS_NEEDED_RE = re.compile(r"\b(?:as needed|to taste|if needed|as required)\b", re.I)
# "1 pound flour, or as needed" gives an amount; the remark only allows a little more
_OR_AS_NEEDED_RE = re.compile(r"\b(?:or|plus)\s+(?:more\s+)?(?:as needed|if needed|as required)\b", re.I)
_OPTIONAL_RE = re.compile(r"\boptional\b", re.I)
# "a pinch of salt" or "pinch of yeast" has no number
_BARE_SMALL_RE = re.compile(r"^\W*(?:a\s+)?(pinch|dash)\b", re.I)
_ALT_RE = re.compile(r"\s+or\s+", re.I)

_SECTION_PREFERMENTS: tuple[tuple[str, str], ...] = (
    ("tangzhong", "tangzhong"),
    ("water roux", "tangzhong"),
    ("yudane", "tangzhong"),
    ("levain", "levain"),
    ("leaven", "levain"),
    ("sourdough starter", "levain"),
    ("starter", "levain"),
    ("poolish", "poolish"),
    ("biga", "biga"),
    ("sponge", "sponge"),
    ("pate fermentee", "pate_fermentee"),
    ("old dough", "pate_fermentee"),
    ("pre-ferment", "preferment"),
    ("preferment", "preferment"),
    ("pre ferment", "preferment"),
)
_SECTION_FINISH = (
    "finish",
    "brush",
    "egg wash",
    "glaze",
    "for the pan",
    "for the top",
    "dusting",
    "wash",
    "boil",
    "bath",
    "poach",
    "seasoning",
    "coating",
    "drizzle",
    "sprinkl",
)
_SECTION_NOT_DOUGH = (
    "sauce",
    "topping",
    "assembly",
    "assemble",
    "filling",
    "frosting",
    "icing",
    "streusel",
    "cheese",
    "garnish",
    "serving",
    "to serve",
    "dip",
    "spread",
)


def section_stage(title: str | None) -> tuple[str | None, str | None]:
    """Return (stage, preferment_kind) for an ingredient section title. (None, None) means dough by default."""
    if not title:
        return None, None
    norm = catalog.normalize(title)
    for word, kind in _SECTION_PREFERMENTS:
        if word in norm:
            return "preferment", kind
    if any(word in norm for word in _SECTION_FINISH):
        return "finish", None
    if any(word in norm for word in _SECTION_NOT_DOUGH):
        return "not_dough", None
    return "dough", None


def is_preferment_reference(text: str) -> bool:
    """True for "All of the poolish" and similar lines that add a preferment section to the final dough."""
    return bool(_PREFERMENT_REF_RE.search(text))


def without_side_remarks(text: str) -> str:
    """Drop "plus more for dusting" and similar remarks that do not change what the line is for."""
    return _SIDE_REMARK_RE.sub(" ", text)


def parse_number(text: str) -> float | None:
    text = text.strip().replace(",", ".")
    try:
        if " " in text:
            whole, frac = text.split(None, 1)
            num, den = frac.split("/")
            return float(whole) + float(num) / float(den)
        if "/" in text:
            num, den = text.split("/")
            return float(num) / float(den)
        return float(text)
    except ValueError, ZeroDivisionError:
        return None


def clean_text(text: str) -> str:
    for char, frac in _FRACTIONS.items():
        text = re.sub(rf"(\d)\s*{char}", rf"\1 {frac}", text)
        text = text.replace(char, frac)
    text = text.replace("\u00a0", " ").replace("–", "-").replace("—", "-")
    # "1 and 1/2" and "1-1/2" are mixed numbers, not a sum or a range
    text = _MIXED_NUMBER_RE.sub(r"\1 \2", text)
    return text.strip()


def _mask_parens(text: str) -> str:
    """Replace text inside brackets with spaces so that splits never cut a bracketed remark."""
    return _PAREN_RE.sub(lambda m: " " * len(m.group(0)), text)


def first_alternative(text: str) -> str:
    masked = _mask_parens(text)
    found = _ALT_RE.search(masked)
    return text[: found.start()] if found else text


def find_weight(text: str) -> tuple[float, bool] | None:
    """Return (grams, is_estimated) for the first weight written in the text. Metric weights win over ounces."""
    found_range = _WEIGHT_RANGE_RE.search(text)
    if found_range:
        low, high = parse_number(found_range.group(1)), parse_number(found_range.group(2))
        factor = WEIGHT_UNITS[found_range.group(3).lower()]
        if low is not None and high is not None and high >= low:
            return (low + high) / 2 * factor, True
    matches = [(m, WEIGHT_UNITS[m.group(2).lower()]) for m in _WEIGHT_RE.finditer(text)]
    metric = [m for m in matches if m[1] in (1.0, 1000.0)]
    for found, factor in metric or matches:
        value = parse_number(found.group(1))
        if value is not None:
            return value * factor, False
    return None


def find_volume(text: str) -> tuple[float, bool] | None:
    """Return (milliliters, is_estimated) for the first volume written in the text. Metric volumes win over cups."""
    found_range = _VOLUME_RANGE_RE.search(text)
    if found_range:
        low, high = parse_number(found_range.group(1)), parse_number(found_range.group(2))
        factor = VOLUME_UNITS[found_range.group(3).lower()]
        if low is not None and high is not None and high >= low:
            return (low + high) / 2 * factor, True
    # a capital T alone means tablespoon, a lower t teaspoon
    matches = [
        (m, VOLUME_UNITS["tablespoon"] if m.group(2) == "T" else VOLUME_UNITS[m.group(2).lower()])
        for m in _VOLUME_RE.finditer(text)
    ]
    metric = [m for m in matches if m[1] in (1.0, 1000.0)]
    for found, factor in metric or matches:
        value = parse_number(found.group(1))
        if value is not None:
            return value * factor, False
    return None


def find_percent(text: str) -> float | None:
    found = _PERCENT_RE.search(text)
    return parse_number(found.group(1)) if found else None


def find_count(text: str) -> tuple[float, bool] | None:
    found = _LEAD_COUNT_RE.search(text)
    if not found:
        return None
    low = parse_number(found.group(1))
    high = parse_number(found.group(2)) if found.group(2) else None
    if low is None:
        return None
    if high is not None and high >= low:
        return (low + high) / 2, True
    return low, False


def strip_amounts(text: str) -> str:
    """Remove amounts and units so the rest names the food."""
    text = _PAREN_RE.sub(" ", text)
    text = _WEIGHT_RANGE_RE.sub(" ", text)
    text = _WEIGHT_RE.sub(" ", text)
    text = _VOLUME_RANGE_RE.sub(" ", text)
    text = _VOLUME_RE.sub(" ", text)
    text = _PERCENT_RE.sub(" ", text)
    text = re.sub(rf"(?<![\w./]){_NUM}", " ", text)
    text = text.replace(":", " ")
    return re.sub(r"\s+", " ", text).strip(" ,.-;")


@dataclass
class LineInput:
    """One recipe ingredient, as plain values."""

    reference_id: str | None = None
    position: int = 0
    section: str | None = None
    quantity: float | None = None
    unit_name: str | None = None
    unit_abbreviation: str | None = None
    unit_standard_quantity: float | None = None
    unit_standard_unit: str | None = None
    food_id: str | None = None
    food_name: str | None = None
    note: str | None = None
    original_text: str | None = None
    display: str | None = None


@dataclass
class LineOverride:
    grams: float | None = None
    role: str | None = None
    stage: str | None = None
    hydration: float | None = None


@dataclass
class ParsedLine:
    reference_id: str | None
    position: int
    section: str | None
    display_name: str
    food_id: str | None
    role: str
    stage: str
    preferment_kind: str | None
    composition: Composition
    grams: float | None = None
    grams_source: str = "none"
    is_estimated: bool = False
    written_percent: float | None = None
    as_needed: bool = False
    is_known_food: bool = True
    starter_hydration: float | None = None
    text: str = ""
    is_optional: bool = False
    extra_kind: str | None = None
    """Set when the line is not part of the dough: topping, filling, glaze, wash, boil, greasing, frying, serving."""
    reasons: list[str] = field(default_factory=list)

    @property
    def is_counted(self) -> bool:
        return self.stage in COUNTED_STAGES and self.grams is not None and not self.as_needed

    @property
    def needs_attention(self) -> bool:
        return self.stage in COUNTED_STAGES and self.grams is None and not self.as_needed


CompositionResolver = Callable[[str | None, str | None], Composition | None]
"""(food_id, food_name) -> stored composition for a Mealie food, or None."""


def _unit_grams_and_ml(line: LineInput) -> tuple[float | None, float | None]:
    """Return (grams per unit, milliliters per unit) for the structured unit."""
    std_qty = line.unit_standard_quantity or 1.0
    std_unit = (line.unit_standard_unit or "").lower()
    if std_unit in STANDARD_UNIT_GRAMS:
        return std_qty * STANDARD_UNIT_GRAMS[std_unit], None
    if std_unit in STANDARD_UNIT_ML:
        return None, std_qty * STANDARD_UNIT_ML[std_unit]
    for name in (line.unit_abbreviation, line.unit_name):
        if not name:
            continue
        key = name.strip().rstrip(".")
        if key.lower() in WEIGHT_UNITS:
            return WEIGHT_UNITS[key.lower()], None
        if key == "T":
            return None, VOLUME_UNITS["tablespoon"]
        if key.lower() in VOLUME_UNITS:
            return None, VOLUME_UNITS[key.lower()]
    return None, None


def _line_text(line: LineInput) -> str:
    parts = [p for p in (line.original_text, line.note, line.display) if p]
    return clean_text(parts[0]) if parts else ""


def _resolve_grams(
    parsed: ParsedLine,
    line: LineInput,
    override: LineOverride | None,
    *,
    structured: bool,
    first: str,
    weight_text: str,
) -> None:
    """Set grams from the first rule that works: user, unit, written weight, volume, then piece count."""
    composition = parsed.composition
    first_weight_text = first_alternative(weight_text)
    unit_g, unit_ml = _unit_grams_and_ml(line) if structured else (None, None)
    quantity = line.quantity if line.quantity else None
    if override and override.grams is not None:
        parsed.grams, parsed.grams_source = override.grams, "user"
        return
    if structured and quantity and unit_g:
        parsed.grams, parsed.grams_source = quantity * unit_g, "unit"
        return
    if found_weight := (find_weight(first_weight_text) or find_weight(weight_text)):
        parsed.grams, parsed.is_estimated = found_weight
        parsed.grams_source = "text"
        return
    ml: float | None = None
    estimated = False
    if structured and quantity and unit_ml:
        ml = quantity * unit_ml
    elif found_volume := find_volume(first):
        ml, estimated = found_volume
    elif bare := _BARE_SMALL_RE.search(first):
        ml = VOLUME_UNITS[bare.group(1).lower()]
    if ml is not None:
        if composition.density_g_per_ml:
            parsed.grams, parsed.grams_source = ml * composition.density_g_per_ml, "volume"
            parsed.is_estimated = estimated
        elif ml <= SMALL_VOLUME_ML:
            # a spoon of a spice or powder with no known density: a small error does not move the formula
            parsed.grams, parsed.grams_source = ml * SMALL_VOLUME_DENSITY, "volume"
            parsed.is_estimated = True
        return
    _resolve_count(parsed, line, structured=structured, first=first, quantity=quantity)


def _resolve_count(
    parsed: ParsedLine, line: LineInput, *, structured: bool, first: str, quantity: float | None
) -> None:
    composition = parsed.composition
    packet = _PACKET_RE.search(first)
    if packet and composition.role == "yeast":
        number = parse_number(packet.group(1)) if packet.group(1) else 1.0
        parsed.grams, parsed.grams_source = (number or 1.0) * YEAST_PACKET_G, "piece"
        return
    if not composition.piece_g:
        return
    count: tuple[float, bool] | None = None
    if structured and quantity and (not line.unit_name or line.unit_name.strip().lower() in PIECE_UNITS):
        count = (quantity, False)
    elif not structured:
        count = find_count(first) or ((quantity, False) if quantity else None)
    if count:
        parsed.grams, parsed.grams_source = count[0] * composition.piece_g, "piece"
        parsed.is_estimated = count[1]


def parse_line(
    line: LineInput,
    *,
    section_stage_kind: tuple[str | None, str | None] = (None, None),
    resolve: CompositionResolver | None = None,
    override: LineOverride | None = None,
) -> ParsedLine:
    structured = bool(line.food_name or line.unit_name)
    text = _line_text(line)
    # weights hidden in the note win over a volume amount
    weight_text = clean_text(" ".join(p for p in (line.note, line.original_text) if p)) if structured else text
    first = first_alternative(text)

    # food and role
    composition: Composition | None = None
    if resolve and (line.food_id or line.food_name):
        composition = resolve(line.food_id, line.food_name)
    if composition is None and line.food_name:
        found = catalog.match(line.food_name)
        composition = found.composition if found else None
    name_source = first
    if composition is None:
        name_text = strip_amounts(first) or strip_amounts(text)
        found = catalog.match(name_text)
        if found is None and (found := catalog.match(strip_amounts(text))):
            # "packed light or dark brown sugar": only the full text names the food
            name_source = text
        composition = found.composition if found else None
    known = composition is not None
    composition = composition or Composition(key=None, role="other")

    display_name = (line.food_name or strip_amounts(name_source) or text or "Ingredient").strip()
    display_name = display_name[:1].upper() + display_name[1:]

    # stage
    stage, kind = section_stage_kind
    remark_free = _SIDE_REMARK_RE.sub(" ", _PAREN_RE.sub(" ", text))
    skip = bool(_SKIP_RE.search(remark_free) or _PAREN_PURPOSE_RE.search(text))
    if stage is None:
        stage = "finish" if skip else ("inclusion" if composition.role == "inclusion" else "dough")
    elif stage == "dough" and skip:
        stage = "finish"
    elif stage == "dough" and composition.role == "inclusion":
        stage = "inclusion"
    as_needed = bool(_AS_NEEDED_RE.search(remark_free) or _PREFERMENT_REF_RE.search(text))
    amount_with_remark = bool(_OR_AS_NEEDED_RE.search(text)) and not _PREFERMENT_REF_RE.search(text)

    parsed = ParsedLine(
        reference_id=line.reference_id,
        position=line.position,
        section=line.section,
        display_name=display_name,
        food_id=line.food_id,
        role=composition.role,
        stage=stage,
        preferment_kind=kind if stage == "preferment" else None,
        composition=composition,
        as_needed=as_needed,
        is_known_food=known,
        text=text,
        is_optional=bool(_OPTIONAL_RE.search(text)),
    )
    parsed.written_percent = find_percent(first)

    _resolve_grams(parsed, line, override, structured=structured, first=first, weight_text=weight_text)
    if amount_with_remark and parsed.grams is not None:
        parsed.as_needed = False

    if override:
        if override.role:
            parsed.role = override.role
        if override.stage:
            parsed.stage = override.stage
            if parsed.stage == "preferment" and not parsed.preferment_kind:
                parsed.preferment_kind = kind or "preferment"
            if parsed.stage != "preferment":
                parsed.preferment_kind = None
        if override.hydration is not None:
            parsed.starter_hydration = override.hydration
        if override.stage == "dough":
            parsed.as_needed = False
    return parsed
