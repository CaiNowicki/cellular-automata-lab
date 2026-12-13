"""Theme constants and a small drawing helper shared by all widgets."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import pygame

Color = Tuple[int, int, int]

# Palette: dark greys for the interface, amber for live cells and highlights.
BACKGROUND: Color = (24, 26, 33)
GRID_LINE: Color = (44, 48, 58)
DEAD: Color = (32, 35, 44)
ALIVE: Color = (240, 196, 25)
PANEL: Color = (36, 39, 48)
BAR: Color = (30, 32, 40)
TEXT: Color = (226, 229, 236)
MUTED: Color = (150, 156, 170)
BUTTON: Color = (58, 63, 76)
BUTTON_HOVER: Color = (78, 84, 100)
ACCENT: Color = (196, 160, 20)
ERROR: Color = (235, 100, 90)

# Tried in order; pygame falls back to its own font if none is installed.
FONT_FAMILIES = "dejavusans,arial,helvetica"
# Font role -> (point size, bold).
FONT_SIZES = {"title": (20, True), "body": (16, False), "small": (13, False)}


class Painter:
    """Draws text and shapes onto one surface using the theme's fonts.

    Widgets draw through a Painter instead of calling pygame's font API
    directly, so fonts are loaded once and text fitting works the same
    everywhere.
    """

    def __init__(self, surface: pygame.Surface,
                 fonts: Optional[Dict[str, pygame.font.Font]] = None) -> None:
        self.surface = surface
        self.fonts = fonts or {
            name: pygame.font.SysFont(FONT_FAMILIES, size, bold=bold)
            for name, (size, bold) in FONT_SIZES.items()
        }

    def font(self, name: str) -> pygame.font.Font:
        """The loaded font for a role in ``FONT_SIZES``."""
        return self.fonts[name]

    def fit(self, text: str, font: str, max_width: Optional[int]) -> str:
        """Shorten ``text`` with an ellipsis until it fits ``max_width``."""
        f = self.fonts[font]
        if max_width is None or f.size(text)[0] <= max_width:
            return text
        while text and f.size(text + "…")[0] > max_width:
            text = text[:-1]
        return text + "…"

    def render(self, text: str, font: str = "small", color: Color = TEXT,
               max_width: Optional[int] = None) -> pygame.Surface:
        """Text as a new surface, shortened to ``max_width`` if given."""
        return self.fonts[font].render(self.fit(text, font, max_width), True, color)

    def text(self, text: str, pos: Tuple[int, int], font: str = "body",
             color: Color = TEXT) -> None:
        """Draw text with its top-left corner at ``pos``."""
        self.surface.blit(self.render(text, font, color), pos)

    def text_in(self, text: str, rect: pygame.Rect, align: str = "center",
                inset: int = 0, font: str = "small", color: Color = TEXT,
                max_width: Optional[int] = None) -> None:
        """Draw text vertically centred in ``rect``, aligned left, centre or right."""
        if max_width is None:
            max_width = rect.width - 2 * max(inset, 4)
        surface = self.render(text, font, color, max_width)
        if align == "left":
            place = {"midleft": (rect.left + inset, rect.centery)}
        elif align == "right":
            place = {"midright": (rect.right - inset, rect.centery)}
        else:
            place = {"center": rect.center}
        self.surface.blit(surface, surface.get_rect(**place))

    def wrapped(self, text: str, pos: Tuple[int, int], width: int,
                font: str = "small", color: Color = TEXT, line_height: int = 17) -> None:
        """Draw text from ``pos``, breaking lines between words to fit ``width``."""
        f = self.fonts[font]
        x, y = pos
        line = ""
        for word in text.split():
            candidate = f"{line} {word}".strip()
            if f.size(candidate)[0] > width and line:
                self.text(line, (x, y), font, color)
                y += line_height
                line = word
            else:
                line = candidate
        if line:
            self.text(line, (x, y), font, color)

    def box(self, rect: pygame.Rect, color: Color, radius: int = 0) -> None:
        """Fill a rectangle, with rounded corners if ``radius`` > 0."""
        pygame.draw.rect(self.surface, color, rect, border_radius=radius)
