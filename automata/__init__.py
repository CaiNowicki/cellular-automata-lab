"""Core cellular automata model: no rendering or input handling lives here.

Modules:
    grid        ``Grid`` (cell storage, neighbor counts) and ``Boundary``
    rules       ``AutomatonRule`` interface, ``LifeLikeRule`` and the presets
    simulation  ``Simulation``: steps the grid and tracks run state
    timing      ``StepTimer`` and ``PopulationHistory``, used by Simulation
    patterns    ``Pattern`` and ``PatternLibrary`` of well-known shapes
    interfaces  ``CellGrid``, the protocol Simulation depends on
    types       shared type aliases such as ``Coordinate``

Everything a caller normally needs is re-exported here.
"""

from .grid import Boundary, Grid
from .interfaces import CellGrid
from .patterns import Pattern, PatternLibrary
from .rules import (
    CONWAY,
    DAY_AND_NIGHT,
    HIGHLIFE,
    PRESET_RULES,
    SEEDS,
    AutomatonRule,
    LifeLikeRule,
    get_rule,
)
from .simulation import Simulation
from .timing import PopulationHistory, StepTimer
from .types import Coordinate

__all__ = [
    "AutomatonRule",
    "Boundary",
    "CellGrid",
    "CONWAY",
    "Coordinate",
    "DAY_AND_NIGHT",
    "Grid",
    "HIGHLIFE",
    "LifeLikeRule",
    "PRESET_RULES",
    "Pattern",
    "PatternLibrary",
    "PopulationHistory",
    "SEEDS",
    "Simulation",
    "StepTimer",
    "get_rule",
]
