"""The simulation engine: advances generations and tracks run state."""

from __future__ import annotations

from typing import List, Optional

import numpy as np

from .grid import Boundary, Grid
from .rules import CONWAY, AutomatonRule


class Simulation:
    """Owns a grid and a rule, and moves the grid forward in time.

    The simulation knows nothing about rendering. A front end calls
    ``update(elapsed_seconds)`` once per frame; the simulation decides how
    many generations that time span is worth at the current speed.
    """

    MIN_SPEED = 0.5    # generations per second
    MAX_SPEED = 60.0
    DEFAULT_SPEED = 8.0

    def __init__(self, grid: Grid, rule: AutomatonRule = CONWAY,
                 speed: float = DEFAULT_SPEED, history_limit: int = 500) -> None:
        self.grid = grid
        self.rule = rule
        self.generation = 0
        self.running = False
        self._speed = self._clamp_speed(speed)
        self._accumulator = 0.0
        self.history_limit = history_limit
        self.population_history: List[int] = [grid.population]

    # ------------------------------------------------------------------ #
    # Stepping
    # ------------------------------------------------------------------ #
    def step(self) -> bool:
        """Advance exactly one generation. Returns whether anything changed."""
        current = self.grid.cells
        next_states = self.rule.apply(current, self.grid.neighbor_counts())
        changed = not np.array_equal(current, next_states)
        self.grid.set_cells(next_states)
        self.generation += 1
        self._record_population()
        return changed

    def update(self, elapsed: float) -> int:
        """Advance as many generations as ``elapsed`` seconds allow.

        Does nothing while paused. Pauses automatically when the grid dies
        out or reaches a still life. Returns the number of generations run.
        """
        if not self.running:
            return 0
        self._accumulator += max(0.0, elapsed)
        interval = 1.0 / self._speed
        steps = 0
        # Cap catch-up work so a long stall can't freeze the program.
        while self._accumulator >= interval and steps < 10:
            self._accumulator -= interval
            steps += 1
            changed = self.step()
            if self.population == 0 or not changed:
                self.pause()
                break
        if steps == 10:
            self._accumulator = 0.0
        return steps

    # ------------------------------------------------------------------ #
    # Run control
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        self.running = True

    def pause(self) -> None:
        self.running = False
        self._accumulator = 0.0

    def toggle_running(self) -> bool:
        if self.running:
            self.pause()
        else:
            self.start()
        return self.running

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._speed = self._clamp_speed(value)

    def faster(self, factor: float = 1.5) -> float:
        self.speed = self._speed * factor
        return self._speed

    def slower(self, factor: float = 1.5) -> float:
        self.speed = self._speed / factor
        return self._speed

    @classmethod
    def _clamp_speed(cls, value: float) -> float:
        return float(min(cls.MAX_SPEED, max(cls.MIN_SPEED, value)))

    # ------------------------------------------------------------------ #
    # Grid editing (each resets the generation count)
    # ------------------------------------------------------------------ #
    def clear(self) -> None:
        self.pause()
        self.grid.clear()
        self._reset_counters()

    def randomize(self, density: float = 0.3,
                  rng: Optional[np.random.Generator] = None) -> None:
        self.grid.randomize(density, rng)
        self._reset_counters()

    def toggle_cell(self, row: int, col: int) -> bool:
        alive = self.grid.toggle(row, col)
        self._sync_population()
        return alive

    def set_cell(self, row: int, col: int, alive: bool) -> None:
        self.grid.set(row, col, alive)
        self._sync_population()

    def load_pattern(self, cells, row: int, col: int, clear: bool = True) -> None:
        if clear:
            self.grid.clear()
        self.grid.place(cells, row, col)
        self._reset_counters()

    def set_rule(self, rule: AutomatonRule) -> None:
        self.rule = rule

    def set_boundary(self, boundary: Boundary) -> None:
        self.grid.boundary = Boundary(boundary)

    # ------------------------------------------------------------------ #
    # Statistics
    # ------------------------------------------------------------------ #
    @property
    def population(self) -> int:
        return self.grid.population

    def _reset_counters(self) -> None:
        self.generation = 0
        self._accumulator = 0.0
        self.population_history = [self.grid.population]

    def _record_population(self) -> None:
        self.population_history.append(self.grid.population)
        if len(self.population_history) > self.history_limit:
            del self.population_history[0]

    def _sync_population(self) -> None:
        """After a manual edit, the latest history entry should match the grid."""
        self.population_history[-1] = self.grid.population

    def __repr__(self) -> str:
        return (f"Simulation(rule={self.rule}, generation={self.generation}, "
                f"population={self.population}, running={self.running})")
