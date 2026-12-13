"""Core cellular automata model: no rendering or input handling lives here."""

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

__all__ = [
    "AutomatonRule",
    "Boundary",
    "CellGrid",
    "CONWAY",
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
