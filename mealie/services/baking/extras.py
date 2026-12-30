"""Sort recipe lines into dough and extras: toppings, fillings, glazes, washes, boil baths and pan grease.

Extras stay on the recipe and scale with it, but they are not part of the dough. They do not count toward
the flour, the dough weight or the baker's percentages, and a missing weight on an extra does not send the
recipe to review. The module is pure, so tests can call it directly.
"""

import re
from collections.abc import Collection, Sequence

from .lines import COUNTED_STAGES, ParsedLine, is_preferment_reference, without_side_remarks

EXTRA_KINDS = ("topping", "filling", "glaze", "wash", "boil", "greasing", "frying", "serving", "sauce", "other")
_NOT_DOUGH_KINDS = ("filling", "sauce", "serving")

_SECTION_KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("boil", re.compile(r"\b(?:boil\w*|bath|poach\w*|simmer\w*)\b", re.I)),
    ("wash", re.compile(r"\b(?:egg wash|wash|brush\w*)\b", re.I)),
    ("glaze", re.compile(r"\b(?:glaze|icing|frosting|drizzle|syrup|soak)\b", re.I)),
    ("filling", re.compile(r"\b(?:filling|streusel|swirl|spread)\b", re.I)),
    ("sauce", re.compile(r"\b(?:sauce|dip)\b", re.I)),
    ("serving", re.compile(r"\b(?:serving|to serve|assembly|assemble)\b", re.I)),
    ("greasing", re.compile(r"\b(?:for the pan|greas\w*|dusting)\b", re.I)),
    (
        "topping",
        re.compile(
            r"\b(?:topping|toppings|garnish\w*|seasoning|finish\w*|for the top|sprinkl\w*|coating|cheese)\b", re.I
        ),
    ),
)

_TEXT_KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "boil",
        re.compile(
            r"\bwater\s+bath\b|\bfor\s+(?:the\s+)?(?:water\s+)?bath\b|\bbath\b|\bfor\s+boiling\b"
            r"|\bfor\s+(?:the\s+)?(?:pot|kettle)\b|\bto\s+fill\s+(?:a|the)\b|\bpoach\w*",
            re.I,
        ),
    ),
    (
        "wash",
        re.compile(
            r"\begg\s+wash\b|\bbeaten\s+with\b|\bfor\s+(?:the\s+)?(?:wash|brush\w*)\b|\bto\s+brush\b|\bfor\s+brushing\b",
            re.I,
        ),
    ),
    ("glaze", re.compile(r"\b(?:glaze|icing|frosting|drizzle)\b|\bfor\s+pouring\b|\bpour\w*\s+over\b", re.I)),
    ("filling", re.compile(r"\bfilling\b", re.I)),
    ("frying", re.compile(r"\bfor\s+(?:deep[- ]|dry\s+)?frying\b|\bfrying\s+oil\b|\bfor\s+the\s+fryer\b", re.I)),
    ("serving", re.compile(r"\bfor\s+serving\b|\bto\s+serve\b", re.I)),
    (
        "greasing",
        re.compile(
            r"\bfor\s+(?:the\s+)?(?:bowl|pan|pans|tray|sheet|greasing|dusting|work\s+surface|kneading|shaping|rolling)\b"
            r"|\b(?:cooking|non-?stick)\s+spray\b|\b(?:for|to)\s+coat(?:ing)?\s+(?:the\s+)?(?:pan|pans|muffins|tray|sheet)\b",
            re.I,
        ),
    ),
    (
        "topping",
        re.compile(
            r"\btoppings?\b|\bfor\s+(?:the\s+)?(?:top|tops|sprinkling|garnish\w*|finishing)\b|\bto\s+(?:top|sprinkle|garnish)\b"
            r"|\beverything\s+(?:bagel\s+)?(?:seasoning|spice|mix)\b|\bflaky\s+(?:sea\s+)?salt\b|\bmaldon\b|\bpretzel\s+salt\b|\bcoarse\s+(?:sea\s+|kosher\s+)?salt\b"
            r"|\b(?:sparkling|pearl|coarse|turbinado|sanding|demerara)\s+sugar\b"
            r"|\bper\s+(?:bagel|bun|roll|pizza|loaf|pretzel)\b|\bhard[- ]boiled\b",
            re.I,
        ),
    ),
)

# food that a pizza recipe puts on the dough, not in it
_PIZZA_TOPPING_RE = re.compile(
    r"\b(?:sauce|tomato(?:es)?|mozzarella|cheese|parmesan|parmigiano|pecorino|fontina|provolone|ricotta|pepperoni"
    r"|sausage|pesto|basil|arugula|olives|mushrooms?|peppers?|pepperoncini|onions?|ham|prosciutto|salami|anchov\w*"
    r"|bacon|jalape\w*|spinach)\b",
    re.I,
)
_SEEDS_RE = re.compile(r"\b(?:seeds?|sesame|poppy\s*seeds?|poppyseeds?|nigella|everything)\b", re.I)
_CHEESE_RE = re.compile(r"\bcheese\b|\bcheddar\b|\bparmesan\b|\basiago\b|\bmozzarella\b", re.I)
_CINNAMON_RE = re.compile(r"\bcinnamon\b", re.I)
_MELTED_RE = re.compile(r"\bmelted\b", re.I)
# flavor lines so light that they do not change the formula
_NEGLIGIBLE_RE = re.compile(r"\bzest\b|\bzested\b|\bto\s+taste\b", re.I)
_AMOUNT_RE = re.compile(r"\d|[\u00bc-\u00be\u2150-\u215e]")
# a dough cannot do without these, so a line with no amount stays a question for the user
_CORE_ROLES = ("flour", "liquid", "yeast", "starter", "salt", "egg")

# a role that a second component (filling, bath, wash) repeats after the dough
_TAIL_ROLES = ("liquid", "sugar", "fat", "salt", "egg", "flour")
# the most flour a filling or streusel may hold, as a share of the dough flour
_TAIL_FLOUR_SHARE = 0.15
# a wash or glaze uses little liquid; more than this share of the flour is the dough liquid
_TAIL_LIQUID_SHARE = 0.25
# water or butter with no hint at the start of a tail, heavier than this share of the flour, is dough
_TAIL_LEAD_SHARE = 0.15


def section_kind(title: str | None) -> str | None:
    if not title:
        return None
    for kind, pattern in _SECTION_KINDS:
        if pattern.search(title):
            return kind
    return None


def text_kind(text: str) -> str | None:
    text = without_side_remarks(text)
    for kind, pattern in _TEXT_KINDS:
        if pattern.search(text):
            return kind
    return None


def _strong_hint(p: ParsedLine) -> str | None:
    """The extra kind a line has on its own when it comes after the dough. None when the line could be dough."""
    if kind := text_kind(p.text):
        return kind
    key = p.composition.key
    name = f"{p.display_name} {p.text}"
    if key == "powdered_sugar":
        return "glaze"
    if key == "cream_cheese":
        return "filling"
    if key == "baking_soda":
        return "boil"
    if key == "egg_white" or (p.role == "egg" and re.search(r"\b(?:white|yolk|beaten)\b", name, re.I)):
        return "wash"
    if key == "seeds" or _SEEDS_RE.search(name):
        return "topping"
    if _CHEESE_RE.search(name):
        return "topping"
    if _CINNAMON_RE.search(name):
        return "filling"
    return None


def _weak_hint(p: ParsedLine) -> str | None:
    if p.role == "fat" and _MELTED_RE.search(p.text):
        return "wash"
    if p.role == "egg":
        return "wash"
    return None


def _mark(p: ParsedLine, kind: str) -> None:
    p.extra_kind = kind
    if p.stage in COUNTED_STAGES:
        p.stage = "not_dough" if kind in _NOT_DOUGH_KINDS else "finish"


def _is_water(p: ParsedLine) -> bool:
    return p.composition.key == "water" or (p.role == "liquid" and "water" in p.text.lower())


def _tail_kinds(tail: Sequence[ParsedLine], flour_g: float) -> list[str]:
    """Give each tail line a kind. A line with no hint of its own takes the kind of the line before it."""
    hints: list[str | None] = [_strong_hint(p) or _weak_hint(p) for p in tail]
    if tail and _is_water(tail[0]) and (tail[0].grams or 0) > flour_g:
        hints[0] = hints[0] or "boil"
    kinds: list[str] = []
    for i, hint in enumerate(hints):
        if hint is None:
            hint = kinds[-1] if kinds else next((h for h in hints[i + 1 :] if h), "other")
        kinds.append(hint)
    return kinds


def _accept_tail(tail: Sequence[ParsedLine], repeats: int, flour_g: float) -> bool:
    for p in tail:
        if p.role in ("yeast", "starter") and not p.as_needed:
            return False
        if p.role == "flour" and (p.grams is None or p.grams > flour_g * _TAIL_FLOUR_SHARE):
            return False
    first = tail[0]
    bath = _is_water(first) and (first.grams or 0) > flour_g
    for p in tail[1:] if bath else tail:
        if p.role == "liquid" and (p.grams or 0) > flour_g * _TAIL_LIQUID_SHARE and not text_kind(p.text):
            return False
    return bath or repeats >= 2 or any(_strong_hint(p) for p in tail)


def _dough_lead(lines: Sequence[ParsedLine], start: int, flour_g: float) -> int:
    """Count the lines at the start of a tail that are late dough lines, such as brioche butter after the eggs.

    Such a line is heavy water, milk or fat with no hint, and the dough above it has no water, milk or fat line
    of that role. A second butter is the filling butter. Dry milk does not count as a liquid here.
    """
    limit = flour_g * _TAIL_LEAD_SHARE
    n = 0
    for p in lines[start:-1]:
        heavy = p.role in ("liquid", "fat") and (p.grams or 0) > limit
        bath = _is_water(p) and (p.grams or 0) > flour_g
        if not heavy or bath or _strong_hint(p) or _weak_hint(p):
            break
        if any(q.role == p.role and (q.role == "fat" or q.composition.is_listed_liquid) for q in lines[: start + n]):
            break
        n += 1
    return n


def _tail_start(lines: Sequence[ParsedLine]) -> tuple[int, float] | None:
    """Find where a second component starts in a list without sections.

    The dough comes first. A role that comes back after the main flour (sugar again, butter again, water
    again) starts a filling, a bath or a wash, if the lines from there on hold no real dough.
    """
    flours = [p for p in lines if p.role == "flour" and p.grams]
    if not flours:
        return None
    main = max(flours, key=lambda p: p.grams or 0)
    flour_g = sum(p.grams or 0 for p in flours)

    seen: set[str] = set()
    previous: str | None = None
    for i, p in enumerate(lines):
        if is_preferment_reference(p.text):
            # the final dough repeats the roles of the preferment
            seen.clear()
            previous = None
            continue
        repeated = p.role in _TAIL_ROLES and p.role in seen and p.role != previous
        if repeated and p.position > main.position:
            tail = lines[i:]
            before = set(seen)
            repeats = sum(1 for q in tail if q.role in _TAIL_ROLES and q.role in before)
            if _accept_tail(tail, repeats, flour_g):
                return i + _dough_lead(lines, i, flour_g), flour_g
        seen.add(p.role)
        previous = p.role
    return None


def mark_extras(parsed: Sequence[ParsedLine], *, is_pizza: bool = False, locked: Collection[str] = ()) -> None:
    """Set `extra_kind` on every line that is not dough and move it out of the counted stages.

    `locked` holds the reference ids of lines whose stage the user set. They stay as the user left them.
    """
    free = [p for p in parsed if not (p.reference_id and p.reference_id in locked)]
    free_ids = {id(p) for p in free}

    # lines that a section or the parser already put outside the dough get a kind for display
    for p in free:
        if p.stage in COUNTED_STAGES:
            continue
        p.extra_kind = section_kind(p.section) or text_kind(p.text) or ("topping" if p.stage == "finish" else "other")

    candidates = [p for p in free if p.stage in ("dough", "inclusion")]
    for p in candidates:
        if kind := text_kind(p.text):
            _mark(p, kind)
        elif is_pizza and not p.is_known_food and _PIZZA_TOPPING_RE.search(p.text or p.display_name):
            _mark(p, "sauce" if re.search(r"\bsauce\b", p.text, re.I) else "topping")

    counted = [p for p in parsed if p.stage in COUNTED_STAGES]
    flour_g = sum(p.grams or 0 for p in counted if p.role == "flour")
    if flour_g > 0:
        waters = [p for p in counted if _is_water(p) and p.grams]
        for p in counted:
            if id(p) not in free_ids:
                continue
            if p.role == "fat" and (p.grams or 0) > flour_g:
                _mark(p, "frying")
            elif len(waters) > 1 and _is_water(p) and (p.grams or 0) > flour_g:
                _mark(p, "boil")

    if not any(p.section for p in parsed):
        lines = [p for p in parsed if p.stage in COUNTED_STAGES]
        if found := _tail_start(lines):
            start, tail_flour_g = found
            tail = [p for p in lines[start:] if id(p) in free_ids]
            for p, kind in zip(tail, _tail_kinds(tail, tail_flour_g), strict=True):
                _mark(p, kind)

    _mark_unweighed([p for p in free if id(p) in free_ids])


def _mark_unweighed(lines: Sequence[ParsedLine]) -> None:
    """Lines with no amount at all ("Sesame seeds", "Olive oil") are used as needed, not weighed into the dough.

    After the main flour, a line with a clear purpose becomes an extra. Other minor lines become "as needed".
    Core dough lines (flour, water, yeast, salt) with no amount stay as they are and send the recipe to review.
    """
    weighed_flours = [p for p in lines if p.role == "flour" and p.grams and p.stage in COUNTED_STAGES]
    main_position = max(weighed_flours, key=lambda p: p.grams or 0).position if weighed_flours else None
    for p in lines:
        if not p.needs_attention:
            continue
        if _NEGLIGIBLE_RE.search(p.text):
            p.as_needed = True
            continue
        if _AMOUNT_RE.search(p.text):
            continue
        hint = _strong_hint(p)
        if hint and main_position is not None and p.position > main_position:
            _mark(p, hint)
        elif p.role not in _CORE_ROLES:
            p.as_needed = True
