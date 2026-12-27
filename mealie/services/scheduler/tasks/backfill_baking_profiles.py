import threading

from sqlalchemy import select

from mealie.core import root_logger
from mealie.db.db_setup import session_context
from mealie.db.models.group.group import Group
from mealie.services.baking.baking_service import BakingService
from mealie.services.baking.defaults import seed_missing_defaults
from mealie.services.pizza.pizza_service import PizzaService

MAX_RECIPES_PER_RUN = 500


def _take(ids: list, remaining: float) -> list:
    return ids if remaining == float("inf") else ids[: int(remaining)]


def start_startup_backfill() -> None:
    """After startup, seed the defaults and read all stale recipes at once, so the pages are ready soon."""

    def run() -> None:
        try:
            seed_missing_defaults()
            backfill_baking_profiles(limit=None)
        except Exception:
            root_logger.get_logger().exception("Bread and Pizza startup backfill failed")

    threading.Thread(target=run, name="bread-pizza-backfill", daemon=True).start()


def backfill_baking_profiles(limit: int | None = MAX_RECIPES_PER_RUN) -> None:
    """Derive baking profiles for new, changed or stale recipes. The scheduler reads a few hundred recipes
    per run. A limit of None reads all of them."""
    logger = root_logger.get_logger()
    with session_context() as session:
        group_ids = list(session.scalars(select(Group.id)))
        remaining = limit if limit is not None else float("inf")
        for group_id in group_ids:
            if remaining <= 0:
                break
            service = BakingService(session, group_id)
            stale = _take(service.stale_recipe_ids(), remaining)
            if stale:
                report = service.sync(stale)
                remaining -= report["checked"]
                logger.info(f"Baking profiles for group {group_id}: {report}")
            pizza = PizzaService(session, group_id)
            if remaining > 0 and pizza.has_components():
                missing = _take(pizza.missing_profile_ids(), remaining)
                if missing:
                    pizza_report = pizza.sync(missing)
                    remaining -= pizza_report["checked"]
                    logger.info(f"Pizza profiles for group {group_id}: {pizza_report}")


def seed_bread_and_pizza_defaults() -> None:
    """Give each group without pizza data the Baker formulas and all pizza data, one time."""
    seed_missing_defaults()
