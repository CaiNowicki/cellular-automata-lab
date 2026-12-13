"""LabController and friends: application behaviour with no display at all."""

import sys

import pytest

from automata import CONWAY, HIGHLIFE, Boundary, Grid, LifeLikeRule, Simulation
from ui.controller import LabController, RuleCatalog, RuleEditor


@pytest.fixture
def ctl():
    return LabController(Simulation(Grid(30, 40)))


def test_controller_does_not_need_pygame():
    import subprocess
    code = ("import sys; from ui.controller import LabController; "
            "assert 'pygame' not in sys.modules")
    subprocess.run([sys.executable, "-c", code], check=True,
                   cwd=__import__("pathlib").Path(__file__).resolve().parent.parent)


def test_place_pattern_centres_and_restarts(ctl):
    sim = ctl.simulation
    sim.randomize(0.5)
    sim.step()
    sim.start()
    ctl.select_pattern("Glider")
    assert sim.population == 5 and sim.generation == 0 and not sim.running
    assert "diagonally" in ctl.message.text


def test_place_pattern_at_origin(ctl):
    ctl.choose_pattern("Block")
    ctl.place_pattern(origin=(0, 0))
    assert ctl.simulation.live_cells() == {(0, 0), (0, 1), (1, 0), (1, 1)}


def test_stamp_keeps_run_going(ctl):
    sim = ctl.simulation
    ctl.select_pattern("Blinker")
    sim.start()
    sim.step()
    ctl.choose_pattern("Block")
    ctl.stamp_pattern((2, 2))
    assert sim.running and sim.generation == 1
    assert {(1, 1), (1, 2), (2, 1), (2, 2)} <= sim.live_cells()
    assert sim.population_history[-1] == sim.population


def test_pattern_hint_for_other_rules(ctl):
    ctl.select_pattern("Replicator")
    assert "B36/S23" in ctl.message.text
    ctl.select_rule("HighLife")
    ctl.select_pattern("Replicator")
    assert "Best under" not in ctl.message.text


def test_cycle_pattern_wraps(ctl):
    first = ctl.pattern_names[0]
    ctl.cycle_pattern(-1)
    assert ctl.current_pattern.name == ctl.pattern_names[-1]
    ctl.cycle_pattern(1)
    assert ctl.current_pattern.name == first


def test_rule_selection_and_cycling(ctl):
    ctl.select_rule("HighLife")
    assert ctl.simulation.rule is HIGHLIFE
    ctl.cycle_rule(-1)
    assert ctl.simulation.rule is CONWAY
    ctl.cycle_rule(-1)
    assert ctl.simulation.rule.name == "Day & Night"


def test_custom_rule_flow(ctl):
    ctl.begin_rule_edit()
    for ch in "b2/s":
        ctl.rule_editor.type(ch)
    assert ctl.submit_rule()
    assert ctl.simulation.rule.name == "Seeds"  # matched the preset
    ctl.begin_rule_edit()
    for ch in "B1/S1":
        ctl.rule_editor.type(ch)
    assert ctl.submit_rule()
    assert ctl.simulation.rule.notation == "B1/S1"
    assert "B1/S1" in ctl.rule_names


def test_invalid_custom_rule_keeps_editing(ctl):
    ctl.begin_rule_edit()
    ctl.rule_editor.type("B")
    assert not ctl.submit_rule()
    assert ctl.rule_editor.active and ctl.message.is_error
    ctl.cancel_rule_edit()
    assert not ctl.rule_editor.active


def test_selecting_a_rule_cancels_typing(ctl):
    ctl.begin_rule_edit()
    ctl.select_rule("HighLife")
    assert not ctl.rule_editor.active


def test_boundary_commands(ctl):
    ctl.toggle_boundary()
    assert ctl.simulation.boundary is Boundary.DEAD
    ctl.set_boundary(Boundary.WRAP)
    assert ctl.simulation.boundary is Boundary.WRAP


def test_run_commands(ctl):
    sim = ctl.simulation
    ctl.randomize()
    assert sim.population > 0
    ctl.toggle_running()
    assert sim.running
    ctl.step_once()
    assert not sim.running and sim.generation == 1
    before = sim.speed
    ctl.faster()
    assert sim.speed > before
    ctl.set_speed(2)
    assert sim.speed == 2
    ctl.clear()
    assert sim.population == 0


def test_controller_adopts_simulation_custom_rule():
    rule = LifeLikeRule.from_notation("B34/S34")
    ctl = LabController(Simulation(Grid(5), rule=rule))
    assert "B34/S34" in ctl.rule_names


def test_rule_catalog_caps_custom_rules():
    catalog = RuleCatalog(max_custom=3)
    for n in range(1, 7):
        catalog.add(LifeLikeRule({n}, set()))
    names = catalog.names()
    assert len(names) == 4 + 3
    assert names[-3:] == ["B4/S", "B5/S", "B6/S"]


def test_rule_catalog_returns_existing_equal_rule():
    catalog = RuleCatalog()
    assert catalog.add(LifeLikeRule.from_notation("B36/S23")) is HIGHLIFE
    with pytest.raises(KeyError):
        catalog.get("nope")


def test_rule_editor_filters_input():
    editor = RuleEditor()
    editor.begin()
    for ch in "b3x/s2 3!":
        editor.type(ch)
    assert editor.text == "B3/S23"
    editor.backspace()
    assert editor.text == "B3/S2"
    for _ in range(40):
        editor.type("1")
    assert len(editor.text) == RuleEditor.MAX_LENGTH
