import json
from pathlib import Path

from mealie.services.baking import formula
from mealie.services.baking.lines import LineInput, parse_line, section_stage

DATA = Path(__file__).parents[3] / "data" / "baking"


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def library_lines(key: str, flour_g: float = 500.0) -> list[tuple[str | None, str]]:
    """Return (section, text) pairs for one test-library bread, written as a plain recipe at the given flour weight.

    Preferment amounts are part of the totals, so the final dough gets the total minus the preferment.
    """
    lib = load("test-library.json")
    bread = lib["breads"][key]
    names = lib["ingredientNames"]
    flours = bread.get("flours", {"bread": 100})
    pre = bread.get("preferment")
    pre_lines = pre["lines"] if pre else {}
    out: list[tuple[str | None, str]] = []
    if pre:
        for item, pct in pre_lines.items():
            out.append((pre["name"], f"{flour_g * pct / 100:.4f}g {names[item]}"))
    dough_section = "Final Dough" if pre else None
    for flour, pct in flours.items():
        remaining = pct - (pre_lines.get("flour", 0) if flour == "bread" else 0)
        out.append((dough_section, f"{flour_g * remaining / 100:.4f}g {names[flour]}"))
    for item, pct in bread["lines"].items():
        remaining = pct - pre_lines.get(item, 0) - (pre_lines.get("yeast", 0) if item == "instant_yeast" else 0)
        if remaining > 1e-9:
            out.append((dough_section, f"{flour_g * remaining / 100:.4f}g {names[item]}"))
    if fin := bread.get("finish"):
        for item, pct in fin["lines"].items():
            out.append((fin["name"], f"{flour_g * pct / 100:.4f}g {names[item]}"))
    return out


def derive_text(pairs: list[tuple[str | None, str]]) -> formula.FormulaResult:
    parsed = []
    section = None
    for i, (title, text) in enumerate(pairs):
        section = title or section
        parsed.append(
            parse_line(LineInput(position=i, note=text, section=section), section_stage_kind=section_stage(section))
        )
    return formula.compute(formula.from_parsed(parsed))
