"""Grid storage: cell access, boundaries, bulk edits and neighbor counting."""

import numpy as np
import pytest

from automata.grid import Boundary, Grid


def test_new_grid_is_empty():
    grid = Grid(4, 6)
    assert grid.shape == (4, 6)
    assert grid.population == 0


def test_square_grid_when_cols_omitted():
    assert Grid(5).shape == (5, 5)


@pytest.mark.parametrize("rows,cols", [(0, 3), (3, 0), (-1, 2)])
def test_rejects_non_positive_dimensions(rows, cols):
    with pytest.raises(ValueError):
        Grid(rows, cols)


def test_toggle_and_set():
    grid = Grid(3)
    assert grid.toggle(1, 1) is True
    assert grid.get(1, 1)
    assert grid.toggle(1, 1) is False
    grid[0, 2] = True
    assert grid[0, 2]
    assert grid.population == 1


def test_cells_view_is_read_only():
    grid = Grid(3)
    with pytest.raises(ValueError):
        grid.cells[0, 0] = True


def test_wrap_boundary_resolves_out_of_range_coordinates():
    grid = Grid(4, 5, boundary=Boundary.WRAP)
    grid.set(-1, -1, True)
    assert grid.get(3, 4)
    assert grid.get(7, 9)  # wraps more than once


def test_dead_boundary_ignores_out_of_range_coordinates():
    grid = Grid(4, boundary=Boundary.DEAD)
    grid.set(-1, 0, True)
    grid.set(4, 4, True)
    assert grid.population == 0
    assert grid.get(-1, 0) is False
    assert grid.toggle(10, 10) is False


def test_corner_neighbors_depend_on_boundary():
    wrapped = Grid(5, boundary=Boundary.WRAP)
    dead = Grid(5, boundary=Boundary.DEAD)
    assert len(wrapped.neighbors(0, 0)) == 8
    assert (4, 4) in wrapped.neighbors(0, 0)
    assert sorted(dead.neighbors(0, 0)) == [(0, 1), (1, 0), (1, 1)]


@pytest.mark.parametrize("boundary", list(Boundary))
def test_vectorised_counts_match_scalar_counts(boundary):
    rng = np.random.default_rng(7)
    grid = Grid(9, 13, boundary=boundary)
    grid.randomize(0.4, rng)
    counts = grid.neighbor_counts()
    for r in range(grid.rows):
        for c in range(grid.cols):
            assert counts[r, c] == grid.live_neighbor_count(r, c), (r, c)


def test_neighbor_counts_wrap_across_edges():
    grid = Grid(5, boundary=Boundary.WRAP)
    grid.set(0, 0, True)
    counts = grid.neighbor_counts()
    assert counts[4, 4] == 1
    assert counts[0, 4] == 1
    assert counts[4, 0] == 1
    assert counts[0, 0] == 0


def test_neighbor_counts_do_not_wrap_with_dead_boundary():
    grid = Grid(5, boundary=Boundary.DEAD)
    grid.set(0, 0, True)
    counts = grid.neighbor_counts()
    assert counts[4, 4] == 0
    assert counts[1, 1] == 1
    assert counts.sum() == 3


def test_randomize_is_reproducible_and_validates_density():
    a, b = Grid(10), Grid(10)
    a.randomize(0.5, np.random.default_rng(1))
    b.randomize(0.5, np.random.default_rng(1))
    assert a == b
    with pytest.raises(ValueError):
        a.randomize(1.5)


def test_randomize_extremes():
    grid = Grid(6)
    grid.randomize(1.0)
    assert grid.population == 36
    grid.randomize(0.0)
    assert grid.population == 0


def test_place_and_clear():
    grid = Grid(5)
    grid.place({(0, 0), (0, 1), (1, 0)}, 2, 2)
    assert grid.live_cells() == {(2, 2), (2, 3), (3, 2)}
    grid.clear()
    assert grid.population == 0


def test_from_array_copy_and_str():
    grid = Grid.from_array([[0, 1], [1, 0]])
    clone = grid.copy()
    assert clone == grid
    clone.toggle(0, 0)
    assert clone != grid
    assert str(grid) == ".O\nO."


def test_set_cells_checks_shape():
    grid = Grid(3)
    with pytest.raises(ValueError):
        grid.set_cells(np.zeros((2, 2), dtype=bool))
