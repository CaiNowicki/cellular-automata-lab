"""Pygame front end: draws a Simulation and turns input into commands.

The view holds no automaton logic. Everything it does to the model goes
through the public methods of ``Simulation``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np
import pygame

from automata import Boundary, LifeLikeRule, PatternLibrary, PRESET_RULES, Simulation

# Palette
BACKGROUND = (24, 26, 33)
GRID_LINE = (44, 48, 58)
DEAD = (32, 35, 44)
ALIVE = (240, 196, 25)
PANEL = (36, 39, 48)
TEXT = (226, 229, 236)
MUTED = (150, 156, 170)
BUTTON = (58, 63, 76)
BUTTON_HOVER = (78, 84, 100)
BUTTON_ACTIVE = (196, 160, 20)
ERROR = (235, 100, 90)

PANEL_WIDTH = 260
PADDING = 14
BUTTON_HEIGHT = 30


@dataclass
class Button:
    label: Callable[[], str] | str
    rect: pygame.Rect
    action: Callable[[], None]
    hotkey: str = ""
    active: Callable[[], bool] = lambda: False

    def text(self) -> str:
        return self.label() if callable(self.label) else self.label


class PygameView:
    """Renders the grid and a control panel, and handles user interaction."""

    def __init__(self, simulation: Simulation, cell_size: int = 14,
                 patterns: Optional[PatternLibrary] = None,
                 rules: Optional[Sequence[LifeLikeRule]] = None) -> None:
        self.simulation = simulation
        self.cell_size = max(2, cell_size)
        self.patterns = patterns or PatternLibrary.default()
        self.pattern_names = self.patterns.names()
        self.pattern_index = 0
        self.rules: List[LifeLikeRule] = list(rules or PRESET_RULES.values())
        if simulation.rule not in self.rules:
            self.rules.append(simulation.rule)
        self.rule_index = self.rules.index(simulation.rule)

        rows, cols = simulation.grid.shape
        grid_w, grid_h = cols * self.cell_size, rows * self.cell_size
        height = max(grid_h, 640)
        # Centre the grid vertically when it is shorter than the panel.
        self.grid_rect = pygame.Rect(0, (height - grid_h) // 2, grid_w, grid_h)
        self.size = (grid_w + PANEL_WIDTH, height)
        self.panel_rect = pygame.Rect(self.grid_rect.right, 0, PANEL_WIDTH, height)

        self.screen: Optional[pygame.Surface] = None
        self.font: Optional[pygame.font.Font] = None
        self.small_font: Optional[pygame.font.Font] = None
        self.buttons: List[Button] = []

        self._paint_value: Optional[bool] = None   # set while dragging
        self._last_painted: Optional[Tuple[int, int]] = None
        self.editing_rule = False
        self.rule_text = ""
        self.message = ""
        self.message_is_error = False
        self.running = True

    # ------------------------------------------------------------------ #
    # Setup
    # ------------------------------------------------------------------ #
    def open(self) -> None:
        pygame.display.init()  # no mixer: the lab makes no sound
        pygame.font.init()
        pygame.display.set_caption("Cellular Automata Lab")
        self.screen = pygame.display.set_mode(self.size)
        self.font = pygame.font.SysFont("dejavusans,arial,helvetica", 16)
        self.small_font = pygame.font.SysFont("dejavusans,arial,helvetica", 13)
        self._build_buttons()

    def _build_buttons(self) -> None:
        x = self.panel_rect.x + PADDING
        full = PANEL_WIDTH - 2 * PADDING
        half = (full - 8) // 2
        third = (full - 16) // 3
        sim = self.simulation
        self.buttons = []
        y = 150

        def row(*specs, widths=None):
            nonlocal y
            widths = widths or [full // len(specs)] * len(specs)
            cx = x
            for spec, w in zip(specs, widths):
                label, action, hotkey, *active = spec
                self.buttons.append(Button(label, pygame.Rect(cx, y, w, BUTTON_HEIGHT),
                                           action, hotkey,
                                           active[0] if active else (lambda: False)))
                cx += w + 8
            y += BUTTON_HEIGHT + 8

        row((lambda: "Pause" if sim.running else "Start", sim.toggle_running, "Space",
             lambda: sim.running),
            ("Step", self.step_once, "N"), widths=[half, half])
        row(("Clear", sim.clear, "C"), ("Random", self.randomize, "R"), widths=[half, half])
        row(("Slower", sim.slower, "-"), (lambda: f"{sim.speed:g}/s", lambda: None, ""),
            ("Faster", sim.faster, "+"), widths=[third, third, third])

        y += 22  # "Pattern" heading
        self._pattern_label_y = y - 20
        row(("<", lambda: self.cycle_pattern(-1), "["),
            (lambda: self.current_pattern_name, self.place_pattern, "P"),
            (">", lambda: self.cycle_pattern(1), "]"), widths=[32, full - 80, 32])

        y += 22  # "Rule" heading
        self._rule_label_y = y - 20
        row(("<", lambda: self.cycle_rule(-1), ","),
            (lambda: self.simulation.rule.name, self.begin_rule_edit, "E",
             lambda: self.editing_rule),
            (">", lambda: self.cycle_rule(1), "."), widths=[32, full - 80, 32])

        y += 22  # "Edges" heading
        self._boundary_label_y = y - 20
        row(("Wrap", lambda: sim.set_boundary(Boundary.WRAP), "B",
             lambda: sim.grid.boundary is Boundary.WRAP),
            ("Dead", lambda: sim.set_boundary(Boundary.DEAD), "B",
             lambda: sim.grid.boundary is Boundary.DEAD), widths=[half, half])
        self._help_y = y + 6

    # ------------------------------------------------------------------ #
    # Commands
    # ------------------------------------------------------------------ #
    @property
    def current_pattern_name(self) -> str:
        return self.pattern_names[self.pattern_index]

    def step_once(self) -> None:
        self.simulation.pause()
        self.simulation.step()

    def randomize(self) -> None:
        self.simulation.randomize(density=0.3)

    def cycle_pattern(self, delta: int) -> None:
        self.pattern_index = (self.pattern_index + delta) % len(self.pattern_names)
        pattern = self.patterns.get(self.current_pattern_name)
        self.flash(pattern.description)

    def place_pattern(self, at: Optional[Tuple[int, int]] = None, clear: bool = True) -> None:
        """Place the selected pattern, centred on the grid or at a cell."""
        pattern = self.patterns.get(self.current_pattern_name)
        rows, cols = self.simulation.grid.shape
        if at is None:
            origin = pattern.centered_origin(rows, cols)
        else:
            origin = (at[0] - pattern.height // 2, at[1] - pattern.width // 2)
        self.simulation.pause()
        self.simulation.load_pattern(pattern.cells, *origin, clear=clear)
        if pattern.rule_hint != self.simulation.rule.notation:
            self.flash(f"Tip: {pattern.name} is meant for {pattern.rule_hint}")

    def cycle_rule(self, delta: int) -> None:
        self.rule_index = (self.rule_index + delta) % len(self.rules)
        rule = self.rules[self.rule_index]
        self.simulation.set_rule(rule)
        self.flash(f"Rule: {rule.notation}")

    def begin_rule_edit(self) -> None:
        self.editing_rule = True
        self.rule_text = self.simulation.rule.notation
        self.flash("Type a rule like B36/S23, then Enter")

    def apply_rule_text(self) -> bool:
        try:
            rule = LifeLikeRule.from_notation(self.rule_text)
        except ValueError:
            self.flash(f"Not a valid rule: {self.rule_text!r}", error=True)
            return False
        existing = next((r for r in self.rules if r == rule), None)
        if existing is None:
            self.rules.append(rule)
            existing = rule
        self.rule_index = self.rules.index(existing)
        self.simulation.set_rule(existing)
        self.editing_rule = False
        self.flash(f"Rule: {existing.notation}")
        return True

    def toggle_boundary(self) -> None:
        current = self.simulation.grid.boundary
        new = Boundary.DEAD if current is Boundary.WRAP else Boundary.WRAP
        self.simulation.set_boundary(new)
        self.flash(f"Edges: {new.value}")

    def flash(self, message: str, error: bool = False) -> None:
        self.message = message
        self.message_is_error = error

    # ------------------------------------------------------------------ #
    # Input
    # ------------------------------------------------------------------ #
    def cell_at(self, pos: Tuple[int, int]) -> Optional[Tuple[int, int]]:
        """Map a pixel position to a (row, col) cell, or None if off-grid."""
        x, y = pos
        if not self.grid_rect.collidepoint(x, y):
            return None
        return ((y - self.grid_rect.y) // self.cell_size,
                (x - self.grid_rect.x) // self.cell_size)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            if self.editing_rule:
                self._handle_rule_typing(event)
            else:
                self._handle_key(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_mouse_down(event)
        elif event.type == pygame.MOUSEMOTION and self._paint_value is not None:
            self._paint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._paint_value = None
            self._last_painted = None

    def _handle_mouse_down(self, event: pygame.event.Event) -> None:
        cell = self.cell_at(event.pos)
        if cell is not None:
            if event.button == 1:
                # Drag paints the opposite of the first cell's state.
                self._paint_value = not self.simulation.grid.get(*cell)
                self._paint(event.pos)
            elif event.button == 3:
                self.place_pattern(at=cell, clear=False)
            return
        if event.button != 1:
            return
        for button in self.buttons:
            if button.rect.collidepoint(event.pos):
                if self.editing_rule and button.action != self.begin_rule_edit:
                    self.editing_rule = False
                button.action()
                return

    def _paint(self, pos: Tuple[int, int]) -> None:
        cell = self.cell_at(pos)
        if cell is None or cell == self._last_painted:
            return
        self.simulation.set_cell(*cell, self._paint_value)
        self._last_painted = cell

    def _handle_key(self, event: pygame.event.Event) -> None:
        key = event.key
        sim = self.simulation
        actions = {
            pygame.K_SPACE: sim.toggle_running,
            pygame.K_n: self.step_once,
            pygame.K_RIGHT: self.step_once,
            pygame.K_c: sim.clear,
            pygame.K_r: self.randomize,
            pygame.K_MINUS: sim.slower,
            pygame.K_KP_MINUS: sim.slower,
            pygame.K_EQUALS: sim.faster,
            pygame.K_PLUS: sim.faster,
            pygame.K_KP_PLUS: sim.faster,
            pygame.K_LEFTBRACKET: lambda: self.cycle_pattern(-1),
            pygame.K_RIGHTBRACKET: lambda: self.cycle_pattern(1),
            pygame.K_p: self.place_pattern,
            pygame.K_COMMA: lambda: self.cycle_rule(-1),
            pygame.K_PERIOD: lambda: self.cycle_rule(1),
            pygame.K_e: self.begin_rule_edit,
            pygame.K_b: self.toggle_boundary,
            pygame.K_ESCAPE: lambda: setattr(self, "running", False),
        }
        action = actions.get(key)
        if action:
            action()

    def _handle_rule_typing(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.apply_rule_text()
        elif event.key == pygame.K_ESCAPE:
            self.editing_rule = False
            self.flash("")
        elif event.key == pygame.K_BACKSPACE:
            self.rule_text = self.rule_text[:-1]
        elif event.unicode and event.unicode.upper() in "BS/012345678" and len(self.rule_text) < 24:
            self.rule_text += event.unicode.upper()

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def draw(self) -> None:
        assert self.screen is not None, "call open() first"
        self.screen.fill(BACKGROUND)
        self._draw_grid()
        self._draw_panel()
        pygame.display.flip()

    def _draw_grid(self) -> None:
        cells = self.simulation.grid.cells
        # Build a one-pixel-per-cell image, then scale it up. Much faster than
        # drawing thousands of rectangles. surfarray expects (x, y) order.
        rgb = np.where(cells[..., None], np.array(ALIVE, np.uint8), np.array(DEAD, np.uint8))
        small = pygame.surfarray.make_surface(rgb.transpose(1, 0, 2))
        self.screen.blit(pygame.transform.scale(small, self.grid_rect.size), self.grid_rect)
        if self.cell_size >= 6:
            left, top = self.grid_rect.topleft
            right, bottom = self.grid_rect.bottomright
            for x in range(left, right + 1, self.cell_size):
                pygame.draw.line(self.screen, GRID_LINE, (x, top), (x, bottom))
            for y in range(top, bottom + 1, self.cell_size):
                pygame.draw.line(self.screen, GRID_LINE, (left, y), (right, y))

    def _text(self, text: str, pos: Tuple[int, int], color=TEXT, font=None) -> None:
        surface = (font or self.font).render(text, True, color)
        self.screen.blit(surface, pos)

    def _draw_panel(self) -> None:
        sim = self.simulation
        pygame.draw.rect(self.screen, PANEL, self.panel_rect)
        x = self.panel_rect.x + PADDING

        self._text("Cellular Automata Lab", (x, PADDING))
        self._text(f"Generation   {sim.generation}", (x, 46))
        self._text(f"Population   {sim.population}", (x, 68))
        self._draw_sparkline(pygame.Rect(x, 94, PANEL_WIDTH - 2 * PADDING, 40))

        self._text("Pattern  (click name to place)",
                   (x, self._pattern_label_y), MUTED, self.small_font)
        self._text("Rule  (click name to type your own)", (x, self._rule_label_y),
                   MUTED, self.small_font)
        self._text("Edges", (x, self._boundary_label_y), MUTED, self.small_font)

        mouse = pygame.mouse.get_pos()
        for button in self.buttons:
            if button.active():
                color = BUTTON_ACTIVE
            elif button.rect.collidepoint(mouse):
                color = BUTTON_HOVER
            else:
                color = BUTTON
            pygame.draw.rect(self.screen, color, button.rect, border_radius=5)
            label = button.text()
            if button.action == self.begin_rule_edit and self.editing_rule:
                label = self.rule_text + "_"
            surface = self.small_font.render(label, True, TEXT)
            if surface.get_width() > button.rect.width - 6:
                surface = pygame.transform.smoothscale(
                    surface, (button.rect.width - 6, surface.get_height()))
            self.screen.blit(surface, surface.get_rect(center=button.rect.center))

        y = self._help_y
        self._text(f"{sim.rule.notation}  ·  {sim.grid.boundary.value} edges",
                   (x, y), MUTED, self.small_font)
        if self.message:
            self._wrap_text(self.message, (x, y + 24), ERROR if self.message_is_error else TEXT)

        help_lines = [
            "Space start/pause   N step",
            "C clear   R random   - + speed",
            "[ ] pattern   P place",
            "Right-click grid: stamp pattern",
            ", . rule   E type rule   B edges",
            "Drag on the grid to draw",
        ]
        hy = self.panel_rect.bottom - PADDING - 18 * len(help_lines)
        for line in help_lines:
            self._text(line, (x, hy), MUTED, self.small_font)
            hy += 18

    def _wrap_text(self, text: str, pos: Tuple[int, int], color) -> None:
        x, y = pos
        width = PANEL_WIDTH - 2 * PADDING
        line = ""
        for word in text.split():
            candidate = f"{line} {word}".strip()
            if self.small_font.size(candidate)[0] > width and line:
                self._text(line, (x, y), color, self.small_font)
                y += 17
                line = word
            else:
                line = candidate
        if line:
            self._text(line, (x, y), color, self.small_font)

    def _draw_sparkline(self, rect: pygame.Rect) -> None:
        history = self.simulation.population_history[-rect.width:]
        pygame.draw.rect(self.screen, DEAD, rect, border_radius=3)
        if len(history) < 2:
            return
        peak = max(history) or 1
        step = rect.width / (len(history) - 1)
        points = [(rect.x + i * step, rect.bottom - 3 - (value / peak) * (rect.height - 6))
                  for i, value in enumerate(history)]
        pygame.draw.lines(self.screen, ALIVE, False, points, 2)

    # ------------------------------------------------------------------ #
    # Main loop
    # ------------------------------------------------------------------ #
    def run(self, fps: int = 60) -> None:
        self.open()
        clock = pygame.time.Clock()
        while self.running:
            elapsed = clock.tick(fps) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.simulation.update(elapsed)
            self.draw()
        pygame.quit()
