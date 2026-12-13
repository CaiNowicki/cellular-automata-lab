"""Compare three ways of computing a generation of Conway's Life.

1. Object cells: a NumPy array of Cell objects, updated with nested loops in
   two passes. This is how the original Pygame project worked.
2. Nested loop: a list of lists of booleans, read from a frozen copy.
3. Vectorised: this project's engine (Grid.neighbor_counts + LifeLikeRule.apply).

All three use wrapping edges. They are checked against each other before
timing.

    python scripts/benchmark.py
    python scripts/benchmark.py --sizes 32 64 128 256 512 1024 --max-loop-size 256
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automata import CONWAY, Boundary, Grid, Simulation  # noqa: E402

# The eight Moore-neighborhood offsets, as (row, col).
OFFSETS = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]


# --------------------------------------------------------------------- #
# 1. One object per cell (the original design)
# --------------------------------------------------------------------- #
class Cell:
    """One cell as an object, as in the original project."""

    def __init__(self, state: bool = False) -> None:
        self.state = state


class ObjectGrid:
    """A NumPy object array of ``Cell``s, stepped with Python loops."""

    def __init__(self, states: np.ndarray) -> None:
        self.n_rows, self.n_cols = states.shape
        self.grid = np.empty(states.shape, dtype=object)
        for r in range(self.n_rows):
            for c in range(self.n_cols):
                self.grid[r, c] = Cell(bool(states[r, c]))

    def step(self) -> None:
        """First pass: find the cells that change. Second pass: flip them."""
        to_flip = []
        for r in range(self.n_rows):
            for c in range(self.n_cols):
                cell = self.grid[r, c]
                live = 0
                for dr, dc in OFFSETS:
                    if self.grid[(r + dr) % self.n_rows, (c + dc) % self.n_cols].state:
                        live += 1
                if cell.state != CONWAY.next_state(cell.state, live):
                    to_flip.append(cell)
        for cell in to_flip:  # second pass keeps the update synchronous
            cell.state = not cell.state

    def states(self) -> np.ndarray:
        """The cell states as a boolean array, for comparison."""
        return np.vectorize(lambda cell: cell.state, otypes=[bool])(self.grid)


# --------------------------------------------------------------------- #
# 2. Nested loops over plain booleans
# --------------------------------------------------------------------- #
def nested_loop_step(cells: list) -> list:
    """One Conway generation on a list of lists, returning a new list.

    Index -1 wraps in Python, so only the right and bottom edges need ``%``.
    """
    rows, cols = len(cells), len(cells[0])
    result = [[False] * cols for _ in range(rows)]
    for r in range(rows):
        above, here, below = cells[r - 1], cells[r], cells[(r + 1) % rows]
        for c in range(cols):
            left, right = c - 1, (c + 1) % cols
            live = (above[left] + above[c] + above[right]
                    + here[left] + here[right]
                    + below[left] + below[c] + below[right])
            result[r][c] = live == 3 or (live == 2 and here[c])
    return result


# --------------------------------------------------------------------- #
# Harness
# --------------------------------------------------------------------- #
def seconds_per_step(step, min_time: float = 0.3, max_steps: int = 2000) -> float:
    """Average time of one call to ``step``, run for at least ``min_time`` s."""
    step()  # warm-up
    steps, start = 0, time.perf_counter()
    while True:
        step()
        steps += 1
        elapsed = time.perf_counter() - start
        if elapsed >= min_time or steps >= max_steps:
            return elapsed / steps


def check_agreement(size: int = 40, generations: int = 30) -> None:
    """Fail loudly if the three implementations ever disagree."""
    states = np.random.default_rng(0).random((size, size)) < 0.35
    objects = ObjectGrid(states)
    loop = states.tolist()
    sim = Simulation(Grid.from_array(states, boundary=Boundary.WRAP), rule=CONWAY)
    for _ in range(generations):
        objects.step()
        loop = nested_loop_step(loop)
        sim.step()
        assert np.array_equal(objects.states(), sim.grid.cells)
        assert np.array_equal(np.array(loop), sim.grid.cells)


def fmt(seconds: float | None) -> str:
    """A duration in s, ms or µs; "–" for a size that was skipped."""
    if seconds is None:
        return "–"
    if seconds >= 1:
        return f"{seconds:.2f} s"
    if seconds >= 1e-3:
        return f"{seconds * 1e3:.1f} ms"
    return f"{seconds * 1e6:.0f} µs"


def main(argv=None) -> None:
    """Check agreement, then print a Markdown table of timings."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sizes", type=int, nargs="+",
                        default=[32, 64, 128, 256, 512, 1024, 2048])
    parser.add_argument("--max-loop-size", type=int, default=512,
                        help="skip the slow implementations above this size")
    args = parser.parse_args(argv)

    check_agreement()
    print("All three implementations agree over 30 generations.\n")
    print("| Grid | Cells | Object cells | Nested loop | NumPy | NumPy speed-up vs loop |")
    print("|---:|---:|---:|---:|---:|---:|")
    rng = np.random.default_rng(1)
    for n in args.sizes:
        states = rng.random((n, n)) < 0.35
        obj = loop = None
        if n <= args.max_loop_size:
            objects = ObjectGrid(states)
            obj = seconds_per_step(objects.step)
            cells = states.tolist()
            loop = seconds_per_step(lambda: nested_loop_step(cells))
        sim = Simulation(Grid.from_array(states), rule=CONWAY)
        fast = seconds_per_step(sim.step)
        ratio = f"{loop / fast:,.0f}×" if loop else "–"
        print(f"| {n}×{n} | {n * n:,} | {fmt(obj)} | {fmt(loop)} | {fmt(fast)} | {ratio} |")


if __name__ == "__main__":
    main()
