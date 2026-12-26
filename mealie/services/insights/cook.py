"""Cook mode for a blend: steps with the blended quantities.

The steps come from one "lead" version: the version that best matches the
cook's choices and the combined recipe. When the group has an AI provider,
the steps can instead be written by AI from several versions, for exactly the
blended ingredients. Each step lists the blended ingredients it mentions, its
timers, and its oven temperatures.
"""

import re
from dataclasses import dataclass, field

from mealie.services.insights.blend import BlendResult, amounts_for

DURATION = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?|an?|one|two|three|four|five|ten|fifteen|twenty|thirty)"
    r"(?:\s*(?:-|–|to|or)\s*(\d+(?:\.\d+)?))?\s*"
    r"(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b",
    re.IGNORECASE,
)
TEMPERATURE = re.compile(r"(\d{2,3})\s*°?\s*(?:degrees\s*)?([FC])\b")
WORD_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15,
                "twenty": 20, "thirty": 30}  # fmt: skip
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600}


@dataclass
class CookTimer:
    label: str
    seconds: int


@dataclass
class CookStep:
    title: str
    text: str
    ingredients: list[str] = field(default_factory=list)
    timers: list[CookTimer] = field(default_factory=list)
    temperatures: list[str] = field(default_factory=list)


def _number(text: str) -> float:
    word = text.lower()
    return float(WORD_NUMBERS[word]) if word in WORD_NUMBERS else float(text)


def timers_in(text: str) -> list[CookTimer]:
    """Durations in a step. A range such as "8 to 10 minutes" gives one timer for the low end."""
    found: list[CookTimer] = []
    for match in DURATION.finditer(text):
        seconds = int(_number(match.group(1)) * UNIT_SECONDS[match.group(3).lower()[0]])
        if 0 < seconds <= 48 * 3600:
            found.append(CookTimer(label=match.group(0).strip(), seconds=seconds))
    return found


def temperatures_in(text: str) -> list[str]:
    return [f"{value}°{scale.upper()}" for value, scale in TEMPERATURE.findall(text)]


def _forms(name: str) -> list[str]:
    words = name.split()
    forms = {name, name + "s", name + "es"}
    if len(words) > 1:
        forms.add(words[-1])
        forms.add(words[-1] + "s")
    if name.endswith("y"):
        forms.add(name[:-1] + "ies")
    return sorted(forms, key=len, reverse=True)


def mentions(text: str, names: list[str]) -> list[str]:
    """Names of ingredients mentioned in a step, in the order of the ingredient list.

    Longer names match first, and their words are then hidden, so "sugar" in "brown sugar" counts only for
    brown sugar, but "the brown sugar and the sugar" mentions both.
    """
    remaining = text.lower()
    hits = set()
    for name in sorted(names, key=len, reverse=True):
        for form in _forms(name):
            pattern = re.compile(rf"\b{re.escape(form)}\b")
            if pattern.search(remaining):
                hits.add(name)
                remaining = pattern.sub(lambda m: " " * len(m.group(0)), remaining)
                break
    return [name for name in names if name in hits]


def lead_version(result: BlendResult) -> str | None:
    """The version to cook from: it counts most for the choices, then it shares most combined ingredients."""
    combined = {s.canonical for s in result.ingredients if s.in_combined}
    best: tuple[float, float, str] | None = None
    for recipe in result.recipes:
        if recipe.recipe_id not in result.included:
            continue
        names = set(amounts_for(recipe).lines)
        union = combined | names
        overlap = len(combined & names) / len(union) if union else 0.0
        key = (result.weights.get(recipe.recipe_id, 1.0), overlap, recipe.recipe_id)
        if best is None or key[:2] > best[:2]:
            best = key
    return best[2] if best else None


def build_steps(raw_steps: list[tuple[str, str]], names: list[str]) -> list[CookStep]:
    steps = []
    for title, text in raw_steps:
        clean = " ".join(text.split())
        if not clean:
            continue
        steps.append(
            CookStep(
                title=title.strip(),
                text=clean,
                ingredients=mentions(clean, names),
                timers=timers_in(clean),
                temperatures=temperatures_in(clean),
            )
        )
    return steps


def adaptation_notes(result: BlendResult, lead_id: str | None) -> list[str]:
    """Differences between the lead version and the blend that the cook must know about."""
    if lead_id is None:
        return []
    lead = next(r for r in result.recipes if r.recipe_id == lead_id)
    names = set(amounts_for(lead).lines)
    combined = {s.canonical for s in result.ingredients if s.in_combined}
    notes = []
    extra = sorted(names - combined)
    missing = sorted(combined - names)
    if extra:
        notes.append("leave-out:" + ", ".join(extra))
    if missing:
        notes.append("add:" + ", ".join(missing))
    return notes
