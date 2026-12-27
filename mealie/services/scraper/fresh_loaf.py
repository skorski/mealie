"""Read a bread formula from one The Fresh Loaf forum post.

The site is a forum with no recipe markup. The reader keeps to the main post and never reads the
comments. It accepts only lines that pair a weight or a percentage with an ingredient, and it needs
flour plus at least two more. It never fills gaps by guessing.
"""

import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup, NavigableString, Tag

from mealie.schema.recipe.recipe import RecipeDraft, RecipeStep
from mealie.services.baking import catalog
from mealie.services.baking.lines import find_percent, find_weight
from mealie.services.scraper import ingredient_sections

DOMAINS = ("thefreshloaf.com",)
NO_FORMULA_MESSAGE = "No formula found in this post"

_BODY_SELECTORS = (
    ".node .field-name-body",
    ".node-content .field-name-body",
    "article .field-name-body",
    ".field--name-body",
    ".node .content",
    "article .content",
    "article",
    "main",
)
_COMMENT_RE = re.compile(r"comment", re.I)
MIN_OTHER_INGREDIENTS = 2
MAX_STEPS = 40


class NoFormulaFoundError(ValueError):
    pass


def is_fresh_loaf(url: str | None) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in DOMAINS)


def _strip_comments(soup: BeautifulSoup) -> None:
    for element in soup.find_all(True):
        if not isinstance(element, Tag) or element.attrs is None:
            continue
        ident = " ".join([element.get("id") or "", *(element.get("class") or [])])
        if _COMMENT_RE.search(ident):
            element.decompose()


def _main_post(soup: BeautifulSoup) -> Tag | None:
    for selector in _BODY_SELECTORS:
        found = soup.select_one(selector)
        if found and found.get_text(strip=True):
            return found
    return soup.body


def _flatten_tables(body: Tag) -> None:
    for table in body.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            rows.append(" ".join(c for c in cells if c))
        table.replace_with(NavigableString("\n" + "\n".join(rows) + "\n"))


def is_formula_line(line: str) -> bool:
    if not (find_weight(line) or find_percent(line) is not None):
        return False
    return catalog.match(line) is not None


def _meta(soup: BeautifulSoup, *names: str) -> str | None:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return str(tag["content"]).strip()
    return None


def read_post(html: str, url: str) -> RecipeDraft:
    """Return a recipe draft for the post, or raise NoFormulaFoundError."""
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("h1")
    name = (title_tag.get_text(" ", strip=True) if title_tag else None) or _meta(soup, "og:title")
    if not name and soup.title:
        name = soup.title.get_text(strip=True).split("|")[0].strip()
    author = None
    author_tag = soup.select_one(".node .username, .submitted .username, .node .submitted a, [rel=author]")
    if author_tag:
        author = author_tag.get_text(" ", strip=True)
    author = author or _meta(soup, "author", "article:author")
    image = _meta(soup, "og:image")

    _strip_comments(soup)
    body = _main_post(soup)
    if body is None:
        raise NoFormulaFoundError(NO_FORMULA_MESSAGE)
    if not image and (img := body.find("img")) and img.get("src"):
        image = str(img["src"])
    _flatten_tables(body)
    for br in body.find_all("br"):
        br.replace_with(NavigableString("\n"))
    text_lines = [ln.strip() for ln in body.get_text("\n").split("\n")]
    text_lines = [re.sub(r"\s+", " ", ln) for ln in text_lines if ln.strip()]

    sections: list[ingredient_sections.Section] = []
    steps: list[str] = []
    title: str | None = None
    formula_started = False
    for i, line in enumerate(text_lines):
        next_line = text_lines[i + 1] if i + 1 < len(text_lines) else None
        if is_formula_line(line):
            formula_started = True
            sections.append((title, line))
            continue
        if ingredient_sections.is_text_heading(line, next_line) and next_line and is_formula_line(next_line):
            title = ingredient_sections.clean_title(line)
            continue
        if formula_started and len(line) > 40 and len(steps) < MAX_STEPS:
            steps.append(line)

    flour = [t for _, t in sections if (m := catalog.match(t)) and m.composition.role in ("flour", "starter")]
    others = [t for _, t in sections if (m := catalog.match(t)) and m.composition.role not in ("flour",)]
    if not flour or len(others) < MIN_OTHER_INGREDIENTS:
        raise NoFormulaFoundError(NO_FORMULA_MESSAGE)

    description = f"Formula from a post by {author} on The Fresh Loaf." if author else "Formula from The Fresh Loaf."
    return RecipeDraft(
        name=name or "Fresh Loaf Formula",
        description=description,
        image=image,
        org_url=url,
        recipe_yield="1",
        recipe_ingredient=ingredient_sections.to_ingredients(sections),
        recipe_instructions=[RecipeStep(text=s) for s in steps],
    )
