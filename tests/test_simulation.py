"""The Simulation: stepping, run control, auto-pause and edits."""

import numpy as np
import pytest

from automata import (
    CONWAY,
    HIGHLIFE,
    SEEDS,
    Boundary,
    Grid,
    PatternLibrary,
    Simulation,
)

LIBRARY = PatternLibrary.default()


def simulation_with(pattern_name, size=20, rule=CONWAY, boundary=Boundary.WRAP, at=None):
    grid = Grid(size, boundary=boundary)
    sim = Simulation(grid, rule=rule)
    pattern = LIBRARY.get(pattern_name)
    origin = at if at is not None else pattern.centered_origin(size, size)
    sim.load_pattern(pattern.cells, *origin)
    return sim


def test_block_is_a_still_life():
    sim = simulation_with("Block")
    before = sim.grid.copy()
    assert sim.step() is False
    assert sim.grid == before


def test_blinker_has_period_two():
    sim = simulation_with("Blinker")
    start = sim.grid.copy()
    sim.step()
    assert sim.grid != start
    sim.step()
    assert sim.grid == start
    assert sim.generation == 2


@pytest.mark.parametrize("name,period", [("Toad", 2), ("Beacon", 2), ("Pulsar", 3)])
def test_oscillator_periods(name, period):
    sim = simulation_with(name)
    start = sim.grid.copy()
    for _ in range(period):
        sim.step()
    assert sim.grid == start


def test_glider_moves_diagonally():
    sim = simulation_with("Glider", at=(5, 5))
    start = sim.grid.live_cells()
    for _ in range(4):
        sim.step()
    assert sim.grid.live_cells() == {(r + 1, c + 1) for r, c in start}


def test_glider_wraps_around_a_torus():
    size = 12
    sim = simulation_with("Glider", size=size, at=(0, 0))
    start = sim.grid.copy()
    for _ in range(4 * size):  # one full lap in both directions
        sim.step()
    assert sim.grid == start


def test_glider_dies_against_dead_edges():
    sim = simulation_with("Glider", size=10, boundary=Boundary.DEAD, at=(0, 0))
    for _ in range(60):
        sim.step()
    # A glider that hits a dead wall turns into a block.
    assert sim.population == 4


def test_diehard_vanishes_after_130_generations():
    sim = simulation_with("Diehard", size=60)
    for _ in range(129):
        sim.step()
    assert sim.population > 0
    sim.step()
    assert sim.population == 0


def test_gosper_gun_grows():
    sim = simulation_with("Gosper glider gun", size=60, boundary=Boundary.DEAD, at=(5, 5))
    start = sim.population
    for _ in range(60):
        sim.step()
    assert sim.population > start  # two gliders have been emitted


def test_replicator_copies_itself_under_highlife_only():
    high = simulation_with("Replicator", size=40, rule=HIGHLIFE)
    conway = simulation_with("Replicator", size=40, rule=CONWAY)
    for _ in range(12):
        high.step()
        conway.step()
    # After 12 generations HighLife has two copies of the original.
    original = LIBRARY.get("Replicator").cells
    assert high.population == 2 * len(original)
    assert conway.grid != high.grid


def test_rule_can_be_swapped_without_changing_engine():
    sim = simulation_with("Blinker", rule=SEEDS)
    sim.step()
    # Under Seeds (B2/S) nothing survives; only the four cells directly above
    # and below the blinker's ends have exactly two live neighbors.
    r, c = LIBRARY.get("Blinker").centered_origin(20, 20)
    assert sim.grid.live_cells() == {(r - 1, c), (r - 1, c + 2), (r + 1, c), (r + 1, c + 2)}
    sim.set_rule(CONWAY)
    assert sim.rule is CONWAY


def test_population_history_tracks_steps_and_edits():
    sim = simulation_with("Blinker")
    assert sim.population_history == [3]
    sim.step()
    assert sim.population_history == [3, 3]
    sim.toggle_cell(0, 0)
    assert sim.population_history[-1] == 4


def test_history_is_bounded():
    sim = Simulation(Grid(20), history_limit=5)
    sim.load_pattern(LIBRARY.get("Blinker").cells, 5, 5)
    for _ in range(20):
        sim.step()
    assert len(sim.population_history) == 5


def test_update_does_nothing_while_paused():
    sim = simulation_with("Blinker")
    assert sim.update(10.0) == 0
    assert sim.generation == 0


def test_update_runs_generations_at_the_configured_speed():
    sim = simulation_with("Blinker")
    sim.speed = 10
    sim.start()
    assert sim.update(0.05) == 0
    assert sim.update(0.06) == 1
    assert sim.update(0.25) == 2
    assert sim.generation == 3


def test_update_caps_catch_up_work():
    sim = simulation_with("Blinker")
    sim.speed = 60
    sim.start()
    assert sim.update(100.0) == 10


def test_update_pauses_when_still_or_extinct():
    still = simulation_with("Block")
    still.start()
    still.update(1.0)
    assert not still.running

    empty = Simulation(Grid(5))
    empty.grid.set(0, 0, True)  # a lone cell dies at once
    empty.start()
    empty.update(1.0)
    assert empty.population == 0
    assert not empty.running


def test_speed_is_clamped_and_adjustable():
    sim = Simulation(Grid(3), speed=1000)
    assert sim.speed == Simulation.MAX_SPEED
    sim.speed = 0
    assert sim.speed == Simulation.MIN_SPEED
    sim.speed = 4
    assert sim.faster(2) == 8
    assert sim.slower(4) == 2


def test_toggle_running():
    sim = Simulation(Grid(3))
    assert sim.toggle_running() is True
    assert sim.toggle_running() is False


def test_clear_and_randomize_reset_generation():
    sim = simulation_with("Glider")
    sim.step()
    sim.start()
    sim.clear()
    assert (sim.generation, sim.population, sim.running) == (0, 0, False)
    sim.step()
    sim.randomize(0.5, np.random.default_rng(0))
    assert sim.generation == 0
    assert sim.population > 0


def test_boundary_can_change_mid_run():
    sim = simulation_with("Glider", size=10, at=(0, 0))
    sim.set_boundary(Boundary.DEAD)
    assert sim.grid.boundary is Boundary.DEAD
