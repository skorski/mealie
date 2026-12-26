from sqlalchemy import select

from mealie.core import root_logger
from mealie.db.db_setup import session_context
from mealie.db.models.group.group import Group
from mealie.services.baking.baking_service import BakingService
from mealie.services.pizza.pizza_service import PizzaService

MAX_RECIPES_PER_RUN = 500


def backfill_baking_profiles(limit: int = MAX_RECIPES_PER_RUN) -> None:
    """Derive baking profiles for new, changed or stale recipes, a few hundred per run."""
    logger = root_logger.get_logger()
    with session_context() as session:
        group_ids = list(session.scalars(select(Group.id)))
        remaining = limit
        for group_id in group_ids:
            if remaining <= 0:
                break
            service = BakingService(session, group_id)
            stale = service.stale_recipe_ids()[:remaining]
            if stale:
                report = service.sync(stale)
                remaining -= report["checked"]
                logger.info(f"Baking profiles for group {group_id}: {report}")
            pizza = PizzaService(session, group_id)
            if remaining > 0 and pizza.has_components():
                missing = pizza.missing_profile_ids()[:remaining]
                if missing:
                    pizza_report = pizza.sync(missing)
                    remaining -= pizza_report["checked"]
                    logger.info(f"Pizza profiles for group {group_id}: {pizza_report}")
