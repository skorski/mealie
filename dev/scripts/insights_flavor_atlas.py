# /// script
# requires-python = ">=3.11"
# dependencies = ["microsoft-copilot-sdk==2.0.16", "pydantic>=2.11"]
# ///
"""Build the flavor atlas for the insights features with the GitHub Copilot SDK.

For each canonical ingredient in the recipe labels, the model gives its tastes,
richness, aromas, textures, how to use it as an accent, its peak season, how
long it keeps, and its classic partners. Elevate uses the atlas to find what a
recipe lacks (acid, crunch, heat, ...) and the week planner uses it to reuse
perishable ingredients and to favor what is in season.

Ingredients come from the label cache of insights_label_recipes.py. Answers are
cached in ~/.local/state/mealie-insights/atlas.jsonl, so a second run only asks
about new ingredients. The result goes to
mealie/services/insights/data/flavor_atlas.json.

    uv run dev/scripts/insights_flavor_atlas.py
"""

import argparse
import asyncio
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "mealie-insights"
LABELS = STATE / "labels.jsonl"
CACHE = STATE / "atlas.jsonl"
OUTPUT = ROOT / "mealie/services/insights/data/flavor_atlas.json"
DEFAULT_MODEL = "claude-sonnet-5.5"
ATTEMPTS = 3

CATEGORIES = (
    "vegetable", "fruit", "herb", "spice", "aromatic", "dairy", "cheese", "meat", "poultry", "seafood", "egg",
    "grain", "legume", "nut-seed", "fat-oil", "sweetener", "condiment", "acid", "alcohol", "baking", "beverage",
    "other",
)  # fmt: skip
AROMAS = (
    "citrus", "herbal", "floral", "fruity", "earthy", "nutty", "roasted", "smoky", "warm-spice", "pungent",
    "allium", "briny", "fermented", "green", "creamy", "caramel", "chocolate-coffee", "piney", "neutral",
)  # fmt: skip
TEXTURES = (
    "crunchy", "crispy", "creamy", "chewy", "juicy", "tender", "silky", "flaky", "crumbly", "sticky", "airy",
    "liquid", "none",
)  # fmt: skip

Category = Literal[CATEGORIES]  # type: ignore[valid-type]
Aroma = Literal[AROMAS]  # type: ignore[valid-type]
Texture = Literal[TEXTURES]  # type: ignore[valid-type]
Level = Annotated[int, Field(ge=0, le=3)]


class Taste(BaseModel):
    model_config = ConfigDict(extra="forbid")
    salty: Level
    sweet: Level
    sour: Level
    bitter: Level
    umami: Level
    heat: Level


class AtlasEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    generic: str = Field(description="Plainest common name, e.g. 'miso' for 'white miso paste'.")
    category: Category
    taste: Taste
    richness: int = Field(ge=0, le=3, description="Fat and body: 0 lean, 3 very rich.")
    aromas: list[Aroma] = Field(max_length=3)
    textures: list[Texture] = Field(max_length=2)
    finishing: bool = Field(description="Works as a last-minute accent on a finished dish.")
    accent_tip: str = Field(max_length=160)
    accent_amount: str = Field(max_length=40)
    season: list[int] = Field(description="Peak months 1-12 (northern hemisphere); [] if year-round.")
    shelf_life_days: int = Field(ge=1, le=3650)
    pantry: bool = Field(description="A staple most kitchens keep stocked (salt, oil, flour, dried spices).")
    affinities: list[str] = Field(max_length=6)


PROMPT = """You are a chef and food scientist. Describe each ingredient below for a flavor atlas.

For each ingredient give:
- generic: the plainest common name of the ingredient (lowercase, singular).
- category: one of {categories}.
- taste: how strongly it brings salty, sweet, sour, bitter, umami, and heat, each 0 (none) to 3 (dominant).
- richness: fat and body, 0 (lean) to 3 (very rich).
- aromas: up to 3 of {aromas}.
- textures: up to 2 of {textures}; the texture it gives to a dish.
- finishing: true if it can go on a finished dish as a last accent (zest, flaky salt, herbs, toasted nuts, chili oil).
- accent_tip: ONE short sentence in your own words: a specific, non-obvious way a home cook can use it
  to lift a dish.
- accent_amount: a typical accent amount for 4 servings, for example "1 tbsp", "zest of 1 lemon", "2 sprigs".
- season: the months (1-12) when it is at its peak in the northern hemisphere; [] for pantry items and
  year-round produce.
- shelf_life_days: how many days it keeps after purchase, stored normally (fresh herbs about 5, dried spices about 365).
- pantry: true for staples that most kitchens keep stocked.
- affinities: up to 6 classic partner ingredients (generic names).

Reply with JSON only: {{"ingredients": [{{"id": "i1", ...}}, ...]}} with exactly {count} entries, one per id.

{items}"""


def say(text: str, error: bool = False) -> None:
    (sys.stderr if error else sys.stdout).write(text + "\n")
    (sys.stderr if error else sys.stdout).flush()


def corpus_ingredients(minimum: int) -> list[str]:
    if not LABELS.is_file():
        sys.exit(f"No label cache at {LABELS}; run insights_label_recipes.py first.")
    counts: Counter[str] = Counter()
    for line in LABELS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        label = json.loads(line)["label"]
        counts.update({i["canonical"].strip().lower() for i in label["ingredients"] if i.get("canonical")})
    return sorted(name for name, count in counts.items() if count >= minimum and name)


def cached() -> dict[str, dict]:
    if not CACHE.is_file():
        return {}
    entries = {}
    for line in CACHE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            entries[record["name"]] = record["entry"]
    return entries


def check(entry: AtlasEntry) -> str | None:
    if any(not 1 <= month <= 12 for month in entry.season) or len(set(entry.season)) != len(entry.season):
        return "season must list distinct months 1-12"
    if not entry.accent_tip.strip() or not entry.accent_amount.strip() or not entry.generic.strip():
        return "generic, accent_tip, and accent_amount must not be empty"
    return None


async def ask(client, model: str, names: list[str], problems: dict[str, str]) -> tuple[dict[str, dict], list[str]]:
    lines = []
    for number, name in enumerate(names, 1):
        note = f"  (previous answer was invalid: {problems[name]})" if name in problems else ""
        lines.append(f"i{number}: {name}{note}")
    prompt = PROMPT.format(
        categories=", ".join(CATEGORIES),
        aromas=", ".join(AROMAS),
        textures=", ".join(TEXTURES),
        count=len(names),
        items="\n".join(lines),
    )
    async with await client.create_session(
        model=model,
        system_message={"mode": "replace", "content": "You are a precise culinary data writer. Output JSON only."},
        tools={"available_tools": []},
        enable_config_discovery=False,
        working_directory=str(STATE),
    ) as session:
        reply = await session.send_and_wait(prompt, timeout=900)
    content = getattr(reply.data, "content", "") if reply else ""
    if "{" not in content:
        raise ValueError("reply has no JSON")
    document = json.loads(content[content.index("{") : content.rindex("}") + 1])
    entries = document.get("ingredients") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise ValueError("reply has no `ingredients` list")
    by_id: dict[str, AtlasEntry | str] = {}
    for raw in entries:
        key = str(raw.get("id", "")).strip().lower() if isinstance(raw, dict) else ""
        try:
            by_id[key] = AtlasEntry.model_validate(raw)
        except ValidationError as error:
            by_id.setdefault(key, "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()[:3]))
    good: dict[str, dict] = {}
    retry: list[str] = []
    for number, name in enumerate(names, 1):
        entry = by_id.get(f"i{number}")
        problem = "missing from reply" if entry is None else entry if isinstance(entry, str) else check(entry)
        if problem:
            problems[name] = problem
            retry.append(name)
        else:
            assert isinstance(entry, AtlasEntry)
            data = entry.model_dump(exclude={"id"})
            data["generic"] = data["generic"].strip().lower()
            data["affinities"] = sorted({a.strip().lower() for a in data["affinities"] if a.strip()})
            data["season"] = sorted(data["season"])
            good[name] = data
    return good, retry


async def build(pending: list[str], model: str, batch_size: int, concurrency: int) -> int:
    from copilot import CopilotClient

    os.environ.pop("COPILOT_CLI_PATH", None)
    STATE.mkdir(parents=True, exist_ok=True)
    batches = [pending[i : i + batch_size] for i in range(0, len(pending), batch_size)]
    gate = asyncio.Semaphore(concurrency)
    done = failed = 0

    async with CopilotClient(mode="coding-agent") as client:

        async def run(batch: list[str]) -> None:
            nonlocal done, failed
            async with gate:
                todo, problems = batch, {}
                for attempt in range(1, ATTEMPTS + 1):
                    try:
                        good, todo = await ask(client, model, todo, problems)
                    except (ValueError, TimeoutError) as error:
                        good = {}
                        problems.update({name: str(error)[:160] for name in todo})
                    with CACHE.open("a", encoding="utf-8") as out:
                        for name, entry in good.items():
                            out.write(json.dumps({"name": name, "model": model, "entry": entry}) + "\n")
                    done += len(good)
                    if not todo:
                        break
                    if attempt == ATTEMPTS:
                        failed += len(todo)
                        for name in todo:
                            say(f"FAILED  {name}: {problems.get(name)}", error=True)
                say(f"[{done}/{len(pending)}] described · {failed} failed")

        await asyncio.gather(*(run(batch) for batch in batches))
    return failed


def write_output(names: list[str]) -> int:
    entries = cached()
    atlas = {name: entries[name] for name in names if name in entries}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "version": 1,
        "generated": time.strftime("%Y-%m-%d"),
        "note": "Generated with the GitHub Copilot SDK by dev/scripts/insights_flavor_atlas.py.",
        "ingredients": atlas,
    }
    OUTPUT.write_text(json.dumps(document, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    return len(atlas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--min-recipes", type=int, default=2, help="Describe ingredients used by this many recipes.")
    parser.add_argument("--batch-size", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()

    names = corpus_ingredients(args.min_recipes)
    known = cached()
    pending = [name for name in names if name not in known]
    say(f"{len(names)} ingredients; {len(names) - len(pending)} cached; {len(pending)} to describe with {args.model}.")
    failed = asyncio.run(build(pending, args.model, args.batch_size, args.concurrency)) if pending else 0
    written = write_output(names)
    say(f"Wrote {written} ingredients to {OUTPUT.relative_to(ROOT)}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
