import hashlib
import threading
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import UUID4

from mealie.core.root_logger import get_logger
from mealie.repos.all_repositories import AllRepositories
from mealie.repos.repository_insights import RecipeMarker, RepositoryInsights, StoredLabel
from mealie.schema.insights.insights import (
    BlendAmountOut,
    BlendDishOut,
    BlendIngredientOut,
    BlendOut,
    BlendRecipeOut,
    DiscoverCardOut,
    DiscoverChoice,
    DiscoverRecommendationOut,
    DiscoverStateOut,
    DiscoverTraitOut,
    InsightLabelCreate,
    InsightLabelsResultOut,
    InsightStatusOut,
)
from mealie.schema.recipe.recipe import RecipeOut
from mealie.schema.response.pagination import PaginationQuery
from mealie.services._base_service import BaseService
from mealie.services.insights import blend as blend_math
from mealie.services.insights import discover, rules
from mealie.services.insights import fingerprint as fingerprint_module
from mealie.services.insights.features import IngredientFeature, RecipeFeatures
from mealie.services.insights.fingerprint import fingerprint, ingredient_lines, ingredient_text, vocabulary

_group_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)


@cache
def features_version() -> str:
    """Changes when the code or vocabulary that builds features changes, so stored features are rebuilt."""
    digest = hashlib.sha256()
    for module in (rules, fingerprint_module, discover):
        digest.update(Path(module.__file__ or "").read_bytes())
    digest.update((Path(fingerprint_module.__file__ or "").parent / "vocabulary.json").read_bytes())
    return digest.hexdigest()[:16]


class InsightsService(BaseService):
    """Recipe blends and Discover for one group.

    Features for every recipe in the group are kept in the insights store. They come from an
    uploaded LLM label when the label matches the recipe's current fingerprint, and from the
    rule-based parser otherwise.
    """

    def __init__(self, repos: AllRepositories, group_repos: AllRepositories, group_id: UUID4) -> None:
        super().__init__()
        self.group_id = group_id
        self.group_repos = group_repos
        self.store = RepositoryInsights(repos.session, group_id, self.directories.DATA_DIR)

    # -------------------------------------------------------------- sync ---

    def sync(self, relabeled: set[str] | None = None, wait: bool = True) -> bool:
        """Bring stored features in line with the group's recipes.

        A recipe is rebuilt when it is new, its update time changed, or it is in `relabeled`. All recipes are
        rebuilt when the code or vocabulary that builds features changed since the last sync.

        With `wait=False`, return False at once when another sync is in progress.
        """
        lock = _group_locks[str(self.group_id)]
        if not lock.acquire(blocking=wait):
            return False
        try:
            self._sync(relabeled or set())
        finally:
            lock.release()
        return True

    def _sync(self, relabeled: set[str]) -> None:
        markers = self.store.recipe_markers()
        stored = self.store.feature_markers()
        outdated = self.store.meta("features_version") != features_version()
        rebuild = [
            m
            for m in markers
            if outdated or m.recipe_id in relabeled or m.recipe_id not in stored or stored[m.recipe_id][0] != m.updated
        ]

        current = {m.recipe_id for m in markers}
        removed = [recipe_id for recipe_id in stored if recipe_id not in current]
        if not rebuild and not removed:
            return
        labels = self.store.labels() if rebuild else {}

        records: list[RecipeFeatures] = []
        for marker in rebuild:
            recipe = self.group_repos.recipes.get_one(marker.recipe_id, "id")
            if recipe is not None:
                records.append(self.build_features(recipe, marker, labels.get(marker.recipe_id)))
        information = discover.prior_information(records)
        for record in records:
            record.prior_information = information[record.recipe_id]

        self.store.upsert_features(records)
        self.store.delete_features(removed)
        if outdated:
            self.store.set_meta("features_version", features_version())
        if records:
            self.logger.info(f"insights: rebuilt features for {len(records)} recipes")

    @staticmethod
    def recipe_lines(recipe: RecipeOut) -> list[str]:
        return ingredient_lines(ingredient_text(i.original_text, i.display, i.note) for i in recipe.recipe_ingredient)

    def build_features(self, recipe: RecipeOut, marker: RecipeMarker, label: StoredLabel | None) -> RecipeFeatures:
        lines = self.recipe_lines(recipe)
        current = fingerprint(recipe.name or "", lines)
        base: dict[str, Any] = {
            "recipe_id": marker.recipe_id,
            "slug": marker.slug,
            "name": marker.name,
            "image": marker.image,
            "recipe_updated": marker.updated,
            "fingerprint": current,
        }
        if label is not None and label.fingerprint == current:
            data = label.data
            by_index = {i["index"]: i for i in data["ingredients"]}
            ingredients = [
                IngredientFeature(
                    index=index,
                    line=line,
                    canonical=(by_index.get(index) or {}).get("canonical"),
                    grams=(by_index.get(index) or {}).get("grams"),
                    optional=bool((by_index.get(index) or {}).get("optional")),
                    role=(by_index.get(index) or {}).get("role") or "other",
                )
                for index, line in enumerate(lines)
            ]
            return RecipeFeatures(
                **base,
                source="llm",
                dish=data["dish"],
                dish_key=rules.dish_key(data["dish"]),
                variant=data.get("variant") or "",
                family=data["family"],
                kind=data["kind"],
                cuisine=data["cuisine"],
                main_ingredient=data["main_ingredient"],
                vegetarian=bool(data.get("vegetarian")),
                ingredients=ingredients,
            )

        parsed = rules.parse_lines(lines)
        traits = rules.classify(
            recipe.name or "",
            [c.name for c in recipe.recipe_category or []],
            [t.name for t in recipe.tags or []],
            parsed,
        )
        dish = rules.dish_from_name(recipe.name or "")
        return RecipeFeatures(
            **base,
            source="rules",
            dish=dish,
            dish_key=rules.dish_key(dish),
            variant="",
            family=str(traits["family"]),
            kind=str(traits["kind"]),
            cuisine=str(traits["cuisine"]),
            main_ingredient=str(traits["main_ingredient"]),
            vegetarian=bool(traits["vegetarian"]),
            ingredients=[IngredientFeature(p.index, p.line, p.canonical, p.grams, p.optional, p.role) for p in parsed],
        )

    # ------------------------------------------------------------ labels ---

    @staticmethod
    def label_problem(label: InsightLabelCreate) -> str | None:
        vocab = vocabulary()
        if label.family not in vocab["families"]:
            return "family"
        if label.kind not in vocab["families"][label.family]:
            return "kind"
        if label.cuisine not in vocab["cuisines"]:
            return "cuisine"
        if label.main_ingredient not in vocab["main_ingredients"]:
            return "main ingredient"
        if any(i.role not in vocab["roles"] for i in label.ingredients):
            return "role"
        if len({i.index for i in label.ingredients}) != len(label.ingredients):
            return "duplicate index"
        return None

    def store_labels(self, labels: list[InsightLabelCreate]) -> InsightLabelsResultOut:
        self.sync()
        stored = self.store.feature_markers()
        result = InsightLabelsResultOut()
        accepted: list[StoredLabel] = []
        for label in labels:
            recipe_id = str(label.recipe_id)
            if recipe_id not in stored:
                result.unknown += 1
            elif stored[recipe_id][1] != label.fingerprint:
                result.stale += 1
            elif self.label_problem(label):
                result.invalid += 1
            else:
                data = label.model_dump(include={"dish", "variant", "family", "kind", "cuisine", "vegetarian"})
                data["main_ingredient"] = label.main_ingredient
                data["ingredients"] = [i.model_dump() for i in label.ingredients]
                accepted.append(StoredLabel(recipe_id, label.fingerprint, label.model, data))
        self.store.upsert_labels(accepted)
        result.stored = len(accepted)
        self.sync(relabeled={label.recipe_id for label in accepted})
        return result

    def status(self) -> InsightStatusOut:
        syncing = not self.sync(wait=False)
        features = self.store.features()
        dishes = Counter(f.dish_key for f in features)
        labeled = sum(1 for f in features if f.labeled)
        return InsightStatusOut(
            recipes=len(features),
            labeled=labeled,
            rule_based=len(features) - labeled,
            dishes_with_versions=sum(1 for n in dishes.values() if n >= 2),
            syncing=syncing,
        )

    # ------------------------------------------------------------- blend ---

    def dishes(self) -> list[BlendDishOut]:
        self.sync()
        groups: defaultdict[str, list[RecipeFeatures]] = defaultdict(list)
        for record in self.store.features():
            groups[record.dish_key].append(record)
        out = []
        for members in groups.values():
            if len(members) < 2:
                continue
            first = Counter((m.dish, m.family, m.kind) for m in members).most_common(1)[0][0]
            out.append(
                BlendDishOut(
                    dish=first[0],
                    family=first[1],
                    kind=first[2],
                    recipe_count=len(members),
                    labeled_count=sum(1 for m in members if m.labeled),
                    recipe_slugs=sorted(m.slug for m in members),
                )
            )
        out.sort(key=lambda d: (-d.recipe_count, d.dish))
        return out

    def blend_for_recipe(
        self, slug: str, exclude: list[str] | None = None, base_grams: float | None = None
    ) -> BlendOut:
        self.sync()
        record = self.store.feature_by_slug(slug)
        if record is None:
            return BlendOut()
        return self._blend(record.dish_key, exclude, base_grams)

    def blend_for_dish(self, dish: str, exclude: list[str] | None = None, base_grams: float | None = None) -> BlendOut:
        self.sync()
        return self._blend(rules.dish_key(dish), exclude, base_grams)

    def _blend(self, dish_key: str, exclude: list[str] | None, base_grams: float | None) -> BlendOut:
        members = self.store.features(dish_key)
        if len(members) < 2:
            return BlendOut(dish=members[0].dish if members else "")
        result = blend_math.blend(members, set(exclude or []), base_grams)
        dish, family, kind = Counter((m.dish, m.family, m.kind) for m in members).most_common(1)[0][0]
        return BlendOut(
            available=True,
            dish=dish,
            family=family,
            kind=kind,
            base_ingredient=result.base_ingredient,
            base_role=result.base_role,
            base_is_group=result.base_is_group,
            standard_base_grams=result.standard_base_grams,
            median_base_grams=result.median_base_grams,
            recipes=[
                BlendRecipeOut(
                    id=r.recipe_id,
                    slug=r.slug,
                    name=r.name,
                    variant=r.variant,
                    image=r.image,
                    base_grams=result.base_grams.get(r.recipe_id),
                    included=r.recipe_id in result.included,
                    labeled=r.labeled,
                )
                for r in result.recipes
            ],
            ingredients=[
                BlendIngredientOut(
                    canonical=s.canonical,
                    role=s.role,
                    recipe_count=s.recipe_count,
                    presence=s.presence,
                    tier=s.tier,
                    is_base=s.is_base,
                    percent_min=s.percent_min,
                    percent_q1=s.percent_q1,
                    percent_median=s.percent_median,
                    percent_q3=s.percent_q3,
                    percent_max=s.percent_max,
                    combined_grams=s.combined_grams,
                    in_combined=s.in_combined,
                    amounts=[
                        BlendAmountOut(
                            recipe_id=recipe_id,
                            grams=s.grams.get(recipe_id),
                            percent=s.percents.get(recipe_id),
                            lines=lines,
                        )
                        for recipe_id, lines in s.lines.items()
                    ],
                )
                for s in result.ingredients
            ],
        )

    # ---------------------------------------------------------- discover ---

    def _session(self, user_id: UUID4) -> str:
        return self.store.active_session(user_id) or self.store.start_session(user_id)

    def discover_state(self, user_id: UUID4, cards: int = 3) -> DiscoverStateOut:
        self.sync()
        session_id = self._session(user_id)
        recipes = self.store.features()
        swipes = [(s.recipe_id, s.choice) for s in self.store.swipes(session_id)]
        result = discover.evaluate(session_id, recipes, swipes, count=cards)
        self.store.save_predictions(session_id, [(recipe_id, p, i) for recipe_id, (p, i) in result.predictions.items()])
        choices = Counter(choice for _, choice in swipes)
        return DiscoverStateOut(
            swipes=len(swipes),
            likes=choices[DiscoverChoice.like.value],
            dislikes=choices[DiscoverChoice.dislike.value],
            skips=choices[DiscoverChoice.skip.value],
            progress=result.progress,
            determined=result.determined,
            traits=[DiscoverTraitOut(**vars(t)) for t in result.traits],
            recommendations=[
                DiscoverRecommendationOut(
                    recipe_id=r.recipe_id,
                    slug=r.slug,
                    name=r.name,
                    image=r.image,
                    family=r.family,
                    kind=r.kind,
                    cuisine=r.cuisine,
                    predicted_like=p,
                )
                for r, p in result.recommendations
            ],
            next_cards=[
                DiscoverCardOut(
                    recipe_id=c.recipe.recipe_id,
                    slug=c.recipe.slug,
                    name=c.recipe.name,
                    image=c.recipe.image,
                    dish=c.recipe.dish,
                    family=c.recipe.family,
                    kind=c.recipe.kind,
                    cuisine=c.recipe.cuisine,
                    main_ingredient=c.recipe.main_ingredient,
                    predicted_like=round(c.probability, 4),
                    information=round(c.information, 5),
                    learning=c.learning,
                )
                for c in result.candidates
            ],
        )

    def swipe(self, user_id: UUID4, recipe_id: UUID4, choice: DiscoverChoice) -> DiscoverStateOut:
        self.sync()
        if self.store.feature_by_slug(str(recipe_id)) is None:
            raise ValueError("unknown recipe")
        session_id = self._session(user_id)
        self.store.add_swipe(session_id, str(recipe_id), choice.value)
        return self.discover_state(user_id)

    def undo(self, user_id: UUID4) -> DiscoverStateOut:
        session_id = self._session(user_id)
        self.store.remove_last_swipe(session_id)
        return self.discover_state(user_id)

    def reset(self, user_id: UUID4) -> DiscoverStateOut:
        self.store.start_session(user_id)
        return self.discover_state(user_id)


def sync_all_groups() -> None:
    from mealie.db.db_setup import session_context
    from mealie.repos.all_repositories import get_repositories

    with session_context() as session:
        repos = get_repositories(session, group_id=None, household_id=None)
        for group in repos.groups.page_all(PaginationQuery(page=1, per_page=-1)).items:
            group_repos = get_repositories(session, group_id=group.id, household_id=None)
            InsightsService(group_repos, group_repos, group.id).sync()


def start_background_sync() -> None:
    """Build missing features after startup, so the first request does not wait for a full sync."""

    def run() -> None:
        try:
            sync_all_groups()
        except Exception:
            get_logger().exception("insights: background sync failed")

    threading.Thread(target=run, name="insights-sync", daemon=True).start()
