import itertools
import time

import pytest

from mealie.services.pizza.engine import Query
from mealie.services.pizza.seed_data import load_seed
from tests.unit_tests.services_tests.pizza.helpers import cid, seed_engine, sid


@pytest.fixture(scope="module")
def engine():
    return seed_engine()


@pytest.fixture(scope="module")
def prd_engine():
    """Only the PRD's pairs and clashes, which its listed scores come from."""
    return seed_engine(reviewed=False)


def keys(engine, ids):
    names = {c.id: c.key for c in engine.components}
    return [names[i] for i in ids if i is not None]


@pytest.mark.parametrize(
    "style, sauce, cheese, toppings, finish, expected",
    [
        ("neapolitan", "crushed_tomato", "fresh_mozz", [], "basil", 99.0),
        ("detroit", "cooked_tomato", "brick", ["pepperoni"], "hot_honey", 100.0),
        ("neapolitan", "fig_jam", "gorgonzola", ["pear"], "walnut", 88.2),
        ("new_york", "garlic_oil", "fontina", ["potato"], "rosemary", 84.3),
        ("new_york", "basil_pesto", "smoked_gouda", ["potato"], "oregano", 56.0),
        ("detroit", "bechamel", "brick", ["bacon"], "burrata", 51.2),
    ],
)
def test_expected_scores(engine, style, sauce, cheese, toppings, finish, expected):
    result = engine.score(sid(style), cid(sauce), cid(cheese), [cid(t) for t in toppings], cid(finish), False)
    assert result.rejected is None
    assert result.score == pytest.approx(expected, abs=0.1)


def test_clash_is_rejected(engine):
    result = engine.score(sid("new_york"), cid("bbq"), cid("lm_mozz"), [cid("anchovy")], cid("basil"), False)
    assert result.score is None
    assert result.rejected is not None and result.rejected.code == "clash"
    assert set(result.rejected.component_ids) == {cid("bbq"), cid("anchovy")}


def test_shared_food_reference_scores(prd_engine):
    # the PRD scored these per component; with links on foods they pick up the shared food's links
    expected = {"Hula Pig": 61.4, "Rosa": 54.9}
    for ref in load_seed().references:
        if ref["name"] in expected:
            result = prd_engine.score_parts(None, [cid(p) for p in ref["components"]], False)
            assert result.score == pytest.approx(expected[ref["name"]], abs=0.1)


def test_reference_scores(prd_engine):
    # hard cheese and the barbecue drizzle share a food with parmesan and barbecue sauce, and affinities
    # belong to foods, so pizzas with those parts pick up the links of the shared food
    shared = {"hard_cheese", "bbq_drizzle"}
    for ref in load_seed().references:
        parts = ref["components"]
        if shared & set(parts):
            continue
        result = prd_engine.score_parts(None, [cid(p) for p in parts], False)
        # One Dad's scores 74.35, which rounds up to 74.4; the PRD lists 74.3
        assert result.score == pytest.approx(ref["safe_bet_score"], abs=0.1 + 1e-9), ref["name"]


def test_detroit_cooked_tomato_five(prd_engine):
    engine = prd_engine
    rec = engine.recommend(Query(style_id=sid("detroit"), sauce_id=cid("cooked_tomato"), use_cooccurrence=False))
    got = [(keys(engine, [b.cheese_id, *b.topping_ids, b.finish_id]), b.score) for b in rec.builds]
    assert got == [
        (["brick", "pepperoni", "hot_honey"], 100.0),
        (["lm_mozz", "fennel_sausage", "giardiniera", "oregano"], 93.9),
        (["lm_mozz", "mushroom", "pepperoni", "parmesan"], 96.5),
        (["fresh_mozz", "soppressata", "basil"], 87.6),
        (["lm_mozz", "soppressata", "hot_honey"], 97.1),
    ]
    assert not rec.shortlisted
    assert rec.empty_reason is None


@pytest.mark.parametrize(
    "parts, expected",
    [
        (["cooked_tomato", "brick", "hot_peppers", "red_onion", "mushroom"], (66.2, "ok")),
        (["bbq", "lm_mozz", "pulled_pork", "hot_peppers", "fried_onion"], (57.8, "ok")),
        # goat cheese never melts into a cheese layer of its own
        (["cooked_tomato", "goat_cheese", "hot_peppers", "red_onion", "mushroom"], (None, "melt")),
        # the barbecue drizzle is the barbecue sauce food again
        (["bbq", "lm_mozz", "pulled_pork", "hot_peppers", "bbq_drizzle"], (None, "same-food")),
        (["fig_jam", "fontina", "peach", "pineapple", "hot_honey"], (None, "too-sweet")),
        (["cooked_tomato", "lm_mozz", "fennel_sausage", "giardiniera", "parmesan"], (None, "familiar")),
        (["bbq", "lm_mozz", "anchovy", "basil"], (None, "clash")),
    ],
)
def test_wildcard_checks(engine, parts, expected):
    assert engine.wildcard_check([cid(p) for p in parts]) == expected


BASES = [
    ("detroit", "cooked_tomato", "brick", ["pepperoni"], "hot_honey"),
    ("neapolitan", "crushed_tomato", "fresh_mozz", [], "basil"),
    ("new_york", "garlic_oil", "pecorino", ["potato"], "rosemary"),
]


@pytest.mark.parametrize("base", BASES, ids=[b[0] for b in BASES])
def test_every_lock_combination_keeps_locked_parts(engine, base):
    style, sauce, cheese, toppings, finish = base
    for lock in itertools.product([False, True], repeat=4):
        q = Query(
            style_id=sid(style) if lock[0] else None,
            sauce_id=cid(sauce) if lock[1] else None,
            cheese_id=cid(cheese) if lock[2] else None,
            topping_ids=[cid(t) for t in toppings] if lock[2] else [],
            finish_id=cid(finish) if lock[3] else None,
        )
        start = time.perf_counter()
        rec = engine.recommend(q)
        elapsed = time.perf_counter() - start
        assert elapsed < 3, (lock, elapsed)
        assert rec.builds, lock
        assert len(rec.builds) == 5
        for b in [*rec.builds, *rec.wildcards]:
            if lock[0]:
                assert b.style_id == sid(style)
            if lock[1]:
                assert b.sauce_id == cid(sauce)
            if lock[2]:
                assert b.cheese_id == cid(cheese)
                assert set(b.topping_ids) >= {cid(t) for t in toppings}
            if lock[3]:
                assert b.finish_id == cid(finish)
        safe = {frozenset([b.sauce_id, b.cheese_id, *b.topping_ids, b.finish_id]) for b in rec.builds}
        wild = {frozenset([w.sauce_id, w.cheese_id, *w.topping_ids, w.finish_id]) for w in rec.wildcards}
        assert not safe & wild


def test_same_request_same_result(engine):
    q = Query(sauce_id=cid("bbq"))
    assert engine.recommend(q) == engine.recommend(q)
    assert engine.recommend(Query()) == engine.recommend(Query())


def test_wildcards_explain_themselves(engine):
    rec = engine.recommend(Query(style_id=sid("detroit"), sauce_id=cid("cooked_tomato"), use_cooccurrence=False))
    assert len(rec.wildcards) == 5
    found = [keys(engine, [w.cheese_id, *w.topping_ids, w.finish_id]) for w in rec.wildcards]
    assert ["brick", "cherry_tomato", "pepperoni", "balsamic"] in found
    for w in rec.wildcards:
        assert len(w.topping_ids) == 2
        assert len(w.jobs) >= 4
        assert len(w.new_pairs) >= 5
        assert w.closest_reference_id is not None


def test_wildcards_use_a_melting_cheese(engine):
    melts = {c.id: c.melt for c in engine.components}
    for q in [
        Query(),
        Query(sauce_id=cid("fig_jam")),
        Query(topping_ids=[cid("pear")]),
        Query(finish_id=cid("hot_honey")),
    ]:
        rec = engine.recommend(q)
        assert rec.wildcards
        assert all(w.cheese_id is not None and melts[w.cheese_id] >= 2 for w in rec.wildcards)
    assert engine.recommend(Query(cheese_id=cid("goat_cheese"))).wildcards == []


def test_locked_clash_names_the_parts(engine):
    rec = engine.recommend(Query(sauce_id=cid("bbq"), topping_ids=[cid("anchovy")]))
    assert rec.builds == [] and rec.wildcards == []
    assert rec.empty_reason is not None
    assert rec.empty_reason.code == "clash"
    assert set(rec.empty_reason.component_ids) == {cid("bbq"), cid("anchovy")}


def test_too_many_locked_toppings(engine):
    tops = [cid("pepperoni"), cid("mushroom"), cid("red_onion")]
    rec = engine.recommend(Query(style_id=sid("neapolitan"), topping_ids=tops))
    assert rec.builds == []
    assert rec.empty_reason is not None and rec.empty_reason.code == "too-many-toppings"
    assert rec.empty_reason.style_id == sid("neapolitan")


def test_filters_apply_to_open_choices_only(engine):
    meat = frozenset(c.id for c in engine.components if "meat" in c.diet_flags and c.slot == "topping")
    rec = engine.recommend(Query(topping_ids=[cid("pepperoni")], excluded_ids=meat))
    assert rec.builds
    for b in rec.builds:
        assert cid("pepperoni") in b.topping_ids
        assert not (set(b.topping_ids) - {cid("pepperoni")}) & meat
    excluded = [o for o in rec.options["topping"] if o.excluded]
    assert {o.id for o in excluded} == meat - {cid("pepperoni")}


def test_option_labels(engine):
    rec = engine.recommend(Query(topping_ids=[cid("pepperoni")]))
    finishes = {o.id: o for o in rec.options["finish"]}
    assert finishes[cid("hot_honey")].label == "classic"
    sauces = {o.id: o for o in rec.options["sauce"]}
    clashing = [o for o in sauces.values() if o.label == "clash"]
    for o in clashing:
        assert o.blocked_reason is not None and o.blocked_reason.code == "clash"
        assert cid("pepperoni") in o.blocked_reason.component_ids
    assert cid("pepperoni") not in {o.id for o in rec.options["topping"]}
    assert "style" in rec.options and "cheese" in rec.options


def test_no_cheese_lock(engine):
    rec = engine.recommend(Query(style_id=sid("neapolitan"), sauce_id=cid("crushed_tomato"), no_cheese=True))
    assert rec.builds
    assert all(b.cheese_id is None for b in rec.builds)
    assert "cheese" not in rec.options


def test_partial_score_and_tip(engine):
    single = engine.score(None, cid("cooked_tomato"))
    assert single.score is None and single.rejected is None
    assert single.tastes["acid"] == 1

    heavy = engine.score(sid("detroit"), cid("bechamel"), cid("brick"), [cid("bacon")], cid("burrata"), False)
    tip = engine.tip(sid("detroit"), [cid("bechamel"), cid("brick"), cid("bacon"), cid("burrata")])
    assert heavy.balance < 1
    assert tip is not None and tip.code == "needs-cut"
    assert 1 <= len(tip.component_ids) <= 2


def test_reasons_name_a_partner(engine):
    rec = engine.recommend(Query(style_id=sid("detroit"), sauce_id=cid("cooked_tomato"), use_cooccurrence=False))
    first = rec.builds[0]
    assert first.reasons
    assert first.reasons[0].code == "classic-partner"
    assert len(first.reasons[0].component_ids) == 2


def test_locked_accent_cheese_joins_every_pizza(engine):
    q = Query(sauce_id=cid("buffalo_sauce"), accent_id=cid("gorgonzola"), topping_ids=[cid("chicken")])
    rec = engine.recommend(q)
    assert rec.builds and rec.wildcards
    for s in [*rec.builds, *rec.wildcards]:
        assert s.accent_id == cid("gorgonzola")
        assert s.cheese_id not in (None, cid("gorgonzola"))
    assert "accent" not in rec.options
    first = rec.builds[0]
    alone = engine.score(first.style_id, first.sauce_id, first.cheese_id, first.topping_ids, first.finish_id)
    assert (
        first.score
        == engine.score(
            first.style_id, first.sauce_id, first.cheese_id, first.topping_ids, first.finish_id, True, cid("gorgonzola")
        ).score
    )
    assert first.score != alone.score


def test_accent_cheese_food_is_not_used_twice(engine):
    rec = engine.recommend(Query(accent_id=cid("ricotta")))
    assert rec.builds
    assert all(b.sauce_id != cid("ricotta_cream") for b in [*rec.builds, *rec.wildcards])
    assert cid("ricotta_cream") in {o.id for o in rec.options["sauce"] if o.excluded}


def test_open_accent_only_when_it_lifts_the_pizza(engine):
    added = 0
    for sauce in engine.slot_ids["sauce"]:
        q = Query(sauce_id=engine.components[sauce].id)
        for b in engine.recommend(q).builds:
            if b.accent_id is None:
                continue
            added += 1
            parts = [b.sauce_id, b.cheese_id, *b.topping_ids, b.finish_id]
            accent = engine.index[b.accent_id]
            assert max(int(engine.level[accent, engine.index[p]]) for p in parts if p) >= 2
            alone = engine.score(b.style_id, b.sauce_id, b.cheese_id, b.topping_ids, b.finish_id)
            assert alone.score is not None and b.score >= alone.score + 1
    assert added > 0
    rec = engine.recommend(Query(no_accent=True))
    assert all(b.accent_id is None for b in [*rec.builds, *rec.wildcards])
    assert "accent" not in rec.options
    assert "accent" in engine.recommend(Query()).options
    assert "accent" not in engine.recommend(Query(no_cheese=True)).options
