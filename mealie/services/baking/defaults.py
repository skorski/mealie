"""Default Bread and Pizza data.

Each group gets the Baker formulas and the full pizza data one time: when it has no pizza styles and no
pizza components. A group that has pizza data is never seeded again, so recipes that a user deletes stay
deleted. The seeders add only what is missing. Components added to the seed later reach groups that have
pizza data through a one-time top-up, and so do Baker formulas and styles added later.
"""

import threading
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mealie.core import root_logger
from mealie.db.db_setup import session_context
from mealie.db.models.group.group import Group
from mealie.db.models.pizza.pizza import PizzaComponentModel, PizzaStyleModel
from mealie.db.models.users.users import User
from mealie.lang.providers import get_locale_provider
from mealie.repos.all_repositories import get_repositories
from mealie.services.baking.seeder import BakingSeeder
from mealie.services.pizza.seeder import PizzaSeeder
from mealie.services.recipe.recipe_service import RecipeService

_lock = threading.Lock()


def needs_defaults(session: Session, group_id: UUID) -> bool:
    for model in (PizzaStyleModel, PizzaComponentModel):
        if session.scalar(select(func.count()).select_from(model).where(model.group_id == group_id)):
            return False
    return True


def _owner_id(session: Session, group_id: UUID) -> UUID | None:
    """The oldest administrator of the group, else its oldest user. The seeded recipes belong to this user."""
    return session.scalar(
        select(User.id)
        .where(User.group_id == group_id, User.household_id.is_not(None))
        .order_by(User.admin.desc(), User.created_at, User.id)
        .limit(1)
    )


def _recipe_service(session: Session, group_id: UUID) -> RecipeService | None:
    """A recipe service that acts as the group owner. Seeded recipes belong to this user."""
    owner_id = _owner_id(session, group_id)
    if owner_id is None:
        return None
    group_repos = get_repositories(session, group_id=group_id, household_id=None)
    user = group_repos.users.get_one(owner_id)
    if user is None:
        return None
    household = group_repos.households.get_one(user.household_id)
    if household is None:
        return None
    repos = get_repositories(session, group_id=group_id, household_id=household.id)
    return RecipeService(repos, user, household, translator=get_locale_provider(None))


def seed_group_defaults(session: Session, group_id: UUID) -> bool:
    """Add the Baker formulas and all pizza data to a group that has no pizza data. Return True if it ran."""
    if not needs_defaults(session, group_id):
        return False
    recipe_service = _recipe_service(session, group_id)
    if recipe_service is None:
        return False
    repos = recipe_service.repos
    logger = root_logger.get_logger()
    baking = BakingSeeder(session, repos, group_id).seed_all(recipe_service)
    pizza = PizzaSeeder(session, repos, group_id).seed_all(recipe_service, include_references=True)
    logger.info(
        f"Bread and Pizza defaults for group {group_id}: Baker {baking.created} created, pizza {pizza.created} created"
    )
    return True


def top_up_group(session: Session, group_id: UUID) -> int:
    """Add the seed's later recipes, styles, pizza components and pairs to a group that already has pizza
    data. Each one is added one time, so a deleted item does not come back."""
    if needs_defaults(session, group_id):
        return 0
    repos = get_repositories(session, group_id=group_id, household_id=None)
    created = 0
    pending = BakingSeeder(session, repos, group_id).pending_recipe_keys()
    if pending and (recipe_service := _recipe_service(session, group_id)):
        seeder = BakingSeeder(session, recipe_service.repos, group_id)
        created += seeder.seed_recipes(recipe_service, only=set(pending)).created
    return created + PizzaSeeder(session, repos, group_id).top_up()


def seed_missing_defaults() -> int:
    """Seed every group that has no pizza data and top up the rest. Return the number of groups seeded."""
    logger = root_logger.get_logger()
    seeded = 0
    with _lock, session_context() as session:
        for group_id in list(session.scalars(select(Group.id))):
            try:
                seeded += seed_group_defaults(session, group_id)
                top_up_group(session, group_id)
            except Exception:
                session.rollback()
                logger.exception(f"Bread and Pizza defaults failed for group {group_id}")
    return seeded
