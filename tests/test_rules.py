"""B/S rule parsing, presets, and the vectorised rule matching the scalar one."""

import numpy as np
import pytest

from automata.rules import (
    CONWAY,
    DAY_AND_NIGHT,
    HIGHLIFE,
    PRESET_RULES,
    SEEDS,
    AutomatonRule,
    LifeLikeRule,
    get_rule,
)


def test_conway_transition_table():
    for neighbors in range(9):
        assert CONWAY.next_state(True, neighbors) == (neighbors in (2, 3))
        assert CONWAY.next_state(False, neighbors) == (neighbors == 3)


def test_highlife_adds_birth_on_six():
    assert HIGHLIFE.next_state(False, 6)
    assert not CONWAY.next_state(False, 6)


def test_seeds_has_no_survival():
    assert all(not SEEDS.next_state(True, n) for n in range(9))
    assert SEEDS.next_state(False, 2)


def test_day_and_night_is_symmetric_under_inversion():
    # Inverting every cell and its neighborhood gives the same rule.
    for alive in (True, False):
        for n in range(9):
            assert DAY_AND_NIGHT.next_state(alive, n) == (
                not DAY_AND_NIGHT.next_state(not alive, 8 - n))


@pytest.mark.parametrize("text,birth,survival", [
    ("B3/S23", {3}, {2, 3}),
    ("b36/s23", {3, 6}, {2, 3}),
    ("B2/S", {2}, set()),
    ("S23/B3", {3}, {2, 3}),
    (" B3678 / S34678 ", {3, 6, 7, 8}, {3, 4, 6, 7, 8}),
])
def test_notation_parsing(text, birth, survival):
    rule = LifeLikeRule.from_notation(text)
    assert rule.birth == birth
    assert rule.survival == survival


@pytest.mark.parametrize("text", ["", "B9/S23", "3/23", "B3S23", "hello"])
def test_invalid_notation_rejected(text):
    with pytest.raises(ValueError):
        LifeLikeRule.from_notation(text)


def test_out_of_range_counts_rejected():
    with pytest.raises(ValueError):
        LifeLikeRule({9}, {2})


def test_notation_round_trip_and_equality():
    rule = LifeLikeRule([6, 3], [3, 2])
    assert rule.notation == "B36/S23"
    assert rule == HIGHLIFE
    assert hash(rule) == hash(HIGHLIFE)
    assert LifeLikeRule.from_notation(rule.notation) == rule


@pytest.mark.parametrize("rule", list(PRESET_RULES.values()), ids=lambda r: r.notation)
def test_vectorised_apply_matches_scalar_rule(rule):
    rng = np.random.default_rng(3)
    states = rng.random((12, 12)) < 0.5
    counts = rng.integers(0, 9, size=(12, 12))
    expected = np.array([[rule.next_state(bool(s), int(n)) for s, n in zip(rs, rn)]
                         for rs, rn in zip(states, counts)])
    assert np.array_equal(rule.apply(states, counts), expected)


def test_custom_rule_subclass_uses_default_apply():
    class Parity(AutomatonRule):
        name = "Parity"

        def next_state(self, alive, neighbors):
            return neighbors % 2 == 1

    states = np.zeros((2, 2), dtype=bool)
    counts = np.array([[1, 2], [3, 4]])
    assert Parity().apply(states, counts).tolist() == [[True, False], [True, False]]


def test_get_rule_by_name_or_notation():
    assert get_rule("highlife") is HIGHLIFE
    assert get_rule("Conway's Life") is CONWAY
    assert get_rule("B1357/S1357").notation == "B1357/S1357"
    assert get_rule("b36/s23") is HIGHLIFE
