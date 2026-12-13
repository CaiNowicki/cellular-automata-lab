"""StepTimer (time to steps) and PopulationHistory (bounded record)."""

import math

import pytest

from automata import PopulationHistory, StepTimer


def test_timer_releases_whole_steps_and_keeps_remainder():
    timer = StepTimer(rate=10, min_rate=1, max_rate=100)
    assert timer.due(0.05) == 0
    assert timer.due(0.06) == 1
    assert timer.due(0.25) == 2


def test_timer_caps_catch_up_and_drops_backlog():
    timer = StepTimer(rate=50, min_rate=1, max_rate=100, max_catch_up=5)
    assert timer.due(10.0) == 5
    assert timer.due(0.0) == 0


def test_timer_clamps_rate():
    timer = StepTimer(rate=1000, min_rate=1, max_rate=60)
    assert timer.rate == 60
    timer.rate = -3
    assert timer.rate == 1
    timer.rate = math.nan
    assert timer.rate == 1
    timer.rate = 10
    assert timer.scale(2) == 20


def test_timer_reset_and_negative_elapsed():
    timer = StepTimer(rate=10, min_rate=1, max_rate=100)
    timer.due(0.09)
    timer.reset()
    assert timer.due(0.02) == 0
    assert timer.due(-5) == 0


def test_timer_validates_range():
    with pytest.raises(ValueError):
        StepTimer(rate=1, min_rate=0, max_rate=10)


def test_population_history():
    history = PopulationHistory(5, limit=3)
    for n in (6, 7, 8):
        history.record(n)
    assert history.values() == [6, 7, 8]
    history.replace_latest(9)
    assert history.values()[-1] == 9
    history.reset(1)
    assert history.values() == [1] and len(history) == 1 and history.limit == 3
