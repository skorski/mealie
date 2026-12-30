"""add pizza component melt and reviewed pairs

Revision ID: 7fde13b0aaf9
Revises: 1f92c11ab956
Create Date: 2026-12-30 17:00:00.000000

"""

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from mealie.db.models._model_utils.guid import GUID

# revision identifiers, used by Alembic.
revision = "7fde13b0aaf9"
down_revision: str | None = "1f92c11ab956"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

# Frozen copies of the seed data at this revision (components.json "melt" and affinities.json "reviewed").
MELT = {
    "fresh_mozz": 3,
    "lm_mozz": 3,
    "brick": 3,
    "provolone": 3,
    "fontina": 3,
    "goat_cheese": 1,
    "gorgonzola": 1,
    "smoked_gouda": 2,
    "pecorino": 1,
    "feta": 0,
    "cheddar": 2,
    "smoked_mozz": 3,
    "stracciatella": 1,
    "hard_cheese": 1,
}

PAIRS = [
    ("anchovy", "hot_peppers", 2),
    ("anchovy", "sweet_corn", 2),
    ("artichoke", "soppressata", 2),
    ("arugula", "peach", 2),
    ("arugula", "soppressata", 2),
    ("bacon", "hot_peppers", 2),
    ("bacon", "kale", 2),
    ("bacon", "mustard_sauce", 2),
    ("bbq", "smoked_mozz", 2),
    ("bechamel", "nduja", 2),
    ("bratwurst", "mustard_sauce", 2),
    ("bratwurst", "sauerkraut", 3),
    ("brick", "crushed_tomato", 2),
    ("broccoli_rabe", "giardiniera", 2),
    ("broccoli_rabe", "peach", 2),
    ("broccoli_rabe", "pulled_pork", 2),
    ("broccoli_rabe", "roasted_garlic", 2),
    ("broccoli_rabe", "soppressata", 2),
    ("burrata", "hot_peppers", 2),
    ("burrata", "soppressata", 2),
    ("caramelized_onion", "chili_crisp", 2),
    ("caramelized_onion", "hot_peppers", 2),
    ("caramelized_onion", "mustard_sauce", 2),
    ("caramelized_onion", "nduja", 2),
    ("caramelized_onion", "pickled_jalapeno", 2),
    ("caramelized_onion", "sauerkraut", 2),
    ("caramelized_onion", "smoked_mozz", 3),
    ("caramelized_onion", "soppressata", 3),
    ("cherry_tomato", "hot_peppers", 2),
    ("cherry_tomato", "nduja", 2),
    ("cherry_tomato", "pepperoni", 2),
    ("cherry_tomato", "roasted_pepper", 2),
    ("cherry_tomato", "smoked_mozz", 2),
    ("cherry_tomato", "soppressata", 2),
    ("chili_crisp", "fennel_sausage", 2),
    ("chili_crisp", "pepperoni", 2),
    ("chili_crisp", "pineapple", 2),
    ("chili_crisp", "soppressata", 2),
    ("crushed_tomato", "roasted_garlic", 2),
    ("fennel_sausage", "fig_jam", 2),
    ("fennel_sausage", "hot_peppers", 2),
    ("fennel_sausage", "kale", 2),
    ("fennel_sausage", "mustard_sauce", 2),
    ("fennel_sausage", "olive", 2),
    ("fennel_sausage", "pickled_jalapeno", 2),
    ("fennel_sausage", "smoked_mozz", 2),
    ("fontina", "kale", 2),
    ("giardiniera", "ham", 2),
    ("giardiniera", "roasted_pepper", 2),
    ("goat_cheese", "peach", 2),
    ("hot_honey", "hot_peppers", 2),
    ("hot_honey", "mortadella", 2),
    ("hot_honey", "pickled_jalapeno", 2),
    ("hot_peppers", "olive", 2),
    ("hot_peppers", "peach", 2),
    ("hot_peppers", "pepperoni", 3),
    ("hot_peppers", "roasted_garlic", 2),
    ("hot_peppers", "roasted_pepper", 2),
    ("hot_peppers", "vodka_sauce", 2),
    ("lamb_sausage", "peach", 2),
    ("mortadella", "vodka_sauce", 2),
    ("mushroom", "smoked_mozz", 2),
    ("nduja", "sweet_corn", 2),
    ("peach", "pickled_jalapeno", 3),
    ("peach", "smoked_mozz", 3),
    ("peach", "soppressata", 2),
    ("pear", "soppressata", 2),
    ("pepper_jam", "soppressata", 2),
    ("pickled_jalapeno", "roasted_pepper", 2),
    ("pickled_jalapeno", "soppressata", 2),
    ("pickled_onion", "pulled_pork", 2),
    ("pickled_onion", "soppressata", 2),
    ("pineapple", "soppressata", 3),
    ("pistachio", "soppressata", 2),
    ("prosciutto", "roasted_pepper", 2),
    ("prosciutto", "sweet_corn", 2),
    ("roasted_pepper", "soppressata", 2),
]

CLASHES = [
    ("anchovy", "cheddar"),
    ("anchovy", "pepper_jam"),
    ("anchovy", "pulled_pork"),
    ("artichoke", "bbq"),
    ("balsamic", "bbq"),
    ("basil_pesto", "bbq_drizzle"),
    ("basil_pesto", "bratwurst"),
    ("basil_pesto", "cheddar"),
    ("basil_pesto", "pepper_jam"),
    ("bbq", "broccoli_rabe"),
    ("bbq", "feta"),
    ("bbq", "giardiniera"),
    ("bbq", "goat_cheese"),
    ("bbq", "mortadella"),
    ("bbq", "nduja"),
    ("bbq", "prosciutto"),
    ("bbq", "sauerkraut"),
    ("bbq", "stracciatella"),
    ("bbq_drizzle", "bechamel"),
    ("bbq_drizzle", "crushed_tomato"),
    ("bbq_drizzle", "miso_garlic_sauce"),
    ("bbq_drizzle", "mustard_sauce"),
    ("bbq_drizzle", "pear"),
    ("bbq_drizzle", "ricotta_cream"),
    ("bbq_drizzle", "vodka_sauce"),
    ("beet", "crushed_tomato"),
    ("beet", "giardiniera"),
    ("beet", "mustard_sauce"),
    ("beet", "smoked_gouda"),
    ("chicken", "fig_jam"),
    ("clam", "feta"),
    ("clam", "pear"),
    ("cooked_tomato", "pear"),
    ("dill_pickle", "fig_jam"),
    ("dill_pickle", "goat_cheese"),
    ("dill_pickle", "pepper_jam"),
    ("dill_pickle", "vodka_sauce"),
    ("feta", "miso_garlic_sauce"),
    ("feta", "mustard_sauce"),
    ("feta", "vodka_sauce"),
    ("fig_jam", "giardiniera"),
    ("fig_jam", "sauerkraut"),
    ("fig_jam", "tzatziki"),
    ("giardiniera", "gorgonzola"),
    ("goat_cheese", "mustard_sauce"),
    ("gorgonzola", "vodka_sauce"),
    ("miso_garlic_sauce", "tzatziki"),
    ("mushroom", "pineapple"),
    ("mustard_sauce", "pineapple"),
    ("pineapple", "vodka_sauce"),
    ("pulled_pork", "vodka_sauce"),
]


def generate_id() -> str:
    return GUID.convert_value_to_guid(GUID.generate(), op.get_bind().dialect)  # type: ignore


def _uuid(value) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def upgrade():
    with op.batch_alter_table("pizza_components", schema=None) as batch_op:
        batch_op.add_column(sa.Column("melt", sa.Integer(), nullable=True))

    conn = op.get_bind()
    for key, melt in MELT.items():
        conn.execute(
            sa.text("UPDATE pizza_components SET melt = :melt WHERE key = :key AND slot = 'cheese' AND melt IS NULL"),
            {"melt": melt, "key": key},
        )

    # groups that were seeded before this revision get the reviewed pairs and clashes, as a new seed would
    foods: dict = {}
    for group_id, key, food_id in conn.execute(sa.text("SELECT group_id, key, food_id FROM pizza_components")):
        foods.setdefault(group_id, {})[key] = food_id
    now = datetime.now(UTC).replace(tzinfo=None)
    rows = [(a, b, level, False) for a, b, level in PAIRS] + [(a, b, None, True) for a, b in CLASHES]
    for group_id, food_of in foods.items():
        existing = {
            frozenset((_uuid(x), _uuid(y)))
            for x, y in conn.execute(
                sa.text(
                    "SELECT food_a_id, food_b_id FROM food_affinities WHERE group_id = :group_id AND source = 'curated'"
                ),
                {"group_id": group_id},
            )
        }
        for a, b, level, is_clash in rows:
            if a not in food_of or b not in food_of:
                continue
            x, y = food_of[a], food_of[b]
            pair = frozenset((_uuid(x), _uuid(y)))
            if len(pair) < 2 or pair in existing:
                continue
            existing.add(pair)
            if _uuid(y) < _uuid(x):
                x, y = y, x
            conn.execute(
                sa.text(
                    "INSERT INTO food_affinities"
                    " (id, group_id, food_a_id, food_b_id, source, level, is_clash, created_at, update_at)"
                    " VALUES (:id, :group_id, :a, :b, 'curated', :level, :is_clash, :now, :now)"
                ),
                {
                    "id": generate_id(),
                    "group_id": group_id,
                    "a": x,
                    "b": y,
                    "level": level,
                    "is_clash": is_clash,
                    "now": now,
                },
            )


def downgrade():
    # the reviewed pairs and clashes stay; they are ordinary curated rows
    with op.batch_alter_table("pizza_components", schema=None) as batch_op:
        batch_op.drop_column("melt")
