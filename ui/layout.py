"""Window geometry, computed once from the grid size. No drawing here."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

# Sizes in pixels.
PANEL_WIDTH = 240
HEADER_HEIGHT = 52
FOOTER_HEIGHT = 30
PADDING = 14
CONTROL_HEIGHT = 30
MIN_BODY_HEIGHT = 560   # tall enough for every panel control on a small grid


@dataclass(frozen=True)
class Layout:
    """Where each region of the window goes.

    ::

        +-------------------- header --------------------+
        |                     body                       |
        |  +------------- grid -------------+ +-panel-+  |
        +-------------------- footer --------------------+
    """

    size: tuple
    header: pygame.Rect
    body: pygame.Rect
    grid: pygame.Rect
    panel: pygame.Rect
    footer: pygame.Rect

    @classmethod
    def for_grid(cls, rows: int, cols: int, cell_size: int) -> "Layout":
        """Size the window to fit the grid at ``cell_size`` pixels per cell."""
        grid_w, grid_h = cols * cell_size, rows * cell_size
        body_h = max(grid_h, MIN_BODY_HEIGHT)
        width = grid_w + PANEL_WIDTH
        height = HEADER_HEIGHT + body_h + FOOTER_HEIGHT
        return cls(
            size=(width, height),
            header=pygame.Rect(0, 0, width, HEADER_HEIGHT),
            body=pygame.Rect(0, HEADER_HEIGHT, width, body_h),
            # Centre the grid vertically when it is shorter than the panel.
            grid=pygame.Rect(0, HEADER_HEIGHT + (body_h - grid_h) // 2, grid_w, grid_h),
            panel=pygame.Rect(grid_w, HEADER_HEIGHT, PANEL_WIDTH, body_h),
            footer=pygame.Rect(0, height - FOOTER_HEIGHT, width, FOOTER_HEIGHT),
        )


class Column:
    """Hands out rectangles stacked top to bottom inside a region.

    Each call moves a cursor (``y``) down, so controls can be laid out in
    the order they appear without computing any positions by hand.
    """

    def __init__(self, region: pygame.Rect, padding: int = PADDING, top: int = 12) -> None:
        self.left = region.left + padding
        self.width = region.width - 2 * padding
        self.y = region.top + top

    def take(self, height: int, gap: int = 8) -> pygame.Rect:
        """A full-width rectangle, followed by ``gap`` pixels of space."""
        rect = pygame.Rect(self.left, self.y, self.width, height)
        self.y += height + gap
        return rect

    def split(self, height: int, parts: int, gap: int = 8,
              spacing: int = 8) -> list:
        """A row of ``parts`` equal rectangles, ``spacing`` pixels apart."""
        width = (self.width - spacing * (parts - 1)) // parts
        rects = [pygame.Rect(self.left + i * (width + spacing), self.y, width, height)
                 for i in range(parts)]
        self.y += height + gap
        return rects

    def skip(self, amount: int) -> None:
        """Leave ``amount`` pixels of empty space."""
        self.y += amount
