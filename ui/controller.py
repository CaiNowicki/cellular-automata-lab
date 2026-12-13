"""Application state and commands, independent of any GUI toolkit.

``LabController`` sits between a front end and the ``Simulation``. It owns
what the user has selected (pattern, rule list, custom rule being typed) and
the status message, and turns user intentions ("place the selected
pattern", "use this rule") into model calls. Nothing here imports pygame, so
all of it is testable without a display, and another front end could reuse
it unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from automata import Boundary, LifeLikeRule, Pattern, PatternLibrary, PRESET_RULES, Simulation

Cell = Tuple[int, int]


@dataclass
class StatusMessage:
    text: str = ""
    is_error: bool = False


class RuleCatalog:
    """The rules a user can choose from: presets plus recent custom rules.

    Custom rules are capped (oldest dropped first) so a menu of them can't
    grow without bound.
    """

    def __init__(self, presets: Iterable[LifeLikeRule] = PRESET_RULES.values(),
                 max_custom: int = 6) -> None:
        self._presets: List[LifeLikeRule] = list(presets)
        self._custom: List[LifeLikeRule] = []
        self.max_custom = max_custom

    @property
    def rules(self) -> List[LifeLikeRule]:
        return self._presets + self._custom

    def names(self) -> List[str]:
        return [rule.name for rule in self.rules]

    def get(self, name: str) -> LifeLikeRule:
        for rule in self.rules:
            if rule.name == name:
                return rule
        raise KeyError(f"no rule named {name!r}")

    def add(self, rule: LifeLikeRule) -> LifeLikeRule:
        """Return the catalogue's equal rule if there is one, else add ``rule``."""
        existing = next((r for r in self.rules if r == rule), None)
        if existing is not None:
            return existing
        self._custom.append(rule)
        del self._custom[:-self.max_custom]
        return rule

    def neighbor(self, rule: LifeLikeRule, delta: int) -> LifeLikeRule:
        """The rule ``delta`` places after ``rule`` in the catalogue, wrapping."""
        rules = self.rules
        if rule not in rules:  # e.g. a non-Life-like rule set in code
            return rules[0] if delta > 0 else rules[-1]
        return rules[(rules.index(rule) + delta) % len(rules)]


class RuleEditor:
    """The text of a B/S rule as it is being typed."""

    ALLOWED = set("BS/012345678")
    MAX_LENGTH = 24

    def __init__(self) -> None:
        self.active = False
        self.text = ""

    def begin(self) -> None:
        self.active = True
        self.text = ""

    def cancel(self) -> None:
        self.active = False
        self.text = ""

    def type(self, char: str) -> bool:
        char = char.upper()
        if len(char) == 1 and char in self.ALLOWED and len(self.text) < self.MAX_LENGTH:
            self.text += char
            return True
        return False

    def backspace(self) -> None:
        self.text = self.text[:-1]

    def parse(self) -> LifeLikeRule:
        """The typed rule. Raises ValueError if the text isn't valid B/S notation."""
        return LifeLikeRule.from_notation(self.text)


class LabController:
    """Everything a user can ask the lab to do, as plain method calls."""

    RANDOM_DENSITY = 0.3

    def __init__(self, simulation: Simulation,
                 patterns: Optional[PatternLibrary] = None,
                 rules: Optional[RuleCatalog] = None,
                 pattern: Optional[str] = None) -> None:
        self.simulation = simulation
        self.patterns = patterns or PatternLibrary.default()
        self.rules = rules or RuleCatalog()
        if isinstance(simulation.rule, LifeLikeRule):
            simulation.set_rule(self.rules.add(simulation.rule))
        names = self.patterns.names()
        self._pattern_name = self.patterns.get(pattern).name if pattern else names[0]
        self.rule_editor = RuleEditor()
        self.message = StatusMessage()

    # ------------------------------------------------------------------ #
    # Status
    # ------------------------------------------------------------------ #
    def flash(self, text: str, error: bool = False) -> None:
        self.message = StatusMessage(text, error)

    # ------------------------------------------------------------------ #
    # Running
    # ------------------------------------------------------------------ #
    def toggle_running(self) -> None:
        self.simulation.toggle_running()

    def step_once(self) -> None:
        self.simulation.pause()
        self.simulation.step()

    def clear(self) -> None:
        self.simulation.clear()

    def randomize(self) -> None:
        self.simulation.randomize(self.RANDOM_DENSITY)

    def faster(self) -> None:
        self.simulation.faster()

    def slower(self) -> None:
        self.simulation.slower()

    def set_speed(self, value: float) -> None:
        self.simulation.speed = value

    # ------------------------------------------------------------------ #
    # Cells
    # ------------------------------------------------------------------ #
    def paint(self, cell: Cell, alive: bool) -> None:
        self.simulation.set_cell(*cell, alive)

    # ------------------------------------------------------------------ #
    # Patterns
    # ------------------------------------------------------------------ #
    @property
    def pattern_names(self) -> List[str]:
        return self.patterns.names()

    @property
    def current_pattern(self) -> Pattern:
        return self.patterns.get(self._pattern_name)

    def choose_pattern(self, name: str) -> None:
        """Select a pattern without placing it."""
        self._pattern_name = self.patterns.get(name).name

    def cycle_pattern(self, delta: int) -> None:
        names = self.pattern_names
        index = (names.index(self._pattern_name) + delta) % len(names)
        self._pattern_name = names[index]
        self.flash(f"{self._pattern_name}: press P to place")

    def select_pattern(self, name: str) -> None:
        """Select a pattern and place it, replacing the grid."""
        self.choose_pattern(name)
        self.place_pattern()

    def place_pattern(self, origin: Optional[Cell] = None) -> None:
        """Replace the grid with the selected pattern and start a new run.

        The pattern is centred unless ``origin`` gives its top-left cell.
        """
        pattern = self.current_pattern
        if origin is None:
            origin = pattern.centered_origin(*self.simulation.shape)
        self.simulation.pause()
        self.simulation.load_pattern(pattern.cells, *origin)
        self._describe(pattern)

    def stamp_pattern(self, centre: Cell) -> None:
        """Add the selected pattern centred on a cell, keeping the current run."""
        pattern = self.current_pattern
        origin = (centre[0] - pattern.height // 2, centre[1] - pattern.width // 2)
        self.simulation.stamp(pattern.cells, *origin)

    def _describe(self, pattern: Pattern) -> None:
        if pattern.rule_hint != self.simulation.rule.notation:
            self.flash(f"{pattern.description} Best under {pattern.rule_hint}.")
        else:
            self.flash(pattern.description)

    # ------------------------------------------------------------------ #
    # Rules
    # ------------------------------------------------------------------ #
    @property
    def rule_names(self) -> List[str]:
        return self.rules.names()

    def _use_rule(self, rule: LifeLikeRule) -> None:
        self.rule_editor.cancel()
        self.simulation.set_rule(rule)
        self.flash(f"Rule: {rule.notation}")

    def select_rule(self, name: str) -> None:
        self._use_rule(self.rules.get(name))

    def cycle_rule(self, delta: int) -> None:
        self._use_rule(self.rules.neighbor(self.simulation.rule, delta))

    def begin_rule_edit(self) -> None:
        self.rule_editor.begin()
        self.flash("Type a rule such as B36/S23, then press Enter. Esc cancels.")

    def cancel_rule_edit(self) -> None:
        self.rule_editor.cancel()
        self.flash("")

    def submit_rule(self) -> bool:
        try:
            rule = self.rule_editor.parse()
        except ValueError:
            self.flash(f"Not a valid rule: {self.rule_editor.text or '(empty)'}", error=True)
            return False
        self._use_rule(self.rules.add(rule))
        return True

    # ------------------------------------------------------------------ #
    # Edges
    # ------------------------------------------------------------------ #
    def set_boundary(self, boundary: Boundary) -> None:
        self.simulation.set_boundary(boundary)
        self.flash(f"Edges: {boundary.value}")

    def toggle_boundary(self) -> None:
        current = self.simulation.boundary
        self.set_boundary(Boundary.DEAD if current is Boundary.WRAP else Boundary.WRAP)


__all__: Sequence[str] = ["LabController", "RuleCatalog", "RuleEditor", "StatusMessage"]
