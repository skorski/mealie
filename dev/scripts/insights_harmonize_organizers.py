# /// script
# requires-python = ">=3.11"
# dependencies = ["microsoft-copilot-sdk==2.0.16", "pydantic>=2.11", "python-slugify>=8"]
# ///
"""Merge Mealie's tags and categories into a short, consistent list with the GitHub Copilot SDK.

Imported recipes bring many tags that mean the same thing ("7 Layer Dip", "Seven Layer Dip Recipe") and many
tags that only repeat the dish name. The job works in three steps:

1. plan: the model reads every tag and category with its recipe count and writes a short canonical list
   for each (for example diets, occasions, seasons, methods and flavors for tags, and courses for categories);
2. map: the model maps each existing tag and category to one canonical name, or to null to remove it;
3. apply (`--apply`): the job makes a Mealie backup, then renames, merges and deletes through the API.

The plan goes to ~/.local/state/mealie-insights/organizers-plan.json and a readable report to
organizers-report.md next to it. A repeat run reuses the saved plan unless you give `--replan`.

    uv run dev/scripts/insights_harmonize_organizers.py            # plan and report only
    uv run dev/scripts/insights_harmonize_organizers.py --apply    # back up, then apply the plan
"""

import argparse
import asyncio
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from slugify import slugify

STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "mealie-insights"
PLAN = STATE / "organizers-plan.json"
REPORT = STATE / "organizers-report.md"
TOKEN_FILE = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "selfhost-setup/mealie.token"
DEFAULT_MODEL = "gpt-6.3-astra"
ATTEMPTS = 3
MAP_BATCH = 300
KINDS = {"tags": "tags", "categories": "categories"}


class Canonical(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(description="Title Case display name, for example 'Gluten-Free' or 'Make-Ahead'.")
    group: str = Field(description="Short facet name, for example 'diet', 'occasion', 'season', 'method'.")


class Vocabulary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tags: list[Canonical]
    categories: list[Canonical]


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    i: int = Field(description="Index of the existing name.")
    to: str | None = Field(description="The canonical name, exactly as in the list, or null to remove.")


class MappingBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    map: list[Mapping]


VOCAB_PROMPT = """You clean up the tags and categories of a home recipe collection of about 5,500 recipes.
Recipes are imported from many websites, so there are thousands of near-duplicate tags and many tags that only
repeat a dish name. Each recipe also has separate AI labels for cuisine, course, dish type and main ingredient,
which the app already uses for search, so tags do not need to repeat those.

Write the canonical lists. Reply only with JSON.

categories: the course or meal of a recipe. 10 to 16 names. Use clear course names, for example Breakfast,
Appetizer, Snack, Main Course, Side Dish, Soup, Salad, Bread, Dessert, Drink, Sauce & Condiment. Merge
synonyms (Main Dish, Mains, Entree and Dinner are Main Course). group: "course".

tags: properties that help a cook choose a recipe and that are not the dish name. At most 150 names. Prefer
names that many recipes share. Good groups: diet (Vegan, Vegetarian, Gluten-Free, Dairy-Free, Low-Carb),
occasion and holiday (Christmas, Thanksgiving, Easter, Party, Weeknight), season (Summer, Fall), method and
equipment (Sourdough, No-Knead, Slow Cooker, Instant Pot, Grilling, Air Fryer, No-Bake, One-Pot), time and
effort (Quick & Easy, Make-Ahead, Freezer-Friendly, Overnight), flavor and character (Chocolate, Spicy,
Comfort Food, Healthy), and broad cuisines only when many recipes use them. Do not include dish names
("Banana Bread", "Seven Layer Dip"), single ingredients that only one or two recipes use, site or system words
("Web", "Recipe", "Other"), or names that only differ in spelling or plural from another name.

Existing {kind} with recipe counts:
"""

MAP_PROMPT = """Map each existing {kind_one} below to one canonical {kind_one}, or to null to remove it.

Canonical {kind}:
{canonical}

Rules:
- Use a canonical name only when it means the same thing or a clear broader thing that is true for the recipes
  (examples shown). "Easy Weeknight Dinners" -> "Quick & Easy"; "Xmas Cookies" -> "Christmas";
  "Gluten Free" -> "Gluten-Free".
- A dish name maps to a canonical name only when the name itself states that property: "Gluten-Free Banana
  Bread" -> "Gluten-Free", "Christmas Cookies" -> "Christmas", "Easy Carrot Cake" -> "Quick & Easy". Never map
  because of a shared word with a different meaning: "Stuffed Pork Chops" is not "Filled" (filled breads),
  "Baked Chicken" is not "Baking", "Brown Rice Salad" is not "Whole Grain" unless the list means grains.
- Use null for any other dish name ("Seven Layer Dip Recipe", "How To Make Eclairs"), a single ingredient that
  is not in the list, site or system words, and anything that does not fit a canonical name.
- `to` must be one of the canonical names exactly, or null. Give exactly one entry for each index.

Existing {kind} (index. name [recipe count] e.g. example recipes):
"""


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

    def request(self, method: str, path: str, body: object | None = None, timeout: float = 300) -> object:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        with self.client.open(request, timeout=timeout) as response:
            raw = response.read()
        return json.loads(raw) if raw else None

    def organizers(self, kind: str) -> list[dict]:
        data = self.request("GET", f"/api/organizers/{kind}?" + urlencode({"perPage": -1}))
        assert isinstance(data, dict)
        return data["items"]

    def recipes(self) -> list[dict]:
        data = self.request("GET", "/api/recipes?" + urlencode({"perPage": -1}))
        assert isinstance(data, dict)
        return data["items"]


def examples_by_organizer(recipes: list[dict]) -> dict[str, dict[str, list[str]]]:
    found: dict[str, dict[str, list[str]]] = {"tags": defaultdict(list), "categories": defaultdict(list)}
    for recipe in recipes:
        for kind, field in (("tags", "tags"), ("categories", "recipeCategory")):
            for organizer in recipe.get(field) or []:
                if len(found[kind][organizer["id"]]) < 2:
                    found[kind][organizer["id"]].append(recipe.get("name") or "")
    return found


async def ask(client, model: str, prompt: str) -> dict:
    async with await client.create_session(
        model=model,
        system_message={"mode": "replace", "content": "You are a precise data librarian. Output JSON only."},
        tools={"available_tools": []},
        enable_config_discovery=False,
        working_directory=str(STATE),
    ) as session:
        reply = await session.send_and_wait(prompt, timeout=900)
    content = getattr(reply.data, "content", "") if reply else ""
    if "{" not in content:
        raise ValueError("reply has no JSON")
    return json.loads(content[content.index("{") : content.rindex("}") + 1])


async def make_vocabulary(client, model: str, items: dict[str, list[dict]]) -> Vocabulary:
    lines = []
    for kind in KINDS:
        lines.append(f"\n{kind}:")
        lines += [f"{o['name']} [{o['recipeCount']}]" for o in sorted(items[kind], key=lambda o: -o["recipeCount"])]
    prompt = VOCAB_PROMPT.format(kind="tags and categories") + "\n".join(lines)
    prompt += "\n\nReply with a single JSON object that matches this JSON Schema.\n"
    prompt += json.dumps(Vocabulary.model_json_schema())
    for attempt in range(1, ATTEMPTS + 1):
        try:
            vocabulary = Vocabulary.model_validate(await ask(client, model, prompt))
        except (ValidationError, ValueError) as error:
            say(f"Vocabulary attempt {attempt} rejected: {str(error)[:200]}", error=True)
            continue
        for kind in KINDS:
            seen: set[str] = set()
            unique = []
            for entry in getattr(vocabulary, kind):
                if entry.name.strip() and entry.name.lower() not in seen:
                    seen.add(entry.name.lower())
                    unique.append(entry)
            setattr(vocabulary, kind, unique)
        return vocabulary
    sys.exit("The model did not give a usable vocabulary.")


async def map_batch(
    client, model: str, kind: str, canonical: list[Canonical], batch: list[tuple[int, dict]], examples: dict
) -> dict[str, str | None]:
    names = {c.name for c in canonical}
    listing = "\n".join(f"- {c.name} ({c.group})" for c in canonical)
    rows = []
    for number, (_, organizer) in enumerate(batch):
        sample = "; ".join(examples.get(organizer["id"], []))
        rows.append(
            f"{number}. {organizer['name']} [{organizer['recipeCount']}]" + (f" e.g. {sample}" if sample else "")
        )
    prompt = MAP_PROMPT.format(kind=kind, kind_one=kind[:-1] if kind == "tags" else "category", canonical=listing)
    prompt += "\n".join(rows)
    prompt += "\n\nReply with a single JSON object that matches this JSON Schema.\n"
    prompt += json.dumps(MappingBatch.model_json_schema())
    problem = ""
    for _ in range(ATTEMPTS):
        try:
            result = MappingBatch.model_validate(await ask(client, model, prompt + problem))
        except (ValidationError, ValueError) as error:
            problem = f"\n\nA previous answer was rejected: {str(error)[:300]}"
            continue
        by_index = {m.i: m.to for m in result.map}
        bad = [
            i for i in range(len(batch)) if i not in by_index or (by_index[i] is not None and by_index[i] not in names)
        ]
        if not bad:
            return {batch[i][1]["id"]: by_index[i] for i in range(len(batch))}
        problem = f"\n\nA previous answer was rejected: indexes {bad[:20]} were missing or used a name not in the list."
    say(f"Could not map a batch of {len(batch)} {kind}; they stay as they are.", error=True)
    return {}


async def make_plan(mealie: Mealie, model: str, saved: Vocabulary | None = None) -> dict:
    from copilot import CopilotClient

    os.environ.pop("COPILOT_CLI_PATH", None)
    STATE.mkdir(parents=True, exist_ok=True)
    items = {kind: mealie.organizers(kind) for kind in KINDS}
    examples = examples_by_organizer(mealie.recipes())
    say(f"Read {len(items['tags'])} tags and {len(items['categories'])} categories.")
    async with CopilotClient(mode="coding-agent") as client:
        vocabulary = saved or await make_vocabulary(client, model, items)
        say(f"Canonical lists: {len(vocabulary.tags)} tags, {len(vocabulary.categories)} categories.")
        gate = asyncio.Semaphore(3)
        mapping: dict[str, dict[str, str | None]] = {kind: {} for kind in KINDS}

        async def run(kind: str, batch: list[tuple[int, dict]]) -> None:
            async with gate:
                mapping[kind].update(
                    await map_batch(client, model, kind, getattr(vocabulary, kind), batch, examples[kind])
                )
                say(f"Mapped {len(mapping[kind])}/{len(items[kind])} {kind}.")

        jobs = []
        for kind in KINDS:
            indexed = list(enumerate(items[kind]))
            jobs += [run(kind, indexed[i : i + MAP_BATCH]) for i in range(0, len(indexed), MAP_BATCH)]
        await asyncio.gather(*jobs)
    return {
        "model": model,
        "planned_at": time.time(),
        "vocabulary": vocabulary.model_dump(),
        "organizers": {
            kind: [
                {
                    "id": o["id"],
                    "name": o["name"],
                    "count": o["recipeCount"],
                    "to": mapping[kind].get(o["id"], o["name"]),
                }
                for o in items[kind]
            ]
            for kind in KINDS
        },
    }


def write_report(plan: dict) -> None:
    lines = [f"# Tag and category plan ({plan['model']})", ""]
    for kind in KINDS:
        entries = plan["organizers"][kind]
        groups: dict[str, list[dict]] = defaultdict(list)
        removed = []
        for entry in entries:
            (removed if entry["to"] is None else groups[entry["to"]]).append(entry)
        recipes_kept = sum(sum(e["count"] for e in members) for members in groups.values())
        lines += [
            f"## {kind.title()}: {len(entries)} → {len(groups)}",
            "",
            f"{len(removed)} removed (on {sum(e['count'] for e in removed)} recipe links); "
            f"{recipes_kept} recipe links kept.",
            "",
            "| Canonical | Recipe links | Merged from |",
            "| --- | --- | --- |",
        ]
        for name, members in sorted(groups.items(), key=lambda g: -sum(e["count"] for e in g[1])):
            sources = ", ".join(e["name"] for e in sorted(members, key=lambda e: -e["count"])[:12])
            more = f" … (+{len(members) - 12})" if len(members) > 12 else ""
            lines.append(f"| {name} | {sum(e['count'] for e in members)} | {sources}{more} |")
        top_removed = sorted(removed, key=lambda e: -e["count"])[:60]
        lines += ["", "Most-used removed names: " + ", ".join(f"{e['name']} ({e['count']})" for e in top_removed), ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def backup(mealie: Mealie) -> str:
    before = {b["name"] for b in (mealie.request("GET", "/api/admin/backups") or {}).get("imports", [])}
    # A backup of about 20k recipes takes around 9 minutes.
    mealie.request("POST", "/api/admin/backups", timeout=1800)
    after = (mealie.request("GET", "/api/admin/backups") or {}).get("imports", [])
    new = [b["name"] for b in after if b["name"] not in before]
    if not new:
        sys.exit("The Mealie backup did not appear; nothing was changed.")
    return new[0]


def apply(mealie: Mealie, plan: dict) -> None:
    say(f"Backup: {backup(mealie)}")
    for kind in KINDS:
        current = {o["id"]: o for o in mealie.organizers(kind)}
        by_name = {o["name"].strip().lower(): o for o in current.values()}
        groups: dict[str, list[dict]] = defaultdict(list)
        removed = []
        for entry in plan["organizers"][kind]:
            if entry["id"] not in current:
                continue
            (removed if entry["to"] is None else groups[entry["to"]]).append(current[entry["id"]])
        renamed = merged = deleted = 0
        by_slug = {o["slug"]: o for o in current.values()}
        for name, members in groups.items():
            # Mealie keeps slugs unique, so "Make Ahead" must become the target for "Make-Ahead".
            target = by_name.get(name.lower()) or by_slug.get(slugify(name))
            if target is None or target["id"] not in current:
                target = max(members, key=lambda o: o["recipeCount"])
            if target["name"] != name:
                mealie.request("PUT", f"/api/organizers/{kind}/{target['id']}", {"name": name})
                renamed += 1
            for member in members:
                if member["id"] != target["id"]:
                    mealie.request(
                        "POST", f"/api/organizers/{kind}/merge", {"fromId": member["id"], "toId": target["id"]}
                    )
                    current.pop(member["id"], None)
                    merged += 1
        for member in removed:
            try:
                mealie.request("DELETE", f"/api/organizers/{kind}/{member['id']}")
            except HTTPError as error:
                if error.code != 404:
                    raise
            deleted += 1
        say(f"{kind.title()}: {renamed} renamed, {merged} merged, {deleted} removed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default=os.getenv("MEALIE_URL", "http://127.0.0.1:9925"))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--replan", action="store_true", help="Make a new plan even when a saved plan exists.")
    parser.add_argument("--remap", action="store_true", help="Keep the saved canonical lists; map the names again.")
    parser.add_argument("--apply", action="store_true", help="Back up Mealie, then apply the plan.")
    args = parser.parse_args()

    mealie = Mealie(args.base_url, mealie_token())
    if PLAN.exists() and args.remap:
        saved = Vocabulary.model_validate(json.loads(PLAN.read_text(encoding="utf-8"))["vocabulary"])
        plan = asyncio.run(make_plan(mealie, args.model, saved))
        PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    elif PLAN.exists() and not args.replan:
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        say(f"Using the saved plan from {PLAN}.")
    else:
        plan = asyncio.run(make_plan(mealie, args.model))
        PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(plan)
    say(f"Report: {REPORT}")
    if args.apply:
        apply(mealie, plan)
    return 0


if __name__ == "__main__":
    sys.exit(main())
