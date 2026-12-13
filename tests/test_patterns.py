"""Pattern parsing and the built-in pattern library."""

import pytest

from automata.patterns import Pattern, PatternLibrary


def test_from_text_parses_live_cells():
    pattern = Pattern.from_text("Glider", """
        .O.
        ..O
        OOO
    """)
    assert pattern.cells == {(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}
    assert (pattern.height, pattern.width) == (3, 3)
    assert str(pattern) == ".O.\n..O\nOOO"


def test_empty_pattern_rejected():
    with pytest.raises(ValueError):
        Pattern.from_text("Nothing", "...")


def test_centered_origin():
    blinker = Pattern.from_text("Blinker", "OOO")
    assert blinker.centered_origin(11, 11) == (5, 4)


def test_default_library_contents():
    library = PatternLibrary.default()
    assert len(library) >= 10
    for name in ("Glider", "Blinker", "Gosper glider gun", "Replicator"):
        assert name in library
    assert library.get("glider").name == "Glider"  # case-insensitive
    assert all(p.category == "Spaceship" for p in library.by_category("Spaceship"))


def test_unknown_pattern_raises():
    with pytest.raises(KeyError):
        PatternLibrary.default().get("Nope")


@pytest.mark.parametrize("name,size", [("Glider", 5), ("Gosper glider gun", 36),
                                       ("Pulsar", 48), ("Acorn", 7)])
def test_known_cell_counts(name, size):
    assert len(PatternLibrary.default().get(name).cells) == size
