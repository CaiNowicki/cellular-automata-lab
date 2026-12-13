"""Command-line options and the starting state they produce."""

import pytest

from automata import HIGHLIFE, Boundary
from main import build_controller, parse_args


def test_default_launch_is_running_a_glider_gun():
    ctl = build_controller(parse_args([]))
    sim = ctl.simulation
    assert sim.running
    assert sim.population == 36
    assert sim.boundary is Boundary.WRAP
    assert ctl.current_pattern.name == "Gosper glider gun"


def test_options():
    sim = build_controller(parse_args(["--rule", "b36/s23", "--pattern", "replicator",
                                       "--boundary", "dead", "--paused",
                                       "--rows", "20", "--cols", "30"])).simulation
    assert sim.rule is HIGHLIFE
    assert sim.shape == (20, 30)
    assert sim.boundary is Boundary.DEAD
    assert not sim.running
    assert sim.population == 12


def test_random_and_empty_starts():
    assert build_controller(parse_args(["--random", "0.5"])).simulation.population > 0
    empty = build_controller(parse_args(["--empty"])).simulation
    assert empty.population == 0 and not empty.running


@pytest.mark.parametrize("argv,fragment", [
    (["--rows", "0"], "at least 1"),
    (["--cell-size", "-2"], "at least 1"),
    (["--random", "2"], "between 0 and 1"),
    (["--pattern", "Nope"], "unknown pattern"),
    (["--rule", "xyz"], "neither a preset"),
])
def test_bad_options_give_a_usage_error_not_a_traceback(argv, fragment, capsys):
    """Regression: these used to crash with ValueError or KeyError."""
    with pytest.raises(SystemExit) as exit_info:
        parse_args(argv)
    assert exit_info.value.code == 2
    assert fragment in capsys.readouterr().err
