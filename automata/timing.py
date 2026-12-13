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
        """Steps per second. Setting it clamps to the limits; NaN becomes the minimum."""
        return self._rate

    @rate.setter
    def rate(self, value: float) -> None:
        self._rate = self._clamp(value)

    def _clamp(self, value: float) -> float:
        if math.isnan(value):
            return self.min_rate
        return float(min(self.max_rate, max(self.min_rate, value)))

    def scale(self, factor: float) -> float:
        """Multiply the rate by ``factor`` (then clamp). Returns the new rate."""
        self.rate = self._rate * factor
        return self._rate

    def reset(self) -> None:
        """Forget partly elapsed time, so the next step waits a full interval."""
        self._accumulated = 0.0

    def due(self, elapsed: float) -> int:
        """Add ``elapsed`` seconds and return how many steps are now due."""
        self._accumulated += max(0.0, elapsed)
        # Leftover time below one interval carries over to the next call,
        # so the average rate is exact even when frames are uneven.
        interval = 1.0 / self._rate
        steps = int(self._accumulated // interval)
        if steps > self.max_catch_up:
            self._accumulated = 0.0
            return self.max_catch_up
        self._accumulated -= steps * interval
        return steps


class PopulationHistory:
    """A bounded record of the population after each generation.

    The first entry is the starting population. Once ``limit`` entries are
    stored, the oldest is dropped for each new one.
    """

    def __init__(self, initial: int, limit: int = 500) -> None:
        self._values: Deque[int] = deque([initial], maxlen=max(1, limit))

    def record(self, population: int) -> None:
        """Append the population after a new generation."""
        self._values.append(population)

    def replace_latest(self, population: int) -> None:
        """Correct the latest entry after a manual edit within a generation."""
        self._values[-1] = population

    def reset(self, population: int) -> None:
        """Start again from a single entry (a new run)."""
        self._values.clear()
        self._values.append(population)

    @property
    def limit(self) -> int:
        """The most entries kept."""
        return self._values.maxlen

    def values(self) -> List[int]:
        """A copy of the stored populations, oldest first."""
        return list(self._values)

    def __len__(self) -> int:
        return len(self._values)
