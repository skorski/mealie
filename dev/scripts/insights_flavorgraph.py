"""Extract the part of FlavorGraph that matches the recipe corpus, for Elevate.

FlavorGraph (Park, Kim, et al., "FlavorGraph: a large-scale food-chemical graph
for generating food representations and recommending food pairings",
Scientific Reports 11, 931, 2021; https://github.com/lamypark/FlavorGraph) is
released under the Apache License 2.0. Its ingredient-ingredient edges score how
often two ingredients appear together in about one million recipes (normalized
PMI). Its ingredient-compound edges link ingredients to their flavor compounds.

This script downloads the graph at a fixed commit, keeps the ingredients that
match a canonical ingredient of the recipe labels (or its generic name in the
flavor atlas), and writes mealie/services/insights/data/flavorgraph.json.

    uv run dev/scripts/insights_flavorgraph.py
"""

import csv
import io
import json
import os
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mealie.services.insights.flavor import graph_candidates  # noqa: E402

COMMIT = "8d3472d0823f4542b2ce47f83e28046c41d2f06a"
BASE = f"https://raw.githubusercontent.com/lamypark/FlavorGraph/{COMMIT}/input"
STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "mealie-insights"
LABELS = STATE / "labels.jsonl"
ATLAS = ROOT / "mealie/services/insights/data/flavor_atlas.json"
OUTPUT = ROOT / "mealie/services/insights/data/flavorgraph.json"
MIN_SCORE = 0.05


def download(name: str) -> list[dict[str, str]]:
    with urllib.request.urlopen(f"{BASE}/{name}", timeout=120) as response:
        return list(csv.DictReader(io.TextIOWrapper(response, encoding="utf-8")))


def corpus_names() -> set[str]:
    names = set()
    for line in LABELS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            label = json.loads(line)["label"]
            names |= {i["canonical"].strip().lower() for i in label["ingredients"] if i.get("canonical")}
    if ATLAS.is_file():
        atlas = json.loads(ATLAS.read_text(encoding="utf-8"))["ingredients"]
        names |= {entry["generic"] for entry in atlas.values()}
        names |= {a for entry in atlas.values() for a in entry["affinities"]}
    return names


def main() -> int:
    nodes = download("nodes_191120.csv")
    edges = download("edges_191120.csv")
    ingredient_names = {
        row["node_id"]: row["name"].replace("_", " ") for row in nodes if row["node_type"] == "ingredient"
    }
    by_name = {name: node for node, name in ingredient_names.items()}

    keep: set[str] = set()
    for name in corpus_names():
        for candidate in graph_candidates(name):
            if candidate in by_name:
                keep.add(by_name[candidate])
                break

    compounds: defaultdict[str, set[int]] = defaultdict(set)
    pairs: dict[tuple[str, str], float] = {}
    for row in edges:
        a, b = row["id_1"], row["id_2"]
        if row["edge_type"] == "ingr-fcomp":
            ingredient, compound = (a, b) if a in ingredient_names else (b, a)
            if ingredient in keep:
                compounds[ingredient].add(int(compound))
        elif row["edge_type"] == "ingr-ingr" and a in keep and b in keep and a != b:
            score = float(row["score"])
            if score >= MIN_SCORE:
                key = (min(a, b), max(a, b))
                pairs[key] = max(score, pairs.get(key, 0.0))

    names = sorted(ingredient_names[node] for node in keep)
    index = {name: i for i, name in enumerate(names)}
    document = {
        "source": "FlavorGraph, https://github.com/lamypark/FlavorGraph (Apache License 2.0)",
        "commit": COMMIT,
        "citation": "Park, D., Kim, K., Kim, S. et al. FlavorGraph: a large-scale food-chemical graph for "
        "generating food representations and recommending food pairings. Sci Rep 11, 931 (2021).",
        "names": names,
        "pairs": sorted(
            [index[ingredient_names[a]], index[ingredient_names[b]], round(score, 4)] for (a, b), score in pairs.items()
        ),
        "compounds": {
            str(index[ingredient_names[node]]): sorted(ids) for node, ids in sorted(compounds.items()) if ids
        },
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(document, separators=(",", ":")) + "\n", encoding="utf-8")
    sys.stdout.write(
        f"Kept {len(names)} ingredients, {len(document['pairs'])} pairs, "
        f"{len(document['compounds'])} with flavor compounds -> {OUTPUT.relative_to(ROOT)}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
