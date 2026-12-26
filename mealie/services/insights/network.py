"""The ingredient network: which ingredients go together, across the whole recipe corpus.

Two ingredients are linked when they appear together in more recipes than
chance predicts. The strength is the normalized pointwise mutual information
(NPMI), from -1 (never together) through 0 (independent) to 1 (always
together). Clusters come from modularity optimization (the local-moving phase
of the Louvain method). Named groups are classic combinations, such as
mirepoix, that cooks treat as one unit.
"""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from mealie.services.insights.features import RecipeFeatures
from mealie.services.insights.flavor import STAPLES

MIN_PAIR = 3
MIN_NPMI = 0.12
GROUP_NPMI = 0.3
GROUP_MIN_STRENGTH = 0.2

# Classic combinations. Each member is a set of canonical names that count as that member.
NAMED_GROUPS: tuple[tuple[str, tuple[frozenset[str], ...]], ...] = (
    ("mirepoix", (frozenset({"onion"}), frozenset({"carrot"}), frozenset({"celery"}))),
    ("holy trinity", (frozenset({"onion"}), frozenset({"celery"}), frozenset({"green bell pepper", "bell pepper"}))),
    ("aromatics", (frozenset({"garlic"}), frozenset({"ginger"}), frozenset({"scallion"}))),
    ("warm spices", (frozenset({"cinnamon"}), frozenset({"nutmeg"}), frozenset({"clove"}), frozenset({"allspice"}),
                     frozenset({"ground ginger"}))),
    ("leaveners", (frozenset({"baking soda"}), frozenset({"baking powder"}))),
    ("woody herbs", (frozenset({"thyme", "fresh thyme"}), frozenset({"rosemary"}), frozenset({"bay leaf"}))),
    ("pico de gallo", (frozenset({"tomato"}), frozenset({"onion", "red onion"}), frozenset({"cilantro"}),
                       frozenset({"jalapeño"}), frozenset({"lime juice", "lime"}))),
    ("curry base", (frozenset({"onion"}), frozenset({"garlic"}), frozenset({"ginger"}), frozenset({"cumin"}),
                    frozenset({"coriander"}), frozenset({"turmeric"}), frozenset({"garam masala"}))),
    ("gremolata", (frozenset({"parsley"}), frozenset({"lemon zest"}), frozenset({"garlic"}))),
    ("japanese seasoning", (frozenset({"soy sauce"}), frozenset({"mirin"}), frozenset({"sake"}))),
    ("chinese seasoning", (frozenset({"soy sauce"}), frozenset({"sesame oil"}), frozenset({"rice vinegar"}))),
    ("chili spices", (frozenset({"chili powder"}), frozenset({"cumin"}), frozenset({"smoked paprika", "paprika"}),
                      frozenset({"oregano", "dried oregano"}))),
)  # fmt: skip


@dataclass
class Corpus:
    """Ingredient counts and pair counts over all recipes of a group."""

    recipes: int
    counts: Counter[str]
    pairs: Counter[tuple[str, str]]
    roles: dict[str, str]
    links: dict[str, dict[str, int]] = field(default_factory=dict)

    def npmi(self, a: str, b: str) -> float:
        together = self.pairs.get((a, b) if a < b else (b, a), 0)
        if together < MIN_PAIR or not self.counts[a] or not self.counts[b]:
            return 0.0
        p_ab = together / self.recipes
        if p_ab >= 1:
            return 1.0
        pmi = math.log(p_ab / ((self.counts[a] / self.recipes) * (self.counts[b] / self.recipes)))
        return pmi / -math.log(p_ab)

    def together(self, a: str, b: str) -> int:
        return self.pairs.get((a, b) if a < b else (b, a), 0)

    def neighbors(self, name: str, limit: int = 12, minimum: float = MIN_NPMI) -> list[tuple[str, float]]:
        scored = [(other, self.npmi(name, other)) for other in self.links.get(name, {})]
        return sorted((x for x in scored if x[1] >= minimum), key=lambda x: (-x[1], x[0]))[:limit]


def ingredient_set(recipe: RecipeFeatures) -> set[str]:
    return {i.canonical for i in recipe.ingredients if i.canonical}


def build_corpus(recipes: list[RecipeFeatures]) -> Corpus:
    counts: Counter[str] = Counter()
    pairs: Counter[tuple[str, str]] = Counter()
    roles: dict[str, Counter[str]] = defaultdict(Counter)
    sets = []
    for recipe in recipes:
        names = ingredient_set(recipe)
        sets.append(names)
        counts.update(names)
        for item in recipe.ingredients:
            if item.canonical:
                roles[item.canonical][item.role] += 1
    for names in sets:
        frequent = sorted(n for n in names if counts[n] >= MIN_PAIR)
        pairs.update(combinations(frequent, 2))
    links: defaultdict[str, dict[str, int]] = defaultdict(dict)
    for (a, b), together in pairs.items():
        links[a][b] = together
        links[b][a] = together
    return Corpus(
        recipes=max(1, len(recipes)),
        counts=counts,
        pairs=pairs,
        roles={name: c.most_common(1)[0][0] for name, c in roles.items()},
        links=dict(links),
    )


@dataclass
class NetworkNode:
    canonical: str
    role: str
    presence: float
    recipe_count: int
    corpus_count: int
    cluster: int = 0
    staple: bool = False


@dataclass
class NetworkEdge:
    source: str
    target: str
    strength: float
    together: int
    in_dish: int


@dataclass
class IngredientGroup:
    name: str
    members: list[str]
    missing: list[str] = field(default_factory=list)
    named: bool = True
    strength: float = 0.0


@dataclass
class DishNetwork:
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    groups: list[IngredientGroup]
    clusters: list[list[str]]


def louvain(nodes: list[str], weights: dict[tuple[str, str], float]) -> dict[str, int]:
    """Clusters that maximize modularity, by local moving (phase one of the Louvain method). Deterministic."""
    adjacency: dict[str, dict[str, float]] = {n: {} for n in nodes}
    for (a, b), w in weights.items():
        adjacency[a][b] = adjacency[a].get(b, 0.0) + w
        adjacency[b][a] = adjacency[b].get(a, 0.0) + w
    degree = {n: sum(adjacency[n].values()) for n in nodes}
    total = sum(degree.values())
    community = {n: i for i, n in enumerate(sorted(nodes))}
    if total <= 0:
        return community
    community_degree: defaultdict[int, float] = defaultdict(float)
    for n in nodes:
        community_degree[community[n]] += degree[n]

    for _ in range(50):
        moved = False
        for n in sorted(nodes):
            current = community[n]
            links: defaultdict[int, float] = defaultdict(float)
            for other, w in adjacency[n].items():
                links[community[other]] += w
            community_degree[current] -= degree[n]
            best, best_gain = current, links.get(current, 0.0) - community_degree[current] * degree[n] / total
            for candidate in sorted(links):
                gain = links[candidate] - community_degree[candidate] * degree[n] / total
                if gain > best_gain + 1e-12:
                    best, best_gain = candidate, gain
            community[n] = best
            community_degree[best] += degree[n]
            moved |= best != current
        if not moved:
            break
    # Renumber: largest cluster first, then by first member name.
    members: defaultdict[int, list[str]] = defaultdict(list)
    for n in nodes:
        members[community[n]].append(n)
    ordered = sorted(members.values(), key=lambda m: (-len(m), sorted(m)[0]))
    return {n: i for i, group in enumerate(ordered) for n in group}


def named_groups(present: set[str], corpus: Corpus) -> list[IngredientGroup]:
    """Classic combinations that are mostly in `present` and that go together in the corpus.

    A group needs at least two members and 60% of its members. A group whose members are all in a larger
    group that was found (onion and celery are in the holy trinity and in mirepoix) is left out.
    """
    found = []
    for name, members in NAMED_GROUPS:
        hits = [sorted(alias & present)[0] for alias in members if alias & present]
        if len(hits) < max(2, math.ceil(0.6 * len(members))):
            continue
        strength = sum(corpus.npmi(a, b) for a, b in combinations(hits, 2)) / math.comb(len(hits), 2)
        if strength < GROUP_MIN_STRENGTH:
            continue
        missing = [
            max(alias, key=lambda option: (corpus.counts[option], option)) for alias in members if not alias & present
        ]
        found.append(IngredientGroup(name=name, members=hits, missing=missing, strength=round(strength, 3)))
    return [group for group in found if not any(set(group.members) < set(other.members) for other in found)]


# A discovered group is a flavor base (like mirepoix), so the main protein, starch and fat do not count.
STRUCTURE_ROLES = {"protein", "grain-pasta", "flour-starch", "leavener", "egg", "fat", "salt", "dairy"}


def discovered_groups(
    sets: list[set[str]], corpus: Corpus, known: list[IngredientGroup], limit: int = 6
) -> list[IngredientGroup]:
    """Trios that strongly go together in the corpus and that versions of this dish use together.

    A trio must be in at least one version, and it is left out when it shares two members with a named group.
    Trios that more versions use come first.
    """
    present = set().union(*sets) if sets else set()
    candidates = sorted(
        n
        for n in present
        if n not in STAPLES and corpus.counts[n] >= MIN_PAIR and corpus.roles.get(n) not in STRUCTURE_ROLES
    )
    scored: list[tuple[int, float, tuple[str, ...]]] = []
    for trio in combinations(candidates, 3):
        scores = [corpus.npmi(a, b) for a, b in combinations(trio, 2)]
        if min(scores) < GROUP_NPMI:
            continue
        if any(len(set(trio) & set(group.members)) >= 2 for group in known):
            continue
        versions = sum(1 for s in sets if set(trio) <= s)
        if versions:
            scored.append((versions, sum(scores) / 3, trio))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
    kept: list[IngredientGroup] = []
    for _, strength, group in scored:
        if all(len(set(group) & set(other.members)) < 2 for other in kept):
            kept.append(
                IngredientGroup(name=" · ".join(group), members=list(group), named=False, strength=round(strength, 3))
            )
        if len(kept) == limit:
            break
    return kept


def dish_network(members: list[RecipeFeatures], corpus: Corpus) -> DishNetwork:
    """The network of the ingredients of one dish, weighted by how they go together in the whole corpus."""
    sets = [ingredient_set(m) for m in members]
    in_dish: Counter[str] = Counter(n for s in sets for n in s)
    roles: dict[str, str] = {}
    for m in members:
        for item in m.ingredients:
            if item.canonical:
                roles.setdefault(item.canonical, item.role)
    names = sorted(in_dish)
    total = max(1, len(members))

    edges: list[NetworkEdge] = []
    weights: dict[tuple[str, str], float] = {}
    for a, b in combinations(names, 2):
        if a in STAPLES or b in STAPLES:
            continue
        strength = corpus.npmi(a, b)
        both = sum(1 for s in sets if a in s and b in s)
        if strength < MIN_NPMI:
            continue
        edges.append(NetworkEdge(a, b, round(strength, 4), corpus.together(a, b), both))
        weights[(a, b)] = strength * (1 + both / total)

    clusters = louvain([n for n in names if n not in STAPLES], weights)
    nodes = [
        NetworkNode(
            canonical=n,
            role=roles.get(n, "other"),
            presence=round(in_dish[n] / total, 4),
            recipe_count=in_dish[n],
            corpus_count=corpus.counts[n],
            cluster=clusters.get(n, -1),
            staple=n in STAPLES,
        )
        for n in names
    ]
    groups = named_groups(set(names), corpus)
    groups += discovered_groups(sets, corpus, groups)
    cluster_lists: defaultdict[int, list[str]] = defaultdict(list)
    for n, c in clusters.items():
        cluster_lists[c].append(n)
    return DishNetwork(
        nodes=nodes,
        edges=sorted(edges, key=lambda e: (-e.strength, e.source, e.target)),
        groups=groups,
        clusters=[sorted(cluster_lists[c]) for c in sorted(cluster_lists)],
    )
