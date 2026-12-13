"""The Pygame window: builds the widgets, routes events, runs the loop.

This module is deliberately thin. Application state and commands live in
``LabController``, geometry in ``Layout``, drawing helpers in ``Painter``,
and each control in its own ``Widget``. The view connects them:

* keyboard events go through ``KEY_BINDINGS`` to controller commands;
* mouse events go to whichever widget claims them;
* each frame, the simulation is advanced and every widget draws itself.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import pygame

from automata import Boundary, Simulation

from .controller import LabController
from .layout import CONTROL_HEIGHT, PADDING, Column, Layout
from .painter import ACCENT, BACKGROUND, BAR, MUTED, PANEL, TEXT, Painter
from .widgets import (
    Button,
    Dropdown,
    GridWidget,
    Label,
    MessageBox,
    Slider,
    Sparkline,
    Widget,
)

# The last entry in the rule menu; choosing it starts typing a rule.
CUSTOM_RULE = "Custom rule..."

# Key -> (LabController method name, arguments). Keeping the bindings as
# data means they can be changed, or loaded from a file, without touching
# any event-handling logic.
KEY_BINDINGS: Dict[int, Tuple[str, tuple]] = {
    pygame.K_SPACE: ("toggle_running", ()),
    pygame.K_RIGHT: ("step_once", ()),
    pygame.K_n: ("step_once", ()),
    pygame.K_c: ("clear", ()),
    pygame.K_r: ("randomize", ()),
    pygame.K_MINUS: ("slower", ()),
    pygame.K_KP_MINUS: ("slower", ()),
    pygame.K_EQUALS: ("faster", ()),
    pygame.K_PLUS: ("faster", ()),
    pygame.K_KP_PLUS: ("faster", ()),
    pygame.K_p: ("place_pattern", ()),
    pygame.K_LEFTBRACKET: ("cycle_pattern", (-1,)),
    pygame.K_RIGHTBRACKET: ("cycle_pattern", (1,)),
    pygame.K_COMMA: ("cycle_rule", (-1,)),
    pygame.K_PERIOD: ("cycle_rule", (1,)),
    pygame.K_e: ("begin_rule_edit", ()),
    pygame.K_b: ("toggle_boundary", ()),
}

FOOTER_HINT = ("Click or drag cells to edit  •  Space play/pause  •  → step  •  "
               "R randomize  •  C clear  •  +/− speed  •  Right-click stamps the pattern")


class PygameView:
    """Renders the lab in a window and turns user input into commands.

    Construct it, then call ``run()``. Tests instead call ``open()``,
    ``handle_event()`` and ``draw()`` directly with synthetic events.
    """

    def __init__(self, controller: LabController, cell_size: int = 12) -> None:
        self.controller = controller
        self.cell_size = max(2, cell_size)
        rows, cols = controller.simulation.shape
        self.layout = Layout.for_grid(rows, cols, self.cell_size)
        self.size = self.layout.size
        self.screen: Optional[pygame.Surface] = None
        self.painter: Optional[Painter] = None
        self.running = True
        self.widgets: List[Widget] = []
        self._build_widgets()

    @property
    def simulation(self) -> Simulation:
        """Shortcut to the controller's simulation."""
        return self.controller.simulation

    # ------------------------------------------------------------------ #
    # Setup
    # ------------------------------------------------------------------ #
    def open(self) -> None:
        """Create the window. Separate from ``__init__`` so widgets can be
        built and tested without a display."""
        pygame.display.init()  # no mixer: the lab makes no sound
        pygame.font.init()
        pygame.display.set_caption("Cellular Automata Lab")
        self.screen = pygame.display.set_mode(self.size)
        self.painter = Painter(self.screen)

    def _build_widgets(self) -> None:
        """Create every widget and wire it to the controller.

        Widgets receive callables rather than values, so they always show
        the current state without the view having to push updates to them.
        """
        ctl, sim, lay = self.controller, self.simulation, self.layout

        self.grid_widget = GridWidget(lay.grid, self.cell_size, lambda: sim.cells,
                                      ctl.paint, ctl.stamp_pattern)

        # Header: title, rule summary, running/paused status. Footer: key hints.
        header = lay.header
        title = Label(pygame.Rect(PADDING, 4, header.width // 2, 26),
                      "Cellular Automata Lab", font="title", color=TEXT)
        rule_line = Label(pygame.Rect(PADDING, 28, header.width - 2 * PADDING - 160, 18),
                          self._rule_summary)
        status = Label(pygame.Rect(header.right - 150 - PADDING, 0, 150, header.height),
                       lambda: "Running" if sim.running else "Paused", font="body",
                       color=lambda: ACCENT if sim.running else MUTED, align="right")
        footer = Label(lay.footer.inflate(-2 * PADDING, 0), FOOTER_HINT)

        # Side panel, top to bottom: statistics, run buttons, speed,
        # pattern and rule menus, edge buttons, then the status message.
        col = Column(lay.panel)
        generation = Label(col.take(20, gap=4), lambda: f"Generation: {sim.generation}",
                           font="body", color=TEXT)
        population = Label(col.take(20), lambda: f"Population: {sim.population}",
                           font="body", color=TEXT)
        sparkline = Sparkline(col.take(36, gap=14), lambda: sim.population_history)

        self.play_button = Button(lambda: "Pause" if sim.running else "Play",
                                  col.take(CONTROL_HEIGHT), ctl.toggle_running,
                                  lambda: sim.running)
        self.step_button = Button("Step", col.take(CONTROL_HEIGHT), ctl.step_once)
        self.clear_button = Button("Clear", col.take(CONTROL_HEIGHT), ctl.clear)
        self.random_button = Button("Randomize", col.take(CONTROL_HEIGHT, gap=12),
                                    ctl.randomize)

        speed_label = Label(col.take(16, gap=4),
                            lambda: f"Speed: {sim.speed:.3g} generations/s")
        self.speed_slider = Slider(col.take(16, gap=14).inflate(-16, 0),
                                   Simulation.MIN_SPEED, Simulation.MAX_SPEED,
                                   lambda: sim.speed, ctl.set_speed)

        pattern_label = Label(col.take(16, gap=4), "Pattern")
        self.pattern_dropdown = Dropdown(
            col.take(CONTROL_HEIGHT, gap=12), lambda: ctl.pattern_names,
            lambda: ctl.current_pattern.name, ctl.select_pattern, lay.body)

        rule_label = Label(col.take(16, gap=4), "Rule")
        editor = ctl.rule_editor
        self.rule_dropdown = Dropdown(
            col.take(CONTROL_HEIGHT, gap=12), lambda: ctl.rule_names + [CUSTOM_RULE],
            lambda: sim.rule.name, self._on_rule_chosen, lay.body,
            label_override=lambda: editor.text + "_" if editor.active else None)

        edges_label = Label(col.take(16, gap=4), "Edges")
        wrap_rect, dead_rect = col.split(CONTROL_HEIGHT, 2, gap=12)
        self.wrap_button = Button("Wrap", wrap_rect,
                                  lambda: ctl.set_boundary(Boundary.WRAP),
                                  lambda: sim.boundary is Boundary.WRAP)
        self.dead_button = Button("Dead", dead_rect,
                                  lambda: ctl.set_boundary(Boundary.DEAD),
                                  lambda: sim.boundary is Boundary.DEAD)
        message = MessageBox(pygame.Rect(col.left, col.y, col.width, lay.panel.bottom - col.y),
                             lambda: (ctl.message.text, ctl.message.is_error))

        self.buttons = [self.play_button, self.step_button, self.clear_button,
                        self.random_button, self.wrap_button, self.dead_button]
        self.dropdowns = [self.pattern_dropdown, self.rule_dropdown]
        # Order matters: earlier widgets get first refusal on clicks.
        self.widgets = [self.grid_widget, *self.buttons, self.speed_slider, *self.dropdowns,
                        title, rule_line, status, footer, generation, population, sparkline,
                        speed_label, pattern_label, rule_label, edges_label, message]

    def _rule_summary(self) -> str:
        """Header text such as "Rule: HighLife  (B36/S23)   ·   wrap edges"."""
        rule = self.simulation.rule
        notation = getattr(rule, "notation", None)
        name = rule.name if notation in (None, rule.name) else f"{rule.name}  ({notation})"
        return f"Rule: {name}   ·   {self.simulation.boundary.value} edges"

    def _on_rule_chosen(self, option: str) -> None:
        """Rule menu callback: a preset or custom rule, or start typing one."""
        if option == CUSTOM_RULE:
            self.controller.begin_rule_edit()
        else:
            self.controller.select_rule(option)

    # ------------------------------------------------------------------ #
    # Input
    # ------------------------------------------------------------------ #
    def handle_event(self, event: pygame.event.Event) -> None:
        """Route one pygame event to the keyboard handler or the widgets."""
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._handle_key(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_mouse_down(event.pos, event.button)
        elif event.type == pygame.MOUSEMOTION:
            for widget in self.widgets:
                widget.mouse_move(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP:
            for widget in self.widgets:
                widget.mouse_up(event.pos)
        elif event.type == pygame.WINDOWLEAVE:
            # A drag that leaves the window never sees its button-up event.
            for widget in self.widgets:
                if not widget.captures_input:
                    widget.release()

    def _capturing(self) -> List[Widget]:
        """Widgets currently holding the input (open menus)."""
        return [w for w in self.widgets if w.captures_input]

    def _handle_mouse_down(self, pos: Tuple[int, int], button: int) -> None:
        """Offer a click to each widget in turn until one uses it."""
        if button not in (1, 3):
            return  # ignore the scroll wheel
        # A widget holding the input (an open menu) is drawn on top of
        # everything else, so it sees the click first and alone.
        capturing = self._capturing()
        if capturing:
            capturing[-1].mouse_down(pos, button)
            return
        # Clicking anywhere except the rule menu abandons a half-typed rule.
        if (self.controller.rule_editor.active and button == 1
                and not self.rule_dropdown.rect.collidepoint(pos)):
            self.controller.cancel_rule_edit()
        for widget in self.widgets:
            if widget.mouse_down(pos, button):
                return

    def _handle_key(self, event: pygame.event.Event) -> None:
        """Esc first, then rule typing (which takes every key), then bindings."""
        ctl = self.controller
        if event.key == pygame.K_ESCAPE:
            self._escape()
        elif ctl.rule_editor.active:
            self._handle_rule_typing(event)
        elif event.key in KEY_BINDINGS:
            name, args = KEY_BINDINGS[event.key]
            getattr(ctl, name)(*args)

    def _escape(self) -> None:
        """Esc backs out one level at a time: menu, then typing, then the app."""
        capturing = self._capturing()
        if capturing:
            for widget in capturing:
                widget.release()
        elif self.controller.rule_editor.active:
            self.controller.cancel_rule_edit()
        else:
            self.running = False

    def _handle_rule_typing(self, event: pygame.event.Event) -> None:
        """Enter submits, Backspace deletes, anything else is typed."""
        ctl = self.controller
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            ctl.submit_rule()
        elif event.key == pygame.K_BACKSPACE:
            ctl.rule_editor.backspace()
        elif event.unicode:
            ctl.rule_editor.type(event.unicode)

    # ------------------------------------------------------------------ #
    # Drawing and main loop
    # ------------------------------------------------------------------ #
    def draw(self) -> None:
        """Draw one frame: background regions, widgets, then overlays."""
        assert self.painter is not None, "call open() first"
        painter, lay = self.painter, self.layout
        mouse = pygame.mouse.get_pos()
        self.screen.fill(BACKGROUND)
        for region, color in ((lay.header, BAR), (lay.footer, BAR), (lay.panel, PANEL)):
            painter.box(region, color)
        for widget in self.widgets:
            widget.draw(painter, mouse)
        for widget in self.widgets:   # open menus go on top
            widget.draw_overlay(painter, mouse)
        pygame.display.flip()

    def run(self, fps: int = 60) -> None:
        """Open the window and loop until the user quits.

        Each frame handles input, advances the simulation by the real time
        that has passed, and redraws. The frame rate is independent of the
        simulation speed, which ``StepTimer`` controls.
        """
        self.open()
        clock = pygame.time.Clock()
        try:
            while self.running:
                elapsed = clock.tick(fps) / 1000.0
                for event in pygame.event.get():
                    self.handle_event(event)
                self.simulation.update(elapsed)
                self.draw()
        finally:
            pygame.quit()
