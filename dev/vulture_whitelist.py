# Names vulture can't see being used: framework hooks called by pydantic, SQLAlchemy, FastAPI and
# alembic. Read by dev/scripts/quality.py (`mise run py:quality`); never imported.
from vulture.whitelist_utils import Whitelist

_ = Whitelist()

# pydantic
_.model_config
_.model_post_init
_.__get_pydantic_core_schema__
_.__get_pydantic_json_schema__

# MealieModel hooks (mealie/schema/_mealie/mealie_model.py)
_.loader_options
_._searchable_properties
_._normalize_search
_._fuzzy_similarity_threshold

# SQLAlchemy
_.__tablename__
_.__table_args__
_.__mapper_args__

# alembic migrations
_.revision
_.down_revision
_.branch_labels
_.depends_on
_.upgrade
_.downgrade
