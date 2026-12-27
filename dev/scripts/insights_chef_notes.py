# /// script
# requires-python = ">=3.11"
# dependencies = ["microsoft-copilot-sdk==2.0.16", "pydantic>=2.11"]
# ///
"""Write chef's elevations and refined steps for Mealie recipes with the GitHub Copilot SDK.

For each selected recipe, the model takes the view of a Michelin-starred chef and gives:

- three elevations, one for each category: texture, sauce and flavor. Each one says what to do, why it
  makes the dish better, the extra ingredients with amounts, and the step where it fits;
- the recipe's own method, rewritten as precise steps for the Modernist layout. The ingredients and amounts
  do not change. Each ingredient line goes with the step that first uses it.

By default every recipe with at least three ingredient lines and some steps gets notes. With `--share`, the
selection is a stable share of those recipes: the ones with the lowest hash of their ID. Notes go to a local
cache, keyed by recipe ID and fingerprint (name plus ingredient lines), so a repeat run writes notes only for
new or changed recipes, and for recipes whose notes came from an older version of the prompt. With
`--upload`, notes go to `PUT /api/insights/chef-notes` (admin token) in groups of 30 as they are written,
and all cached notes are sent again at the end.

    uv run dev/scripts/insights_chef_notes.py --upload
"""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener

from pydantic import BaseModel, ConfigDict, Field, ValidationError

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("insights_fingerprint", ROOT / "mealie/services/insights/fingerprint.py")
assert _spec and _spec.loader
fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fp)

STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "mealie-insights"
CACHE = STATE / "chef_notes.jsonl"
LABELS = STATE / "labels.jsonl"
TOKEN_FILE = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "selfhost-setup/mealie.token"
DEFAULT_MODEL = "gpt-6.3-astra"
ATTEMPTS = 3
# Stored with each note, so notes from an older prompt can be found and rewritten.
PROMPT_VERSION = 2
CATEGORIES = ("texture", "sauce", "flavor")
MIN_LINES = 3
MAX_STEP_TEXT = 6000


class ExtraIngredient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(description="Lowercase ingredient name, for example 'brown butter' or 'flaky sea salt'.")
    amount: str = Field(description="Amount for the whole recipe, US first then metric: '2 tbsp (28 g)'.")


class Elevation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Literal["texture", "sauce", "flavor"]
    title: str = Field(description="Title Case, at most 8 words, for example 'Brown Butter Crumb'.")
    why: str = Field(description="One or two sentences: what it adds to this dish and why it works.")
    how: str = Field(description="Two to four short imperative sentences that a home cook can follow.")
    ingredients: list[ExtraIngredient] = Field(description="Extra ingredients, 0 to 5. Empty for a technique.")
    step: str | None = Field(description="The exact title of the refined step where the cook does this, or null.")


class ChefStep(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(description="Title Case, 2 to 5 words, for example 'Brown the Butter'.")
    text: str = Field(description="Precise imperative instructions with temperatures, times and a doneness cue.")
    ingredients: list[int] = Field(description="Indexes of the ingredient lines that this step uses first.")


class ChefNotes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    summary: str = Field(description="One sentence: the chef's view of what makes this dish good.")
    elevations: list[Elevation]
    steps: list[ChefStep]


class NotesBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipes: list[ChefNotes]


INSTRUCTIONS = """You are a chef with three Michelin stars who also teaches home cooks. For each recipe below, give
practical advice in your own voice. Do not use the name of a real chef. Reply only with the requested JSON.

1. summary: one sentence about what makes this dish good when it is done well.

2. elevations: exactly three, one for each category, in this order:
   - texture: a change to the dish's texture or a textural contrast.
   - sauce: a sauce, glaze, jus, syrup, dressing, cream or finishing liquid. For a dessert, a dessert sauce.
     For a drink, a syrup, a foam or a rim.
   - flavor: an added flavor that lifts the dish.
   Before you write an elevation, decide what this particular dish lacks or could do better. Read its
   ingredients, method, cuisine and flavor gaps (when given), and let that decide the idea. Rules:
   - Specific to this dish: an elevation that would fit almost any dish of the same kind is not good enough.
     The `why` must say what this dish lacks and how the idea fixes it.
   - Avoid reflex additions. Citrus zest, brown butter, honey, caramel, flaky salt, cardamom, espresso,
     cinnamon and toasted nuts are fine only when they are clearly the best idea for this dish; never use
     them as a default. The three elevations of one recipe must use different main ingredients.
   - Stay true to the dish's cuisine and tradition; prefer techniques and pairings from that tradition.
   - It must work in a home kitchen with normal equipment.
   - Be specific: name ingredients, amounts for the whole recipe (US first, then metric in parentheses),
     temperatures in degrees F and C, and times.
   - Do not only repeat an ingredient that the recipe already has, unless the technique changes it.
   - Pairing ideas, when given, come from flavor-pairing data for this recipe. Use one only when it suits
     the dish; you may ignore them all.
   - step: the exact title of the refined step (from your `steps`) where the cook does it, or null when it is
     made separately, for example a sauce made while the dish rests.

3. steps: the recipe's own method, rewritten as clear, precise steps in the style of Modernist Cuisine.
   - Keep the same dish, ingredients and amounts. Do not add, remove or change an ingredient or an amount.
     The elevations are separate; do not put them in the steps.
   - Use 3 to 12 steps. Each step has a short Title Case title and imperative text of one to four sentences.
   - Give oven and cooking temperatures in degrees F and C, times, pan sizes when the recipe has them, and a
     doneness cue (color, texture, internal temperature). Keep safe internal temperatures for meat, poultry,
     fish and eggs.
   - ingredients: the indexes of the ingredient lines that the step uses first. Put each ingredient line in
     exactly one step: the first step that uses it. Lines marked [heading] are section titles: leave them out.
"""

SCHEMA_NOTE = (
    "\n\nReply with a single JSON object that matches this JSON Schema. No prose, no code fences.\n"
    + json.dumps(NotesBatch.model_json_schema())
)


def say(text: str, error: bool = False) -> None:
    stream = sys.stderr if error else sys.stdout
    stream.write(text + "\n")
    stream.flush()


def mealie_token() -> str:
    token = os.getenv("MEALIE_TOKEN") or (TOKEN_FILE.read_text().strip() if TOKEN_FILE.is_file() else "")
    if not token:
        sys.exit(f"Set MEALIE_TOKEN or save a token in {TOKEN_FILE}.")
    return token


class Mealie:
    def __init__(self, base: str, token: str) -> None:
        self.base = base.rstrip("/")
        self.token = token
        self.client = build_opener(ProxyHandler({}))

    def request(self, method: str, path: str, body: object | None = None) -> object:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        with self.client.open(request, timeout=120) as response:
            return json.load(response)

    def summaries(self) -> list[dict]:
        items, page = [], 1
        while True:
            data = self.request("GET", "/api/recipes?" + urlencode({"page": page, "perPage": 500}))
            assert isinstance(data, dict)
            items += data.get("items", [])
            if page >= int(data.get("total_pages") or data.get("totalPages") or 1):
                return items
            page += 1

    def recipe(self, slug: str) -> dict:
        data = self.request("GET", f"/api/recipes/{quote(slug, safe='')}")
        assert isinstance(data, dict)
        return data

    def elevate(self, slug: str) -> dict:
        """Flavor gaps and pairing ideas from the Elevate data, or {} when they are not available."""
        try:
            data = self.request("GET", f"/api/insights/recipes/{quote(slug, safe='')}/elevate")
        except HTTPError, OSError:
            return {}
        if not isinstance(data, dict) or not data.get("available"):
            return {}
        return {
            "gaps": [b["element"] for b in data.get("balance") or [] if b.get("status") == "low"],
            "pairings": [
                s["ingredient"] + (f" (goes with {', '.join(s['partners'][:3])})" if s.get("partners") else "")
                for s in (data.get("suggestions") or [])[:6]
            ],
        }


def stable_rank(recipe_id: str) -> str:
    return hashlib.sha256(recipe_id.encode()).hexdigest()


def read_labels() -> dict[tuple[str, str], dict]:
    labels: dict[tuple[str, str], dict] = {}
    if LABELS.exists():
        for line in LABELS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                labels[(record["recipe_id"], record["fingerprint"])] = record["label"]
    return labels


def recipe_input(recipe: dict, labels: dict[tuple[str, str], dict]) -> dict:
    lines = fp.ingredient_lines(
        fp.ingredient_text(i.get("originalText"), i.get("display"), i.get("note"))
        for i in recipe.get("recipeIngredient") or []
    )
    steps = [fp.clean_line(s.get("text")) for s in recipe.get("recipeInstructions") or []]
    steps = [s for s in steps if s]
    fingerprint = fp.fingerprint(recipe.get("name") or "", lines)
    label = labels.get((recipe["id"], fingerprint))
    headings = (
        {i["index"] for i in label["ingredients"] if i.get("canonical") is None}
        if label
        else {n for n, line in enumerate(lines) if line.endswith(":")}
    )
    return {
        "id": recipe["id"],
        "slug": recipe["slug"],
        "name": recipe.get("name") or "",
        "fingerprint": fingerprint,
        "lines": lines,
        "headings": sorted(headings),
        "steps": steps,
        "yield": recipe.get("recipeYield") or "",
        "dish": f"{label['dish']} ({label['cuisine']}, {label['family']})" if label else "",
    }


def select(items: list[dict], share: float, total: int) -> list[dict]:
    """The stable share of all recipes, taken from the recipes that have enough to work with."""
    eligible = [i for i in items if len(i["lines"]) >= MIN_LINES and i["steps"]]
    eligible.sort(key=lambda i: stable_rank(i["id"]))
    return eligible[: math.ceil(total * share)]


def read_cache() -> dict[tuple[str, str], dict]:
    cached: dict[tuple[str, str], dict] = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                if record.get("prompt", 1) == PROMPT_VERSION:
                    cached[(record["recipe_id"], record["fingerprint"])] = record
    return cached


def check_notes(item: dict, notes: ChefNotes) -> str | None:
    """Return a problem with the notes, or None when they are usable."""
    categories = [e.category for e in notes.elevations]
    if categories != list(CATEGORIES):
        return f"elevations must be texture, sauce, flavor in this order (got {categories})"
    if not 1 <= len(notes.steps) <= 16:
        return f"{len(notes.steps)} steps"
    count = len(item["lines"])
    used: list[int] = [n for step in notes.steps for n in step.ingredients]
    if any(n < 0 or n >= count for n in used):
        return f"an ingredient index is outside 0-{count - 1}"
    if len(used) != len(set(used)):
        return "an ingredient line is in more than one step"
    missing = set(range(count)) - set(item["headings"]) - set(used)
    if missing:
        return f"ingredient lines {sorted(missing)} are in no step"
    for elevation in notes.elevations:
        if elevation.step is not None and elevation.step not in {s.title for s in notes.steps}:
            return f"elevation step {elevation.step!r} is not the title of a step"
        if not (elevation.title.strip() and elevation.why.strip() and elevation.how.strip()):
            return "an elevation has an empty field"
    if any(not (s.title.strip() and s.text.strip()) for s in notes.steps):
        return "a step has an empty title or text"
    if not notes.summary.strip():
        return "empty summary"
    return None


def prompt_for(batch: list[dict], problems: dict[str, str] | None = None) -> str:
    parts = [
        INSTRUCTIONS,
        f"\nWrite notes for all {len(batch)} recipes below. Reply with exactly {len(batch)} entries in `recipes`, "
        "one for each id.",
        "\nRecipes:",
    ]
    for number, item in enumerate(batch, 1):
        headings = set(item["headings"])
        lines = "\n".join(
            f"  {n}. {'[heading] ' if n in headings else ''}{line}" for n, line in enumerate(item["lines"])
        )
        steps = "\n".join(f"  {n + 1}. {text}" for n, text in enumerate(item["steps"]))[:MAX_STEP_TEXT]
        context = item.get("elevate") or {}
        gaps = ", ".join(context.get("gaps") or [])
        pairings = "; ".join(context.get("pairings") or [])
        parts.append(
            f"\nid: r{number}\nname: {item['name']}"
            + (f"\ndish: {item['dish']}" if item["dish"] else "")
            + (f"\nyield: {item['yield']}" if item["yield"] else "")
            + f"\ningredients ({len(item['lines'])} lines, indexes 0-{len(item['lines']) - 1}):\n{lines}"
            + f"\nmethod:\n{steps}"
            + (f"\nflavor gaps compared with similar dishes: {gaps}" if gaps else "")
            + (f"\npairing ideas: {pairings}" if pairings else "")
        )
        if problems and item["id"] in problems:
            parts.append(f"note: a previous answer for r{number} was rejected: {problems[item['id']]}")
    return "\n".join(parts)


def entry_problem(error: ValidationError) -> str:
    details = []
    for issue in error.errors()[:3]:
        field = ".".join(str(part) for part in issue["loc"])
        details.append(f"{field}: {issue['msg']}"[:300])
    return "; ".join(details)


async def notes_batch(
    client, model: str, batch: list[dict], problems: dict[str, str] | None = None
) -> tuple[list[tuple[dict, ChefNotes]], list[tuple[dict, str]]]:
    """Write notes for a batch. Returns the usable notes and the recipes that need another try."""
    async with await client.create_session(
        model=model,
        system_message={"mode": "replace", "content": "You are a Michelin-starred chef and teacher. Output JSON only."},
        tools={"available_tools": []},
        enable_config_discovery=False,
        working_directory=str(STATE),
    ) as session:
        reply = await session.send_and_wait(prompt_for(batch, problems) + SCHEMA_NOTE, timeout=900)
    content = getattr(reply.data, "content", "") if reply else ""
    if "{" not in content:
        raise ValueError("reply has no JSON")
    document = json.loads(content[content.index("{") : content.rindex("}") + 1])
    entries = document.get("recipes") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise ValueError("reply has no `recipes` list")
    by_id: dict[str, ChefNotes | str] = {}
    for entry in entries:
        key = str(entry.get("id", "")).strip().lower() if isinstance(entry, dict) else ""
        try:
            by_id[key] = ChefNotes.model_validate(entry)
        except ValidationError as error:
            by_id.setdefault(key, entry_problem(error))
    written, retry = [], []
    for number, item in enumerate(batch, 1):
        notes = by_id.get(f"r{number}")
        if notes is None:
            problem: str | None = "missing from reply"
        elif isinstance(notes, str):
            problem = notes
        else:
            problem = check_notes(item, notes)
        if problem:
            retry.append((item, problem))
        else:
            assert isinstance(notes, ChefNotes)
            written.append((item, notes.model_copy(update={"id": item["id"]})))
    return written, retry


def save(model: str, written: list[tuple[dict, ChefNotes]]) -> None:
    with CACHE.open("a", encoding="utf-8") as out:
        for item, notes in written:
            record = {
                "recipe_id": item["id"],
                "slug": item["slug"],
                "fingerprint": item["fingerprint"],
                "model": model,
                "prompt": PROMPT_VERSION,
                "written_at": time.time(),
                "notes": notes.model_dump(exclude={"id"}),
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")


UPLOAD_EVERY = 30


def upload_written(mealie: Mealie, model: str, written: list[tuple[dict, ChefNotes]]) -> None:
    """Send new notes to Mealie while the job runs. The final upload retries any that fail here."""
    records = [
        {
            "recipeId": item["id"],
            "fingerprint": item["fingerprint"],
            "model": model,
            **notes.model_dump(exclude={"id"}),
        }
        for item, notes in written
    ]
    try:
        result = mealie.request("PUT", "/api/insights/chef-notes", {"notes": records})
    except (HTTPError, OSError) as error:
        say(f"Upload of {len(records)} notes failed ({error}); they are sent again at the end.", error=True)
        return
    assert isinstance(result, dict)
    say(f"Uploaded {result.get('stored', 0)} notes to Mealie.")


async def write_all(
    pending: list[dict], model: str, batch_size: int, concurrency: int, mealie: Mealie | None = None
) -> int:
    """Write notes for the pending recipes. With `mealie`, fetch each batch's Elevate data and upload as it goes."""
    from copilot import CopilotClient

    os.environ.pop("COPILOT_CLI_PATH", None)
    STATE.mkdir(parents=True, exist_ok=True)
    batches = [pending[i : i + batch_size] for i in range(0, len(pending), batch_size)]
    gate = asyncio.Semaphore(concurrency)
    done = failed = 0
    started = time.monotonic()
    unsent: list[tuple[dict, ChefNotes]] = []

    async def send(force: bool = False) -> None:
        if mealie is None or not unsent or (len(unsent) < UPLOAD_EVERY and not force):
            return
        batch = unsent.copy()
        unsent.clear()
        await asyncio.to_thread(upload_written, mealie, model, batch)

    async with CopilotClient(mode="coding-agent") as client:

        async def run(batch: list[dict]) -> None:
            nonlocal done, failed
            async with gate:
                if mealie is not None:
                    contexts = await asyncio.to_thread(lambda: [mealie.elevate(i["slug"]) for i in batch])
                    for item, context in zip(batch, contexts, strict=True):
                        item["elevate"] = context
                todo = batch
                problems: dict[str, str] = {}
                for attempt in range(1, ATTEMPTS + 1):
                    try:
                        written, retry = await notes_batch(client, model, todo, problems)
                    except (ValidationError, ValueError, TimeoutError, AssertionError) as error:
                        written, retry = [], [(item, str(error)[:200]) for item in todo]
                    save(model, written)
                    unsent.extend(written)
                    done += len(written)
                    if not retry:
                        break
                    if attempt == ATTEMPTS:
                        for item, problem in retry:
                            failed += 1
                            say(f"FAILED  {item['slug']}: {problem}", error=True)
                        break
                    todo = [item for item, _ in retry]
                    problems = {item["id"]: problem for item, problem in retry}
                rate = done / max(time.monotonic() - started, 1)
                left = (len(pending) - done - failed) / rate if rate else 0
                say(f"[{done}/{len(pending)}] written · {failed} failed · ~{left / 60:.0f} min left")
                await send()

        await asyncio.gather(*(run(b) for b in batches))
        await send(force=True)
    return failed


def upload(mealie: Mealie, current: dict[str, dict], cached: dict[tuple[str, str], dict]) -> None:
    records = []
    for recipe_id, item in current.items():
        record = cached.get((recipe_id, item["fingerprint"]))
        if record:
            records.append(
                {
                    "recipeId": recipe_id,
                    "fingerprint": item["fingerprint"],
                    "model": record["model"],
                    **record["notes"],
                }
            )
    totals = {"stored": 0, "stale": 0, "unknown": 0, "invalid": 0}
    for start in range(0, len(records), 100):
        try:
            result = mealie.request("PUT", "/api/insights/chef-notes", {"notes": records[start : start + 100]})
        except HTTPError as error:
            sys.exit(f"Upload failed: HTTP {error.code}. Is the insights build of Mealie running?")
        assert isinstance(result, dict)
        for key in totals:
            totals[key] += int(result.get(key, 0))
    say(
        f"Uploaded: {totals['stored']} stored, {totals['stale']} stale, "
        f"{totals['unknown']} unknown, {totals['invalid']} invalid."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default=os.getenv("MEALIE_URL", "http://127.0.0.1:9925"))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--share", type=float, default=1.0, help="Share of all recipes to write notes for.")
    parser.add_argument("--batch-size", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--only", nargs="*", default=[], help="Write notes only for these recipe slugs.")
    parser.add_argument("--limit", type=int, default=0, help="Write notes for at most this many recipes.")
    parser.add_argument("--upload", action="store_true", help="Send cached notes to Mealie after writing.")
    parser.add_argument("--upload-only", action="store_true", help="Send cached notes without writing.")
    args = parser.parse_args()

    mealie = Mealie(args.base_url, mealie_token())
    summaries = mealie.summaries()
    total = len(summaries)
    if args.only:
        summaries = [s for s in summaries if s["slug"] in set(args.only)]
    say(f"Reading {len(summaries)} recipes from Mealie…")
    with ThreadPoolExecutor(8) as pool:
        recipes = list(pool.map(lambda s: mealie.recipe(s["slug"]), summaries))
    labels = read_labels()
    items = [recipe_input(r, labels) for r in recipes]
    chosen = items if args.only else select(items, args.share, total)
    cached = read_cache()
    pending = [item for item in chosen if (item["id"], item["fingerprint"]) not in cached]
    if args.limit:
        pending = pending[: args.limit]
    say(
        f"{len(chosen)} recipes selected ({args.share:.0%} of {total}); {len(chosen) - len(pending)} have notes; "
        f"{len(pending)} to write with {args.model}."
    )

    failed = 0
    if pending and not args.upload_only:
        live = mealie if args.upload else None
        if live is None:
            with ThreadPoolExecutor(8) as pool:
                for item, context in zip(pending, pool.map(lambda i: mealie.elevate(i["slug"]), pending), strict=True):
                    item["elevate"] = context
        failed = asyncio.run(write_all(pending, args.model, args.batch_size, args.concurrency, live))
        cached = read_cache()
    if args.upload or args.upload_only:
        upload(mealie, {item["id"]: item for item in items}, cached)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
