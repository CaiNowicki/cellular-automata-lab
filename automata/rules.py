"""State-transition rules for two-state, Moore-neighborhood automata."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Dict, Iterable

import numpy as np


class AutomatonRule(ABC):
    """Decides each cell's next state from its state and live-neighbor count.

    Subclasses implement the scalar ``next_state``. ``apply`` evaluates the
    rule over a whole grid; the default works for any subclass, and
    subclasses may override it with a faster vectorised version.
    """

    name: str = "Unnamed rule"

    @abstractmethod
    def next_state(self, alive: bool, neighbors: int) -> bool:
        """Return whether a cell is alive in the next generation."""

    def apply(self, states: np.ndarray, neighbor_counts: np.ndarray) -> np.ndarray:
        """Next states for a whole grid, as a new boolean array.

        ``states`` and ``neighbor_counts`` have the same shape. This default
        calls ``next_state`` once per cell: correct for any rule, but slow.
        """
        vectorised = np.vectorize(self.next_state, otypes=[bool])
        return vectorised(states, neighbor_counts)


# Rule notation, e.g. "B36/S23": the digits after B are the neighbor counts
# that bring a dead cell to life, the digits after S those that keep a live
# cell alive. Either list may be empty ("B2/S" is Seeds). Some sources write
# survival first ("23/3" or "S23/B3"); the second pattern accepts "S23/B3".
_NOTATION = re.compile(r"^\s*B([0-8]*)\s*/\s*S([0-8]*)\s*$", re.IGNORECASE)
_SURVIVAL_FIRST = re.compile(r"^\s*S([0-8]*)\s*/\s*B([0-8]*)\s*$", re.IGNORECASE)


class LifeLikeRule(AutomatonRule):
    """A "Life-like" rule given by birth and survival neighbor counts.

    Conway's Game of Life is ``LifeLikeRule({3}, {2, 3})``, written B3/S23:
    a dead cell with exactly three live neighbors is born, and a live cell
    with two or three live neighbors survives. Every other cell is dead in
    the next generation.
    """

    def __init__(self, birth: Iterable[int], survival: Iterable[int],
                 name: str | None = None) -> None:
        self.birth = frozenset(int(n) for n in birth)
        self.survival = frozenset(int(n) for n in survival)
        for count in self.birth | self.survival:
            if not 0 <= count <= 8:
                raise ValueError(f"neighbor count {count} is outside 0-8")
        self.name = name or self.notation
        # Lookup table indexed by alive * 9 + neighbors: entries 0-8 are the
        # birth conditions, entries 9-17 the survival conditions.
        self._table = np.zeros(18, dtype=bool)
        self._table[list(self.birth)] = True
        self._table[[9 + n for n in self.survival]] = True

    @classmethod
    def from_notation(cls, notation: str, name: str | None = None) -> "LifeLikeRule":
        """Parse B/S notation such as ``"B3/S23"`` (``"S23/B3"`` also works)."""
        match = _NOTATION.match(notation)
        if match:
            birth, survival = match.groups()
        else:
            match = _SURVIVAL_FIRST.match(notation)
            if not match:
                raise ValueError(f"not a valid B/S rule: {notation!r}")
            survival, birth = match.groups()
        return cls((int(d) for d in birth), (int(d) for d in survival), name=name)

    @property
    def notation(self) -> str:
        """Canonical B/S notation, digits sorted: ``B36/S23``."""
        birth = "".join(str(n) for n in sorted(self.birth))
        survival = "".join(str(n) for n in sorted(self.survival))
        return f"B{birth}/S{survival}"

    def next_state(self, alive: bool, neighbors: int) -> bool:
        """Survive if alive and the count is in S; be born if dead and it is in B."""
        if alive:
            return neighbors in self.survival
        return neighbors in self.birth

    def apply(self, states: np.ndarray, neighbor_counts: np.ndarray) -> np.ndarray:
        # One table lookup per cell. This is several times faster than
        # testing set membership with np.isin, and works for any B/S rule.
        index = states.astype(np.uint8) * 9 + neighbor_counts.astype(np.uint8)
        return self._table[index]

    def __eq__(self, other: object) -> bool:
        """Rules are equal when they behave the same; the name is ignored,
        so ``LifeLikeRule.from_notation("B3/S23") == CONWAY``."""
        if not isinstance(other, LifeLikeRule):
            return NotImplemented
        return self.birth == other.birth and self.survival == other.survival

    def __hash__(self) -> int:
        return hash((self.birth, self.survival))

    def __repr__(self) -> str:
        return f"LifeLikeRule.from_notation({self.notation!r}, name={self.name!r})"

    def __str__(self) -> str:
        return self.name if self.name == self.notation else f"{self.name} ({self.notation})"


# --------------------------------------------------------------------- #
# Presets
# --------------------------------------------------------------------- #
CONWAY = LifeLikeRule.from_notation("B3/S23", name="Conway's Life")
HIGHLIFE = LifeLikeRule.from_notation("B36/S23", name="HighLife")
SEEDS = LifeLikeRule.from_notation("B2/S", name="Seeds")
DAY_AND_NIGHT = LifeLikeRule.from_notation("B3678/S34678", name="Day & Night")

PRESET_RULES: Dict[str, LifeLikeRule] = {
    rule.name: rule for rule in (CONWAY, HIGHLIFE, SEEDS, DAY_AND_NIGHT)
}


def get_rule(name_or_notation: str) -> LifeLikeRule:
    """Look up a preset by name (case-insensitive) or parse B/S notation."""
    for name, rule in PRESET_RULES.items():
        if name.lower() == name_or_notation.strip().lower():
            return rule
    parsed = LifeLikeRule.from_notation(name_or_notation)
    # Typing a preset's notation should give back the named preset.
    return next((rule for rule in PRESET_RULES.values() if rule == parsed), parsed)
