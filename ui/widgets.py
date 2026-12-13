"""Interface widgets behind one small ``Widget`` interface.

Every widget handles its own mouse input and draws itself through a
``Painter``. Widgets talk to the rest of the program only through the
callables they are given, never by importing the view, controller or model.
That keeps each one reusable and lets the view treat them all the same way.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Protocol, Tuple, Union, runtime_checkable

import numpy as np
import pygame

from automata.types import Coordinate

from .painter import (
    ACCENT,
    ALIVE,
    BAR,
    BUTTON,
    BUTTON_HOVER,
    DEAD,
    ERROR,
    GRID_LINE,
    MUTED,
    TEXT,
    Color,
    Painter,
)

Point = Tuple[int, int]   # a pixel position (x, y), unlike a (row, col) Coordinate
# Text that is either fixed or computed afresh every frame (a callable).
Text = Union[str, Callable[[], str]]

LEFT, RIGHT = 1, 3   # pygame mouse button numbers


def _resolve(text: Text) -> str:
    """The current string for a ``Text``."""
    return text() if callable(text) else text


@runtime_checkable
class Widget(Protocol):
    """What the view needs from anything it puts on screen."""

    def mouse_down(self, pos: Point, button: int) -> bool:
        """Handle a press. Return True if this widget used it."""

    def mouse_move(self, pos: Point) -> None:
        """Track the pointer (used by drags). Every widget sees every move."""

    def mouse_up(self, pos: Point) -> None:
        """End any drag. Every widget sees every release."""

    @property
    def captures_input(self) -> bool:
        """True while the widget must see the next click first (an open menu)."""

    def release(self) -> None:
        """Give up a capture (for example, close an open menu)."""

    def draw(self, painter: Painter, mouse: Point) -> None:
        """Draw the widget; ``mouse`` is the pointer position, for hover effects."""

    def draw_overlay(self, painter: Painter, mouse: Point) -> None:
        """Draw anything that must appear above every other widget."""


class BaseWidget:
    """No-op defaults for the parts of ``Widget`` a subclass doesn't need."""

    rect: pygame.Rect

    def mouse_down(self, pos: Point, button: int) -> bool:
        return False

    def mouse_move(self, pos: Point) -> None:
        pass

    def mouse_up(self, pos: Point) -> None:
        pass

    @property
    def captures_input(self) -> bool:
        return False

    def release(self) -> None:
        pass

    def draw(self, painter: Painter, mouse: Point) -> None:
        pass

    def draw_overlay(self, painter: Painter, mouse: Point) -> None:
        pass


class Label(BaseWidget):
    """Text that may change every frame. Takes no input."""

    def __init__(self, rect: pygame.Rect, text: Text, font: str = "small",
                 color: Union[Color, Callable[[], Color]] = MUTED, align: str = "left") -> None:
        self.rect = rect
        self.text = text
        self.font = font
        self.color = color
        self.align = align

    def draw(self, painter: Painter, mouse: Point) -> None:
        color = self.color() if callable(self.color) else self.color
        painter.text_in(_resolve(self.text), self.rect, align=self.align,
                        font=self.font, color=color, max_width=self.rect.width)


class MessageBox(BaseWidget):
    """A short status message, wrapped to the box width."""

    def __init__(self, rect: pygame.Rect, message: Callable[[], Tuple[str, bool]]) -> None:
        self.rect = rect
        self.message = message

    def draw(self, painter: Painter, mouse: Point) -> None:
        text, is_error = self.message()
        if text:
            painter.wrapped(text, self.rect.topleft, self.rect.width,
                            color=ERROR if is_error else TEXT)


class Button(BaseWidget):
    """A clickable box. ``active`` highlights it (Play while running, Wrap/Dead)."""

    def __init__(self, label: Text, rect: pygame.Rect, on_click: Callable[[], object],
                 active: Callable[[], bool] = lambda: False) -> None:
        self.label = label
        self.rect = rect
        self.on_click = on_click
        self.active = active

    def mouse_down(self, pos: Point, button: int) -> bool:
        if button == LEFT and self.rect.collidepoint(pos):
            self.on_click()
            return True
        return False

    def draw(self, painter: Painter, mouse: Point) -> None:
        if self.active():
            color = ACCENT
        elif self.rect.collidepoint(mouse):
            color = BUTTON_HOVER
        else:
            color = BUTTON
        painter.box(self.rect, color, radius=5)
        painter.text_in(_resolve(self.label), self.rect)


class Slider(BaseWidget):
    """A horizontal slider over a logarithmic range.

    Logarithmic, so that equal distances along the track multiply the value
    by equal factors: 1 to 2 generations/s gets as much room as 30 to 60.
    """

    def __init__(self, rect: pygame.Rect, low: float, high: float,
                 get: Callable[[], float], set_: Callable[[float], None]) -> None:
        if not 0 < low < high:
            raise ValueError("need 0 < low < high for a logarithmic slider")
        self.rect = rect
        self.low, self.high = low, high
        self.get, self.set = get, set_
        self.dragging = False

    def fraction(self) -> float:
        """Where the current value sits along the track, from 0 to 1."""
        value = min(self.high, max(self.low, self.get()))
        return math.log(value / self.low) / math.log(self.high / self.low)

    def value_at(self, x: int) -> float:
        """The value for a pixel x position (the inverse of ``fraction``)."""
        t = (x - self.rect.left) / max(1, self.rect.width)
        t = min(1.0, max(0.0, t))
        return self.low * (self.high / self.low) ** t

    def hit_rect(self) -> pygame.Rect:
        # Generous target: the ends of the track and the knob's overhang count.
        return self.rect.inflate(20, 16)

    def mouse_down(self, pos: Point, button: int) -> bool:
        if button == LEFT and self.hit_rect().collidepoint(pos):
            self.dragging = True
            self.set(self.value_at(pos[0]))
            return True
        return False

    def mouse_move(self, pos: Point) -> None:
        if self.dragging:
            self.set(self.value_at(pos[0]))

    def mouse_up(self, pos: Point) -> None:
        self.dragging = False

    def release(self) -> None:
        self.dragging = False

    def draw(self, painter: Painter, mouse: Point) -> None:
        track = pygame.Rect(self.rect.left, self.rect.centery - 2, self.rect.width, 4)
        painter.box(track, BUTTON, radius=2)
        x = self.rect.left + round(self.fraction() * self.rect.width)
        painter.box(pygame.Rect(track.left, track.top, x - track.left, track.height),
                    ACCENT, radius=2)
        pygame.draw.circle(painter.surface, TEXT, (x, self.rect.centery), 8)


class Dropdown(BaseWidget):
    """A box showing the current choice; clicking it opens a list.

    ``label_override`` can replace the box's text, as the rule menu does to
    show a custom rule while it is being typed.
    """

    ITEM_HEIGHT = 24

    def __init__(self, rect: pygame.Rect, options: Callable[[], List[str]],
                 current: Callable[[], str], on_select: Callable[[str], None],
                 bounds: pygame.Rect,
                 label_override: Callable[[], Optional[str]] = lambda: None) -> None:
        self.rect = rect
        self.options = options
        self.current = current
        self.on_select = on_select
        self.bounds = bounds              # the open list must stay inside this
        self.label_override = label_override
        self.open = False

    @property
    def captures_input(self) -> bool:
        return self.open

    def release(self) -> None:
        self.open = False

    def item_rects(self) -> List[pygame.Rect]:
        """Screen rectangles for the open list's items, top to bottom.

        If there are more options than fit inside ``bounds``, only the
        first ones that fit are shown.
        """
        count = len(self.options())
        max_items = max(1, self.bounds.height // self.ITEM_HEIGHT)
        count = min(count, max_items)
        height = self.ITEM_HEIGHT * count
        top = self.rect.bottom + 2
        if top + height > self.bounds.bottom:  # not enough room below: open upwards
            top = max(self.bounds.top, self.rect.top - 2 - height)
        return [pygame.Rect(self.rect.left, top + i * self.ITEM_HEIGHT,
                            self.rect.width, self.ITEM_HEIGHT) for i in range(count)]

    def mouse_down(self, pos: Point, button: int) -> bool:
        if self.open:
            # While open, every click is ours: pick an item or close.
            self.open = False
            if button == LEFT:
                for option, rect in zip(self.options(), self.item_rects()):
                    if rect.collidepoint(pos):
                        self.on_select(option)
                        break
            return True
        if button == LEFT and self.rect.collidepoint(pos):
            self.open = True
            return True
        return False

    def draw(self, painter: Painter, mouse: Point) -> None:
        hover = self.rect.collidepoint(mouse)
        painter.box(self.rect, BUTTON_HOVER if hover or self.open else BUTTON, radius=5)
        label = self.label_override()
        text = label if label is not None else self.current()
        painter.text_in(text, self.rect, align="left", inset=10,
                        max_width=self.rect.width - 34)
        arrow = pygame.Rect(self.rect.right - 24, self.rect.top, 24, self.rect.height)
        painter.text_in("▲" if self.open else "▼", arrow, align="left", inset=4)

    def draw_overlay(self, painter: Painter, mouse: Point) -> None:
        if not self.open:
            return
        rects = self.item_rects()
        painter.box(rects[0].unionall(rects[1:]).inflate(4, 4), BAR, radius=6)
        current = self.current()
        for option, rect in zip(self.options(), rects):
            if rect.collidepoint(mouse):
                painter.box(rect, BUTTON_HOVER, radius=4)
            painter.text_in(option, rect, align="left", inset=10,
                            color=ACCENT if option == current else TEXT)


class Sparkline(BaseWidget):
    """A small line chart of recent values, scaled to the largest one shown."""

    def __init__(self, rect: pygame.Rect, values: Callable[[], List[int]]) -> None:
        self.rect = rect
        self.values = values

    def draw(self, painter: Painter, mouse: Point) -> None:
        painter.box(self.rect, DEAD, radius=3)
        history = self.values()[-self.rect.width:]
        if len(history) < 2:
            return
        peak = max(history) or 1
        step = self.rect.width / (len(history) - 1)
        inner = self.rect.height - 6
        points = [(self.rect.x + i * step, self.rect.bottom - 3 - (v / peak) * inner)
                  for i, v in enumerate(history)]
        pygame.draw.lines(painter.surface, ALIVE, False, points, 2)


class GridWidget(BaseWidget):
    """Shows the cells and turns clicks and drags on them into edits.

    Left-click toggles a cell; dragging paints every cell crossed with the
    opposite of the first cell's state. Right-click stamps a pattern.
    """

    def __init__(self, rect: pygame.Rect, cell_size: int,
                 cells: Callable[[], np.ndarray],
                 on_paint: Callable[[Coordinate, bool], None],
                 on_stamp: Callable[[Coordinate], None]) -> None:
        self.rect = rect
        self.cell_size = cell_size
        self.cells = cells
        self.on_paint = on_paint
        self.on_stamp = on_stamp
        self._paint_value: Optional[bool] = None
        self._last: Optional[Coordinate] = None

    def cell_at(self, pos: Point) -> Optional[Coordinate]:
        """Map a pixel position to a (row, col) cell, or None if off-grid."""
        if not self.rect.collidepoint(pos):
            return None
        return ((pos[1] - self.rect.y) // self.cell_size,
                (pos[0] - self.rect.x) // self.cell_size)

    def mouse_down(self, pos: Point, button: int) -> bool:
        cell = self.cell_at(pos)
        if cell is None:
            return False
        if button == LEFT:
            self._paint_value = not bool(self.cells()[cell])
            self._paint(cell)
        elif button == RIGHT:
            self.on_stamp(cell)
        return True

    def mouse_move(self, pos: Point) -> None:
        if self._paint_value is not None:
            cell = self.cell_at(pos)
            if cell is not None:
                self._paint(cell)

    def mouse_up(self, pos: Point) -> None:
        self.release()

    def release(self) -> None:
        self._paint_value = None
        self._last = None

    def _paint(self, cell: Coordinate) -> None:
        if cell != self._last:
            self.on_paint(cell, self._paint_value)
            self._last = cell

    def draw(self, painter: Painter, mouse: Point) -> None:
        cells = self.cells()
        # Build a one-pixel-per-cell image, then scale it up. This is much
        # faster than drawing thousands of rectangles. surfarray uses (x, y).
        rgb = np.where(cells[..., None], np.array(ALIVE, np.uint8), np.array(DEAD, np.uint8))
        small = pygame.surfarray.make_surface(rgb.transpose(1, 0, 2))
        painter.surface.blit(pygame.transform.scale(small, self.rect.size), self.rect)
        if self.cell_size >= 6:
            left, top = self.rect.topleft
            right, bottom = self.rect.bottomright
            for x in range(left, right + 1, self.cell_size):
                pygame.draw.line(painter.surface, GRID_LINE, (x, top), (x, bottom))
            for y in range(top, bottom + 1, self.cell_size):
                pygame.draw.line(painter.surface, GRID_LINE, (left, y), (right, y))
