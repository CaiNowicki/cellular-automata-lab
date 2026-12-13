"""Defined behaviour of very small grids.

With WRAP edges, a grid narrower than three cells in some direction maps
several of a cell's eight neighbor positions onto the same physical cell.
On a 1-cell-wide grid, some positions even map onto the cell itself.

Policy: neighbors are counted **by position**, not by distinct cell. Each
of the eight offsets contributes once, whichever cell it lands on. This is
exactly the count the cell would have in the infinite plane tiled with
copies of the grid, so a wrapped grid always simulates that periodic
pattern faithfully. ``test_small_torus_matches_its_tiling`` checks this
property directly.

With DEAD edges nothing wraps, so every neighbor is a distinct cell, and
positions outside the grid count as dead.
"""

import numpy as np
import pytest

from automata import CONWAY, DAY_AND_NIGHT, HIGHLIFE, SEEDS, Boundary, Grid, Simulation

WRAP, DEAD = Boundary.WRAP, Boundary.DEAD


def grid_with(rows, cols, live, boundary=WRAP):
    grid = Grid(rows, cols, boundary=boundary)
    for cell in live:
        grid.set(*cell, True)
    return grid


# --------------------------------------------------------------------- #
# Exact counts
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("rows,cols,live,expected", [
    # A lone cell on a 1x1 torus is all eight of its own neighbors.
    (1, 1, [(0, 0)], [[8]]),
    (1, 1, [], [[0]]),
    # 2x2: the cell diagonally opposite a live cell sees it 4 times,
    # orthogonal cells see it twice, and the live cell sees itself 0 times.
    (2, 2, [(0, 0)], [[0, 2], [2, 4]]),
    (2, 2, [(0, 0), (0, 1), (1, 0), (1, 1)], [[8, 8], [8, 8]]),
    # 1x3: the three rows of the neighborhood all land on row 0, so a cell
    # sees its own column twice (itself, from above and below).
    (1, 3, [(0, 1)], [[3, 2, 3]]),
    # 1x2: the empty cell sees the live one from 3 rows x 2 columns.
    (1, 2, [(0, 0)], [[2, 6]]),
    # 3x3 is the smallest torus where all eight neighbors are distinct.
    (3, 3, [(0, 0)], [[0, 1, 1], [1, 1, 1], [1, 1, 1]]),
])
def test_wrapped_counts_are_by_position(rows, cols, live, expected):
    assert grid_with(rows, cols, live).neighbor_counts().tolist() == expected


@pytest.mark.parametrize("rows,cols,live,expected", [
    (1, 1, [(0, 0)], [[0]]),
    (2, 2, [(0, 0)], [[0, 1], [1, 1]]),
    (2, 2, [(0, 0), (0, 1), (1, 0), (1, 1)], [[3, 3], [3, 3]]),
    (1, 3, [(0, 1)], [[1, 0, 1]]),
])
def test_dead_edge_counts_are_by_distinct_cell(rows, cols, live, expected):
    assert grid_with(rows, cols, live, DEAD).neighbor_counts().tolist() == expected


@pytest.mark.parametrize("rows,cols", [(1, 1), (1, 2), (2, 1), (2, 2), (1, 3), (2, 3), (3, 3)])
def test_wrapped_cells_always_have_eight_neighbor_positions(rows, cols):
    grid = Grid(rows, cols, boundary=WRAP)
    for r in range(rows):
        for c in range(cols):
            assert len(grid.neighbors(r, c)) == 8


@pytest.mark.parametrize("rows,cols,self_count,distinct", [
    (1, 1, 8, 0),   # every position is the cell itself
    (1, 2, 2, 1),
    (1, 3, 2, 2),
    (2, 2, 0, 3),   # repeats, but never itself
    (2, 3, 0, 5),
    (3, 3, 0, 8),   # the normal case
])
def test_when_a_wrapped_cell_is_its_own_neighbor(rows, cols, self_count, distinct):
    """A cell neighbors itself exactly when the grid is one cell wide or tall."""
    positions = Grid(rows, cols, boundary=WRAP).neighbors(0, 0)
    assert positions.count((0, 0)) == self_count
    assert len(set(positions) - {(0, 0)}) == distinct


@pytest.mark.parametrize("rows,cols", [(1, 1), (1, 2), (2, 2), (1, 3), (2, 3)])
def test_dead_edge_neighbors_are_distinct_and_never_self(rows, cols):
    grid = Grid(rows, cols, boundary=DEAD)
    for r in range(rows):
        for c in range(cols):
            positions = grid.neighbors(r, c)
            assert len(positions) == len(set(positions))
            assert (r, c) not in positions


@pytest.mark.parametrize("boundary", list(Boundary))
@pytest.mark.parametrize("rows,cols", [(1, 1), (1, 2), (2, 1), (2, 2), (1, 5), (2, 3), (3, 2)])
def test_fast_and_simple_counts_agree_on_small_grids(rows, cols, boundary):
    rng = np.random.default_rng(rows * 10 + cols)
    for _ in range(5):
        grid = Grid(rows, cols, boundary=boundary)
        grid.randomize(0.5, rng)
        scalar = [[grid.live_neighbor_count(r, c) for c in range(cols)] for r in range(rows)]
        assert grid.neighbor_counts().tolist() == scalar


# --------------------------------------------------------------------- #
# Why positions: a small torus is a periodic tiling of the plane
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("rule", [CONWAY, HIGHLIFE, SEEDS, DAY_AND_NIGHT], ids=lambda r: r.name)
@pytest.mark.parametrize("rows,cols", [(1, 1), (1, 2), (2, 2), (1, 3), (2, 3), (3, 3)])
def test_small_torus_matches_its_tiling(rows, cols, rule):
    """A tiny wrapped grid evolves exactly like a big wrapped grid made of
    copies of it, where every neighbor is a distinct cell. Counting by
    position is what makes this true."""
    rng = np.random.default_rng(rows * 7 + cols)
    for _ in range(4):
        states = rng.random((rows, cols)) < 0.5
        small = Simulation(Grid.from_array(states, WRAP), rule=rule)
        big = Simulation(Grid.from_array(np.tile(states, (3, 3)), WRAP), rule=rule)
        for _ in range(8):
            small.step()
            big.step()
            assert np.array_equal(big.cells, np.tile(small.cells, (3, 3)))


# --------------------------------------------------------------------- #
# Consequences
# --------------------------------------------------------------------- #
def test_lone_cell_on_1x1_torus_dies_under_conway_but_lives_under_day_and_night():
    # It has 8 live neighbors, as every cell in an all-live plane would.
    conway = Simulation(grid_with(1, 1, [(0, 0)]), rule=CONWAY)
    conway.step()
    assert conway.population == 0
    day_night = Simulation(grid_with(1, 1, [(0, 0)]), rule=DAY_AND_NIGHT)  # S8 survives
    for _ in range(5):
        day_night.step()
    assert day_night.population == 1


def test_lone_cell_on_1x1_grid_with_dead_edges_has_no_neighbors():
    sim = Simulation(grid_with(1, 1, [(0, 0)], DEAD), rule=CONWAY)
    sim.step()
    assert sim.population == 0
    # B0 would bring an isolated dead cell to life.
    from automata import LifeLikeRule
    born = Simulation(Grid(1, 1, boundary=DEAD), rule=LifeLikeRule.from_notation("B0/S"))
    born.step()
    assert born.population == 1


def test_1x3_torus_history():
    # One live cell: its neighbors see it 3 times (born), and it sees
    # itself twice (survives), so the row fills. A full 1x3 row is an
    # all-live plane: every cell has 8 neighbors, so everything dies.
    sim = Simulation(grid_with(1, 3, [(0, 1)]), rule=CONWAY)
    sim.step()
    assert sim.live_cells() == {(0, 0), (0, 1), (0, 2)}
    sim.step()
    assert sim.population == 0


@pytest.mark.parametrize("rows,cols", [(1, 1), (2, 2), (1, 4)])
def test_tiny_grids_run_through_the_whole_simulation(rows, cols):
    sim = Simulation(Grid(rows, cols))
    sim.randomize(0.5, np.random.default_rng(0))
    sim.start()
    sim.update(5.0)
    sim.toggle_cell(0, 0)
    sim.stamp({(0, 0), (5, 5)}, 0, 0)   # wraps onto the tiny grid
    assert 0 <= sim.population <= rows * cols
