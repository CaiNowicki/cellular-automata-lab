"""Predefined starting configurations.

Patterns are drawn as plaintext art below, which keeps them easy to read
and check against references such as the LifeWiki.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterator, List

from .types import Coordinate


@dataclass(frozen=True)
class Pattern:
    """A named set of live cells, stored as (row, col) offsets from (0, 0)."""

    name: str
    cells: FrozenSet[Coordinate]
    description: str = ""
    category: str = "Misc"
    rule_hint: str = "B3/S23"  # the rule the pattern is known for

    @classmethod
    def from_text(cls, name: str, text: str, **kwargs) -> "Pattern":
        """Build a pattern from plaintext art.

        ``O``, ``*`` or ``#`` is a live cell; any other character (normally
        ``.``) is dead. Leading indentation is ignored, so the art can be
        indented to match the code around it. Extra keyword arguments are
        passed to the constructor (``description``, ``category``, ...).
        """
        lines = [line.strip() for line in text.strip("\n").splitlines()]
        cells = frozenset(
            (r, c)
            for r, line in enumerate(lines)
            for c, ch in enumerate(line)
            if ch in "O*#"
        )
        if not cells:
            raise ValueError(f"pattern {name!r} has no live cells")
        return cls(name=name, cells=cells, **kwargs)

    @property
    def height(self) -> int:
        """Rows spanned by the pattern's bounding box."""
        return max(r for r, _ in self.cells) + 1

    @property
    def width(self) -> int:
        """Columns spanned by the pattern's bounding box."""
        return max(c for _, c in self.cells) + 1

    def centered_origin(self, rows: int, cols: int) -> Coordinate:
        """The top-left position that centres this pattern on a grid."""
        return (rows - self.height) // 2, (cols - self.width) // 2

    def __str__(self) -> str:
        return "\n".join(
            "".join("O" if (r, c) in self.cells else "." for c in range(self.width))
            for r in range(self.height)
        )


_BUILT_INS: List[Pattern] = [
    # Still lifes
    Pattern.from_text("Block", """
        OO
        OO
    """, category="Still life", description="The smallest still life."),
    Pattern.from_text("Beehive", """
        .OO.
        O..O
        .OO.
    """, category="Still life", description="A common six-cell still life."),
    # Oscillators
    Pattern.from_text("Blinker", """
        OOO
    """, category="Oscillator", description="Period-2; the smallest oscillator."),
    Pattern.from_text("Toad", """
        .OOO
        OOO.
    """, category="Oscillator", description="Period-2 oscillator."),
    Pattern.from_text("Beacon", """
        OO..
        OO..
        ..OO
        ..OO
    """, category="Oscillator", description="Period-2 oscillator."),
    Pattern.from_text("Pulsar", """
        ..OOO...OOO..
        .............
        O....O.O....O
        O....O.O....O
        O....O.O....O
        ..OOO...OOO..
        .............
        ..OOO...OOO..
        O....O.O....O
        O....O.O....O
        O....O.O....O
        .............
        ..OOO...OOO..
    """, category="Oscillator", description="Period-3 oscillator."),
    # Spaceships
    Pattern.from_text("Glider", """
        .O.
        ..O
        OOO
    """, category="Spaceship", description="Travels diagonally, one cell every 4 generations."),
    Pattern.from_text("Lightweight spaceship", """
        .O..O
        O....
        O...O
        OOOO.
    """, category="Spaceship", description="Travels orthogonally at c/2."),
    # Guns
    Pattern.from_text("Gosper glider gun", """
        ........................O...........
        ......................O.O...........
        ............OO......OO............OO
        ...........O...O....OO............OO
        OO........O.....O...OO..............
        OO........O...O.OO....O.O...........
        ..........O.....O.......O...........
        ...........O...O....................
        ............OO......................
    """, category="Gun", description="Fires a new glider every 30 generations."),
    # Methuselahs
    Pattern.from_text("R-pentomino", """
        .OO
        OO.
        .O.
    """, category="Methuselah", description="Five cells that take 1103 generations to settle."),
    Pattern.from_text("Acorn", """
        .O.....
        ...O...
        OO..OOO
    """, category="Methuselah", description="Seven cells that run for 5206 generations."),
    Pattern.from_text("Diehard", """
        ......O.
        OO......
        .O...OOO
    """, category="Methuselah", description="Vanishes completely after 130 generations."),
    # HighLife
    Pattern.from_text("Replicator", """
        ..OOO
        .O..O
        O...O
        O..O.
        OOO..
    """, category="Replicator", rule_hint="B36/S23",
        description="Under HighLife (B36/S23), copies itself repeatedly."),
]


@dataclass
class PatternLibrary:
    """A lookup of named patterns, preserving insertion order."""

    patterns: Dict[str, Pattern] = field(default_factory=dict)

    @classmethod
    def default(cls) -> "PatternLibrary":
        """A library holding every built-in pattern, in menu order."""
        library = cls()
        for pattern in _BUILT_INS:
            library.add(pattern)
        return library

    def add(self, pattern: Pattern) -> None:
        """Add a pattern, replacing any pattern with the same name."""
        self.patterns[pattern.name] = pattern

    def get(self, name: str) -> Pattern:
        """Look up a pattern by name, ignoring case. Raises KeyError."""
        for key, pattern in self.patterns.items():
            if key.lower() == name.strip().lower():
                return pattern
        raise KeyError(f"no pattern named {name!r}")

    def names(self) -> List[str]:
        """Pattern names in the order they were added."""
        return list(self.patterns)

    def by_category(self, category: str) -> List[Pattern]:
        """Every pattern in one category, such as "Oscillator"."""
        return [p for p in self.patterns.values() if p.category == category]

    def __contains__(self, name: str) -> bool:
        try:
            self.get(name)
        except KeyError:
            return False
        return True

    def __iter__(self) -> Iterator[Pattern]:
        return iter(self.patterns.values())

    def __len__(self) -> int:
        return len(self.patterns)
