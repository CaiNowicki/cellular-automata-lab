"""The CellGrid interface really is all the simulation needs.

``SparseGrid`` below stores only live cells in a Python set, which is a
completely different storage strategy from ``Grid``'s NumPy array. The
simulation runs it unchanged and gets identical results.
"""

from typing import Iterable, Optional, Set, Tuple

import numpy as np
import pytest

from automata import CONWAY, HIGHLIFE, Boundary, CellGrid, Grid, Simulation


class SparseGrid:
    def __init__(self, rows: int, cols: int, boundary: Boundary = Boundary.WRAP) -> None:
        self.rows, self.cols = rows, cols
        self.boundary = boundary
        self.alive: Set[Tuple[int, int]] = set()

    @property
    def shape(self):
        return self.rows, self.cols

    @property
    def cells(self) -> np.ndarray:
        array = np.zeros(self.shape, dtype=bool)
        for r, c in self.alive:
            array[r, c] = True
        array.flags.writeable = False
        return array

    @property
    def population(self) -> int:
        return len(self.alive)

    def neighbor_counts(self) -> np.ndarray:
        counts = np.zeros(self.shape, dtype=np.uint8)
        for r, c in self.alive:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if (dr, dc) != (0, 0):
                        pos = self.boundary.resolve(r + dr, c + dc, self.rows, self.cols)
                        if pos is not None:
                            counts[pos] += 1
        return counts

    def set_cells(self, states: np.ndarray) -> None:
        self.alive = {(int(r), int(c)) for r, c in np.argwhere(states)}

    def get(self, row: int, col: int) -> bool:
        pos = self.boundary.resolve(row, col, self.rows, self.cols)
        return pos in self.alive

    def set(self, row: int, col: int, alive: bool) -> None:
        pos = self.boundary.resolve(row, col, self.rows, self.cols)
        if pos is not None:
            (self.alive.add if alive else self.alive.discard)(pos)

    def toggle(self, row: int, col: int) -> bool:
        self.set(row, col, not self.get(row, col))
        return self.get(row, col)

    def clear(self) -> None:
        self.alive.clear()

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None:
        rng = rng or np.random.default_rng()
        self.set_cells(rng.random(self.shape) < density)

    def place(self, cells: Iterable[Tuple[int, int]], row: int, col: int) -> None:
        for dr, dc in cells:
            self.set(row + dr, col + dc, True)

    def live_cells(self):
        return set(self.alive)


def test_both_grids_satisfy_the_interface():
    assert isinstance(Grid(3), CellGrid)
    assert isinstance(SparseGrid(3, 3), CellGrid)


@pytest.mark.parametrize("boundary", list(Boundary))
@pytest.mark.parametrize("rule", [CONWAY, HIGHLIFE], ids=lambda r: r.name)
def test_simulation_runs_any_cell_grid(rule, boundary):
    states = np.random.default_rng(4).random((14, 18)) < 0.35
    dense = Simulation(Grid.from_array(states, boundary=boundary), rule=rule)
    sparse_grid = SparseGrid(14, 18, boundary)
    sparse_grid.set_cells(states)
    sparse = Simulation(sparse_grid, rule=rule)
    for _ in range(25):
        dense.step()
        sparse.step()
        assert sparse.live_cells() == dense.live_cells()
    assert sparse.population_history == dense.population_history


def test_simulation_editing_works_on_any_cell_grid():
    sim = Simulation(SparseGrid(10, 10))
    sim.toggle_cell(1, 1)
    sim.stamp({(0, 0), (0, 1)}, 5, 5)
    assert sim.live_cells() == {(1, 1), (5, 5), (5, 6)}
    sim.clear()
    assert sim.population == 0
