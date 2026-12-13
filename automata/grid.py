"""Grid storage and neighborhood logic.

The grid stores cell states as a 2-D NumPy boolean array rather than as a
matrix of ``Cell`` objects. See ``docs/architecture.md`` for the reasoning.
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable, List, Optional, Set, Tuple

import numpy as np

from .types import Coordinate


class Boundary(Enum):
    """How the grid treats cells beyond its edges.

    Each member carries its own behaviour, so ``Grid`` never branches on the
    boundary type. Adding a boundary (for example a mirrored edge) means
    adding a member and its two cases here, and nothing else.
    """

    WRAP = "wrap"  # toroidal: the top edge touches the bottom, the left the right
    DEAD = "dead"  # everything outside the grid is permanently dead

    def resolve(self, row: int, col: int, rows: int, cols: int) -> Optional[Coordinate]:
        """Map a coordinate onto a rows x cols grid, or None if it lies outside."""
        if self is Boundary.WRAP:
            return row % rows, col % cols
        if 0 <= row < rows and 0 <= col < cols:
            return row, col
        return None

    def pad(self, cells: np.ndarray) -> np.ndarray:
        """Surround ``cells`` with a one-cell border of what lies beyond the edge."""
        if self is Boundary.WRAP:
            return np.pad(cells, 1, mode="wrap")   # copies of the opposite edges
        return np.pad(cells, 1, mode="constant", constant_values=0)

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
        """Build a grid from any 2-D array-like of truthy/falsy values.

        The data is copied, so later changes to ``states`` don't affect the grid.
        """
        array = np.asarray(states, dtype=bool)
        if array.ndim != 2:
            raise ValueError("states must be a 2-D array")
        grid = cls(*array.shape, boundary=boundary)
        grid._cells[:] = array
        return grid

    def copy(self) -> "Grid":
        """An independent grid with the same cells and boundary."""
        return Grid.from_array(self._cells.copy(), boundary=self.boundary)

    # ------------------------------------------------------------------ #
    # State access
    # ------------------------------------------------------------------ #
    @property
    def shape(self) -> Tuple[int, int]:
        """``(rows, cols)``, in the same order as NumPy's ``shape``."""
        return self.rows, self.cols

    @property
    def cells(self) -> np.ndarray:
        """A read-only view of the cell states.

        It is a view, not a copy, so it is cheap to take every frame, but it
        reflects later changes to the grid. Writing to it raises an error:
        all changes go through the grid's own methods.
        """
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
        return self.boundary.resolve(row, col, self.rows, self.cols)

    def in_bounds(self, row: int, col: int) -> bool:
        """Whether (row, col) is on the grid itself, ignoring wrapping."""
        return 0 <= row < self.rows and 0 <= col < self.cols

    def get(self, row: int, col: int) -> bool:
        """A cell's state. Coordinates wrap or read as dead per the boundary."""
        resolved = self._resolve(row, col)
        return False if resolved is None else bool(self._cells[resolved])

    def set(self, row: int, col: int, alive: bool) -> None:
        """Set a cell's state. Off-grid writes on a DEAD grid are ignored."""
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

    # grid[row, col] is shorthand for get/set.
    def __getitem__(self, position: Coordinate) -> bool:
        return self.get(*position)

    def __setitem__(self, position: Coordinate, alive: bool) -> None:
        self.set(*position, alive)

    # ------------------------------------------------------------------ #
    # Bulk operations
    # ------------------------------------------------------------------ #
    @property
    def population(self) -> int:
        """The number of live cells."""
        return int(np.count_nonzero(self._cells))

    def clear(self) -> None:
        """Kill every cell."""
        self._cells[:] = False

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None:
        """Make each cell independently alive with probability ``density``.

        Pass a seeded ``rng`` for a repeatable result (the tests do).
        """
        if not 0.0 <= density <= 1.0:
            raise ValueError("density must be between 0 and 1")
        rng = rng if rng is not None else np.random.default_rng()
        self._cells[:] = rng.random(self.shape) < density

    def place(self, cells: Iterable[Coordinate], row: int, col: int) -> None:
        """Turn on each (dr, dc) offset relative to (row, col).

        Cells already alive stay alive; nothing is cleared. Offsets that land
        off the grid wrap or are dropped, according to the boundary.
        """
        for dr, dc in cells:
            self.set(row + dr, col + dc, True)

    def live_cells(self) -> Set[Coordinate]:
        """The coordinates of every live cell, as plain Python ints."""
        return {(int(r), int(c)) for r, c in np.argwhere(self._cells)}

    # ------------------------------------------------------------------ #
    # Neighborhoods
    # ------------------------------------------------------------------ #
    def neighbors(self, row: int, col: int) -> List[Coordinate]:
        """Coordinates of a cell's neighbor positions, one per offset.

        With WRAP edges there are always eight positions. On a grid smaller
        than 3 in some direction, several positions land on the same cell,
        and on a grid 1 cell wide or tall some land on the cell itself.
        Repeats are kept: neighbors are counted by position, which matches
        the infinite plane tiled with copies of this grid. With DEAD edges,
        positions off the grid are dropped and the rest are distinct.
        """
        result: List[Coordinate] = []
        for dr, dc in MOORE_OFFSETS:
            resolved = self._resolve(row + dr, col + dc)
            if resolved is not None:
                result.append(resolved)
        return result

    def live_neighbor_count(self, row: int, col: int) -> int:
        """Live neighbors of one cell. Slow but simple: a reference for
        ``neighbor_counts``, which the simulation actually uses."""
        return sum(self._cells[pos] for pos in self.neighbors(row, col))

    def neighbor_counts(self) -> np.ndarray:
        """Live-neighbor count for every cell, computed in one vectorised pass.

        The grid is padded with a one-cell border, then the eight shifted
        views of the padded array are added together. For a WRAP boundary
        the border is a copy of the opposite edge, so cells see across it.
        For a DEAD boundary the border is all zeros, so nothing leaks around
        the edges.

        Counts are by position, as in ``neighbors()``: on a very small
        wrapped grid one cell can be counted more than once. On a 1x1 torus,
        for example, a live cell has 8 live neighbors (itself, 8 times).
        """
        # Viewing the bools as uint8 lets the slices be summed directly.
        # A count never exceeds 8, so uint8 can't overflow.
        padded = self.boundary.pad(self._cells.view(np.uint8))
        counts = np.zeros(self.shape, dtype=np.uint8)
        for dr, dc in MOORE_OFFSETS:
            counts += padded[1 + dr:1 + dr + self.rows, 1 + dc:1 + dc + self.cols]
        return counts

    # ------------------------------------------------------------------ #
    # Presentation and comparison
    # ------------------------------------------------------------------ #
    def __eq__(self, other: object) -> bool:
        """Grids are equal when their cells and boundary match.

        Grids are mutable, so defining ``__eq__`` leaves them unhashable on
        purpose: they can't be used as dict keys or set members.
        """
        if not isinstance(other, Grid):
            return NotImplemented
        return (self.boundary is other.boundary
                and np.array_equal(self._cells, other._cells))

    def __repr__(self) -> str:
        return (f"Grid(rows={self.rows}, cols={self.cols}, "
                f"boundary={self.boundary.value}, population={self.population})")

    def __str__(self) -> str:
        """The grid as text, "O" for live and "." for dead (as in tests)."""
        return "\n".join("".join("O" if alive else "." for alive in row)
                         for row in self._cells)
