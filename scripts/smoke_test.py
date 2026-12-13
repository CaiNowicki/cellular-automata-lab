"""Open the real window on a hidden display and draw some frames.

Used by CI to check that the default launch path works end to end.

    python scripts/smoke_test.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import build_controller, parse_args  # noqa: E402
from ui.pygame_view import PygameView  # noqa: E402


def main(frames: int = 30) -> None:
    view = PygameView(build_controller(parse_args([])))
    view.open()
    for _ in range(frames):
        view.simulation.update(1 / 30)
        view.draw()
    generation = view.simulation.generation
    if generation == 0:
        sys.exit("smoke test failed: the simulation did not advance")
    print(f"Window drew {frames} frames; reached generation {generation}")


if __name__ == "__main__":
    main()
