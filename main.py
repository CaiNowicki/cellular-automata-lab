"""Launch the Cellular Automata Lab.

Examples:
    python main.py
    python main.py --rule HighLife --pattern Replicator
    python main.py --rule B36/S23 --rows 60 --cols 90 --cell-size 10 --boundary dead
"""

from __future__ import annotations

import argparse

from automata import Boundary, Grid, PatternLibrary, Simulation, get_rule


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Interactive cellular automata simulator")
    parser.add_argument("--rows", type=int, default=48)
    parser.add_argument("--cols", type=int, default=64)
    parser.add_argument("--cell-size", type=int, default=14, help="pixels per cell")
    parser.add_argument("--rule", default="Conway's Life",
                        help="a preset name (Conway's Life, HighLife, Seeds, "
                             "Day & Night) or B/S notation such as B36/S23")
    parser.add_argument("--boundary", choices=[b.value for b in Boundary],
                        default=Boundary.WRAP.value)
    parser.add_argument("--pattern", help="name of a preset pattern to start with")
    parser.add_argument("--random", type=float, metavar="DENSITY",
                        help="start from a random grid with this live-cell density")
    parser.add_argument("--speed", type=float, default=Simulation.DEFAULT_SPEED,
                        help="generations per second")
    return parser.parse_args(argv)


def build_simulation(args: argparse.Namespace) -> Simulation:
    grid = Grid(args.rows, args.cols, boundary=Boundary(args.boundary))
    simulation = Simulation(grid, rule=get_rule(args.rule), speed=args.speed)
    if args.pattern:
        pattern = PatternLibrary.default().get(args.pattern)
        simulation.load_pattern(pattern.cells, *pattern.centered_origin(args.rows, args.cols))
    elif args.random is not None:
        simulation.randomize(args.random)
    return simulation


def main(argv=None) -> None:
    args = parse_args(argv)
    simulation = build_simulation(args)
    # Imported here so the model can be used (and tested) without pygame.
    from ui.pygame_view import PygameView
    PygameView(simulation, cell_size=args.cell_size).run()


if __name__ == "__main__":
    main()
