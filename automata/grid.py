"""Grid storage and neighborhood logic.

The grid stores cell states as a 2-D NumPy boolean array rather than as a
matrix of ``Cell`` objects. See ``docs/architecture.md`` for the reasoning.
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable, Optional, Tuple

import numpy as np

Coordinate = Tuple[int, int]


class Boundary(Enum):
    """How the grid treats cells beyond its edges."""

    WRAP = "wrap"  # toroidal: the top edge touches the bottom, the left the right
    DEAD = "dead"  # everything outside the grid is permanently dead

    def __str__(self) -> str:
        return self.value


# The eight (row, column) offsets of the Moore neighborhood.
MOORE_OFFSETS: Tuple[Coordinate, ...] = tuple(
    (dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)
)


class Grid:
    """A rectangular field of live/dead cells with configurable boundaries."""

    def __init__(self, rows: int, cols: Optional[int] = None,
                 boundary: Boundary = Boundary.WRAP) -> None:
        cols = rows if cols is None else cols
        if rows < 1 or cols < 1:
            raise ValueError("grid dimensions must be positive")
        self.rows = rows
        self.cols = cols
        self.boundary = Boundary(boundary)
        self._cells = np.zeros((rows, cols), dtype=bool)

    # ------------------------------------------------------------------ #
    # Construction helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def from_array(cls, states, boundary: Boundary = Boundary.WRAP) -> "Grid":
        array = np.asarray(states, dtype=bool)
        if array.ndim != 2:
            raise ValueError("states must be a 2-D array")
        grid = cls(*array.shape, boundary=boundary)
        grid._cells[:] = array
        return grid

    def copy(self) -> "Grid":
        return Grid.from_array(self._cells.copy(), boundary=self.boundary)

    # ------------------------------------------------------------------ #
    # State access
    # ------------------------------------------------------------------ #
    @property
    def shape(self) -> Tuple[int, int]:
        return self.rows, self.cols

    @property
    def cells(self) -> np.ndarray:
        """A read-only view of the cell states."""
        view = self._cells.view()
        view.flags.writeable = False
        return view

    def set_cells(self, states) -> None:
        """Replace every cell state at once (used by the simulation step)."""
        array = np.asarray(states, dtype=bool)
        if array.shape != self.shape:
            raise ValueError(f"expected shape {self.shape}, got {array.shape}")
        self._cells[:] = array

    def _resolve(self, row: int, col: int) -> Optional[Coordinate]:
        """Map a coordinate onto the grid, honouring the boundary rule.

        Returns ``None`` for coordinates that fall outside a DEAD-bounded grid.
        """
        if self.boundary is Boundary.WRAP:
            return row % self.rows, col % self.cols
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return row, col
        return None

    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.rows and 0 <= col < self.cols

    def get(self, row: int, col: int) -> bool:
        resolved = self._resolve(row, col)
        return False if resolved is None else bool(self._cells[resolved])

    def set(self, row: int, col: int, alive: bool) -> None:
        resolved = self._resolve(row, col)
        if resolved is not None:
            self._cells[resolved] = bool(alive)

    def toggle(self, row: int, col: int) -> bool:
        """Flip a cell and return its new state."""
        resolved = self._resolve(row, col)
        if resolved is None:
            return False
        self._cells[resolved] = not self._cells[resolved]
        return bool(self._cells[resolved])

    def __getitem__(self, position: Coordinate) -> bool:
        return self.get(*position)

    def __setitem__(self, position: Coordinate, alive: bool) -> None:
        self.set(*position, alive)

    # ------------------------------------------------------------------ #
    # Bulk operations
    # ------------------------------------------------------------------ #
    @property
    def population(self) -> int:
        return int(np.count_nonzero(self._cells))

    def clear(self) -> None:
        self._cells[:] = False

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None:
        if not 0.0 <= density <= 1.0:
            raise ValueError("density must be between 0 and 1")
        rng = rng if rng is not None else np.random.default_rng()
        self._cells[:] = rng.random(self.shape) < density

    def place(self, cells: Iterable[Coordinate], row: int, col: int) -> None:
        """Turn on each (dr, dc) offset relative to (row, col)."""
        for dr, dc in cells:
            self.set(row + dr, col + dc, True)

    def live_cells(self) -> set:
        return {(int(r), int(c)) for r, c in np.argwhere(self._cells)}

    # ------------------------------------------------------------------ #
    # Neighborhoods
    # ------------------------------------------------------------------ #
    def neighbors(self, row: int, col: int) -> list:
        """Coordinates of the (up to eight) neighbors of a cell."""
        result = []
        for dr, dc in MOORE_OFFSETS:
            resolved = self._resolve(row + dr, col + dc)
            if resolved is not None:
                result.append(resolved)
        return result

    def live_neighbor_count(self, row: int, col: int) -> int:
        return sum(self._cells[pos] for pos in self.neighbors(row, col))

    def neighbor_counts(self) -> np.ndarray:
        """Live-neighbor count for every cell, computed in one vectorised pass.

        For a WRAP boundary the array is shifted with ``np.roll``. For a DEAD
        boundary it is padded with a ring of dead cells and sliced, so nothing
        leaks around the edges.
        """
        cells = self._cells.astype(np.uint8)
        if self.boundary is Boundary.WRAP:
            return sum(np.roll(cells, (dr, dc), axis=(0, 1))
                       for dr, dc in MOORE_OFFSETS)
        padded = np.pad(cells, 1, mode="constant", constant_values=0)
        counts = np.zeros(self.shape, dtype=np.uint8)
        for dr, dc in MOORE_OFFSETS:
            counts += padded[1 + dr:1 + dr + self.rows, 1 + dc:1 + dc + self.cols]
        return counts

    # ------------------------------------------------------------------ #
    # Presentation and comparison
    # ------------------------------------------------------------------ #
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Grid):
            return NotImplemented
        return (self.boundary is other.boundary
                and np.array_equal(self._cells, other._cells))

    def __repr__(self) -> str:
        return (f"Grid(rows={self.rows}, cols={self.cols}, "
                f"boundary={self.boundary.value}, population={self.population})")

    def __str__(self) -> str:
        return "\n".join("".join("O" if alive else "." for alive in row)
                         for row in self._cells)
