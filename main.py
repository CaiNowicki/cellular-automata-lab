"""Launch the Cellular Automata Lab.

Examples:
    python main.py                      # opens with a glider gun already running
    python main.py --rule HighLife --pattern Replicator
    python main.py --rule B36/S23 --rows 60 --cols 90 --cell-size 10 --boundary dead
"""

from __future__ import annotations

import argparse
from typing import Optional, Tuple

from automata import Boundary, Grid, PatternLibrary, Simulation, get_rule
from ui.controller import LabController  # no pygame import, unlike ui.pygame_view

# Opens with something moving straight away: a gun firing gliders.
DEFAULT_PATTERN = "Gosper glider gun"


def _positive_int(text: str) -> int:
    """argparse type: an integer of at least 1."""
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def _density(text: str) -> float:
    """argparse type: a probability between 0 and 1."""
    value = float(text)
    if not 0.0 <= value <= 1.0:
        raise argparse.ArgumentTypeError(f"must be between 0 and 1, got {value}")
    return value


def build_parser() -> argparse.ArgumentParser:
    """The command-line options. See ``python main.py --help``."""
    parser = argparse.ArgumentParser(description="Interactive cellular automata simulator")
    parser.add_argument("--rows", type=_positive_int, default=48)
    parser.add_argument("--cols", type=_positive_int, default=64)
    parser.add_argument("--cell-size", type=_positive_int, default=12, help="pixels per cell")
    parser.add_argument("--rule", default="Conway's Life",
                        help="a preset name (Conway's Life, HighLife, Seeds, "
                             "Day & Night) or B/S notation such as B36/S23")
    parser.add_argument("--boundary", choices=[b.value for b in Boundary],
                        default=Boundary.WRAP.value)
    parser.add_argument("--pattern", help="preset pattern to start with "
                                          f"(default: {DEFAULT_PATTERN})")
    parser.add_argument("--random", type=_density, metavar="DENSITY",
                        help="start from a random grid with this live-cell density")
    parser.add_argument("--speed", type=float, default=Simulation.DEFAULT_SPEED,
                        help="generations per second")
    parser.add_argument("--paused", action="store_true",
                        help="open paused instead of running")
    parser.add_argument("--empty", action="store_true",
                        help="open with an empty grid")
    return parser


def parse_args(argv=None) -> argparse.Namespace:
    """Parse and validate options. Bad values exit with a usage message."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.rule = get_rule(args.rule)
    except ValueError:
        parser.error(f"--rule: {args.rule!r} is neither a preset name nor B/S notation "
                     "such as B36/S23")
    library = PatternLibrary.default()
    if args.pattern is not None and args.pattern not in library:
        parser.error(f"--pattern: unknown pattern {args.pattern!r}. "
                     f"Choose from: {', '.join(library.names())}")
    return args


def starting_pattern(args: argparse.Namespace) -> Optional[str]:
    """The name of the pattern the window opens with, or None."""
    if args.empty or (args.random is not None and not args.pattern):
        return None
    return args.pattern or DEFAULT_PATTERN


def starting_origin(args: argparse.Namespace) -> Optional[Tuple[int, int]]:
    """Top-left cell for the starting pattern, or None to centre it.

    The default gun goes near the top-left so its gliders have room to fly
    before they wrap around. A pattern the user asked for is centred.
    """
    if args.pattern is None and starting_pattern(args) is not None:
        return args.rows // 8, 1
    return None


def build_controller(args: argparse.Namespace) -> LabController:
    """Create the model and the controller in their starting state."""
    grid = Grid(args.rows, args.cols, boundary=Boundary(args.boundary))
    simulation = Simulation(grid, rule=args.rule, speed=args.speed)
    pattern = starting_pattern(args)
    controller = LabController(simulation, PatternLibrary.default(), pattern=pattern)
    if pattern is not None:
        controller.place_pattern(origin=starting_origin(args))
    elif args.random is not None and not args.empty:
        simulation.randomize(args.random)
    # Something should be moving within seconds of opening the window.
    if simulation.population and not args.paused:
        simulation.start()
    return controller


def main(argv=None) -> None:
    """Parse options, build the model and controller, and open the window."""
    args = parse_args(argv)
    controller = build_controller(args)
    from ui.pygame_view import PygameView  # pygame is only needed for the window
    PygameView(controller, cell_size=args.cell_size).run()


if __name__ == "__main__":
    main()
