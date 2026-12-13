# Architecture and design decisions

Cellular Automata Lab has three layers. Each one depends only on the layer
below it, and only through a small interface.

```
 ┌─────────────────────────── ui/ (pygame) ───────────────────────────┐
 │ PygameView ── routes events to ──▶ Widget (Button, Slider,          │
 │   │                                  Dropdown, GridWidget, Label…) │
 │   │  Layout (geometry)   Painter (theme + text)   KEY_BINDINGS     │
 └───┼────────────────────────────────────────────────────────────────┘
     │ calls commands on
 ┌───▼──────────────────────── ui/controller.py (no pygame) ──────────┐
 │ LabController ── RuleCatalog, RuleEditor, StatusMessage            │
 └───┼────────────────────────────────────────────────────────────────┘
     │ calls public methods on
 ┌───▼──────────────────────── automata/ (NumPy only) ────────────────┐
 │ Simulation ──▶ CellGrid «interface» ◁·· Grid ──▶ Boundary           │
 │     │      ──▶ AutomatonRule «interface» ◁── LifeLikeRule           │
 │     │      ──▶ StepTimer, PopulationHistory                         │
 │ PatternLibrary ──▶ Pattern                                          │
 └────────────────────────────────────────────────────────────────────┘
```

- **`automata/` (the model)** never imports `ui` or `pygame`.
- **`ui/controller.py`** holds the application state and the commands. It
  imports the model but not Pygame, so it runs and is tested without a
  display.
- **`ui/` widgets and view** are the only code that touches Pygame.
- **`main.py`** parses options, builds a `Simulation` and a
  `LabController`, and opens a `PygameView`.

Two tests run fresh interpreters to check that importing the model, or the
controller, loads no Pygame.

## Class diagram

```mermaid
classDiagram
    direction LR

    class CellGrid {
        <<interface>>
        +boundary: Boundary
        +shape
        +cells: ndarray
        +population: int
        +neighbor_counts() ndarray
        +set_cells(states)
        +get() / set() / toggle()
        +clear() / randomize() / place()
        +live_cells() set
    }

    class Grid {
        -_cells: ndarray~bool~
        +rows: int
        +cols: int
        +neighbors(row, col) list
        +live_neighbor_count(row, col) int
    }

    class Boundary {
        <<enumeration>>
        WRAP
        DEAD
        +resolve(row, col, rows, cols)
        +pad(cells) ndarray
    }

    class AutomatonRule {
        <<interface>>
        +name: str
        +next_state(alive, neighbors)* bool
        +apply(states, neighbor_counts) ndarray
    }

    class LifeLikeRule {
        +birth: frozenset~int~
        +survival: frozenset~int~
        +notation: str
        -_table: ndarray~bool~
        +from_notation(text)$ LifeLikeRule
    }

    class Simulation {
        +grid: CellGrid
        +rule: AutomatonRule
        +generation: int
        +running: bool
        +auto_pause: bool
        +step() bool
        +update(elapsed) int
        +start() / pause() / toggle_running()
        +speed / faster() / slower()
        +cells / shape / boundary / population
        +load_pattern() / stamp()
        +set_cell() / toggle_cell()
        +clear() / randomize()
        +set_rule() / set_boundary()
    }

    class StepTimer {
        +rate: float
        +due(elapsed) int
        +scale(factor) float
        +reset()
    }

    class PopulationHistory {
        +record(n)
        +replace_latest(n)
        +reset(n)
        +values() list
    }

    class Pattern {
        <<dataclass>>
        +name: str
        +cells: frozenset~tuple~
        +rule_hint: str
        +from_text(name, text)$ Pattern
        +centered_origin(rows, cols)
    }

    class PatternLibrary {
        +default()$ PatternLibrary
        +get(name) Pattern
        +names() list
    }

    class LabController {
        +simulation: Simulation
        +message: StatusMessage
        +toggle_running() / step_once()
        +clear() / randomize() / set_speed()
        +paint(cell, alive)
        +select_pattern() / place_pattern()
        +stamp_pattern(centre)
        +select_rule() / cycle_rule()
        +begin_rule_edit() / submit_rule()
        +set_boundary() / toggle_boundary()
    }

    class RuleCatalog {
        +rules: list
        +add(rule) LifeLikeRule
        +get(name) LifeLikeRule
        +neighbor(rule, delta)
    }

    class RuleEditor {
        +active: bool
        +text: str
        +type(char) bool
        +parse() LifeLikeRule
    }

    class PygameView {
        +controller: LabController
        +layout: Layout
        +widgets: list~Widget~
        +handle_event(event)
        +draw()
        +run(fps)
    }

    class Widget {
        <<interface>>
        +mouse_down(pos, button) bool
        +mouse_move(pos)
        +mouse_up(pos)
        +captures_input: bool
        +release()
        +draw(painter, mouse)
        +draw_overlay(painter, mouse)
    }

    class Painter {
        +text() / text_in() / wrapped()
        +box(rect, color)
    }

    class Layout {
        <<dataclass>>
        +header / body / grid / panel / footer
        +for_grid(rows, cols, cell_size)$
    }

    CellGrid <|.. Grid
    Grid --> Boundary
    AutomatonRule <|-- LifeLikeRule
    Simulation o-- CellGrid
    Simulation o-- AutomatonRule
    Simulation *-- StepTimer
    Simulation *-- PopulationHistory
    PatternLibrary o-- Pattern
    LabController --> Simulation
    LabController --> PatternLibrary
    LabController *-- RuleCatalog
    LabController *-- RuleEditor
    PygameView --> LabController
    PygameView *-- Layout
    PygameView *-- "many" Widget
    Widget ..> Painter : draws with
    Widget <|.. Button
    Widget <|.. Slider
    Widget <|.. Dropdown
    Widget <|.. GridWidget
    Widget <|.. Label
```

## Responsibilities

| Class | Module | Responsibility |
|---|---|---|
| `CellGrid` | `automata/interfaces.py` | Interface: what the simulation needs from any grid |
| `Grid` | `automata/grid.py` | Store cell states in a NumPy array, retrieve neighbors |
| `Boundary` | `automata/grid.py` | Decide what lies beyond the edges (`resolve`, `pad`) |
| `AutomatonRule` | `automata/rules.py` | Interface: define state-transition behaviour |
| `LifeLikeRule` | `automata/rules.py` | Implement configurable birth and survival conditions (`B3/S23`) |
| `Simulation` | `automata/simulation.py` | Advance generations; track generation and run state; offer read-only state to front ends |
| `StepTimer` | `automata/timing.py` | Turn elapsed time into whole steps at a clamped rate |
| `PopulationHistory` | `automata/timing.py` | Keep a bounded record of population per generation |
| `Pattern`, `PatternLibrary` | `automata/patterns.py` | Provide predefined starting configurations |
| `LabController` | `ui/controller.py` | Application commands and state: selected pattern, rule list, custom-rule typing, status messages |
| `RuleCatalog`, `RuleEditor` | `ui/controller.py` | The choosable rules (presets plus capped custom rules); text entry of a new rule |
| `PygameView` | `ui/pygame_view.py` | Build the widgets, route events, run the frame loop |
| `Widget` and its implementations | `ui/widgets.py` | Each control handles its own mouse input and draws itself |
| `Layout`, `Column` | `ui/layout.py` | Window geometry, computed from the grid size |
| `Painter` | `ui/painter.py` | Theme colours and fonts, text fitting and drawing |

## How one generation happens

```
Simulation.step()
  1. counts = grid.neighbor_counts()           # from the current generation
  2. next   = rule.apply(grid.cells, counts)   # a brand-new array
  3. grid.set_cells(next)                      # replaces every cell at once
  4. generation += 1; history.record(population)
```

Each frame, `PygameView.run()` calls `Simulation.update(elapsed_seconds)`.
The simulation asks its `StepTimer` how many steps are due, runs them, and
pauses itself if the grid dies out or stops changing (unless `auto_pause`
is off).

## Interfaces and coupling

This structure came out of a design review of the first version. The
review looked for overloaded classes and for code that depended on another
class's internals.

| Problem in the first version | Change |
|---|---|
| `PygameView` was a 635-line god object: layout maths, widget construction, key map, mouse routing, application state (selected pattern, rule list, typed text, messages), all drawing, and the main loop | Split by responsibility: `LabController` (state and commands, no Pygame), `Layout`, `Painter`, the widgets, and the key bindings as data. `PygameView` now only wires these together (about 270 lines, much of it the widget list) |
| The view reached through `Simulation` into `Grid` (`sim.grid.get`, `.shape`, `.boundary`, `.cells`) in eight places | `Simulation` offers read-only properties (`cells`, `shape`, `boundary`, `population`, `is_alive`, `live_cells`), and front ends use only those |
| `Simulation` depended on the concrete `Grid` class | `Simulation` depends on the `CellGrid` protocol. A test runs a completely different set-based `SparseGrid` through the unchanged engine and gets identical results |
| `Grid` branched on the boundary type in two separate methods | Each `Boundary` member carries its own `resolve` and `pad` behaviour, so `Grid` doesn't branch at all. A new boundary type would touch one place |
| `Simulation.update()` mixed timekeeping, stepping, the catch-up cap and auto-pause | `StepTimer` owns time and `PopulationHistory` owns statistics. `update()` is now six lines, and auto-pause is a switch |
| Widgets called back into the view to draw text, and read the global mouse position | Widgets share one `Widget` protocol, draw through a `Painter`, receive the mouse position as an argument, and talk to the rest of the program only through callables they're given |
| Mouse routing was a hand-written chain of special cases (open menu? grid? slider? buttons?) | One loop: a widget that `captures_input` (an open menu) gets the click first and alone; otherwise each widget is offered the click in order until one accepts it |
| Keyboard handling was a dictionary of lambdas rebuilt on every key press | `KEY_BINDINGS` maps keys to controller method names and arguments. A test checks that every binding names a real method |
| `main.py` contained a special case keyed on the glider gun's name | `main.py` decides where the starting pattern goes; `LabController.place_pattern(origin=...)` places it |

Each interface is a seam for a likely future change:

| Interface | What it lets you change without touching the rest |
|---|---|
| `CellGrid` | Storage: sparse, bit-packed, GPU, or unbounded grids |
| `AutomatonRule` | Rules: new rule families, faster implementations |
| `Boundary` | Edge behaviour: mirrored or fixed-alive edges |
| `StepTimer` | Timing: fixed-step replay, frame-locked stepping |
| `LabController` | Front end: a web, terminal or notebook UI can drive the same commands |
| `Widget` | Controls: add a control by writing one class and adding it to the list |
| `KEY_BINDINGS` | Keyboard layout: rebind keys or load them from a file |

## Design questions

### Why is the simulation engine independent of the graphical interface?

- **Testing.** The engine and the controller are tested quickly, with no
  window. The engine tests (`test_grid`, `test_rules`, `test_simulation`,
  `test_engine`, `test_interfaces`, `test_timing`) import only NumPy. The
  Pygame tests run with a hidden display.
- **One reason to change per module.** Rendering changes (colours,
  layout, a different toolkit) don't touch the rules. Rule changes don't
  touch rendering. The original project mixed the two: grid state was kept
  twice, once as `Cell` objects and once as two lists of pixel coordinates,
  and the event loop copied between them every generation.
- **Reuse.** The same `Simulation` drives the window, the demo recorder
  (`scripts/record_demo.py`), the benchmark, and plain scripts. The same
  `LabController` would serve a different front end.
- **Time is a model concern.** The original loop called `time.sleep()`
  between generations, which also froze input handling. Now the view never
  waits. It reports elapsed time, and the simulation's `StepTimer` decides
  how many generations that is worth.

### How can new automata rules be introduced without modifying the simulation loop?

`Simulation.step()` doesn't contain a single rule condition. It hands the
current states and neighbor counts to `self.rule.apply()` and stores what
comes back. Anything that implements the `AutomatonRule` interface can be
plugged in:

1. **Any Life-like rule** is just data: `LifeLikeRule.from_notation("B36/S23")`.
   The four presets are four instances of one class. A rule typed into the
   interface at runtime becomes another. No code changes.
2. **Any other two-state, eight-neighbor rule:** subclass `AutomatonRule`
   and write the one-cell `next_state(alive, neighbors)`. The base class
   provides a generic `apply()`. The tests include a `Parity` rule built
   this way.
3. **For speed,** override `apply()` with a vectorised version, as
   `LifeLikeRule` does. Tests check that the fast path matches the simple
   path for every preset.

This is the Strategy pattern: the simulation is the context and the rule
is the interchangeable strategy. Rules with more than two states (Brian's
Brain, Wireworld) would need a wider interface, such as integer states and
counts per state, but the loop itself would stay the same.

### Why individual cell objects or array-based storage?

**Array-based storage.** Both earlier prototypes gave every cell a `Cell`
object (`state`, `color`, `clickable`) inside a NumPy array of
`dtype=object`. This version stores the grid as one `ndarray` of `bool`.

- **A cell has no behaviour of its own.** Its next state depends on its
  neighbors and the rule, both of which live outside it. An object that
  only wraps one boolean adds indirection without encapsulating anything.
- **The rest of the old `Cell` belonged elsewhere.** `color` is a
  presentation detail and now lives in the widgets. `clickable` was
  interface state, which follows from whether the simulation is running.
- **Synchronous updates come for free** (see below).
- **Speed and memory.** One byte per cell instead of a Python object of
  roughly 50 bytes plus a pointer. Whole-grid operations also run in
  compiled code. The benchmark below measures the difference.

Objects are kept where something has real behaviour or real variation:
rules, grids (behind `CellGrid`), boundaries, the timer, the simulation's
state machine, and the interface widgets. Object-oriented design is about
putting responsibilities in the right place. It does not require every
conceptual noun to become a class.

The storage choice is also no longer locked in: `Simulation` depends on
`CellGrid`, not on the NumPy array. `tests/test_interfaces.py` runs a
set-of-live-cells grid through the unchanged engine.

### How do boundary conditions affect the simulation?

A finite grid has to decide what lies beyond its edges. `Boundary` offers
two choices:

- **`WRAP` (toroidal).** The top edge touches the bottom and the left
  touches the right. Every cell has exactly eight neighbors and the grid
  has no special places. A glider leaving one side reappears on the
  opposite side, and a gun's gliders eventually loop round and hit the gun.
  The results can depend on the grid size: a glider on an 8×8 torus is back
  where it started after 32 generations.
- **`DEAD` (fixed).** Everything outside the grid is permanently dead.
  Edge cells have five neighbors and corner cells three. Patterns get cut
  off: a blinker touching the edge loses a cell and dies, and a glider
  crashes into a corner and becomes a block. This approximates an infinite
  plane only while the pattern stays away from the edges.

In code, a boundary does two things, and both are methods on the
`Boundary` member itself. `resolve()` maps an out-of-range coordinate
(wrap with `%`, or treat it as dead). `pad()` puts a one-cell border
around the array before neighbors are counted: a copy of the opposite
edge, or zeros. The rules and the simulation are unaware of either, and
the boundary can be switched mid-run.

#### Very small wrapped grids

On a wrapped grid smaller than 3 cells in some direction, several of a
cell's eight neighbor positions land on the same physical cell. On a grid
only 1 cell wide or tall, some of them land on the cell itself.

**The defined behaviour is to count by position, not by distinct cell.**
Each of the eight offsets contributes once, whichever cell it lands on:

| Wrapped grid | Live cells | Neighbor counts |
|---|---|---|
| 1×1 | the only cell | 8: it is all eight of its own neighbors |
| 1×2 | `(0,0)` | `(0,0)`: 2 (itself, from above and below); `(0,1)`: 6 |
| 2×2 | `(0,0)` | `(0,0)`: 0; `(0,1)` and `(1,0)`: 2; `(1,1)`: 4 |
| 2×2 | all four | 8 each |
| 3×3 or larger | any | every neighbor is a distinct cell, as usual |

The reason is that a wrapped grid stands for the infinite plane tiled with
copies of itself. Counting by position gives each cell exactly the count it
would have in that infinite periodic pattern. So a tiny torus evolves
exactly like any larger torus made of copies of it, whose neighbors are all
distinct. Counting distinct cells instead would break that equivalence. It
would also make the fast vectorised count, which pads by copying the
opposite edge, disagree with the coordinate-by-coordinate count.

Some consequences, all covered in `tests/test_small_grids.py`:

- A lone live cell on a 1×1 torus has 8 live neighbors, as every cell in an
  all-live plane would. It dies under Conway's Life, and survives forever
  under Day & Night, whose survival set includes 8.
- On a 1×3 torus, one live cell fills the row in one generation: its
  neighbors see it 3 times, and it sees itself twice. The full row then
  dies, because every cell has 8 live neighbors.
- The property test `test_small_torus_matches_its_tiling` runs 1×1 through
  3×3 grids under all four preset rules. For each, it checks against a 3×3
  tiling of the same grid, generation by generation.

With **dead edges** nothing wraps. Positions off the grid count as dead,
and every remaining neighbor is a distinct cell other than the cell itself.

### How do you ensure that generation updates are synchronous?

Every cell's next state must come from the previous generation. A
nested-loop version that writes into the grid while it is still reading
neighbors is a classic bug. The original project avoided it with a
`cells_to_update` list and a second pass.

Here the structure rules it out:

1. `neighbor_counts()` computes the counts for **every** cell into a new
   array before anything changes.
2. `rule.apply()` is a pure function. It returns a **new** array and never
   writes to its inputs.
3. `grid.set_cells()` replaces all states in one assignment.
4. `Grid.cells` is a **read-only** view, so a rule can't write into the
   grid by accident.

The tests prove this rather than assert it (`tests/test_engine.py`):

- The engine is compared generation by generation with a deliberately
  plain reference implementation that only reads from a frozen copy. This
  covers every preset rule and both boundaries.
- An in-place (wrong) implementation is shown to give a different answer
  for the blinker, so the comparison can actually catch the bug.
- A spy rule records the arrays it receives and checks that the grid
  hasn't changed while the rule is deciding.

### What would need to change to support significantly larger grids?

Measured on this engine (below), one generation of a 2048×2048 grid
(4 million cells) takes about 20 ms. So the engine scales well into
millions of cells. What breaks first is everything around it:

| Area | Today | For much larger grids |
|---|---|---|
| Display | Every cell drawn at a fixed pixel size, so the window is as big as the grid | A viewport with zoom and pan inside `GridWidget`. Draw only visible cells, scaling one image (already done) and dropping grid lines when zoomed out |
| Step rate | One step costs O(cells); `StepTimer` allows up to 10 steps per frame | A lower catch-up cap at large sizes, or run the simulation on a background thread so drawing stays smooth |
| Extra passes per step | `step()` also compares old and new grids (for auto-pause) and counts the population | Fold these into one pass, or compute them every *n* generations |
| Counting neighbors | Eight array additions | A single 2-D convolution (`scipy.signal`), Numba, or a GPU with CuPy (a drop-in for NumPy), as a new `CellGrid` |
| Memory | 1 byte per cell, plus temporaries | Bit-packing (8 cells per byte) and in-place buffers that swap each step |
| Sparse or unbounded worlds | Fixed rectangle | A `CellGrid` that stores only live cells (`tests/test_interfaces.py` has a small one), or Hashlife, which memoises repeated regions and can jump billions of generations for structured patterns |

Because each of these sits behind an interface (`CellGrid`, `StepTimer`,
`Widget`), none of them would change `Simulation.step()`, any
`AutomatonRule`, or the controller.

## Optional extension: nested loops versus NumPy

`scripts/benchmark.py` times one generation of Conway's Life (wrapping
edges, 35% density) three ways, after checking that all three produce
identical grids for 30 generations:

1. **Object cells:** a NumPy array of `Cell` objects updated with nested
   loops and a two-pass flip list, as in the original Pygame project.
2. **Nested loop:** lists of booleans read from the previous generation,
   with row references hoisted out of the inner loop.
3. **Vectorised:** this engine, `Simulation.step()`.

Results from a 4-core x86-64 cloud container with Python 3.13 (times per
generation, lower is better):

| Grid | Cells | Object cells | Nested loop | NumPy | NumPy vs nested loop |
|---:|---:|---:|---:|---:|---:|
| 32×32 | 1,024 | 926 µs | 204 µs | 52 µs | 4× |
| 64×64 | 4,096 | 3.8 ms | 649 µs | 54 µs | 12× |
| 128×128 | 16,384 | 15.7 ms | 2.7 ms | 105 µs | 25× |
| 256×256 | 65,536 | 61.4 ms | 10.3 ms | 275 µs | 38× |
| 512×512 | 262,144 | 313.5 ms | 44.9 ms | 985 µs | 46× |
| 1024×1024 | 1,048,576 | – | – | 4.9 ms | – |
| 2048×2048 | 4,194,304 | – | – | 20.2 ms | – |

What the numbers show:

- **Everything is O(n) in the number of cells.** The difference is the
  constant factor. The Python versions pay interpreter overhead for every
  cell and every neighbor (about 170 ns per cell for the plain loop, about
  1.2 µs per cell with objects). NumPy pays it once per array operation,
  and the per-cell work runs in compiled loops at about 5 ns per cell.
- **On tiny grids the gap is small,** because NumPy's fixed overhead of
  about 50 µs per call dominates. The advantage grows with size until
  memory bandwidth takes over.
- **Objects are about 6× slower than plain booleans** even with the same
  algorithm. That's the cost of an attribute lookup on a heap object for
  each of eight neighbors, which supports the storage decision above.
- **Profiling found a slow spot inside NumPy, too.** The first vectorised
  rule tested set membership with `np.isin` and took 6.5 ms per call at
  512×512. Replacing it with an 18-entry lookup table indexed by
  `alive * 9 + neighbors` made the whole step about 5× faster, from 4.9 ms
  to under 1 ms. Counting neighbors from one wrap-padded copy, rather than
  eight `np.roll` copies, also helped a little. "Vectorised" is not
  automatically fast: it still pays to measure.

At the default 48×64 grid, a step takes about 60 µs, which leaves almost the
whole 16 ms frame for drawing. The refactor into `StepTimer`,
`PopulationHistory` and the `CellGrid` interface did not change these
timings measurably.

Run it yourself with `python scripts/benchmark.py`.

## Testing

| File | What it covers |
|---|---|
| `tests/test_engine.py` | The engine behaviour table: empty grid, isolated cell, block, blinker, glider, wrapping and fixed boundaries, custom rules, synchronous updates, generation and population tracking |
| `tests/test_interfaces.py` | `CellGrid`: a set-based `SparseGrid` runs through the unchanged engine with identical results |
| `tests/test_small_grids.py` | 1×1 to 3×3 grids: exact counts by position, when a cell is its own neighbor, and a tiny torus evolving exactly like a tiling of itself |
| `tests/test_grid.py` | Coordinates, boundary resolution, neighbor sets, vectorised versus scalar counts, seeded randomness |
| `tests/test_rules.py` | Transition tables, B/S parsing and validation, Day & Night symmetry, vectorised versus scalar rule |
| `tests/test_simulation.py` | Known patterns (oscillator periods, Diehard dies at generation 130, Gosper gun, HighLife replicator), speed, auto-pause, history |
| `tests/test_timing.py` | `StepTimer` and `PopulationHistory` |
| `tests/test_patterns.py` | Pattern parsing and library lookup |
| `tests/test_controller.py` | Application commands without a display: placing and stamping patterns, rule catalogue and custom rules, boundaries |
| `tests/test_view.py` | The window on a hidden display: buttons, keyboard, slider, menus, custom rule entry, drawing cells, Esc behaviour |
| `tests/test_main.py` | Command-line options, the default launch, and clean errors for bad options |
