import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from tests.utils.alembic_reader import ALEMBIC_MIGRATIONS, import_file

GROUP = "a" * 32
FOODS = {"bbq": "1" * 32, "feta": "2" * 32, "goat_cheese": "3" * 32, "peach": "4" * 32, "lm_mozz": "5" * 32}


def _migration():
    path = next(ALEMBIC_MIGRATIONS.glob("*7fde13b0aaf9*.py"))
    return import_file("add_pizza_component_melt", path)


def test_migration_sets_melt_and_adds_reviewed_links() -> None:
    engine = sa.create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            connection.execute(
                sa.text(
                    "CREATE TABLE pizza_components (id CHAR(32) PRIMARY KEY, group_id CHAR(32), key VARCHAR,"
                    " slot VARCHAR, food_id CHAR(32))"
                )
            )
            connection.execute(
                sa.text(
                    "CREATE TABLE food_affinities (id CHAR(32) PRIMARY KEY, group_id CHAR(32), food_a_id CHAR(32),"
                    " food_b_id CHAR(32), source VARCHAR, level INTEGER, strength FLOAT, is_clash BOOLEAN,"
                    " note VARCHAR, created_at DATETIME, update_at DATETIME)"
                )
            )
            slots = {"bbq": "sauce", "feta": "cheese", "goat_cheese": "cheese", "peach": "topping", "lm_mozz": "cheese"}
            for i, (key, food) in enumerate(FOODS.items()):
                connection.execute(
                    sa.text("INSERT INTO pizza_components VALUES (:id, :g, :key, :slot, :food)"),
                    {"id": str(i) * 32, "g": GROUP, "key": key, "slot": slots[key], "food": food},
                )
            # bbq and feta already have a curated row, so the reviewed clash is not added again
            connection.execute(
                sa.text(
                    "INSERT INTO food_affinities (id, group_id, food_a_id, food_b_id, source, level, is_clash)"
                    " VALUES (:id, :g, :a, :b, 'curated', 1, 0)"
                ),
                {"id": "f" * 32, "g": GROUP, "a": FOODS["bbq"], "b": FOODS["feta"]},
            )

            with Operations.context(MigrationContext.configure(connection)):
                _migration().upgrade()

            melt = dict(connection.execute(sa.text("SELECT key, melt FROM pizza_components")).all())
            links = connection.execute(
                sa.text("SELECT food_a_id, food_b_id, level, is_clash FROM food_affinities ORDER BY food_a_id")
            ).all()
    finally:
        engine.dispose()

    assert melt == {"bbq": None, "feta": 0, "goat_cheese": 1, "peach": None, "lm_mozz": 3}
    assert [tuple(r) for r in links] == [
        (FOODS["bbq"], FOODS["feta"], 1, 0),
        (FOODS["bbq"], FOODS["goat_cheese"], None, 1),
        (FOODS["goat_cheese"], FOODS["peach"], 2, 0),
    ]
