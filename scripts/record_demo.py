"""Record docs/demo.gif by driving the real interface with scripted input.

Uses a hidden Pygame display, so it also runs on a machine with no screen.
Needs Pillow (pip install -r requirements-dev.txt).

    python scripts/record_demo.py [output.gif]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from main import build_controller, parse_args  # noqa: E402
from ui.pygame_view import PygameView  # noqa: E402

SCALE = 0.6           # output size relative to the window
FRAME_MS = 100        # one simulated "tick" of the recording
# Outline of the arrow pointer drawn onto frames, relative to its tip.
CURSOR = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]


def load_font(size: int):
    """A bold font for captions, falling back to Pillow's built-in one."""
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


class Recorder:
    """Drives a ``PygameView`` like a user would and collects GIF frames.

    Clicks are real pygame events sent through ``view.handle_event``, so
    the recording shows the actual interface behaving as it does live.
    """

    def __init__(self, view: PygameView) -> None:
        self.view = view
        self.frames: list[Image.Image] = []
        self.durations: list[int] = []
        self.cursor = view.layout.grid.center
        self.caption = ""
        self.font = load_font(22)

    # -- capturing ------------------------------------------------------
    def snap(self, ms: int = FRAME_MS) -> None:
        """Draw the window and keep it as a frame shown for ``ms``, adding
        the caption and the pointer."""
        self.view.draw()
        raw = pygame.image.tostring(self.view.screen, "RGB")
        image = Image.frombytes("RGB", self.view.size, raw)
        draw = ImageDraw.Draw(image)
        if self.caption:
            grid = self.view.layout.grid
            box = draw.textbbox((0, 0), self.caption, font=self.font)
            w, h = box[2] - box[0], box[3] - box[1]
            x, y = grid.left + 16, grid.bottom - h - 34
            draw.rounded_rectangle((x - 12, y - 10, x + w + 12, y + h + 14),
                                   radius=8, fill=(10, 11, 15))
            draw.text((x, y), self.caption, font=self.font, fill=(240, 196, 25))
        cx, cy = self.cursor
        arrow = [(cx + dx, cy + dy) for dx, dy in CURSOR]
        draw.polygon(arrow, fill=(255, 255, 255), outline=(0, 0, 0))
        size = (round(image.width * SCALE), round(image.height * SCALE))
        self.frames.append(image.resize(size, Image.LANCZOS))
        self.durations.append(ms)

    def hold(self, ms: int) -> None:
        """Keep the current picture on screen for ``ms``."""
        self.snap(ms)

    # -- input ----------------------------------------------------------
    def move(self, target, steps: int = 6) -> None:
        """Glide the drawn pointer to ``target`` over a few frames."""
        sx, sy = self.cursor
        tx, ty = target
        for i in range(1, steps + 1):
            t = i / steps
            t = t * t * (3 - 2 * t)  # ease in and out
            self.cursor = (round(sx + (tx - sx) * t), round(sy + (ty - sy) * t))
            self.snap(40)

    def click(self, target, button: int = 1) -> None:
        """Move to ``target`` and click there."""
        self.move(target)
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.view.handle_event(pygame.event.Event(kind, pos=target, button=button))
        self.snap(250)

    def choose(self, dropdown, option: str) -> None:
        """Open ``dropdown`` and click ``option``."""
        self.click(dropdown.rect.center)
        index = dropdown.options().index(option)
        self.hold(500)
        self.click(dropdown.item_rects()[index].center)

    def run(self, generations: int, ms: int = FRAME_MS) -> None:
        """Record ``generations`` frames, stepping once per frame while running.

        Stepping per frame, rather than by real time, makes the GIF the same
        on every machine.
        """
        sim = self.view.simulation
        for _ in range(generations):
            if sim.running:
                sim.step()
            self.snap(ms)

    def save(self, path: Path) -> None:
        """Write the frames as a looping GIF."""
        # One shared palette, built from frames across the whole recording so
        # every colour that appears (button text included) gets an entry.
        samples = self.frames[::max(1, len(self.frames) // 12)]
        w, h = samples[0].size
        sheet = Image.new("RGB", (w, h * len(samples)))
        for i, frame in enumerate(samples):
            sheet.paste(frame, (0, i * h))
        palette_source = sheet.quantize(64, method=Image.Quantize.MEDIANCUT)
        frames = [f.quantize(palette=palette_source, dither=Image.Dither.NONE)
                  for f in self.frames]
        frames[0].save(path, save_all=True, append_images=frames[1:],
                       duration=self.durations, loop=0, optimize=True, disposal=1)


def main() -> None:
    """Script the tour shown in the README."""
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "demo.gif"
    args = parse_args(["--rows", "40", "--cols", "56", "--cell-size", "12"])
    view = PygameView(build_controller(args), cell_size=args.cell_size)
    sim = view.simulation
    view.open()
    rec = Recorder(view)

    rec.caption = "Opens with a glider gun running"
    rec.run(36)

    rec.caption = "Place a pattern"
    rec.choose(view.pattern_dropdown, "Glider")
    rec.hold(600)

    rec.caption = "Advance one generation at a time"
    for _ in range(4):
        rec.click(view.step_button.rect.center)
        rec.hold(350)

    rec.caption = "Run continuously"
    rec.click(view.play_button.rect.center)
    rec.run(24)
    rec.click(view.play_button.rect.center)

    rec.caption = "Switch rules: the Replicator..."
    rec.choose(view.pattern_dropdown, "Replicator")
    rec.click(view.play_button.rect.center)
    rec.run(12, ms=150)
    rec.caption = "...does nothing special under Conway's Life"
    rec.hold(1200)

    rec.caption = "...but copies itself under HighLife (B36/S23)"
    rec.choose(view.pattern_dropdown, "Replicator")
    rec.choose(view.rule_dropdown, "HighLife")
    rec.click(view.play_button.rect.center)
    rec.run(48, ms=120)

    rec.caption = "Day & Night (B3678/S34678) on a random grid"
    rec.choose(view.rule_dropdown, "Day & Night")
    sim.randomize(0.5)
    rec.click(view.play_button.rect.center)
    rec.run(36)
    rec.hold(1000)

    rec.save(out)
    pygame.quit()
    print(f"wrote {out} ({len(rec.frames)} frames, {out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
