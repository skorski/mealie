# /// script
# requires-python = ">=3.11"
# dependencies = ["microsoft-copilot-sdk==2.0.16", "pydantic>=2.11"]
# ///
"""Label Mealie recipes for the insights features with the GitHub Copilot SDK.

For each recipe, the model gives the canonical dish, the course family and
kind, the cuisine, the main ingredient, and for each ingredient line a
canonical name, an estimated weight in grams, and a role. The insights
backend uses these labels for recipe blends (bakers' percentages) and for
the Discover preference model.

Labels go to a local cache, keyed by recipe ID and fingerprint (name plus
ingredient lines), so each run only labels new or changed recipes. With
`--upload`, the cached labels go to `PUT /api/insights/labels` (admin token).

    uv run dev/scripts/insights_label_recipes.py --upload
"""

import argparse
import asyncio
import importlib.util
import json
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

VOCAB = fp.vocabulary()
FAMILIES = VOCAB["families"]
STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "mealie-insights"
CACHE = STATE / "labels.jsonl"
TOKEN_FILE = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "selfhost-setup/mealie.token"
DEFAULT_MODEL = "claude-sonnet-5.5"
ATTEMPTS = 3

Family = Literal[tuple(FAMILIES)]  # type: ignore[valid-type]
Kind = Literal[tuple(sorted({k for kinds in FAMILIES.values() for k in kinds}))]  # type: ignore[valid-type]
Cuisine = Literal[tuple(VOCAB["cuisines"])]  # type: ignore[valid-type]
MainIngredient = Literal[tuple(VOCAB["main_ingredients"])]  # type: ignore[valid-type]
Role = Literal[tuple(VOCAB["roles"])]  # type: ignore[valid-type]


class IngredientLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: int = Field(description="Index of the ingredient line, starting at 0.")
    canonical: str | None = Field(
        description="Generic lowercase singular name, or null for a section heading or a non-ingredient line."
    )
    grams: float | None = Field(description="Estimated total weight in grams, or null when no amount is given.")
    optional: bool
    role: Role


class RecipeLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    dish: str = Field(description="Canonical base dish, lowercase singular English.")
    variant: str = Field(description="Short flavor or style variation of the dish, or an empty string.")
    family: Family
    kind: Kind
    cuisine: Cuisine
    main_ingredient: MainIngredient
    vegetarian: bool
    ingredients: list[IngredientLabel]


class LabelBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipes: list[RecipeLabel]


INSTRUCTIONS = f"""You label recipes for a recipe database. Reply only with the requested JSON.

For each recipe:
- dish: the canonical base dish in lowercase singular English. Different versions of the same dish
  must get exactly the same string. Drop words such as best, easy, classic, authentic, homemade,
  perfect, grandma's, and site or author names. When a version is still the same dish with a
  different flavor, put the flavor in `variant` and keep the base dish. Examples:
  "Chocolate Pizzelle" -> dish "pizzelle", variant "chocolate";
  "Nonna's Pizzelle" -> dish "pizzelle", variant "";
  "Spaghetti Bolognese", "Ragu alla Bolognese", "Bolognese Sauce" -> dish "bolognese";
  "Lentil Bolognese" -> dish "bolognese", variant "lentil";
  "Pizzelle Cannoli" -> dish "cannoli", variant "pizzelle shell";
  "Lasagna Bolognese" -> dish "lasagna", variant "bolognese".
- family and kind: kind must be one of the kinds listed for the family:
  {json.dumps(FAMILIES)}
- cuisine and main_ingredient: pick the closest value; use "other" only when nothing fits.
- vegetarian: true when the recipe has no meat, poultry, fish, or shellfish.
- ingredients: one entry for each numbered line, in order, with the same index.
  canonical: the most generic name that a cook treats as interchangeable, lowercase and singular:
  "all-purpose flour", "unbleached flour" -> "flour"; "large eggs" -> "egg"; "granulated sugar" -> "sugar";
  "unsalted butter" -> "butter"; "pure vanilla extract" -> "vanilla extract"; "kosher salt" -> "salt".
  Keep different ingredients apart: "brown sugar", "bread flour", "egg yolk", "anise seed", "anise extract".
  Use null for a section heading ("For the filling:") or a line that is not an ingredient.
  grams: the total weight for the whole line. Use a weight written in the line when there is one.
  Otherwise convert with these US values: 1 cup flour 120 g, 1 cup sugar 200 g, 1 cup packed brown sugar
  213 g, 1 cup powdered sugar 120 g, 1 cup butter 227 g (1 stick 113 g), 1 cup milk or water 240 g,
  1 cup oil 218 g, 1 cup honey 340 g, 1 cup cocoa 85 g, 1 large egg 50 g, 1 egg yolk 18 g, 1 egg white 30 g,
  1 tsp table salt 6 g, 1 tsp kosher salt 3 g, 1 tsp baking powder 4 g, 1 tsp baking soda 5 g,
  1 tsp extract 4 g, 1 tbsp = 3 tsp, 1 cup = 16 tbsp. For counted produce use typical weights
  (medium onion 150 g, garlic clove 5 g, carrot 60 g, celery rib 40 g). For a range, use the midpoint.
  Use null when the line has no amount ("salt to taste", "oil for frying").
  optional: true for "optional", "to taste", "for serving", "for garnish", and similar.
"""


SCHEMA_NOTE = (
    "\n\nReply with a single JSON object that matches this JSON Schema. No prose, no code fences.\n"
    + json.dumps(LabelBatch.model_json_schema())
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


def recipe_input(recipe: dict) -> dict:
    lines = fp.ingredient_lines(
        fp.ingredient_text(i.get("originalText"), i.get("display"), i.get("note"))
        for i in recipe.get("recipeIngredient") or []
    )
    steps = " ".join(fp.clean_line(s.get("text")) for s in recipe.get("recipeInstructions") or [])
    return {
        "id": recipe["id"],
        "slug": recipe["slug"],
        "name": recipe.get("name") or "",
        "fingerprint": fp.fingerprint(recipe.get("name") or "", lines),
        "lines": lines,
        "categories": [c["name"] for c in recipe.get("recipeCategory") or []],
        "tags": [t["name"] for t in recipe.get("tags") or []][:8],
        "steps": steps[:400],
    }


def read_cache() -> dict[tuple[str, str], dict]:
    cached: dict[tuple[str, str], dict] = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                cached[(record["recipe_id"], record["fingerprint"])] = record
    return cached


def check_label(item: dict, label: RecipeLabel) -> str | None:
    """Return a problem with the label, or None when it is usable."""
    if label.kind not in FAMILIES[label.family]:
        allowed = ", ".join(FAMILIES[label.family])
        return f"kind {label.kind!r} is not in family {label.family!r} (allowed: {allowed})"
    if sorted(i.index for i in label.ingredients) != list(range(len(item["lines"]))):
        return "ingredient indexes do not match the lines"
    if not label.dish.strip():
        return "empty dish"
    return None


def prompt_for(batch: list[dict], problems: dict[str, str] | None = None) -> str:
    parts = [
        INSTRUCTIONS,
        f"\nLabel all {len(batch)} recipes below. Reply with exactly {len(batch)} entries in `recipes`, "
        "one for each id. Each recipe must have one `ingredients` entry for each numbered line.",
        "\nRecipes:",
    ]
    for number, item in enumerate(batch, 1):
        lines = "\n".join(f"  {n}. {line}" for n, line in enumerate(item["lines"]))
        parts.append(
            f"\nid: r{number}\nname: {item['name']}\ncategories: {', '.join(item['categories']) or '-'}"
            f"\ntags: {', '.join(item['tags']) or '-'}"
            f"\ningredients ({len(item['lines'])} lines, indexes 0-{len(item['lines']) - 1}):\n{lines}"
            f"\nsteps: {item['steps'] or '-'}"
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


async def label_batch(
    client, model: str, batch: list[dict], problems: dict[str, str] | None = None
) -> tuple[list[tuple[dict, RecipeLabel]], list[tuple[dict, str]]]:
    """Label a batch. Returns the usable labels and the recipes that need another try."""
    async with await client.create_session(
        model=model,
        system_message={"mode": "replace", "content": "You are a precise culinary data labeler. Output JSON only."},
        tools={"available_tools": []},
        enable_config_discovery=False,
        working_directory=str(STATE),
    ) as session:
        # Plain JSON in the reply text: structured-output mode sometimes stops after the first recipe.
        reply = await session.send_and_wait(prompt_for(batch, problems) + SCHEMA_NOTE, timeout=900)
    content = getattr(reply.data, "content", "") if reply else ""
    if "{" not in content:
        raise ValueError("reply has no JSON")
    document = json.loads(content[content.index("{") : content.rindex("}") + 1])
    entries = document.get("recipes") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise ValueError("reply has no `recipes` list")
    by_id: dict[str, RecipeLabel | str] = {}
    for entry in entries:
        key = str(entry.get("id", "")).strip().lower() if isinstance(entry, dict) else ""
        try:
            by_id[key] = RecipeLabel.model_validate(entry)
        except ValidationError as error:
            by_id.setdefault(key, entry_problem(error))
    labeled, retry = [], []
    for number, item in enumerate(batch, 1):
        label = by_id.get(f"r{number}")
        if label is None:
            problem: str | None = "missing from reply"
        elif isinstance(label, str):
            problem = label
        else:
            problem = check_label(item, label)
        if problem:
            retry.append((item, problem))
        else:
            assert isinstance(label, RecipeLabel)
            labeled.append((item, label.model_copy(update={"id": item["id"]})))
    return labeled, retry


def save(model: str, labeled: list[tuple[dict, RecipeLabel]]) -> None:
    with CACHE.open("a", encoding="utf-8") as out:
        for item, label in labeled:
            record = {
                "recipe_id": item["id"],
                "slug": item["slug"],
                "fingerprint": item["fingerprint"],
                "model": model,
                "labeled_at": time.time(),
                "lines": item["lines"],
                "label": label.model_dump(),
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")


async def label_all(pending: list[dict], model: str, batch_size: int, concurrency: int) -> int:
    from copilot import CopilotClient

    os.environ.pop("COPILOT_CLI_PATH", None)
    STATE.mkdir(parents=True, exist_ok=True)
    batches = [pending[i : i + batch_size] for i in range(0, len(pending), batch_size)]
    gate = asyncio.Semaphore(concurrency)
    done = failed = 0
    started = time.monotonic()

    async with CopilotClient(mode="coding-agent") as client:

        async def run(batch: list[dict]) -> None:
            nonlocal done, failed
            async with gate:
                todo = batch
                problems: dict[str, str] = {}
                for attempt in range(1, ATTEMPTS + 1):
                    try:
                        labeled, retry = await label_batch(client, model, todo, problems)
                    except (ValidationError, ValueError, TimeoutError, AssertionError) as error:
                        labeled, retry = [], [(item, str(error)[:200]) for item in todo]
                    save(model, labeled)
                    done += len(labeled)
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
                say(f"[{done}/{len(pending)}] labeled · {failed} failed · ~{left / 60:.0f} min left")

        await asyncio.gather(*(run(b) for b in batches))
    return failed


def upload(mealie: Mealie, current: dict[str, dict], cached: dict[tuple[str, str], dict]) -> None:
    records = []
    for recipe_id, item in current.items():
        record = cached.get((recipe_id, item["fingerprint"]))
        if not record:
            continue
        label = record["label"]
        records.append(
            {
                "recipeId": recipe_id,
                "fingerprint": item["fingerprint"],
                "model": record["model"],
                "dish": label["dish"],
                "variant": label["variant"],
                "family": label["family"],
                "kind": label["kind"],
                "cuisine": label["cuisine"],
                "mainIngredient": label["main_ingredient"],
                "vegetarian": label["vegetarian"],
                "ingredients": [
                    {
                        "index": i["index"],
                        "line": record["lines"][i["index"]],
                        "canonical": i["canonical"],
                        "grams": i["grams"],
                        "optional": i["optional"],
                        "role": i["role"],
                    }
                    for i in label["ingredients"]
                ],
            }
        )
    totals = {"stored": 0, "stale": 0, "unknown": 0, "invalid": 0}
    for start in range(0, len(records), 200):
        try:
            result = mealie.request("PUT", "/api/insights/labels", {"labels": records[start : start + 200]})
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
    parser.add_argument("--batch-size", type=int, default=12)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--only", nargs="*", default=[], help="Label only these recipe slugs.")
    parser.add_argument("--limit", type=int, default=0, help="Label at most this many recipes.")
    parser.add_argument("--upload", action="store_true", help="Send cached labels to Mealie after labeling.")
    parser.add_argument("--upload-only", action="store_true", help="Send cached labels without labeling.")
    args = parser.parse_args()

    mealie = Mealie(args.base_url, mealie_token())
    summaries = mealie.summaries()
    if args.only:
        summaries = [s for s in summaries if s["slug"] in set(args.only)]
    say(f"Reading {len(summaries)} recipes from Mealie…")
    with ThreadPoolExecutor(8) as pool:
        recipes = list(pool.map(lambda s: mealie.recipe(s["slug"]), summaries))
    current = {r["id"]: recipe_input(r) for r in recipes}
    cached = read_cache()
    pending = [item for item in current.values() if (item["id"], item["fingerprint"]) not in cached and item["lines"]]
    if args.limit:
        pending = pending[: args.limit]
    say(f"{len(current) - len(pending)} already labeled; {len(pending)} to label with {args.model}.")

    failed = 0
    if pending and not args.upload_only:
        failed = asyncio.run(label_all(pending, args.model, args.batch_size, args.concurrency))
        cached = read_cache()
    if args.upload or args.upload_only:
        upload(mealie, current, cached)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
