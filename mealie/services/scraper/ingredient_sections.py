"""Keep ingredient sections when a recipe is imported.

Mealie used to flatten all ingredient lists into one. For dough that mixes a pizza sauce's oil and
sugar into the dough. These helpers find the section each ingredient belongs to and set `title` on
the first ingredient of every section, which is how Mealie stores sections.
"""

import re
from collections.abc import Sequence
from typing import Any

from bs4 import BeautifulSoup, Tag

from mealie.schema.recipe.recipe_ingredient import RecipeIngredient

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
SOFT_HEADING_TAGS = ("strong", "b", "p", "span", "div", "dt", "th", "caption", "legend")
GENERIC_TITLES = {"ingredients", "ingredient", "ingredient list", "you will need", "what you need"}
MAX_HEADING_LENGTH = 60
LOOKBACK_LIMIT = 40

Section = tuple[str | None, str]


def _norm(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("’", "'")
    text = re.sub(r"[^\w%/.' ]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def clean_title(text: str) -> str | None:
    title = re.sub(r"\s+", " ", text).strip().strip(":").strip()
    if not title or _norm(title) in GENERIC_TITLES:
        return None
    return title


def to_ingredients(sections: Sequence[Section]) -> list[RecipeIngredient]:
    """Build Mealie ingredients. Only the first ingredient of each section carries the title."""
    out: list[RecipeIngredient] = []
    previous: str | None = None
    for title, text in sections:
        ingredient = RecipeIngredient(note=text)
        if title and title != previous:
            ingredient.title = title
        previous = title
        out.append(ingredient)
    return out


def has_sections(sections: Sequence[Section] | None) -> bool:
    return bool(sections) and len({title for title, _ in sections or []}) > 1


def from_scraper_groups(groups: Any, ingredients: Sequence[str]) -> list[Section] | None:
    """Use recipe-scrapers `ingredient_groups()` output when it splits the list into named groups."""
    try:
        group_list = list(groups or [])
    except TypeError:
        return None
    if len(group_list) < 2:
        return None
    lookup = {_norm(i): i for i in ingredients}
    out: list[Section] = []
    for group in group_list:
        title = clean_title(getattr(group, "purpose", None) or "")
        for raw in getattr(group, "ingredients", []) or []:
            out.append((title, lookup.get(_norm(raw), raw)))
    if len(out) != len(ingredients) or not has_sections(out):
        return None
    return out


def _is_soft_heading(tag: Tag) -> bool:
    if tag.name not in SOFT_HEADING_TAGS:
        return False
    if tag.find(["ul", "ol", "li", "table"]):
        return False
    text = tag.get_text(" ", strip=True)
    if not text or len(text) > MAX_HEADING_LENGTH or re.search(r"\d", text):
        return False
    if tag.name in ("p", "div", "span"):
        # a paragraph heading reads as a short phrase: bold text, or a line ending in a colon
        return text.endswith(":") or bool(tag.find(["strong", "b"])) or "heading" in " ".join(tag.get("class") or [])
    return True


def _heading_before(container: Tag, stop: set[int]) -> str | None:
    seen = 0
    for element in container.find_all_previous():
        if not isinstance(element, Tag):
            continue
        if id(element) in stop:
            return None
        seen += 1
        if seen > LOOKBACK_LIMIT:
            return None
        if element.name in HEADING_TAGS or _is_soft_heading(element):
            return element.get_text(" ", strip=True)
    return None


def from_html(html: str | BeautifulSoup | None, ingredients: Sequence[str]) -> list[Section] | None:
    """Find the heading above each ingredient list in the page. Return None when the page has one list only."""
    if not html or not ingredients:
        return None
    soup = html if isinstance(html, BeautifulSoup) else BeautifulSoup(html, "html.parser")
    items = soup.find_all("li")
    item_text = [_norm(li.get_text(" ", strip=True)) for li in items]
    used: set[int] = set()
    matched: list[Tag] = []
    for ingredient in ingredients:
        target = _norm(ingredient)
        if not target:
            return None
        index = next(
            (
                i
                for i, text in enumerate(item_text)
                if i not in used and (text == target or (target in text and len(target) >= 0.6 * len(text)))
            ),
            None,
        )
        if index is None:
            return None
        used.add(index)
        matched.append(items[index])

    containers: list[Tag] = []
    for li in matched:
        parent = li.find_parent(["ul", "ol"]) or li
        containers.append(parent)
    distinct = list(dict.fromkeys(id(c) for c in containers))
    if len(distinct) < 2:
        return None

    by_id = {id(c): c for c in containers}
    titles: dict[int, str | None] = {}
    matched_ids = {id(li) for li in matched}
    for cid in distinct:
        container = by_id[cid]
        stop = matched_ids - {id(li) for li in container.find_all("li")}
        stop |= {other for other in distinct if other != cid}
        heading = _heading_before(container, stop)
        titles[cid] = clean_title(heading) if heading else None
    out = [(titles[id(c)], text) for c, text in zip(containers, ingredients, strict=True)]
    return out if has_sections(out) else None


# ---------------------------------------------------------------- plain text paste

_INSTRUCTION_HEADERS = re.compile(
    r"^(?:instructions|directions|method|steps|preparation|procedure|how to make it)\s*:?$", re.I
)
_INGREDIENT_HEADERS = re.compile(r"^(?:ingredients|ingredient list|you will need)\s*:?$", re.I)
_STEP_NUMBER = re.compile(r"^\s*(?:step\s*)?\d+\s*[.):-]\s*", re.I)
_BULLET = re.compile(r"^\s*[-*•·▢□]\s*")


def is_text_heading(line: str, next_line: str | None) -> bool:
    from mealie.services.baking import catalog
    from mealie.services.baking.lines import section_stage

    stripped = line.strip()
    if not stripped or len(stripped) > MAX_HEADING_LENGTH or re.search(r"\d", stripped):
        return False
    if stripped.endswith(":"):
        return True
    stage, _ = section_stage(stripped)
    words = stripped.split()
    if stage in ("preferment", "finish", "not_dough") and len(words) <= 4:
        return True
    if _norm(stripped) in {"dough", "final dough", "final mix", "main dough"}:
        return True
    if "," in stripped or len(words) > 5:
        return False
    if catalog.match(stripped):
        return False
    return bool(next_line and re.search(r"\d", next_line))


def _is_name_line(line: str) -> bool:
    from mealie.services.baking.lines import section_stage

    if (
        re.search(r"\d", line)
        or line.endswith(":")
        or _INGREDIENT_HEADERS.match(line)
        or _INSTRUCTION_HEADERS.match(line)
    ):
        return False
    if _norm(line) in {"dough", "final dough", "final mix", "main dough"}:
        return False
    return section_stage(line)[0] == "dough"


def parse_plain_text(text: str) -> tuple[str | None, list[Section], list[str]]:
    """Read a pasted recipe: an optional name line, ingredient lines with headings, and optional steps."""
    lines = [_BULLET.sub("", ln).strip() for ln in text.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln]
    name: str | None = None
    if lines and _is_name_line(lines[0]):
        name = lines.pop(0)

    sections: list[Section] = []
    steps: list[str] = []
    title: str | None = None
    in_steps = False
    for i, line in enumerate(lines):
        if _INSTRUCTION_HEADERS.match(line):
            in_steps = True
            continue
        if in_steps:
            steps.append(_STEP_NUMBER.sub("", line))
            continue
        if _INGREDIENT_HEADERS.match(line):
            continue
        next_line = lines[i + 1] if i + 1 < len(lines) else None
        if is_text_heading(line, next_line):
            title = clean_title(line)
            continue
        sections.append((title, line))
    return name, sections, steps
