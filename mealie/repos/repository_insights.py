"""Storage for recipe insights (blends and Discover).

Insights data lives in its own SQLite file in the data directory, apart from
the main Mealie database. The main database keeps the upstream schema, so a
switch back to an upstream Mealie image needs no migration.
"""

import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from mealie.core.config import get_app_dirs
from mealie.db.models.household.household_to_recipe import HouseholdToRecipe
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.users.user_to_recipe import UserToRecipe
from mealie.db.models.users.users import User
from mealie.services.insights.features import IngredientFeature, RecipeFeatures

INSIGHTS_DB = "insights.db"
SCHEMA_VERSION = "1"

metadata = sa.MetaData()

labels_table = sa.Table(
    "insight_labels",
    metadata,
    sa.Column("recipe_id", sa.String, primary_key=True),
    sa.Column("group_id", sa.String, nullable=False, index=True),
    sa.Column("fingerprint", sa.String, nullable=False),
    sa.Column("model", sa.String, nullable=False),
    sa.Column("labeled_at", sa.Float, nullable=False),
    sa.Column("data", sa.Text, nullable=False),
)

features_table = sa.Table(
    "insight_features",
    metadata,
    sa.Column("recipe_id", sa.String, primary_key=True),
    sa.Column("group_id", sa.String, nullable=False, index=True),
    sa.Column("slug", sa.String, nullable=False),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("image", sa.String),
    sa.Column("recipe_updated", sa.String, nullable=False),
    sa.Column("fingerprint", sa.String, nullable=False),
    sa.Column("source", sa.String, nullable=False),
    sa.Column("dish", sa.String, nullable=False),
    sa.Column("dish_key", sa.String, nullable=False, index=True),
    sa.Column("variant", sa.String, nullable=False),
    sa.Column("family", sa.String, nullable=False),
    sa.Column("kind", sa.String, nullable=False),
    sa.Column("cuisine", sa.String, nullable=False),
    sa.Column("main_ingredient", sa.String, nullable=False),
    sa.Column("vegetarian", sa.Boolean, nullable=False),
    sa.Column("ingredients", sa.Text, nullable=False),
    sa.Column("prior_information", sa.Float, nullable=False, default=0.0),
    sa.Column("computed_at", sa.Float, nullable=False),
)

sessions_table = sa.Table(
    "discover_sessions",
    metadata,
    sa.Column("id", sa.String, primary_key=True),
    sa.Column("user_id", sa.String, nullable=False, index=True),
    sa.Column("group_id", sa.String, nullable=False),
    sa.Column("active", sa.Boolean, nullable=False),
    sa.Column("created_at", sa.Float, nullable=False),
    sa.Column("updated_at", sa.Float, nullable=False),
)

swipes_table = sa.Table(
    "discover_swipes",
    metadata,
    sa.Column("session_id", sa.String, primary_key=True),
    sa.Column("position", sa.Integer, primary_key=True),
    sa.Column("recipe_id", sa.String, nullable=False),
    sa.Column("choice", sa.String, nullable=False),
    sa.Column("created_at", sa.Float, nullable=False),
)

predictions_table = sa.Table(
    "discover_predictions",
    metadata,
    sa.Column("session_id", sa.String, primary_key=True),
    sa.Column("recipe_id", sa.String, primary_key=True),
    sa.Column("predicted_like", sa.Float, nullable=False),
    sa.Column("information", sa.Float, nullable=False),
)

asks_table = sa.Table(
    "discover_asks",
    metadata,
    sa.Column("session_id", sa.String, primary_key=True),
    sa.Column("cravings", sa.Text, nullable=False),
    sa.Column("avoid", sa.Text, nullable=False),
    sa.Column("updated_at", sa.Float, nullable=False),
)

# A like swipe that made the recipe a favorite. Undo of that swipe removes the favorite again.
swipe_favorites_table = sa.Table(
    "discover_swipe_favorites",
    metadata,
    sa.Column("session_id", sa.String, primary_key=True),
    sa.Column("position", sa.Integer, primary_key=True),
)

ratings_table = sa.Table(
    "discover_ratings",
    metadata,
    sa.Column("session_id", sa.String, primary_key=True),
    sa.Column("trait", sa.String, primary_key=True),
    sa.Column("rating", sa.Integer, nullable=False),
    sa.Column("updated_at", sa.Float, nullable=False),
)

chef_notes_table = sa.Table(
    "insight_chef_notes",
    metadata,
    sa.Column("recipe_id", sa.String, primary_key=True),
    sa.Column("group_id", sa.String, nullable=False, index=True),
    sa.Column("fingerprint", sa.String, nullable=False),
    sa.Column("model", sa.String, nullable=False),
    sa.Column("written_at", sa.Float, nullable=False),
    sa.Column("data", sa.Text, nullable=False),
)

meta_table = sa.Table(
    "insight_meta",
    metadata,
    sa.Column("key", sa.String, primary_key=True),
    sa.Column("value", sa.String, nullable=False),
)

_create_lock = threading.Lock()


@cache
def insights_engine(path: str) -> Engine:
    engine = sa.create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 30})

    @sa.event.listens_for(engine, "connect")
    def _pragmas(connection, _record) -> None:  # type: ignore[no-untyped-def]
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with _create_lock:
        metadata.create_all(engine)
        with engine.begin() as conn:
            conn.execute(
                sa.insert(meta_table).prefix_with("OR IGNORE").values(key="schema_version", value=SCHEMA_VERSION)
            )
    return engine


@dataclass
class RecipeMarker:
    recipe_id: str
    slug: str
    name: str
    image: str | None
    updated: str


@dataclass
class StoredLabel:
    recipe_id: str
    fingerprint: str
    model: str
    data: dict


@dataclass
class StoredChefNotes:
    recipe_id: str
    fingerprint: str
    model: str
    data: dict


@dataclass
class Swipe:
    position: int
    recipe_id: str
    choice: str


@dataclass
class FindRecipeRow:
    """What Find needs about one recipe from the Mealie database, for one user and household."""

    recipe_id: str
    slug: str
    name: str
    image: str | None
    org_url: str | None
    total_time: str | None
    total_time_seconds: int | None
    prep_time_seconds: int | None
    perform_time_seconds: int | None
    rating: float | None
    user_rating: float | None
    favorite: bool
    last_made: datetime | None
    created_at: datetime | None


@dataclass
class MatchRow:
    """What Best match needs about one recipe from the Mealie database, for one user."""

    recipe_id: str
    has_image: bool
    favorite: bool
    user_rating: float | None
    rating: float | None
    created_at: datetime | None


@dataclass
class FindFeatureRow:
    recipe_id: str
    dish: str
    family: str
    kind: str
    cuisine: str
    main_ingredient: str
    vegetarian: bool


class RepositoryInsights:
    """Insights data for one group. Reads recipe markers from the Mealie session."""

    def __init__(self, session: Session, group_id: UUID, data_dir: Path | None = None) -> None:
        self.session = session
        self.group_id = str(group_id)
        self.engine = insights_engine(str((data_dir or get_app_dirs().DATA_DIR) / INSIGHTS_DB))

    # ----------------------------------------------------------- recipes ---

    def recipe_markers(self) -> list[RecipeMarker]:
        rows = self.session.execute(
            sa.select(RecipeModel.id, RecipeModel.slug, RecipeModel.name, RecipeModel.image, RecipeModel.updated_at)
            .where(RecipeModel.group_id == UUID(self.group_id))
            .where(RecipeModel.slug.is_not(None))
        ).all()
        return [
            RecipeMarker(str(r.id), r.slug, r.name, r.image, r.updated_at.isoformat() if r.updated_at else "")
            for r in rows
        ]

    def find_rows(self, user_id: UUID, household_id: UUID | None) -> list[FindRecipeRow]:
        """Every recipe in the group with the user's favorite and rating and the household's last made date."""
        user_link = sa.and_(UserToRecipe.recipe_id == RecipeModel.id, UserToRecipe.user_id == user_id)
        household_link = sa.and_(
            HouseholdToRecipe.recipe_id == RecipeModel.id, HouseholdToRecipe.household_id == household_id
        )
        rows = self.session.execute(
            sa.select(
                RecipeModel.id,
                RecipeModel.slug,
                RecipeModel.name,
                RecipeModel.image,
                RecipeModel.org_url,
                RecipeModel.total_time,
                RecipeModel.total_time_seconds,
                RecipeModel.prep_time_seconds,
                RecipeModel.perform_time_seconds,
                RecipeModel.rating,
                RecipeModel.last_made,
                RecipeModel.created_at,
                UserToRecipe.rating.label("user_rating"),
                UserToRecipe.is_favorite,
                HouseholdToRecipe.last_made.label("household_last_made"),
            )
            .outerjoin(UserToRecipe, user_link)
            .outerjoin(HouseholdToRecipe, household_link)
            .where(RecipeModel.group_id == UUID(self.group_id))
            .where(RecipeModel.slug.is_not(None))
        ).all()
        return [
            FindRecipeRow(
                recipe_id=str(r.id),
                slug=r.slug,
                name=r.name or "",
                image=r.image,
                org_url=r.org_url,
                total_time=r.total_time,
                total_time_seconds=r.total_time_seconds,
                prep_time_seconds=r.prep_time_seconds,
                perform_time_seconds=r.perform_time_seconds,
                rating=r.rating if r.rating and r.rating > 0 else None,
                user_rating=r.user_rating if r.user_rating and r.user_rating > 0 else None,
                favorite=bool(r.is_favorite),
                last_made=r.household_last_made or r.last_made,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def match_rows(self, user_id: UUID) -> list[MatchRow]:
        """Every recipe in the group with the user's favorite and rating."""
        user_link = sa.and_(UserToRecipe.recipe_id == RecipeModel.id, UserToRecipe.user_id == user_id)
        rows = self.session.execute(
            sa.select(
                RecipeModel.id,
                RecipeModel.image,
                RecipeModel.rating,
                RecipeModel.created_at,
                UserToRecipe.rating.label("user_rating"),
                UserToRecipe.is_favorite,
            )
            .outerjoin(UserToRecipe, user_link)
            .where(RecipeModel.group_id == UUID(self.group_id))
        ).all()
        return [
            MatchRow(
                recipe_id=str(r.id),
                has_image=bool(r.image),
                favorite=bool(r.is_favorite),
                user_rating=r.user_rating if r.user_rating and r.user_rating > 0 else None,
                rating=r.rating if r.rating and r.rating > 0 else None,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def favorite_ids(self, user_id: UUID) -> set[str]:
        rows = self.session.execute(
            sa.select(UserToRecipe.recipe_id)
            .join(RecipeModel, RecipeModel.id == UserToRecipe.recipe_id)
            .where(UserToRecipe.user_id == user_id)
            .where(UserToRecipe.is_favorite.is_(True))
            .where(RecipeModel.group_id == UUID(self.group_id))
        ).scalars()
        return {str(r) for r in rows}

    def group_user_ids(self) -> set[str]:
        rows = self.session.execute(sa.select(User.id).where(User.group_id == UUID(self.group_id))).scalars()
        return {str(r) for r in rows}

    # ------------------------------------------------------------ labels ---

    def upsert_labels(self, labels: list[StoredLabel]) -> None:
        if not labels:
            return
        now = time.time()
        with self.engine.begin() as conn:
            for label in labels:
                values = {
                    "group_id": self.group_id,
                    "fingerprint": label.fingerprint,
                    "model": label.model,
                    "labeled_at": now,
                    "data": json.dumps(label.data),
                }
                updated = conn.execute(
                    sa.update(labels_table).where(labels_table.c.recipe_id == label.recipe_id).values(**values)
                )
                if not updated.rowcount:
                    conn.execute(sa.insert(labels_table).values(recipe_id=label.recipe_id, **values))

    def labels(self) -> dict[str, StoredLabel]:
        with self.engine.connect() as conn:
            rows = conn.execute(sa.select(labels_table).where(labels_table.c.group_id == self.group_id)).all()
        return {r.recipe_id: StoredLabel(r.recipe_id, r.fingerprint, r.model, json.loads(r.data)) for r in rows}

    # -------------------------------------------------------- chef notes ---

    def upsert_chef_notes(self, notes: list[StoredChefNotes]) -> None:
        if not notes:
            return
        now = time.time()
        with self.engine.begin() as conn:
            conn.execute(
                sa.delete(chef_notes_table).where(chef_notes_table.c.recipe_id.in_([n.recipe_id for n in notes]))
            )
            conn.execute(
                sa.insert(chef_notes_table),
                [
                    {
                        "recipe_id": n.recipe_id,
                        "group_id": self.group_id,
                        "fingerprint": n.fingerprint,
                        "model": n.model,
                        "written_at": now,
                        "data": json.dumps(n.data),
                    }
                    for n in notes
                ],
            )

    def chef_notes(self, recipe_id: str | None = None) -> dict[str, StoredChefNotes]:
        query = sa.select(chef_notes_table).where(chef_notes_table.c.group_id == self.group_id)
        if recipe_id is not None:
            query = query.where(chef_notes_table.c.recipe_id == recipe_id)
        with self.engine.connect() as conn:
            rows = conn.execute(query).all()
        return {r.recipe_id: StoredChefNotes(r.recipe_id, r.fingerprint, r.model, json.loads(r.data)) for r in rows}

    # ---------------------------------------------------------- features ---

    def feature_markers(self) -> dict[str, tuple[str, str, str]]:
        """recipe_id -> (recipe_updated, fingerprint, source)."""
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(
                    features_table.c.recipe_id,
                    features_table.c.recipe_updated,
                    features_table.c.fingerprint,
                    features_table.c.source,
                ).where(features_table.c.group_id == self.group_id)
            ).all()
        return {r.recipe_id: (r.recipe_updated, r.fingerprint, r.source) for r in rows}

    def upsert_features(self, records: list[RecipeFeatures]) -> None:
        if not records:
            return
        now = time.time()
        with self.engine.begin() as conn:
            ids = [r.recipe_id for r in records]
            conn.execute(sa.delete(features_table).where(features_table.c.recipe_id.in_(ids)))
            conn.execute(
                sa.insert(features_table),
                [
                    {
                        "recipe_id": r.recipe_id,
                        "group_id": self.group_id,
                        "slug": r.slug,
                        "name": r.name,
                        "image": r.image,
                        "recipe_updated": r.recipe_updated,
                        "fingerprint": r.fingerprint,
                        "source": r.source,
                        "dish": r.dish,
                        "dish_key": r.dish_key,
                        "variant": r.variant,
                        "family": r.family,
                        "kind": r.kind,
                        "cuisine": r.cuisine,
                        "main_ingredient": r.main_ingredient,
                        "vegetarian": r.vegetarian,
                        "ingredients": json.dumps(r.ingredients_json()),
                        "prior_information": r.prior_information,
                        "computed_at": now,
                    }
                    for r in records
                ],
            )

    def delete_features(self, recipe_ids: list[str]) -> None:
        if not recipe_ids:
            return
        with self.engine.begin() as conn:
            conn.execute(sa.delete(features_table).where(features_table.c.recipe_id.in_(recipe_ids)))
            conn.execute(sa.delete(labels_table).where(labels_table.c.recipe_id.in_(recipe_ids)))
            conn.execute(sa.delete(chef_notes_table).where(chef_notes_table.c.recipe_id.in_(recipe_ids)))
            conn.execute(sa.delete(predictions_table).where(predictions_table.c.recipe_id.in_(recipe_ids)))

    def features(self, dish_key: str | None = None) -> list[RecipeFeatures]:
        query = sa.select(features_table).where(features_table.c.group_id == self.group_id)
        if dish_key is not None:
            query = query.where(features_table.c.dish_key == dish_key)
        with self.engine.connect() as conn:
            rows = conn.execute(query).all()
        return [self._to_features(r) for r in rows]

    def find_features(self) -> dict[str, FindFeatureRow]:
        """The facets of every recipe, without ingredients."""
        c = features_table.c
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(c.recipe_id, c.dish, c.family, c.kind, c.cuisine, c.main_ingredient, c.vegetarian).where(
                    c.group_id == self.group_id
                )
            ).all()
        return {
            r.recipe_id: FindFeatureRow(
                r.recipe_id, r.dish, r.family, r.kind, r.cuisine, r.main_ingredient, bool(r.vegetarian)
            )
            for r in rows
        }

    def features_revision(self) -> tuple[int, float]:
        """Changes whenever stored features change: their number and the time of the last rebuild."""
        with self.engine.connect() as conn:
            count, latest = conn.execute(
                sa.select(sa.func.count(), sa.func.max(features_table.c.computed_at)).where(
                    features_table.c.group_id == self.group_id
                )
            ).one()
        return int(count or 0), float(latest or 0.0)

    def feature_by_slug(self, slug: str) -> RecipeFeatures | None:
        with self.engine.connect() as conn:
            row = conn.execute(
                sa.select(features_table)
                .where(features_table.c.group_id == self.group_id)
                .where(sa.or_(features_table.c.slug == slug, features_table.c.recipe_id == slug))
            ).first()
        return self._to_features(row) if row else None

    @staticmethod
    def _to_features(row: sa.Row) -> RecipeFeatures:
        return RecipeFeatures(
            recipe_id=row.recipe_id,
            slug=row.slug,
            name=row.name,
            image=row.image,
            recipe_updated=row.recipe_updated,
            fingerprint=row.fingerprint,
            source=row.source,
            dish=row.dish,
            dish_key=row.dish_key,
            variant=row.variant,
            family=row.family,
            kind=row.kind,
            cuisine=row.cuisine,
            main_ingredient=row.main_ingredient,
            vegetarian=bool(row.vegetarian),
            ingredients=[IngredientFeature(**i) for i in json.loads(row.ingredients)],
            prior_information=row.prior_information,
        )

    def meta(self, key: str) -> str | None:
        with self.engine.connect() as conn:
            query = sa.select(meta_table.c.value).where(meta_table.c.key == f"{self.group_id}:{key}")
            return conn.execute(query).scalar()

    def set_meta(self, key: str, value: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(sa.delete(meta_table).where(meta_table.c.key == f"{self.group_id}:{key}"))
            conn.execute(sa.insert(meta_table).values(key=f"{self.group_id}:{key}", value=value))

    # ---------------------------------------------------------- discover ---

    def active_session(self, user_id: UUID) -> str | None:
        with self.engine.connect() as conn:
            return conn.execute(
                sa.select(sessions_table.c.id)
                .where(sessions_table.c.user_id == str(user_id))
                .where(sessions_table.c.group_id == self.group_id)
                .where(sessions_table.c.active.is_(True))
                .order_by(sessions_table.c.created_at.desc())
            ).scalar()

    def session_started(self, session_id: str) -> float | None:
        with self.engine.connect() as conn:
            return conn.execute(
                sa.select(sessions_table.c.created_at).where(sessions_table.c.id == session_id)
            ).scalar()

    def start_session(self, user_id: UUID) -> str:
        now = time.time()
        session_id = str(uuid4())
        with self.engine.begin() as conn:
            conn.execute(
                sa.update(sessions_table)
                .where(sessions_table.c.user_id == str(user_id))
                .where(sessions_table.c.group_id == self.group_id)
                .values(active=False)
            )
            conn.execute(
                sa.insert(sessions_table).values(
                    id=session_id,
                    user_id=str(user_id),
                    group_id=self.group_id,
                    active=True,
                    created_at=now,
                    updated_at=now,
                )
            )
        return session_id

    def swipes(self, session_id: str) -> list[Swipe]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(swipes_table).where(swipes_table.c.session_id == session_id).order_by(swipes_table.c.position)
            ).all()
        return [Swipe(r.position, r.recipe_id, r.choice) for r in rows]

    def add_swipe(self, session_id: str, recipe_id: str, choice: str, created_favorite: bool = False) -> int:
        now = time.time()
        with self.engine.begin() as conn:
            position = conn.execute(
                sa.select(sa.func.coalesce(sa.func.max(swipes_table.c.position), 0)).where(
                    swipes_table.c.session_id == session_id
                )
            ).scalar_one()
            conn.execute(
                sa.insert(swipes_table).values(
                    session_id=session_id, position=position + 1, recipe_id=recipe_id, choice=choice, created_at=now
                )
            )
            if created_favorite:
                conn.execute(sa.insert(swipe_favorites_table).values(session_id=session_id, position=position + 1))
            conn.execute(sa.update(sessions_table).where(sessions_table.c.id == session_id).values(updated_at=now))
        return position + 1

    def mark_created_favorite(self, session_id: str, position: int) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                sa.insert(swipe_favorites_table)
                .prefix_with("OR IGNORE")
                .values(session_id=session_id, position=position)
            )

    def remove_last_swipe(self, session_id: str) -> tuple[Swipe, bool] | None:
        """Remove the newest swipe. Return it and whether that swipe made the recipe a favorite."""
        with self.engine.begin() as conn:
            row = conn.execute(
                sa.select(swipes_table)
                .where(swipes_table.c.session_id == session_id)
                .order_by(swipes_table.c.position.desc())
                .limit(1)
            ).first()
            if row is None:
                return None
            favorite_link = sa.and_(
                swipe_favorites_table.c.session_id == session_id, swipe_favorites_table.c.position == row.position
            )
            created_favorite = conn.execute(sa.delete(swipe_favorites_table).where(favorite_link)).rowcount > 0
            conn.execute(
                sa.delete(swipes_table)
                .where(swipes_table.c.session_id == session_id)
                .where(swipes_table.c.position == row.position)
            )
        return Swipe(row.position, row.recipe_id, row.choice), created_favorite

    def latest_choices(self, user_id: UUID) -> dict[str, str]:
        """The newest swipe choice for each recipe, over all Discover sessions of the user in this group."""
        latest = (
            sa.select(
                swipes_table.c.recipe_id,
                swipes_table.c.choice,
                sa.func.row_number()
                .over(
                    partition_by=swipes_table.c.recipe_id,
                    order_by=(swipes_table.c.created_at.desc(), swipes_table.c.position.desc()),
                )
                .label("n"),
            )
            .join(sessions_table, sessions_table.c.id == swipes_table.c.session_id)
            .where(sessions_table.c.user_id == str(user_id))
            .where(sessions_table.c.group_id == self.group_id)
            .subquery()
        )
        with self.engine.connect() as conn:
            rows = conn.execute(sa.select(latest.c.recipe_id, latest.c.choice).where(latest.c.n == 1)).all()
        return {r.recipe_id: r.choice for r in rows}

    def session_like_positions(self, session_id: str) -> dict[str, int]:
        """recipe_id -> position of its like swipe in the session."""
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(swipes_table.c.recipe_id, swipes_table.c.position)
                .where(swipes_table.c.session_id == session_id)
                .where(swipes_table.c.choice == "like")
            ).all()
        return {r.recipe_id: r.position for r in rows}

    def discover_user_ids(self) -> set[str]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(sessions_table.c.user_id).where(sessions_table.c.group_id == self.group_id).distinct()
            ).scalars()
            return set(rows)

    def predictions(self, session_id: str) -> dict[str, float]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa.select(predictions_table.c.recipe_id, predictions_table.c.predicted_like).where(
                    predictions_table.c.session_id == session_id
                )
            ).all()
        return {r.recipe_id: r.predicted_like for r in rows}

    def asks(self, session_id: str) -> tuple[list[dict], list[dict]]:
        """What the cook said they crave and want to leave out this week: [{facet, value}] each."""
        with self.engine.connect() as conn:
            row = conn.execute(sa.select(asks_table).where(asks_table.c.session_id == session_id)).first()
        if row is None:
            return [], []
        return json.loads(row.cravings), json.loads(row.avoid)

    def set_asks(self, session_id: str, cravings: list[dict], avoid: list[dict]) -> None:
        now = time.time()
        with self.engine.begin() as conn:
            conn.execute(sa.delete(asks_table).where(asks_table.c.session_id == session_id))
            conn.execute(
                sa.insert(asks_table).values(
                    session_id=session_id, cravings=json.dumps(cravings), avoid=json.dumps(avoid), updated_at=now
                )
            )
            conn.execute(sa.update(sessions_table).where(sessions_table.c.id == session_id).values(updated_at=now))

    def ratings(self, session_id: str) -> dict[str, int]:
        with self.engine.connect() as conn:
            rows = conn.execute(sa.select(ratings_table).where(ratings_table.c.session_id == session_id)).all()
        return {r.trait: r.rating for r in rows}

    def set_rating(self, session_id: str, trait: str, rating: int | None) -> None:
        """Rate a trait from -2 to 2; None removes the rating."""
        now = time.time()
        with self.engine.begin() as conn:
            conn.execute(
                sa.delete(ratings_table)
                .where(ratings_table.c.session_id == session_id)
                .where(ratings_table.c.trait == trait)
            )
            if rating is not None:
                conn.execute(
                    sa.insert(ratings_table).values(session_id=session_id, trait=trait, rating=rating, updated_at=now)
                )
            conn.execute(sa.update(sessions_table).where(sessions_table.c.id == session_id).values(updated_at=now))

    def save_predictions(self, session_id: str, values: list[tuple[str, float, float]]) -> None:
        with self.engine.begin() as conn:
            conn.execute(sa.delete(predictions_table).where(predictions_table.c.session_id == session_id))
            if values:
                conn.execute(
                    sa.insert(predictions_table),
                    [
                        {"session_id": session_id, "recipe_id": r, "predicted_like": p, "information": i}
                        for r, p, i in values
                    ],
                )
