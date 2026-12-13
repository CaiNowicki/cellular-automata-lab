"""Turning wall-clock time into simulation steps, and recording statistics."""

from __future__ import annotations

import math
from collections import deque
from typing import Deque, List


class StepTimer:
    """Converts elapsed seconds into a whole number of steps at a given rate.

    The rate is clamped to ``[min_rate, max_rate]`` steps per second. If a
    frame arrives very late (the window was dragged, the machine stalled),
    at most ``max_catch_up`` steps are released and the backlog is dropped,
    so the program never freezes trying to catch up.
    """

    def __init__(self, rate: float, min_rate: float, max_rate: float,
                 max_catch_up: int = 10) -> None:
        if not 0 < min_rate <= max_rate:
            raise ValueError("need 0 < min_rate <= max_rate")
        self.min_rate = min_rate
        self.max_rate = max_rate
        self.max_catch_up = max_catch_up
        self._rate = self._clamp(rate)
        self._accumulated = 0.0

    @property
    def rate(self) -> float:
        return self._rate

    @rate.setter
    def rate(self, value: float) -> None:
        self._rate = self._clamp(value)

    def _clamp(self, value: float) -> float:
        if math.isnan(value):
            return self.min_rate
        return float(min(self.max_rate, max(self.min_rate, value)))

    def scale(self, factor: float) -> float:
        self.rate = self._rate * factor
        return self._rate

    def reset(self) -> None:
        self._accumulated = 0.0

    def due(self, elapsed: float) -> int:
        """Add ``elapsed`` seconds and return how many steps are now due."""
        self._accumulated += max(0.0, elapsed)
        interval = 1.0 / self._rate
        steps = int(self._accumulated // interval)
        if steps > self.max_catch_up:
            self._accumulated = 0.0
            return self.max_catch_up
        self._accumulated -= steps * interval
        return steps


class PopulationHistory:
    """A bounded record of the population after each generation."""

    def __init__(self, initial: int, limit: int = 500) -> None:
        self._values: Deque[int] = deque([initial], maxlen=max(1, limit))

    def record(self, population: int) -> None:
        self._values.append(population)

    def replace_latest(self, population: int) -> None:
        """After a manual edit, the latest entry should match the grid."""
        self._values[-1] = population

    def reset(self, population: int) -> None:
        self._values.clear()
        self._values.append(population)

    @property
    def limit(self) -> int:
        return self._values.maxlen

    def values(self) -> List[int]:
        return list(self._values)

    def __len__(self) -> int:
        return len(self._values)
