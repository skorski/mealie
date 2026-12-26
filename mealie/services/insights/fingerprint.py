"""Recipe fingerprints shared by the insights backend and the offline labeler.

This module only uses the standard library, so the labeler script can load it
by file path without the rest of Mealie.
"""

import hashlib
import json
from collections.abc import Iterable
from functools import cache
from pathlib import Path

VOCABULARY_FILE = Path(__file__).with_name("vocabulary.json")


def clean_line(text: str | None) -> str:
    return " ".join((text or "").split())


def ingredient_lines(texts: Iterable[str | None]) -> list[str]:
    """The non-empty ingredient lines of a recipe, in order."""
    return [line for line in (clean_line(text) for text in texts) if line]


def ingredient_text(original_text: str | None, display: str | None, note: str | None) -> str | None:
    """The text of one ingredient as the cook wrote it.

    The original text comes first: it does not change when the ingredient is parsed into a quantity,
    a unit, and a food, so the labels stay valid after parsing.
    """
    return next((text for text in (original_text, display, note) if clean_line(text)), None)


def fingerprint(name: str, lines: list[str]) -> str:
    """A short hash of what a label depends on: the recipe name and its ingredient lines."""
    payload = json.dumps([clean_line(name), lines], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


@cache
def vocabulary() -> dict:
    return json.loads(VOCABULARY_FILE.read_text(encoding="utf-8"))
