"""Behaviour of the simulation engine, run entirely without Pygame.

Each section matches one row of the engine specification: empty grid,
isolated cell, block, blinker, glider, wrapping and fixed boundaries, custom
rules, synchronous updates, and generation and population tracking.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from automata import (
    CONWAY,
    DAY_AND_NIGHT,
    HIGHLIFE,
    PRESET_RULES,
    SEEDS,
    AutomatonRule,
    Boundary,
    Grid,
    LifeLikeRule,
    Simulation,
)

GLIDER = {(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}
BLOCK = {(0, 0), (0, 1), (1, 0), (1, 1)}
HORIZONTAL_BLINKER = {(0, 0), (0, 1), (0, 2)}


def make(cells, size=10, rule=CONWAY, boundary=Boundary.WRAP, at=(0, 0)):
    sim = Simulation(Grid(size, boundary=boundary), rule=rule)
    sim.load_pattern(cells, *at)
    return sim


def shifted(cells, dr, dc):
    return {(r + dr, c + dc) for r, c in cells}


def test_engine_does_not_import_pygame():
    # A fresh interpreter, because other test files may have loaded pygame.
    code = ("import sys, automata; from automata import Simulation, Grid; "
            "Simulation(Grid(5)).step(); assert 'pygame' not in sys.modules")
    root = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, "-c", code], cwd=root, check=True)


# --------------------------------------------------------------------- #
# Empty grid and isolated cells
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("boundary", list(Boundary))
@pytest.mark.parametrize("rule", [CONWAY, HIGHLIFE, SEEDS], ids=lambda r: r.name)
def test_empty_grid_remains_empty(rule, boundary):
    sim = Simulation(Grid(8, boundary=boundary), rule=rule)
    for _ in range(5):
        sim.step()
    assert sim.population == 0
    assert sim.generation == 5


@pytest.mark.parametrize("position", [(4, 4), (0, 0), (0, 7), (7, 7)])
@pytest.mark.parametrize("boundary", list(Boundary))
def test_isolated_cell_dies(position, boundary):
    sim = make({position}, size=8, boundary=boundary)
    sim.step()
    assert sim.population == 0


def test_pair_of_cells_dies():
    sim = make({(0, 0), (0, 1)}, at=(4, 4))
    sim.step()
    assert sim.population == 0


# --------------------------------------------------------------------- #
# Still life, oscillator, spaceship
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("boundary", list(Boundary))
def test_block_remains_unchanged(boundary):
    sim = make(BLOCK, boundary=boundary, at=(4, 4))
    before = sim.grid.live_cells()
    for _ in range(10):
        sim.step()
        assert sim.grid.live_cells() == before


def test_block_in_a_corner_is_stable_with_dead_edges():
    sim = make(BLOCK, boundary=Boundary.DEAD, at=(0, 0))
    sim.step()
    assert sim.grid.live_cells() == BLOCK


def test_blinker_alternates_between_two_states():
    sim = make(HORIZONTAL_BLINKER, at=(5, 4))
    horizontal = {(5, 4), (5, 5), (5, 6)}
    vertical = {(4, 5), (5, 5), (6, 5)}
    assert sim.grid.live_cells() == horizontal
    for generation in range(1, 7):
        sim.step()
        expected = vertical if generation % 2 else horizontal
        assert sim.grid.live_cells() == expected


def test_glider_moves_one_cell_diagonally_every_four_generations():
    sim = make(GLIDER, size=20, at=(2, 2))
    start = sim.grid.live_cells()
    for lap in range(1, 4):
        for _ in range(4):
            sim.step()
        assert sim.grid.live_cells() == shifted(start, lap, lap)


def test_glider_passes_through_intermediate_shapes():
    sim = make(GLIDER, size=20, at=(2, 2))
    shapes = set()
    for _ in range(4):
        sim.step()
        assert sim.population == 5
        shapes.add(frozenset(sim.grid.live_cells()))
    assert len(shapes) == 4  # four distinct phases, not a still life


# --------------------------------------------------------------------- #
# Boundaries
# --------------------------------------------------------------------- #
def test_wrapping_blinker_interacts_across_left_and_right_edges():
    size = 10
    sim = make({(4, 0), (5, 0), (6, 0)}, size=size, boundary=Boundary.WRAP)
    sim.step()
    # The horizontal phase straddles the seam: column -1 is column 9.
    assert sim.grid.live_cells() == {(5, size - 1), (5, 0), (5, 1)}
    sim.step()
    assert sim.grid.live_cells() == {(4, 0), (5, 0), (6, 0)}


def test_wrapping_blinker_interacts_across_top_and_bottom_edges():
    size = 10
    sim = make({(0, 4), (0, 5), (0, 6)}, size=size, boundary=Boundary.WRAP)
    sim.step()
    assert sim.grid.live_cells() == {(size - 1, 5), (0, 5), (1, 5)}


def test_wrapping_corners_are_neighbors():
    # Three corner cells of a torus are mutual neighbors, so the fourth
    # corner is born and the result is a block that spans all four corners.
    n = 6
    sim = make({(0, 0), (0, n - 1), (n - 1, 0)}, size=n, boundary=Boundary.WRAP)
    sim.step()
    assert sim.grid.live_cells() == {(0, 0), (0, n - 1), (n - 1, 0), (n - 1, n - 1)}


def test_glider_returns_home_after_lapping_the_torus():
    size = 8
    sim = make(GLIDER, size=size, boundary=Boundary.WRAP)
    start = sim.grid.live_cells()
    for _ in range(4 * size):
        sim.step()
    assert sim.grid.live_cells() == start


def test_fixed_boundary_treats_outside_cells_as_dead():
    full = Grid.from_array(np.ones((5, 5), dtype=bool), boundary=Boundary.DEAD)
    counts = full.neighbor_counts()
    assert counts[0, 0] == 3      # corner: only 3 neighbors exist
    assert counts[0, 2] == 5      # edge
    assert counts[2, 2] == 8      # interior


def test_fixed_boundary_blinker_is_clipped_at_the_edge():
    sim = make({(4, 0), (5, 0), (6, 0)}, size=10, boundary=Boundary.DEAD)
    sim.step()
    # The cell at column -1 can't exist, so only two cells remain...
    assert sim.grid.live_cells() == {(5, 0), (5, 1)}
    sim.step()
    # ...and two isolated-ish cells die out.
    assert sim.population == 0


def test_fixed_boundary_glider_does_not_wrap():
    sim = make(GLIDER, size=8, boundary=Boundary.DEAD, at=(4, 4))
    for _ in range(40):
        sim.step()
    # It crashes into the corner and settles as a block, never reappearing
    # at the opposite edge.
    assert sim.grid.live_cells() == {(6, 6), (6, 7), (7, 6), (7, 7)}


# --------------------------------------------------------------------- #
# Custom rules
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("rule", list(PRESET_RULES.values()) + [
    LifeLikeRule.from_notation("B1/S"),
    LifeLikeRule.from_notation("B35678/S5678"),
    LifeLikeRule.from_notation("B/S012345678"),
], ids=lambda r: r.notation)
def test_engine_applies_every_birth_and_survival_count(rule):
    """For each count 0-8, build a centre cell with exactly that many live
    neighbors and check the engine produces the rule's transition."""
    ring = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    for alive in (False, True):
        for count in range(9):
            grid = Grid(7, boundary=Boundary.DEAD)
            grid.place(ring[:count], 3, 3)
            grid.set(3, 3, alive)
            sim = Simulation(grid, rule=rule)
            sim.step()
            assert sim.grid.get(3, 3) == rule.next_state(alive, count), (alive, count)


def test_custom_notation_rule_runs_in_the_engine():
    # B1/S: every dead cell with exactly one live neighbor is born, and
    # nothing survives, so a lone cell turns into its eight-cell ring.
    sim = make({(0, 0)}, size=9, rule=LifeLikeRule.from_notation("B1/S"), at=(4, 4))
    sim.step()
    assert sim.grid.live_cells() == {(r, c) for r in (3, 4, 5) for c in (3, 4, 5)} - {(4, 4)}


def test_highlife_birth_on_six_differs_from_conway():
    six = {(0, 0), (0, 1), (0, 2), (2, 0), (2, 1), (2, 2)}  # centre (1, 1) has 6
    high = make(six, rule=HIGHLIFE, at=(3, 3))
    conway = make(six, rule=CONWAY, at=(3, 3))
    high.step()
    conway.step()
    assert high.grid.get(4, 4) is True
    assert conway.grid.get(4, 4) is False


def test_day_and_night_engine_is_symmetric():
    rng = np.random.default_rng(11)
    states = rng.random((16, 16)) < 0.5
    a = Simulation(Grid.from_array(states), rule=DAY_AND_NIGHT)
    b = Simulation(Grid.from_array(~states), rule=DAY_AND_NIGHT)
    for _ in range(5):
        a.step()
        b.step()
        assert np.array_equal(a.grid.cells, ~b.grid.cells)


def test_non_life_like_rule_subclass_runs_in_the_engine():
    class Parity(AutomatonRule):
        """Alive next generation iff an odd number of neighbors are alive."""

        def next_state(self, alive, neighbors):
            return neighbors % 2 == 1

    sim = make({(0, 0)}, size=9, rule=Parity(), at=(4, 4))
    sim.step()
    assert sim.population == 8


# --------------------------------------------------------------------- #
# Synchronous updates
# --------------------------------------------------------------------- #
def reference_step(cells, rule, boundary):
    """A deliberately plain implementation: read only from a frozen copy."""
    rows, cols = len(cells), len(cells[0])
    previous = [list(row) for row in cells]

    def alive(r, c):
        if boundary is Boundary.WRAP:
            return previous[r % rows][c % cols]
        return 0 <= r < rows and 0 <= c < cols and previous[r][c]

    return [[rule.next_state(previous[r][c],
                             sum(alive(r + dr, c + dc)
                                 for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                                 if (dr, dc) != (0, 0)))
             for c in range(cols)] for r in range(rows)]


def in_place_step(cells, rule):
    """The bug we must avoid: updating cells while still reading neighbors."""
    rows, cols = len(cells), len(cells[0])
    cells = [list(row) for row in cells]
    for r in range(rows):
        for c in range(cols):
            n = sum(cells[(r + dr) % rows][(c + dc) % cols]
                    for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0))
            cells[r][c] = rule.next_state(cells[r][c], n)
    return cells


@pytest.mark.parametrize("boundary", list(Boundary))
@pytest.mark.parametrize("rule", list(PRESET_RULES.values()), ids=lambda r: r.name)
def test_engine_matches_a_synchronous_reference(rule, boundary):
    rng = np.random.default_rng(5)
    states = rng.random((12, 15)) < 0.4
    sim = Simulation(Grid.from_array(states, boundary=boundary), rule=rule)
    expected = states.tolist()
    for _ in range(15):
        sim.step()
        expected = reference_step(expected, rule, boundary)
        assert sim.grid.cells.tolist() == expected


def test_in_place_updating_would_break_the_blinker():
    """Shows the synchronous tests above can tell the difference."""
    grid = Grid(7)
    grid.place(HORIZONTAL_BLINKER, 3, 2)
    wrong = in_place_step(grid.cells.tolist(), CONWAY)
    right = reference_step(grid.cells.tolist(), CONWAY, Boundary.WRAP)
    sim = Simulation(grid)
    sim.step()
    assert sim.grid.cells.tolist() == right
    assert sim.grid.cells.tolist() != wrong


def test_rule_sees_only_the_previous_generation():
    snapshots = []

    class Spy(AutomatonRule):
        def apply(self, states, neighbor_counts):
            snapshots.append((states.copy(), neighbor_counts.copy()))
            result = CONWAY.apply(states, neighbor_counts)
            # The grid has not been touched while the rule is deciding.
            assert np.array_equal(sim.grid.cells, snapshots[-1][0])
            return result

        def next_state(self, alive, neighbors):  # pragma: no cover
            return CONWAY.next_state(alive, neighbors)

    sim = make(GLIDER, size=10, rule=Spy())
    before = sim.grid.cells.copy()
    sim.step()
    states_seen, counts_seen = snapshots[0]
    assert np.array_equal(states_seen, before)
    assert np.array_equal(counts_seen, Grid.from_array(before).neighbor_counts())


# --------------------------------------------------------------------- #
# Generation and population tracking
# --------------------------------------------------------------------- #
def test_generation_and_population_are_tracked():
    sim = make(GLIDER, size=12)
    assert (sim.generation, sim.population) == (0, 5)
    for expected_generation in range(1, 9):
        sim.step()
        assert sim.generation == expected_generation
        assert sim.population == 5
    assert sim.population_history == [5] * 9


def test_population_follows_a_dying_pattern():
    sim = make({(0, 0), (0, 1)}, at=(3, 3))
    assert sim.population == 2
    sim.step()
    assert (sim.generation, sim.population) == (1, 0)
    assert sim.population_history == [2, 0]


def test_editing_resets_generation_but_toggling_does_not():
    sim = make(GLIDER, size=12)
    sim.step()
    sim.step()
    sim.toggle_cell(0, 0)
    assert sim.generation == 2
    sim.randomize(0.5, np.random.default_rng(0))
    assert sim.generation == 0
    sim.step()
    sim.clear()
    assert (sim.generation, sim.population) == (0, 0)
