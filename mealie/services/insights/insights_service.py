import hashlib
import threading
import time
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import UUID4

from mealie.core.root_logger import get_logger
from mealie.repos.all_repositories import AllRepositories
from mealie.repos.repository_insights import RecipeMarker, RepositoryInsights, StoredChefNotes, StoredLabel
from mealie.schema.insights.insights import (
    BlendAmountOut,
    BlendDishOut,
    BlendIngredientOut,
    BlendOut,
    BlendRecipeOut,
    ChefElevationOut,
    ChefNotesCreate,
    ChefNotesListItem,
    ChefNotesOut,
    ChefStepOut,
    CookIngredientOut,
    CookOut,
    CookRecipeOut,
    CookRequest,
    CookStepOut,
    CookTimerOut,
    DiscoverAskOptionOut,
    DiscoverAsksUpdate,
    DiscoverCardOut,
    DiscoverChoice,
    DiscoverRateableOut,
    DiscoverRatingUpdate,
    DiscoverRecommendationOut,
    DiscoverStateOut,
    DiscoverTraitOut,
    ElevateOut,
    ElevateSuggestionOut,
    FindFacetOut,
    FindFacetValueOut,
    FindFlagsOut,
    FindOut,
    FindQuery,
    FindRecipeOut,
    FlavorElementOut,
    IngredientGroupOut,
    InsightLabelCreate,
    InsightLabelsResultOut,
    InsightStatusOut,
    NetworkEdgeOut,
    NetworkNodeOut,
    NetworkOut,
    PlanNightOut,
    PlanOut,
    PlanReasonOut,
    PlanRequest,
    PlanSharedOut,
    PlanTraitIn,
    RecipeWeightLineOut,
    RecipeWeightsOut,
)
from mealie.schema.openai._base import OpenAIBase
from mealie.schema.recipe.recipe import RecipeOut
from mealie.schema.response.pagination import PaginationQuery
from mealie.schema.user.user import UserRatingSave
from mealie.services._base_service import BaseService
from mealie.services.insights import best_match, discover, finder, network, planner, rules
from mealie.services.insights import blend as blend_math
from mealie.services.insights import cook as cook_math
from mealie.services.insights import elevate as elevate_math
from mealie.services.insights import fingerprint as fingerprint_module
from mealie.services.insights.features import IngredientFeature, RecipeFeatures
from mealie.services.insights.fingerprint import fingerprint, ingredient_lines, ingredient_text, vocabulary
from mealie.services.insights.flavor import STAPLES
from mealie.services.openai import OpenAIService

_group_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)
_contexts: dict[str, tuple[tuple[int, float], elevate_math.FlavorContext]] = {}
_context_lock = threading.Lock()
_find_synced: dict[str, float] = {}
FIND_SYNC_SECONDS = 60
FAVORITES_BACKFILL = "favorites_backfill"

PLAN_FACETS = {"kind", "cuisine", "main"}
ASK_FACETS = ("main", "kind", "cuisine")
ASK_MIN_RECIPES = 3
ASK_INGREDIENTS = 80
ASK_INGREDIENT_MIN_RECIPES = 8
TWIST_ORDER = ("balance", "texture", "wild-card", "classic")
COOK_PROMPT = (
    "You are a recipe developer. Write the method for one recipe that uses exactly the given ingredients and "
    "amounts. Base the technique on the reference versions: keep their order of work, temperatures, and times, "
    "and merge them where they agree. Do not add or remove ingredients. Name the amount in grams the first time "
    "an ingredient is used. Each step is one action a home cook can do without reading ahead; give a short "
    "title for each step. Use plain, direct English."
)


class CookStepAI(OpenAIBase):
    title: str
    text: str


class CookStepsAI(OpenAIBase):
    steps: list[CookStepAI]


@cache
def features_version() -> str:
    """Changes when the code or vocabulary that builds features changes, so stored features are rebuilt."""
    digest = hashlib.sha256()
    for module in (rules, fingerprint_module, discover):
        digest.update(Path(module.__file__ or "").read_bytes())
    digest.update((Path(fingerprint_module.__file__ or "").parent / "vocabulary.json").read_bytes())
    return digest.hexdigest()[:16]


def _today() -> date:
    return datetime.now(UTC).date()


CHEF_CATEGORIES = ("texture", "sauce", "flavor")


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
                    canonical=rules.normalize_canonical((by_index.get(index) or {}).get("canonical")),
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
            ingredients=[
                IngredientFeature(p.index, p.line, rules.normalize_canonical(p.canonical), p.grams, p.optional, p.role)
                for p in parsed
            ],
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

    # -------------------------------------------------------- chef notes ---

    @staticmethod
    def chef_notes_problem(notes: ChefNotesCreate, line_count: int) -> str | None:
        if [e.category for e in notes.elevations] != list(CHEF_CATEGORIES):
            return "elevations"
        if not notes.steps:
            return "no steps"
        used = [n for step in notes.steps for n in step.ingredients]
        if any(n < 0 or n >= line_count for n in used) or len(used) != len(set(used)):
            return "ingredient index"
        titles = {step.title for step in notes.steps}
        if any(e.step is not None and e.step not in titles for e in notes.elevations):
            return "elevation step"
        return None

    def store_chef_notes(self, notes: list[ChefNotesCreate]) -> InsightLabelsResultOut:
        self.sync()
        features = {f.recipe_id: f for f in self.store.features()}
        result = InsightLabelsResultOut()
        accepted: list[StoredChefNotes] = []
        for item in notes:
            recipe_id = str(item.recipe_id)
            record = features.get(recipe_id)
            if record is None:
                result.unknown += 1
            elif record.fingerprint != item.fingerprint:
                result.stale += 1
            elif self.chef_notes_problem(item, len(record.ingredients)):
                result.invalid += 1
            else:
                data = item.model_dump(include={"summary", "elevations", "steps"})
                accepted.append(StoredChefNotes(recipe_id, item.fingerprint, item.model, data))
        self.store.upsert_chef_notes(accepted)
        result.stored = len(accepted)
        return result

    @staticmethod
    def _chef_elevations(data: dict, with_steps: bool) -> list[ChefElevationOut]:
        titles = [step["title"] for step in data["steps"]]
        return [
            ChefElevationOut(
                category=e["category"],
                title=e["title"],
                why=e["why"],
                how=e["how"],
                ingredients=e["ingredients"],
                step_index=titles.index(e["step"]) if with_steps and e.get("step") in titles else None,
            )
            for e in data["elevations"]
        ]

    def chef_notes_for_recipe(self, slug: str) -> ChefNotesOut:
        self.sync()
        record = self.store.feature_by_slug(slug)
        if record is None:
            return ChefNotesOut()
        stored = self.store.chef_notes(record.recipe_id).get(record.recipe_id)
        if stored is None:
            return ChefNotesOut()
        stale = stored.fingerprint != record.fingerprint
        steps: list[ChefStepOut] = []
        recipe = None if stale else self.group_repos.recipes.get_one(record.recipe_id, "id")
        if recipe is not None:
            # Chef note indexes count the non-empty ingredient lines, as recipe_lines() does.
            references = [
                i.reference_id
                for i in recipe.recipe_ingredient
                if fingerprint_module.clean_line(ingredient_text(i.original_text, i.display, i.note))
            ]
            steps = [
                ChefStepOut(
                    title=step["title"],
                    text=step["text"],
                    references=[references[n] for n in step["ingredients"] if n < len(references) and references[n]],
                )
                for step in stored.data["steps"]
            ]
        return ChefNotesOut(
            available=True,
            stale=stale,
            model=stored.model,
            summary=stored.data["summary"],
            elevations=self._chef_elevations(stored.data, with_steps=bool(steps)),
            steps=steps,
        )

    def chef_notes_list(self) -> list[ChefNotesListItem]:
        self.sync()
        features = {f.recipe_id: f for f in self.store.features()}
        items = [
            ChefNotesListItem(
                recipe_id=recipe_id,
                slug=features[recipe_id].slug,
                name=features[recipe_id].name,
                image=features[recipe_id].image,
                summary=stored.data["summary"],
                elevations=self._chef_elevations(stored.data, with_steps=False),
            )
            for recipe_id, stored in self.store.chef_notes().items()
            if recipe_id in features
        ]
        return sorted(items, key=lambda item: item.name.lower())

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
        self,
        slug: str,
        exclude: list[str] | None = None,
        base_grams: float | None = None,
        require: list[str] | None = None,
        avoid: list[str] | None = None,
    ) -> BlendOut:
        self.sync()
        record = self.store.feature_by_slug(slug)
        if record is None:
            return BlendOut()
        return self._blend(record.dish_key, exclude, base_grams, require, avoid)

    def recipe_weights(self, slug: str) -> RecipeWeightsOut:
        """Grams and the percentage of the base for each ingredient line of one recipe."""
        self.sync()
        record = self.store.feature_by_slug(slug)
        recipe = self.group_repos.recipes.get_one(slug, "slug")
        if record is None or recipe is None:
            return RecipeWeightsOut()
        # Feature indexes count the non-empty ingredient lines, as recipe_lines() does.
        references = [
            i.reference_id
            for i in recipe.recipe_ingredient
            if fingerprint_module.clean_line(ingredient_text(i.original_text, i.display, i.note))
        ]
        amounts = blend_math.amounts_for(record)
        # The same base as the blend of the dish (protein for bolognese), when the recipe has it.
        versions = [blend_math.amounts_for(f) for f in self.store.features() if f.dish_key == record.dish_key]
        base = blend_math.choose_base(versions) if len(versions) > 1 else None
        base_grams = blend_math.base_weight(amounts, base) if base else None
        if not base_grams:
            base = blend_math.choose_base([amounts])
            base_grams = blend_math.base_weight(amounts, base) if base else None
        group_role = (
            base.removeprefix(blend_math.GROUP_PREFIX) if base and base.startswith(blend_math.GROUP_PREFIX) else None
        )
        lines = []
        for item in record.ingredients:
            grams = item.grams if item.grams and item.grams > 0 else None
            is_base = bool(
                base
                and item.canonical
                and (item.role == group_role and not item.optional if group_role else item.canonical == base)
            )
            lines.append(
                RecipeWeightLineOut(
                    reference_id=references[item.index] if item.index < len(references) else None,
                    index=item.index,
                    canonical=item.canonical,
                    grams=round(grams, 1) if grams else None,
                    percent=round(100 * grams / base_grams, 1) if grams and base_grams else None,
                    role=item.role,
                    is_base=is_base,
                )
            )
        weighed = [line.grams for line in lines if line.grams]
        return RecipeWeightsOut(
            available=bool(weighed and base_grams),
            base_ingredient=group_role or base,
            base_role=group_role or amounts.roles.get(base or ""),
            base_is_group=group_role is not None,
            base_grams=round(base_grams, 1) if base_grams else None,
            total_grams=round(sum(weighed), 1) if weighed else None,
            weighed_lines=len(weighed),
            lines=lines,
        )

    def blend_for_dish(
        self,
        dish: str,
        exclude: list[str] | None = None,
        base_grams: float | None = None,
        require: list[str] | None = None,
        avoid: list[str] | None = None,
    ) -> BlendOut:
        self.sync()
        return self._blend(rules.dish_key(dish), exclude, base_grams, require, avoid)

    def _blend_result(
        self,
        dish_key: str,
        exclude: list[str] | None,
        base_grams: float | None,
        require: list[str] | None = None,
        avoid: list[str] | None = None,
    ) -> tuple[list[RecipeFeatures], blend_math.BlendResult | None]:
        members = self.store.features(dish_key)
        if len(members) < 2:
            return members, None
        clean = {rules.normalize_canonical(n) or "" for n in require or []} - {""}
        unwanted = {rules.normalize_canonical(n) or "" for n in avoid or []} - {""}
        return members, blend_math.blend(members, set(exclude or []), base_grams, clean, unwanted)

    @staticmethod
    def _dish_identity(members: list[RecipeFeatures]) -> tuple[str, str, str]:
        return Counter((m.dish, m.family, m.kind) for m in members).most_common(1)[0][0]

    def _blend(
        self,
        dish_key: str,
        exclude: list[str] | None,
        base_grams: float | None,
        require: list[str] | None = None,
        avoid: list[str] | None = None,
    ) -> BlendOut:
        members, result = self._blend_result(dish_key, exclude, base_grams, require, avoid)
        if result is None:
            return BlendOut(dish=members[0].dish if members else "")
        dish, family, kind = self._dish_identity(members)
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
                    weight=result.weights.get(r.recipe_id, 0.0),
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
                    weighted_presence=s.weighted_presence,
                    required=s.required,
                    avoided=s.avoided,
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

    # ----------------------------------------------------------- flavor ---

    def flavor_context(self) -> elevate_math.FlavorContext:
        """Corpus facts for the network, Elevate, and the planner; rebuilt only when stored features change."""
        revision = self.store.features_revision()
        key = str(self.group_id)
        with _context_lock:
            cached = _contexts.get(key)
        if cached and cached[0] == revision:
            return cached[1]
        context = elevate_math.build_context(self.store.features())
        with _context_lock:
            _contexts[key] = (revision, context)
        return context

    def network_for_dish(self, dish: str) -> NetworkOut:
        self.sync()
        members = self.store.features(rules.dish_key(dish))
        if len(members) < 2:
            return NetworkOut(dish=members[0].dish if members else "")
        result = network.dish_network(members, self.flavor_context().corpus)
        return NetworkOut(
            dish=self._dish_identity(members)[0],
            nodes=[NetworkNodeOut(**vars(n)) for n in result.nodes],
            edges=[NetworkEdgeOut(**vars(e)) for e in result.edges],
            groups=[IngredientGroupOut(**vars(g)) for g in result.groups],
            clusters=result.clusters,
        )

    @staticmethod
    def _elevate_out(result: elevate_math.ElevateResult, family: str, kind: str) -> ElevateOut:
        return ElevateOut(
            available=True,
            family=family,
            kind=kind,
            balance=[FlavorElementOut(**vars(b)) for b in result.balance],
            suggestions=[ElevateSuggestionOut(**vars(x)) for x in result.suggestions],
        )

    def elevate_recipe(self, slug: str, avoid: list[str] | None = None) -> ElevateOut:
        self.sync()
        record = self.store.feature_by_slug(slug)
        if record is None:
            return ElevateOut()
        result = elevate_math.elevate(
            self.flavor_context(),
            elevate_math.recipe_ingredients(record),
            record.family,
            record.kind,
            record.cuisine,
            avoid=set(avoid or []),
            month=_today().month,
        )
        return self._elevate_out(result, record.family, record.kind)

    def elevate_dish(
        self,
        dish: str,
        exclude: list[str] | None = None,
        require: list[str] | None = None,
        avoid: list[str] | None = None,
    ) -> ElevateOut:
        """Elevate for the combined recipe of a blend."""
        self.sync()
        members, result = self._blend_result(rules.dish_key(dish), exclude, None, require, avoid)
        if result is None:
            return ElevateOut()
        _, family, kind = self._dish_identity(members)
        cuisine = Counter(m.cuisine for m in members).most_common(1)[0][0]
        ingredients = [(s.canonical, s.role, False) for s in result.ingredients if s.in_combined]
        found = elevate_math.elevate(
            self.flavor_context(),
            ingredients,
            family,
            kind,
            cuisine,
            avoid=set(avoid or []),
            month=_today().month,
        )
        return self._elevate_out(found, family, kind)

    # ------------------------------------------------------------- cook ---

    def _recipe(self, recipe_id: str) -> RecipeOut | None:
        return self.group_repos.recipes.get_one(recipe_id, "id")

    @staticmethod
    def _recipe_card(recipe: RecipeFeatures) -> CookRecipeOut:
        return CookRecipeOut(id=recipe.recipe_id, slug=recipe.slug, name=recipe.name, image=recipe.image)

    def _ai_service(self) -> OpenAIService | None:
        try:
            service = OpenAIService(self.group_repos)
        except Exception:
            return None
        return service if service.default_provider is not None else None

    async def cook(self, dish: str, request: CookRequest) -> CookOut:
        self.sync()
        members, result = self._blend_result(
            rules.dish_key(dish),
            [str(x) for x in request.exclude],
            request.base_grams,
            request.require,
            request.avoid,
        )
        if result is None:
            return CookOut(dish=members[0].dish if members else "")
        dish_name = self._dish_identity(members)[0]
        combined = sorted(
            (s for s in result.ingredients if s.in_combined and s.combined_grams),
            key=lambda s: (not s.is_base, -(s.combined_grams or 0.0), s.canonical),
        )
        names = [s.canonical for s in combined]
        lead_id = cook_math.lead_version(result)
        by_id = {r.recipe_id: r for r in result.recipes}
        lead = by_id.get(lead_id) if lead_id else None
        lead_recipe = self._recipe(lead_id) if lead_id else None
        raw = (
            [(step.title or "", step.text or "") for step in (lead_recipe.recipe_instructions or [])]
            if lead_recipe
            else []
        )
        notes = cook_math.adaptation_notes(result, lead_id)
        ai = self._ai_service()
        out = CookOut(
            available=True,
            dish=dish_name,
            base_label=result.base_ingredient,
            base_is_group=result.base_is_group,
            base_grams=result.standard_base_grams,
            ingredients=[
                CookIngredientOut(
                    canonical=s.canonical, grams=s.combined_grams, percent=s.percent_median, is_base=s.is_base
                )
                for s in combined
            ],
            steps=[CookStepOut(**self._step_dict(step)) for step in cook_math.build_steps(raw, names)],
            lead=self._recipe_card(lead) if lead else None,
            leave_out=next((n.split(":", 1)[1].split(", ") for n in notes if n.startswith("leave-out:")), []),
            add=next((n.split(":", 1)[1].split(", ") for n in notes if n.startswith("add:")), []),
            ai_available=ai is not None,
        )
        if not request.use_ai or ai is None:
            return out
        references = sorted(
            (r for r in result.recipes if r.recipe_id in result.included),
            key=lambda r: (r.recipe_id != lead_id, -result.weights.get(r.recipe_id, 0.0), r.name),
        )[:3]
        sources = []
        for reference in references:
            full = self._recipe(reference.recipe_id)
            if full and full.recipe_instructions:
                steps = "\n".join(f"- {step.text}" for step in full.recipe_instructions if step.text)
                sources.append(f"Version: {reference.name}\n{steps}")
        message = (
            f"Dish: {dish_name}\nIngredients of the blend (grams):\n"
            + "\n".join(f"- {s.canonical}: {s.combined_grams:g} g" for s in combined)
            + "\n\nSteps of reference versions:\n\n"
            + "\n\n".join(sources)
        )
        try:
            written = await ai.get_response(COOK_PROMPT, message, response_schema=CookStepsAI)
        except Exception as error:
            self.logger.warning(f"insights: AI cook steps failed for {dish_name!r}: {error}")
            out.ai_error = error.__class__.__name__
            return out
        if written and written.steps:
            pairs = [(step.title, step.text) for step in written.steps]
            out.steps = [CookStepOut(**self._step_dict(step)) for step in cook_math.build_steps(pairs, names)]
            out.source = "ai"
            out.references = [self._recipe_card(r) for r in references]
            out.leave_out, out.add = [], []
        else:
            out.ai_error = "empty"
        return out

    @staticmethod
    def _step_dict(step: cook_math.CookStep) -> dict[str, Any]:
        return {
            "title": step.title,
            "text": step.text,
            "ingredients": step.ingredients,
            "timers": [CookTimerOut(label=t.label, seconds=t.seconds) for t in step.timers],
            "temperatures": step.temperatures,
        }

    # ------------------------------------------------------------- plan ---

    def plan(self, user_id: UUID4, request: PlanRequest) -> PlanOut:
        self.sync()
        recipes = self.store.features()
        session_id = self._session(user_id)
        swipes, _, _ = self._taste_swipes(user_id, session_id)
        cravings = [planner.Craving(c.facet, c.value.strip().lower()) for c in request.cravings]
        avoid = [planner.Craving(c.facet, c.value.strip().lower()) for c in request.avoid]
        # What the cook told Discover this week always counts, like the cravings typed here.
        asked_cravings, asked_avoid = self._asks(session_id)
        for extra, target in ((asked_cravings, cravings), (asked_avoid, avoid)):
            known = {(c.facet, c.value) for c in cravings + avoid}
            target.extend(c for c in extra if (c.facet, c.value) not in known)
        predictions: dict[str, float] = {}
        ratings = self.store.ratings(session_id)
        if swipes or ratings:
            result = discover.evaluate(session_id, recipes, swipes, count=1, ratings=ratings)
            predictions = {rid: p for rid, (p, _) in result.predictions.items()}
            if request.use_profile:
                known = {(c.facet, c.value) for c in cravings + avoid}
                for trait in result.traits:
                    if trait.facet not in PLAN_FACETS or (trait.facet, trait.value) in known:
                        continue
                    if trait.status == "likes":
                        cravings.append(planner.Craving(trait.facet, trait.value))
                    elif trait.status == "dislikes":
                        avoid.append(planner.Craving(trait.facet, trait.value))
        start = request.start_date or _today()
        planned = planner.plan_week(
            recipes,
            predictions,
            request.nights,
            cravings,
            avoid,
            start.month,
            families=tuple(request.families) or planner.DEFAULT_FAMILIES,
            slots=[str(s) if s else None for s in request.slots],
            exclude={str(x) for x in request.exclude},
            terms=[night[:5] for night in request.night_terms],
        )
        context = self.flavor_context()
        avoid_terms = {c.value for c in avoid if c.facet == "ingredient"}
        nights = []
        for night in planned.nights:
            recipe = night.recipe
            found = elevate_math.elevate(
                context,
                elevate_math.recipe_ingredients(recipe),
                recipe.family,
                recipe.kind,
                recipe.cuisine,
                avoid=avoid_terms,
                month=start.month,
            )
            twist = next(
                (x for kind in TWIST_ORDER for x in found.suggestions if x.kind == kind),
                None,
            )
            nights.append(
                PlanNightOut(
                    date=start + timedelta(days=night.position),
                    recipe_id=recipe.recipe_id,
                    slug=recipe.slug,
                    name=recipe.name,
                    image=recipe.image,
                    family=recipe.family,
                    kind=recipe.kind,
                    cuisine=recipe.cuisine,
                    main_ingredient=recipe.main_ingredient,
                    predicted_like=night.predicted_like,
                    reasons=[PlanReasonOut(kind=r.kind, values=r.values, number=r.number) for r in night.reasons],
                    perishables=night.perishables,
                    twist=ElevateSuggestionOut(**vars(twist)) if twist else None,
                    locked=night.locked,
                )
            )
        return PlanOut(
            nights=nights,
            shared=[PlanSharedOut(ingredient=k, nights=v) for k, v in planned.shared.items()],
            single_use=planned.single_use,
            cravings=[PlanTraitIn(facet=c.facet, value=c.value) for c in cravings],
            avoid=[PlanTraitIn(facet=c.facet, value=c.value) for c in avoid],
            candidates=planned.candidates,
        )

    # ---------------------------------------------------------- discover ---

    def _session(self, user_id: UUID4) -> str:
        return self.store.active_session(user_id) or self.store.start_session(user_id)

    def _asks(self, session_id: str) -> tuple[list[planner.Craving], list[planner.Craving]]:
        cravings, avoid = self.store.asks(session_id)
        return (
            [planner.Craving(c["facet"], c["value"]) for c in cravings],
            [planner.Craving(c["facet"], c["value"]) for c in avoid],
        )

    @staticmethod
    def _ask_matches(
        recipes: list[RecipeFeatures], cravings: list[planner.Craving], avoid: list[planner.Craving]
    ) -> tuple[dict[str, int], set[str]]:
        craved: dict[str, int] = {}
        avoided: set[str] = set()
        if not cravings and not avoid:
            return craved, avoided
        for recipe in recipes:
            names = network.ingredient_set(recipe)
            if any(c.matches(recipe, names) for c in avoid):
                avoided.add(recipe.recipe_id)
            elif matches := sum(1 for c in cravings if c.matches(recipe, names)):
                craved[recipe.recipe_id] = matches
        return craved, avoided

    @staticmethod
    def _ask_options(recipes: list[RecipeFeatures]) -> list[DiscoverAskOptionOut]:
        """Things to offer for "craving?" and "leave out?": main ingredients, dish types, cuisines, ingredients."""
        counts: Counter[tuple[str, str]] = Counter()
        ingredients: Counter[str] = Counter()
        for recipe in recipes:
            for facet_name, value in (
                ("main", recipe.main_ingredient),
                ("kind", recipe.kind),
                ("cuisine", recipe.cuisine),
            ):
                if value and value not in {"other", "unknown", "none", "general"}:
                    counts[(facet_name, value)] += 1
            ingredients.update(n for n in network.ingredient_set(recipe) if n not in STAPLES)
        options = [
            DiscoverAskOptionOut(facet=f, value=v, recipes=n) for (f, v), n in counts.items() if n >= ASK_MIN_RECIPES
        ]
        options.sort(key=lambda o: (ASK_FACETS.index(o.facet), -o.recipes, o.value))
        options += [
            DiscoverAskOptionOut(facet="ingredient", value=name, recipes=n)
            for name, n in ingredients.most_common(ASK_INGREDIENTS)
            if n >= max(2, min(ASK_INGREDIENT_MIN_RECIPES, len(recipes) // 50))
        ]
        return options

    def set_asks(self, user_id: UUID4, data: DiscoverAsksUpdate) -> DiscoverStateOut:
        session_id = self._session(user_id)

        def clean(items: list[PlanTraitIn]) -> list[dict]:
            seen: set[tuple[str, str]] = set()
            out = []
            for item in items:
                value = " ".join(item.value.strip().lower().split())
                if value and (item.facet, value) not in seen:
                    seen.add((item.facet, value))
                    out.append({"facet": item.facet, "value": value})
            return out

        cravings = clean(data.cravings)
        avoid = clean(data.avoid)
        # The same thing cannot be both wanted and left out; the newest answer (leave out) wins.
        left_out = {(a["facet"], a["value"]) for a in avoid}
        cravings = [c for c in cravings if (c["facet"], c["value"]) not in left_out]
        self.store.set_asks(session_id, cravings, avoid)
        return self.discover_state(user_id)

    def set_rating(self, user_id: UUID4, data: DiscoverRatingUpdate) -> DiscoverStateOut:
        key = discover.trait_key(data.facet, data.value.strip().lower(), data.parent)
        if key is None:
            raise ValueError("unknown trait")
        self.store.set_rating(self._session(user_id), key, data.rating)
        return self.discover_state(user_id)

    def _taste_swipes(self, user_id: UUID4, session_id: str) -> tuple[list[tuple[str, str]], set[str], set[str]]:
        """The swipes for the taste model, the recipes that are not new cards, and the user's favorites.

        Favorites count as likes before the swipes of this week. A like of this week on a recipe that is no
        longer a favorite counts as a skip. Favorites and the recipes whose newest swipe in any week is a
        dislike are not shown as new cards.
        """
        favorites = self.store.favorite_ids(user_id)
        session = [(s.recipe_id, s.choice) for s in self.store.swipes(session_id)]
        swiped = {recipe_id for recipe_id, _ in session}
        taste = [(recipe_id, DiscoverChoice.like.value) for recipe_id in sorted(favorites - swiped)]
        for recipe_id, choice in session:
            if choice == DiscoverChoice.like.value and recipe_id not in favorites:
                choice = DiscoverChoice.skip.value
            taste.append((recipe_id, choice))
        passed = {r for r, c in self.store.latest_choices(user_id).items() if c == DiscoverChoice.dislike.value}
        return taste, (passed | favorites) - swiped, favorites

    def discover_state(self, user_id: UUID4, cards: int = 3) -> DiscoverStateOut:
        self.sync()
        self.backfill_favorites(user_id)
        session_id = self._session(user_id)
        recipes = self.store.features()
        swipes = [(s.recipe_id, s.choice) for s in self.store.swipes(session_id)]
        taste, hidden, favorites = self._taste_swipes(user_id, session_id)
        asked_cravings, asked_avoid = self._asks(session_id)
        craved, avoided = self._ask_matches(recipes, asked_cravings, asked_avoid)
        result = discover.evaluate(
            session_id,
            recipes,
            taste,
            count=cards,
            craved=craved,
            avoided=avoided | hidden,
            ratings=self.store.ratings(session_id),
        )
        self.store.save_predictions(session_id, [(recipe_id, p, i) for recipe_id, (p, i) in result.predictions.items()])
        choices = Counter(choice for _, choice in swipes)
        started = self.store.session_started(session_id)
        return DiscoverStateOut(
            session_started=datetime.fromtimestamp(started, tz=UTC) if started else None,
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
                    craved=r.recipe_id in result.craved,
                    favorite=r.recipe_id in favorites,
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
                    craved=c.craved,
                )
                for c in result.candidates
            ],
            cravings=[PlanTraitIn(facet=c.facet, value=c.value) for c in asked_cravings],
            avoid=[PlanTraitIn(facet=c.facet, value=c.value) for c in asked_avoid],
            ask_options=self._ask_options(recipes),
            rateable=[DiscoverRateableOut(facet=f, value=v, parent=p, recipes=n) for f, v, p, n in result.rateable],
            excluded_recipes=len(avoided),
        )

    def swipe(self, user_id: UUID4, recipe_id: UUID4, choice: DiscoverChoice) -> DiscoverStateOut:
        self.sync()
        if self.store.feature_by_slug(str(recipe_id)) is None:
            raise ValueError("unknown recipe")
        session_id = self._session(user_id)
        created_favorite = False
        if choice == DiscoverChoice.like:
            created_favorite = self.set_favorite(user_id, str(recipe_id), True)
        self.store.add_swipe(session_id, str(recipe_id), choice.value, created_favorite)
        return self.discover_state(user_id)

    def undo(self, user_id: UUID4) -> DiscoverStateOut:
        session_id = self._session(user_id)
        removed = self.store.remove_last_swipe(session_id)
        if removed is not None:
            swipe, created_favorite = removed
            if swipe.choice == DiscoverChoice.like.value and created_favorite:
                self.set_favorite(user_id, swipe.recipe_id, False)
        return self.discover_state(user_id)

    # --------------------------------------------------------- favorites ---

    def set_favorite(self, user_id: UUID4, recipe_id: str, favorite: bool) -> bool:
        """Set the user's Mealie favorite for a recipe, as the favorites API does. Return True if it changed."""
        ratings = self.group_repos.user_ratings
        current = ratings.get_by_user_and_recipe(user_id, UUID(recipe_id))
        if current is None:
            if not favorite:
                return False
            ratings.create(UserRatingSave(user_id=user_id, recipe_id=recipe_id, rating=None, is_favorite=True))
            return True
        if current.is_favorite == favorite:
            return False
        current.is_favorite = favorite
        ratings.update(current.id, current)
        return True

    def backfill_favorites(self, user_id: UUID4) -> int:
        """Make each recipe that the user liked in Discover a favorite. Runs once for each user.

        A recipe counts when its newest swipe in any week is a like. A like of the active week that
        makes a favorite is marked, so undo of that swipe removes the favorite again.
        """
        key = f"{FAVORITES_BACKFILL}:{user_id}"
        if self.store.meta(key):
            return 0
        recipes = {m.recipe_id for m in self.store.recipe_markers()}
        active = self.store.active_session(user_id)
        positions = self.store.session_like_positions(active) if active else {}
        added = 0
        for recipe_id, choice in self.store.latest_choices(user_id).items():
            if choice != DiscoverChoice.like.value or recipe_id not in recipes:
                continue
            if self.set_favorite(user_id, recipe_id, True):
                added += 1
                if active and recipe_id in positions:
                    self.store.mark_created_favorite(active, positions[recipe_id])
        self.store.set_meta(key, str(time.time()))
        if added:
            self.logger.info(f"insights: made {added} Discover likes into favorites for user {user_id}")
        return added

    # -------------------------------------------------------------- find ---

    def _sync_for_find(self) -> None:
        group = str(self.group_id)
        now = time.monotonic()
        if now - _find_synced.get(group, -FIND_SYNC_SECONDS) < FIND_SYNC_SECONDS:
            return
        if self.sync(wait=False):
            _find_synced[group] = now

    def find(self, user_id: UUID4, household_id: UUID4 | None, query: FindQuery) -> FindOut:
        """Filter the group's recipes and count every facet value with the other filters applied."""
        self._sync_for_find()
        self.backfill_favorites(user_id)
        session_id = self.store.active_session(user_id)
        items = finder.build_items(
            self.store.find_rows(user_id, household_id),
            self.store.find_features(),
            self.store.latest_choices(user_id),
            self.store.predictions(session_id) if session_id else {},
        )
        terms = query.q.lower().split()
        filters = finder.FindFilters(
            facets={
                "cuisine": set(query.cuisine),
                "family": set(query.family),
                "kind": set(query.kind),
                "main_ingredient": set(query.main_ingredient),
                "source": set(query.source),
            },
            flags={name for name in finder.FLAGS if getattr(query, name, False)},
            include_passed=query.include_passed,
            terms=terms,
        )
        result = finder.search(items, filters)
        ordered = finder.sort_items(result.items, query.sort.value, terms, query.seed)
        start = (query.page - 1) * query.per_page
        page = ordered[start : start + query.per_page]

        facets = []
        for name in finder.FACETS:
            selected = filters.facets[name]
            values = {item.facet(name) for item in items} | selected
            counts = result.facet_counts[name]
            facets.append(
                FindFacetOut(
                    name=name,
                    values=sorted(
                        (
                            FindFacetValueOut(
                                value=value,
                                label=finder.facet_label(name, value),
                                count=counts[value],
                                selected=value in selected,
                            )
                            for value in values
                        ),
                        key=lambda v: (-v.count, v.label.lower()),
                    ),
                )
            )
        total = len(result.items)
        return FindOut(
            total=total,
            page=query.page,
            per_page=query.per_page,
            total_pages=(total + query.per_page - 1) // query.per_page,
            seed=query.seed,
            items=[
                FindRecipeOut(
                    recipe_id=item.row.recipe_id,
                    slug=item.row.slug,
                    name=item.row.name,
                    image=item.row.image,
                    favorite=item.row.favorite,
                    passed=item.passed,
                    rating=item.row.user_rating or item.row.rating,
                    total_minutes=item.minutes,
                    last_made=item.row.last_made,
                    source=item.source,
                    source_name=finder.source_name(item.source),
                    family=item.family,
                    kind=item.kind,
                    cuisine=item.cuisine,
                    main_ingredient=item.main_ingredient,
                    vegetarian=item.vegetarian,
                )
                for item in page
            ],
            facets=facets,
            flags=FindFlagsOut(**{name: result.flag_counts[name] for name in finder.FLAGS}),
        )

    # -------------------------------------------------------- best match ---

    def best_match_positions(self, user_id: UUID4, seed: str | None = None) -> dict[str, int]:
        """The position of each recipe of the group in the Best match order for the user.

        All requests with the same seed get the same ranking for a time, so the pages of one listing agree.
        """
        key = (str(self.group_id), str(user_id), seed or "")
        positions = best_match.cached(key)
        if positions is not None:
            return positions
        session_id = self.store.active_session(user_id)
        if session_id:
            taste, _, _ = self._taste_swipes(user_id, session_id)
            ratings = self.store.ratings(session_id)
        else:
            taste = [(recipe_id, DiscoverChoice.like.value) for recipe_id in sorted(self.store.favorite_ids(user_id))]
            ratings = {}
        predictions = discover.predict(self.store.find_features(), taste, ratings) if taste or ratings else {}
        passed = {r for r, c in self.store.latest_choices(user_id).items() if c == DiscoverChoice.dislike.value}
        positions = best_match.rank(self.store.match_rows(user_id), predictions, passed)
        best_match.remember(key, positions, seeded=bool(seed))
        return positions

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
            service = InsightsService(group_repos, group_repos, group.id)
            service.sync()
            members = service.store.group_user_ids()
            for user_id in service.store.discover_user_ids() & members:
                service.backfill_favorites(UUID(user_id))


def start_background_sync() -> None:
    """Build missing features after startup, so the first request does not wait for a full sync."""

    def run() -> None:
        try:
            sync_all_groups()
        except Exception:
            get_logger().exception("insights: background sync failed")

    threading.Thread(target=run, name="insights-sync", daemon=True).start()
