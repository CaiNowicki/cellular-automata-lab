# Cellular Automata Lab

An interactive, extensible cellular automata simulator built in Python with
NumPy and Pygame. It runs Conway's Game of Life and any other "Life-like"
rule, and is structured to show object-oriented design, separation of
concerns, and how simple local rules produce complex emergent behaviour.

![Demo: a Gosper glider gun, then a random soup under Conway's Life](docs/demo.gif)

## Features

- Conway's Game of Life, plus HighLife, Seeds and Day & Night presets
- **Custom rules:** type any B/S rule (for example `B36/S23`) while the simulation runs
- Click to toggle cells, or drag to draw
- Start/pause, advance one generation, clear, randomize
- Adjustable speed (0.5–60 generations per second)
- Generation counter, population counter and a population graph
- Preset patterns: still lifes, oscillators, spaceships, the Gosper glider
  gun, methuselahs, and the HighLife replicator
- Wrapping (toroidal) or dead edges, switchable mid-run
- Auto-pause when the grid dies out or settles into a still life

## Getting started

Requires Python 3.9 or later.

```bash
pip install -r requirements.txt
python main.py
```

Options:

```bash
python main.py --rule HighLife --pattern Replicator
python main.py --rule B36/S23 --rows 60 --cols 90 --cell-size 10 --boundary dead
python main.py --random 0.3 --speed 20
```

| Option | Default | Meaning |
|---|---|---|
| `--rows`, `--cols` | 48, 64 | Grid size in cells |
| `--cell-size` | 14 | Pixels per cell |
| `--rule` | `Conway's Life` | A preset name or B/S notation |
| `--boundary` | `wrap` | `wrap` or `dead` |
| `--pattern` | none | A preset pattern to start with, centred |
| `--random` | none | Start from a random grid with this density |
| `--speed` | 8 | Generations per second |

## Controls

| Action | Mouse | Key |
|---|---|---|
| Toggle or draw cells | Left-click or drag on grid | |
| Start / pause | **Start** | Space |
| One generation | **Step** | N or → |
| Clear / randomize | **Clear** / **Random** | C / R |
| Slower / faster | **Slower** / **Faster** | − / + |
| Choose pattern | **<** **>** beside the pattern | [ / ] |
| Place pattern (centred, replaces grid) | Click the pattern name | P |
| Stamp pattern at a cell (keeps grid) | Right-click on grid | |
| Choose rule | **<** **>** beside the rule | , / . |
| Type a custom rule | Click the rule name | E, then Enter |
| Wrap / dead edges | **Wrap** / **Dead** | B |
| Quit | | Esc |

## Rules

A Life-like rule is written `B…/S…`: the neighbor counts that cause a dead
cell to be **b**orn, and the counts that let a live cell **s**urvive. Every
other cell is dead in the next generation. Neighbors are the eight
surrounding cells.

| Automaton | Rule | Behaviour |
|---|---|---|
| Conway's Life | B3/S23 | Familiar emergent patterns: gliders, oscillators, guns |
| HighLife | B36/S23 | Like Life, plus a small pattern that replicates itself |
| Seeds | B2/S | Nothing survives; patterns explode outward |
| Day & Night | B3678/S34678 | Live and dead regions behave symmetrically |

## Project structure

```
cellular-automata-lab/
├── main.py              entry point and command-line options
├── automata/            the model: no Pygame imports
│   ├── grid.py          Grid, Boundary
│   ├── rules.py         AutomatonRule, LifeLikeRule, presets
│   ├── simulation.py    Simulation
│   └── patterns.py      Pattern, PatternLibrary
├── ui/
│   └── pygame_view.py   PygameView
├── tests/               pytest suite for the model
└── docs/
    ├── architecture.md  design decisions
    └── demo.gif
```

[`docs/architecture.md`](docs/architecture.md) explains the class
responsibilities and the main design decisions. One of them is storing
cells in a NumPy boolean array instead of as individual `Cell` objects.

### Using the model without the UI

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

### Adding a rule

Any B/S rule works without code changes. For a rule that isn't Life-like,
subclass `AutomatonRule` and implement `next_state(alive, neighbors)`:

```python
from automata import AutomatonRule

class Parity(AutomatonRule):
    name = "Parity"
    def next_state(self, alive, neighbors):
        return neighbors % 2 == 1
```

## Tests

```bash
pip install pytest
python -m pytest
```

## Roadmap

- Save and load patterns (plaintext `.cells` and RLE formats)
- Larger grids with zoom and pan
- Multi-state rules, such as Brian's Brain and Wireworld

## Background

This project combines two earlier experiments: a Pygame Game of Life with
wrapping edges, and a Colab notebook trying object-oriented cells, NumPy
grids and Plotly/Matplotlib interaction. It keeps Pygame for the interface
and rebuilds the engine around a clean model/view split and pluggable rules.

## License

MIT. See [LICENSE](LICENSE).
