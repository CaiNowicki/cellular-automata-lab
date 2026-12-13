"""Core cellular automata model: no rendering or input handling lives here."""

from .grid import Boundary, Grid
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

__all__ = [
    "AutomatonRule",
    "Boundary",
    "CONWAY",
    "DAY_AND_NIGHT",
    "Grid",
    "HIGHLIFE",
    "LifeLikeRule",
    "PRESET_RULES",
    "Pattern",
    "PatternLibrary",
    "SEEDS",
    "Simulation",
    "get_rule",
]
