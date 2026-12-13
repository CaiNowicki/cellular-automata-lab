"""Interfaces between the parts of the model.

``Simulation`` depends on these protocols, not on concrete classes, so a
different storage strategy (sparse, bit-packed, GPU-backed, ...) can replace
``Grid`` without any change to the simulation loop. ``AutomatonRule`` in
``rules.py`` plays the same role for transition rules.
"""

from __future__ import annotations

from typing import Iterable, Optional, Protocol, Set, Tuple, runtime_checkable

import numpy as np

from .grid import Boundary

Coordinate = Tuple[int, int]


@runtime_checkable
class CellGrid(Protocol):
    """What the simulation needs from a grid of two-state cells."""

    boundary: Boundary

    @property
    def shape(self) -> Tuple[int, int]:
        """(rows, cols)."""

    @property
    def cells(self) -> np.ndarray:
        """Every cell state as a 2-D boolean array. Callers must not modify it."""

    @property
    def population(self) -> int:
        """The number of live cells."""

    def neighbor_counts(self) -> np.ndarray:
        """Live-neighbor count for every cell, from the current states."""

    def set_cells(self, states: np.ndarray) -> None:
        """Replace every cell state at once."""

    def get(self, row: int, col: int) -> bool: ...

    def set(self, row: int, col: int, alive: bool) -> None: ...

    def toggle(self, row: int, col: int) -> bool: ...

    def clear(self) -> None: ...

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None: ...

    def place(self, cells: Iterable[Coordinate], row: int, col: int) -> None: ...

    def live_cells(self) -> Set[Coordinate]: ...
