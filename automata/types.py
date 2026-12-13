"""Type aliases shared by the model and the user interface."""

from typing import Tuple

# A (row, column) position on a grid, or a (row, column) offset within a
# pattern. Rows grow downwards and columns grow to the right.
Coordinate = Tuple[int, int]

__all__ = ["Coordinate"]
