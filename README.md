# Cellular Automata Lab

[![Tests](https://github.com/CaiNowicki/cellular-automata-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/CaiNowicki/cellular-automata-lab/actions/workflows/tests.yml)

An interactive, extensible cellular automata simulator built in Python with
NumPy and Pygame. It runs Conway's Game of Life and any other "Life-like"
rule. It is built to show object-oriented design, separation of concerns,
discrete mathematics, and how simple local rules produce complex emergent
behaviour.

![Demo: placing a glider, stepping it one generation at a time, running it, then switching rules so the Replicator copies itself under HighLife](docs/demo.gif)

*The demo opens with a glider gun running. It then places a glider,
advances it one generation at a time, runs it continuously, and switches
rules: the Replicator copies itself only under HighLife (B36/S23).*

## Installation

Requires Python 3.9 or later.

```bash
git clone https://github.com/CaiNowicki/cellular-automata-lab.git
cd cellular-automata-lab
pip install -r requirements.txt
python main.py
```

The window opens with a Gosper glider gun already running. Press Space to
pause, or pick another pattern from the panel.

### Command-line options

```bash
python main.py --rule HighLife --pattern Replicator
python main.py --rule B36/S23 --rows 60 --cols 90 --cell-size 10 --boundary dead
python main.py --random 0.3 --speed 20
```

| Option | Default | Meaning |
|---|---|---|
| `--rows`, `--cols` | 48, 64 | Grid size in cells |
| `--cell-size` | 12 | Pixels per cell |
| `--rule` | `Conway's Life` | A preset name or B/S notation such as `B36/S23` |
| `--boundary` | `wrap` | `wrap` or `dead` |
| `--pattern` | Gosper glider gun | A preset pattern to start with |
| `--random DENSITY` | | Start from a random grid instead |
| `--speed` | 8 | Generations per second |
| `--paused` | | Open paused |
| `--empty` | | Open with an empty grid |

## Features

- **Rules:** Conway's Life, HighLife, Seeds and Day & Night, plus any B/S
  rule you type while it runs
- **Editing:** click to toggle cells, drag to draw, right-click to stamp the
  selected pattern into a running simulation
- **Controls:** play/pause, single step, clear, randomize, and a speed
  slider from 0.5 to 60 generations per second
- **Statistics:** generation counter, population counter and a population
  graph
- **Preset patterns:** block, beehive, blinker, toad, beacon, pulsar,
  glider, lightweight spaceship, Gosper glider gun, R-pentomino, acorn,
  diehard, and the HighLife replicator
- **Boundaries:** wrapping (toroidal) or dead edges, switchable mid-run.
  Even 1×1 and 2×2 grids have defined, tested behaviour (see
  [architecture.md](docs/architecture.md#very-small-wrapped-grids))
- **Auto-pause:** stops when the grid dies out or settles into a still life

### Controls

| Action | Mouse | Key |
|---|---|---|
| Toggle or draw cells | Click or drag on the grid | |
| Play / pause | **Play** | Space |
| Advance one generation | **Step** | → (or N) |
| Randomize / clear | **Randomize** / **Clear** | R / C |
| Speed | Drag the slider | + / − |
| Place a pattern (replaces the grid) | Choose from **Pattern** | [ / ] to choose, P to place |
| Stamp a pattern (keeps the grid) | Right-click on the grid | |
| Change rule | Choose from **Rule** | , / . |
| Type a custom rule | **Rule** → *Custom rule…* | E, type, Enter |
| Wrap / dead edges | **Wrap** / **Dead** | B |
| Close a menu, cancel typing, quit | | Esc |

### Rules

A Life-like rule is written `B…/S…`. It lists the neighbor counts that
cause a dead cell to be **b**orn and the counts that let a live cell
**s**urvive. Every other cell is dead in the next generation. A cell's
neighbors are the eight cells around it.

| Automaton | Rule | Behaviour |
|---|---|---|
| Conway's Life | B3/S23 | Familiar emergent patterns: gliders, oscillators, guns |
| HighLife | B36/S23 | Like Life, plus a small pattern that copies itself |
| Seeds | B2/S | Nothing survives; patterns explode outward |
| Day & Night | B3678/S34678 | Live and dead regions behave symmetrically |

## Architecture

The code has three layers. Each depends only on the one below it, through a
small interface:

```
ui/pygame_view.py, ui/widgets.py   Pygame window: widgets, layout, drawing, key bindings
          │
ui/controller.py                   LabController: commands and app state (no Pygame)
          │
automata/                          The model (NumPy only)
          Simulation ── CellGrid «interface» ◁── Grid ── Boundary
                     ── AutomatonRule «interface» ◁── LifeLikeRule
                     ── StepTimer, PopulationHistory
          PatternLibrary ── Pattern
```

```
cellular-automata-lab/
├── main.py                 entry point and command-line options
├── automata/               the model: never imports Pygame
│   ├── interfaces.py       CellGrid protocol
│   ├── grid.py             Grid, Boundary
│   ├── rules.py            AutomatonRule, LifeLikeRule, presets
│   ├── simulation.py       Simulation
│   ├── timing.py           StepTimer, PopulationHistory
│   ├── patterns.py         Pattern, PatternLibrary
│   └── types.py            Coordinate type alias
├── ui/
│   ├── controller.py       LabController, RuleCatalog, RuleEditor (no Pygame)
│   ├── pygame_view.py      PygameView, KEY_BINDINGS
│   ├── widgets.py          Widget protocol, Button, Slider, Dropdown, GridWidget…
│   ├── layout.py           Layout, Column
│   └── painter.py          Painter, theme colours
├── scripts/
│   ├── benchmark.py        nested loops versus NumPy
│   ├── record_demo.py      regenerates docs/demo.gif
│   └── smoke_test.py       opens the window headlessly (used by CI)
├── tests/
└── docs/
    ├── architecture.md     UML class diagram and design decisions
    └── demo.gif
```

[`docs/architecture.md`](docs/architecture.md) has the UML class diagram
and covers:

- why the engine is independent of the interface;
- how new rules plug in without changing the simulation loop;
- why cells are stored in a NumPy array rather than as `Cell` objects;
- how boundary conditions change behaviour;
- how synchronous updates are guaranteed and tested;
- what would change for much larger grids;
- the interfaces that came out of a design review, and what each one
  makes easy to change;
- a benchmark of nested loops against NumPy. At 512×512, the vectorised
  engine is about 46× faster than a plain Python loop and about 300× faster
  than one object per cell.

### Using the model without the window

```python
from automata import Grid, Simulation, PatternLibrary, HIGHLIFE

grid = Grid(40)
sim = Simulation(grid, rule=HIGHLIFE)
replicator = PatternLibrary.default().get("Replicator")
sim.load_pattern(replicator.cells, *replicator.centered_origin(40, 40))
for _ in range(12):
    sim.step()
print(sim.generation, sim.population)   # 12 24: two copies of the original
print(grid)
```

### Extending it

- **A new Life-like rule** needs no code: `LifeLikeRule.from_notation("B34/S34")`,
  or type it in the window.
- **A different kind of rule:** subclass `AutomatonRule` and write
  `next_state(alive, neighbors)`.

  ```python
  from automata import AutomatonRule

  class Parity(AutomatonRule):
      name = "Parity"
      def next_state(self, alive, neighbors):
          return neighbors % 2 == 1
  ```

- **A different grid storage** (sparse, bit-packed, GPU): implement the
  `CellGrid` protocol. `tests/test_interfaces.py` has a short set-based
  example.
- **A pattern:** add one `Pattern.from_text(...)` entry in
  `automata/patterns.py`.
- **A control:** write a `Widget` and add it to the list in
  `PygameView._build_widgets`. Rebind keys in `KEY_BINDINGS`.

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest
```

258 tests. The model and controller tests need no display, and the window
tests run Pygame on a hidden display, so the suite also runs on a server.
GitHub Actions runs it on every push and pull request: Python 3.9 to 3.13
on Ubuntu, plus Windows and macOS. CI also opens the real window on a
hidden display and draws 30 frames.
They check:

- **Engine behaviour:** an empty grid stays empty, an isolated cell dies,
  a block is still, a blinker alternates, and a glider moves one diagonal
  cell every four generations.
- **Boundaries:** wrapping and fixed edges, both checked across every edge
  and corner. Grids as small as 1×1 are checked too: on a tiny wrapped grid
  neighbors are counted by position, and a property test checks that such a
  grid evolves exactly like a larger grid tiled with copies of it.
- **Custom rules:** the engine produces every birth and survival count of
  every rule.
- **Synchronous updates:** the engine matches a reference implementation
  generation by generation, and an in-place implementation demonstrably
  fails the same test.
- **Known long-run behaviour:** Diehard vanishes at exactly generation 130,
  the Gosper gun grows, and the Replicator copies itself under HighLife.
- **Interfaces:** a completely different grid implementation runs through
  the unchanged engine.
- **The window:** every button, key binding, slider, menu and the
  custom-rule entry. Also regression tests for fixed bugs.

To regenerate the demo GIF, which needs Pillow from `requirements-dev.txt`:

```bash
python scripts/record_demo.py
```

To reproduce the benchmark:

```bash
python scripts/benchmark.py
```

## Educational applications

- **Emergent behaviour:** watch gliders, guns and oscillators arise from a
  rule that fits on one line. Compare how the same starting pattern
  behaves under different rules.
- **Discrete mathematics:** each rule is a function from (state, neighbor
  count) to state. Each grid is a finite set of cells, and wrapping edges
  make it a torus. Students can predict a pattern's next generation by
  hand, then check with **Step**.
- **Experiment design:** use **Randomize** at a fixed density, run it, and
  compare final populations across rules, densities or boundary types.
  `PopulationHistory` and the model API make this scriptable without the
  window.
- **Software design:** a small, complete example of separating a model
  from its interface. It covers the Strategy pattern (`AutomatonRule`),
  programming to an interface (`CellGrid`, `Widget`), and testing that
  documents behaviour.
- **Algorithm optimisation:** `scripts/benchmark.py` compares object-based,
  nested-loop and vectorised implementations. It also shows a case where
  profiling found a 5× speed-up inside already-"vectorised" code.

## Roadmap

- Save and load patterns (plaintext `.cells` and RLE formats)
- Zoom and pan for grids larger than the window
- Multi-state rules, such as Brian's Brain and Wireworld

## Development history and authorship

This is the third iteration of the project. It follows a hand-written 2020
Pygame Game of Life and a Colab notebook that experimented with clickable
grids in Plotly and Matplotlib.

The author, Cai Nowicki, set the objective, the step-by-step plan, the
architecture and the review rounds. The code, tests and documentation in
this repository were written with **Claude Code**, Anthropic's AI coding
agent, following that plan.

[docs/development.md](docs/development.md) covers what changed between
versions, what carried over, and how the AI-assisted work was checked.

## License

MIT. See [LICENSE](LICENSE).
