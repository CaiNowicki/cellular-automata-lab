"""The simulation engine: advances generations and tracks run state."""

from __future__ import annotations

from typing import Iterable, List, Optional, Set, Tuple

import numpy as np

from .grid import Boundary
from .interfaces import CellGrid
from .rules import CONWAY, AutomatonRule
from .timing import PopulationHistory, StepTimer
from .types import Coordinate


class Simulation:
    """Owns a grid and a rule, and moves the grid forward in time.

    The simulation knows nothing about rendering. A front end calls
    ``update(elapsed_seconds)`` once per frame; the simulation's
    ``StepTimer`` decides how many generations that time is worth.

    It depends only on the ``CellGrid`` and ``AutomatonRule`` interfaces.
    Front ends should read state through the properties here (``cells``,
    ``shape``, ``boundary``, ``is_alive``) rather than reaching into
    ``grid``.
    """

    MIN_SPEED = 0.5    # generations per second
    MAX_SPEED = 60.0
    DEFAULT_SPEED = 8.0

    def __init__(self, grid: CellGrid, rule: AutomatonRule = CONWAY,
                 speed: float = DEFAULT_SPEED, history_limit: int = 500,
                 auto_pause: bool = True) -> None:
        self.grid = grid
        self.rule = rule
        self.generation = 0
        self.running = False
        self.auto_pause = auto_pause  # pause when extinct or still
        self.timer = StepTimer(speed, self.MIN_SPEED, self.MAX_SPEED)
        self.history = PopulationHistory(grid.population, history_limit)

    # ------------------------------------------------------------------ #
    # Stepping
    # ------------------------------------------------------------------ #
    def step(self) -> bool:
        """Advance exactly one generation. Returns whether anything changed.

        Synchronous by construction: neighbor counts are computed for every
        cell from the current generation, the rule returns a brand-new
        array, and that array replaces the grid in a single assignment.
        """
        current = self.grid.cells
        next_states = self.rule.apply(current, self.grid.neighbor_counts())
        changed = not np.array_equal(current, next_states)
        self.grid.set_cells(next_states)
        self.generation += 1
        self.history.record(self.grid.population)
        return changed

    def update(self, elapsed: float) -> int:
        """Advance as many generations as ``elapsed`` seconds allow.

        Does nothing while paused. With ``auto_pause`` on, pauses when the
        grid dies out or reaches a still life. Returns the generations run.
        """
        if not self.running:
            return 0
        due = self.timer.due(elapsed)
        for done in range(1, due + 1):
            changed = self.step()
            if self.auto_pause and (not changed or self.population == 0):
                self.pause()
                return done
        return due

    # ------------------------------------------------------------------ #
    # Run control
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        """Resume automatic stepping in ``update``."""
        self.running = True

    def pause(self) -> None:
        """Stop automatic stepping and drop any partly elapsed step time."""
        self.running = False
        self.timer.reset()

    def toggle_running(self) -> bool:
        """Start if paused, pause if running. Returns the new running state."""
        if self.running:
            self.pause()
        else:
            self.start()
        return self.running

    @property
    def speed(self) -> float:
        """Generations per second, clamped to [MIN_SPEED, MAX_SPEED]."""
        return self.timer.rate

    @speed.setter
    def speed(self, value: float) -> None:
        self.timer.rate = value

    def faster(self, factor: float = 1.5) -> float:
        """Multiply the speed by ``factor`` (within limits). Returns the new speed."""
        return self.timer.scale(factor)

    def slower(self, factor: float = 1.5) -> float:
        """Divide the speed by ``factor`` (within limits). Returns the new speed."""
        return self.timer.scale(1 / factor)

    # ------------------------------------------------------------------ #
    # Read-only state for front ends
    # ------------------------------------------------------------------ #
    @property
    def cells(self) -> np.ndarray:
        """A read-only view of the current cell states."""
        return self.grid.cells

    @property
    def shape(self) -> Tuple[int, int]:
        return self.grid.shape

    @property
    def boundary(self) -> Boundary:
        return self.grid.boundary

    @property
    def population(self) -> int:
        return self.grid.population

    @property
    def population_history(self) -> List[int]:
        """Population at each recent generation, oldest first (bounded)."""
        return self.history.values()

    def is_alive(self, row: int, col: int) -> bool:
        """Whether one cell is alive (coordinates follow the boundary)."""
        return self.grid.get(row, col)

    def live_cells(self) -> Set[Coordinate]:
        return self.grid.live_cells()

    # ------------------------------------------------------------------ #
    # Replacing the grid's contents: these start a new run at generation 0
    # ------------------------------------------------------------------ #
    def clear(self) -> None:
        """Empty the grid and pause: there is nothing left to run."""
        self.pause()
        self.grid.clear()
        self._restart_counters()

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None:
        """Fill the grid at random (see ``Grid.randomize``). Keeps running if running."""
        self.grid.randomize(density, rng)
        self._restart_counters()

    def load_pattern(self, cells: Iterable[Coordinate], row: int, col: int,
                     clear: bool = True) -> None:
        """Put a pattern's cells at (row, col) offsets, by default on an empty grid."""
        if clear:
            self.grid.clear()
        self.grid.place(cells, row, col)
        self._restart_counters()

    # ------------------------------------------------------------------ #
    # Editing the current run: the generation count carries on
    # ------------------------------------------------------------------ #
    # An edit changes the population without adding a generation, so it
    # corrects the latest history entry instead of appending a new one.
    def toggle_cell(self, row: int, col: int) -> bool:
        """Flip one cell and return its new state."""
        alive = self.grid.toggle(row, col)
        self.history.replace_latest(self.grid.population)
        return alive

    def set_cell(self, row: int, col: int, alive: bool) -> None:
        """Set one cell's state."""
        self.grid.set(row, col, alive)
        self.history.replace_latest(self.grid.population)

    def stamp(self, cells: Iterable[Coordinate], row: int, col: int) -> None:
        """Add a pattern's cells to the grid without clearing or restarting."""
        self.grid.place(cells, row, col)
        self.history.replace_latest(self.grid.population)

    def set_rule(self, rule: AutomatonRule) -> None:
        """Switch rules mid-run; the next step uses the new rule."""
        self.rule = rule

    def set_boundary(self, boundary: Boundary) -> None:
        """Switch edge behaviour mid-run; the cells themselves are unchanged."""
        self.grid.boundary = Boundary(boundary)

    def _restart_counters(self) -> None:
        """Begin a new run: generation 0, fresh timer and population history."""
        self.generation = 0
        self.timer.reset()
        self.history.reset(self.grid.population)

    def __repr__(self) -> str:
        return (f"Simulation(rule={self.rule}, generation={self.generation}, "
                f"population={self.population}, running={self.running})")
