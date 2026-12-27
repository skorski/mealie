import pytest
from fastapi.testclient import TestClient

from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut
from mealie.schema.recipe.recipe_ingredient import RecipeIngredient
from mealie.schema.response.pagination import OrderDirection, PaginationQuery
from mealie.services.insights import best_match, discover
from mealie.services.insights.insights_service import InsightsService
from tests.utils import api_routes
from tests.utils.fixture_schemas import TestUser


@pytest.fixture(autouse=True)
def clear_best_match_cache():
    best_match.clear_cache()
    yield
    best_match.clear_cache()


def create_recipe(user: TestUser, name: str, lines: list[str] | None = None) -> RecipeOut:
    return user.repos.recipes.create(
        RecipeDraft(
            user_id=user.user_id,
            group_id=user.group_id,
            name=name,
            recipe_ingredient=[RecipeIngredient(note=line) for line in lines or ["1 cup flour"]],
        )
    )


def fake_taste(monkeypatch: pytest.MonkeyPatch, likes: dict[str, float]) -> None:
    """Replace the taste model with fixed like probabilities."""
    monkeypatch.setattr(discover, "predict", lambda recipes, swipes, ratings=None: dict(likes))


def best_match_slugs(api_client: TestClient, user: TestUser, **params) -> list[str]:
    params = {"orderBy": "match", "paginationSeed": "seed", "perPage": -1} | params
    response = api_client.get(api_routes.recipes, params=params, headers=user.token)
    assert response.status_code == 200
    return [r["slug"] for r in response.json()["items"]]


def pass_in_discover(user: TestUser, recipe: RecipeOut) -> None:
    store = InsightsService(user.repos, user.repos, user._group_id).store
    week = store.active_session(user.user_id) or store.start_session(user.user_id)
    store.add_swipe(week, str(recipe.id), "dislike")


def test_best_match_ranks_by_taste_favorites_ratings_and_passes(
    api_client: TestClient, unique_user_fn_scoped: TestUser, monkeypatch: pytest.MonkeyPatch
):
    user = unique_user_fn_scoped
    liked, plain, rated, favorite, passed = (create_recipe(user, f"Dish {name}") for name in "ABCDE")
    fake_taste(
        monkeypatch,
        {str(liked.id): 0.9, str(plain.id): 0.7, str(rated.id): 0.6, str(favorite.id): 0.5, str(passed.id): 0.8},
    )
    api_client.post(api_routes.users_id_favorites_slug(user.user_id, favorite.slug), headers=user.token)
    api_client.post(api_routes.users_id_ratings_slug(user.user_id, rated.slug), json={"rating": 5}, headers=user.token)
    pass_in_discover(user, passed)

    # 0.9 | 0.5 + favorite 0.3 | 0.6 + 5 stars 0.16 | 0.7 | 0.8 - pass 0.4
    assert best_match_slugs(api_client, user) == [liked.slug, favorite.slug, rated.slug, plain.slug, passed.slug]


def test_best_match_pages_agree_and_filters_apply(
    api_client: TestClient, unique_user_fn_scoped: TestUser, monkeypatch: pytest.MonkeyPatch
):
    user = unique_user_fn_scoped
    recipes = [create_recipe(user, f"Soup {i}") for i in range(7)]
    taco_night = create_recipe(user, "Taco Night")
    zest_bowl = create_recipe(user, "Zest Bowl", ["1 tbsp taco seasoning"])
    likes = {str(r.id): 0.1 * i for i, r in enumerate(recipes)} | {str(taco_night.id): 0.1, str(zest_bowl.id): 0.99}
    fake_taste(monkeypatch, likes)
    api_client.post(api_routes.users_id_favorites_slug(user.user_id, recipes[0].slug), headers=user.token)

    everything = best_match_slugs(api_client, user)
    assert len(everything) == len(set(everything)) == 9
    pages = [best_match_slugs(api_client, user, page=page, perPage=4) for page in (1, 2, 3)]
    assert [slug for page in pages for slug in page] == everything

    # A favorite made during a listing does not move the recipes of the same listing between pages.
    api_client.post(api_routes.users_id_favorites_slug(user.user_id, recipes[1].slug), headers=user.token)
    assert best_match_slugs(api_client, user, page=2, perPage=4) == pages[1]
    assert best_match_slugs(api_client, user, paginationSeed="new").index(recipes[1].slug) < everything.index(
        recipes[1].slug
    )

    chosen = [recipes[2], recipes[5], zest_bowl]
    query_filter = "id IN [" + ", ".join(f'"{r.id}"' for r in chosen) + "]"
    assert best_match_slugs(api_client, user, queryFilter=query_filter) == [
        zest_bowl.slug,
        recipes[5].slug,
        recipes[2].slug,
    ]

    # A search keeps its relevance first: a name match comes before an ingredient match.
    assert best_match_slugs(api_client, user, search="taco") == [taco_night.slug, zest_bowl.slug]


def test_best_match_without_a_user_ranking_is_newest_first(unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    recipes = [create_recipe(user, f"Bread {i}") for i in range(3)]
    newest = user.repos.recipes.page_all(PaginationQuery(order_by="created_at", order_direction=OrderDirection.desc))

    fallback = user.repos.recipes.page_all(PaginationQuery(order_by="match", order_direction=OrderDirection.asc))
    assert [r.slug for r in fallback.items] == [r.slug for r in newest.items]
    assert {r.slug for r in fallback.items} == {r.slug for r in recipes}


def test_best_match_for_a_user_without_taste_data(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    older, rated, newer = (create_recipe(user, f"Pie {i}") for i in range(3))
    api_client.post(api_routes.users_id_ratings_slug(user.user_id, rated.slug), json={"rating": 4}, headers=user.token)

    assert best_match_slugs(api_client, user) == [rated.slug, newer.slug, older.slug]
