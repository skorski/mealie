"""Best match: order the recipe list by how likely the user is to like each recipe.

score = predicted_like                     taste model of Discover (0..1, NEUTRAL without swipes)
      + FAVORITE_BONUS                     if the recipe is a favorite
      - PASSED_PENALTY                     if the newest Discover swipe is a pass and it is not a favorite
      + STAR_WEIGHT * (stars - 3)          the user's own rating, or
      + GROUP_STAR_WEIGHT * (stars - 3)    the recipe's average rating, when the user gave none
      + PICTURE_BONUS                      if the recipe has a picture

Equal scores go to the newest recipe, then to the recipe id, so the order is the same on each request.
"""

import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from mealie.repos.repository_insights import MatchRow

NEUTRAL = 0.5
FAVORITE_BONUS = 0.3
PASSED_PENALTY = 0.4
STAR_WEIGHT = 0.08
GROUP_STAR_WEIGHT = 0.04
PICTURE_BONUS = 0.03

# A ranking stays the same for one listing (one pagination seed), so all pages of it use the same order.
SNAPSHOT_SECONDS = 15 * 60
# Without a seed, a ranking stays for a short time only.
FRESH_SECONDS = 30
CACHE_SIZE = 256


def score(row: MatchRow, predicted_like: float | None, passed: bool) -> float:
    value = NEUTRAL if predicted_like is None else predicted_like
    if row.favorite:
        value += FAVORITE_BONUS
    elif passed:
        value -= PASSED_PENALTY
    if row.user_rating:
        value += STAR_WEIGHT * (row.user_rating - 3)
    elif row.rating:
        value += GROUP_STAR_WEIGHT * (row.rating - 3)
    if row.has_image:
        value += PICTURE_BONUS
    return value


def _newest_first(created_at: datetime | None) -> float:
    return -created_at.timestamp() if created_at else 0.0


def rank(rows: Iterable[MatchRow], predictions: dict[str, float], passed: set[str]) -> dict[str, int]:
    """The position of each recipe id in the Best match order, from 0."""
    ordered = sorted(
        rows,
        key=lambda r: (
            -round(score(r, predictions.get(r.recipe_id), r.recipe_id in passed), 6),
            _newest_first(r.created_at),
            r.recipe_id,
        ),
    )
    return {row.recipe_id: position for position, row in enumerate(ordered)}


@dataclass
class _Entry:
    expires: float
    positions: dict[str, int]


_cache: dict[tuple[str, str, str], _Entry] = {}
_cache_lock = threading.Lock()


def cached(key: tuple[str, str, str]) -> dict[str, int] | None:
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None or entry.expires < time.monotonic():
            return None
        return entry.positions


def remember(key: tuple[str, str, str], positions: dict[str, int], seeded: bool) -> None:
    now = time.monotonic()
    with _cache_lock:
        for old in [k for k, e in _cache.items() if e.expires < now]:
            del _cache[old]
        while len(_cache) >= CACHE_SIZE:
            del _cache[min(_cache, key=lambda k: _cache[k].expires)]
        _cache[key] = _Entry(now + (SNAPSHOT_SECONDS if seeded else FRESH_SECONDS), positions)


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
