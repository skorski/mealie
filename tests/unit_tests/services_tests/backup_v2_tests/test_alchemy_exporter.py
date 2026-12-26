import json

from mealie.core.config import get_app_settings
from mealie.db.models._model_base import SqlAlchemyBase
from mealie.db.models._model_utils.datetime import NaiveDateTime
from mealie.services.backups_v2.alchemy_exporter import AlchemyExporter
from tests.utils.alembic_reader import alembic_versions


def test_alchemy_exporter():
    settings = get_app_settings()
    exporter = AlchemyExporter(settings.DB_URL)
    data = exporter.dump()

    assert data["alembic_version"] == alembic_versions()
    assert json.dumps(data, indent=4)  # Make sure data is json-serializable

    exporter.engine.dispose()


def test_every_datetime_column_survives_a_backup():
    """Restores rebuild datetimes by column name, so an unregistered one comes back as a string.

    The failure is silent at backup time and only shows up on restore, so this asserts the two stay
    in step rather than waiting for someone to notice a broken restore.
    """
    datetime_columns = {
        column.name
        for table in SqlAlchemyBase.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, NaiveDateTime)
    }

    unregistered = datetime_columns - AlchemyExporter.look_for_datetime
    assert not unregistered, (
        f"datetime columns missing from AlchemyExporter.look_for_datetime: {sorted(unregistered)}. "
        "Add them, or they will restore as strings."
    )


def test_convert_types_keeps_json_columns():
    exporter = AlchemyExporter(get_app_settings().DB_URL)
    row = {
        "review_reasons": ["missing_grams:Flour", "no_flour_weight"],
        "flour_mix": {"bread_flour": 0.8, "whole_wheat": 0.2},
        "derived_at": "2026-01-02T03:04:05",
        "strand_options": [3, 4],
    }

    converted = exporter.convert_types(row)
    exporter.engine.dispose()

    assert converted["review_reasons"] == ["missing_grams:Flour", "no_flour_weight"]
    assert converted["flour_mix"] == {"bread_flour": 0.8, "whole_wheat": 0.2}
    assert converted["strand_options"] == [3, 4]
    assert converted["derived_at"].year == 2026
