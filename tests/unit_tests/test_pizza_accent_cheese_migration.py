import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from tests.utils.alembic_reader import ALEMBIC_MIGRATIONS, import_file


def _migration():
    path = next(ALEMBIC_MIGRATIONS.glob("*b3c1a7e5d2f4*.py"))
    return import_file("add_pizza_accent_cheese", path)


def test_migration_sets_accent_placement_on_cheeses() -> None:
    engine = sa.create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            connection.execute(
                sa.text("CREATE TABLE pizza_components (id CHAR(32) PRIMARY KEY, key VARCHAR, slot VARCHAR)")
            )
            connection.execute(sa.text("CREATE TABLE pizza_build_parts (id CHAR(32) PRIMARY KEY)"))
            rows = [("gorgonzola", "cheese"), ("pecorino", "cheese"), ("my_cheese", "cheese"), ("bbq", "sauce")]
            for i, (key, slot) in enumerate(rows):
                connection.execute(
                    sa.text("INSERT INTO pizza_components VALUES (:id, :key, :slot)"),
                    {"id": str(i) * 32, "key": key, "slot": slot},
                )

            with Operations.context(MigrationContext.configure(connection)):
                _migration().upgrade()

            placement = dict(connection.execute(sa.text("SELECT key, accent_placement FROM pizza_components")).all())
            columns = {c["name"] for c in sa.inspect(connection).get_columns("pizza_build_parts")}
    finally:
        engine.dispose()

    assert placement == {"gorgonzola": "under", "pecorino": "after", "my_cheese": None, "bbq": None}
    assert {"role", "placement"} <= columns
