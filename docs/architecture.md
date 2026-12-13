# Architecture

Cellular Automata Lab is split into a **model** (`automata/`) that knows
nothing about graphics, and a **view** (`ui/`) that knows nothing about
automaton rules. `main.py` wires the two together.

```
             main.py  (parses options, builds the objects)
                │
      ┌─────────┴───────────┐
      ▼                     ▼
 ui/pygame_view.py     automata/
   PygameView ───────▶  Simulation ──▶ Grid
   (draws, reads        │              (cell states, neighbors,
    mouse/keyboard)     │               boundaries)
                        ├──▶ AutomatonRule ◀── LifeLikeRule
                        │    (state transitions)
   PatternLibrary ◀─────┘
   (starting configurations)
```

Dependencies point one way: `ui` imports `automata`, and `automata` never
imports `ui` or `pygame`. You can run, script and test the whole model
without opening a window, and a different front end could replace the Pygame
one without changing the engine.

## Responsibilities

| Class | Module | Responsibility |
|---|---|---|
| `Grid` | `automata/grid.py` | Stores cell states; finds neighbors; applies the boundary rule (`Boundary.WRAP` or `Boundary.DEAD`) |
| `AutomatonRule` | `automata/rules.py` | Abstract base: `next_state(alive, neighbors) -> bool` |
| `LifeLikeRule` | `automata/rules.py` | Birth and survival sets, parsed from B/S notation such as `B3/S23` |
| `Simulation` | `automata/simulation.py` | Advances generations; tracks generation count, population history, running/paused state and speed |
| `Pattern`, `PatternLibrary` | `automata/patterns.py` | Named starting configurations stored as cell offsets |
| `PygameView` | `ui/pygame_view.py` | Draws the grid and control panel; turns clicks and keys into `Simulation` calls |

## Design decisions

### Cells are array entries, not objects

The earlier prototypes (the Pygame project and the Colab notebook) gave
every cell its own `Cell` object, holding a `state`, a `color` and a
`clickable` flag, inside a NumPy array of `dtype=object`. This version
stores the whole grid as a single `numpy.ndarray` of `bool`.

That was a deliberate choice:

- **A cell has no behaviour of its own.** Its next state depends on its
  neighbors and the rule, both of which live outside it. An object that only
  wraps one boolean adds indirection and no encapsulation.
- **The rest of the old `Cell` belonged elsewhere.** `color` is a
  presentation concern and now lives in the view. `clickable` was UI state
  (whether input was accepted), which the view derives from whether the
  simulation is running.
- **Updates must be simultaneous.** Every cell's next state has to be
  computed from the *current* generation. With mutable cell objects that
  means a second pass or a "pending changes" list. The old code kept a
  `cells_to_update` list for this. With arrays, the next generation is a
  new array computed from the old one, so this kind of bug can't happen.
- **Speed.** Counting neighbors for the whole grid takes eight shifted
  array additions (`np.roll` for wrapped edges, a zero-padded slice for dead
  edges) instead of eight Python lookups per cell. A step on a 48×64 grid
  takes microseconds, which leaves the frame budget for drawing.

Objects are kept where they model something with real behaviour or
variation: the *rule* (several interchangeable implementations), the
*grid* (boundary policy and neighborhood logic), the *simulation* (its own
state machine) and the *view*. Object-oriented design is about putting
responsibilities in the right place. It does not require every conceptual
noun to be a class.

`Grid` still has scalar methods (`get`, `set`, `toggle`, `neighbors`,
`live_neighbor_count`) for clarity and for the UI. The tests check that the
vectorised `neighbor_counts()` agrees with the scalar
`live_neighbor_count()` for both boundary types.

### Rules are objects, so the engine has no rule logic in it

`Simulation.step()` does three things: count neighbors, ask the rule for the
next states, and store them. It contains no `== 3` or `in (2, 3)`
anywhere. Conway's Life, HighLife, Seeds and Day & Night are four
`LifeLikeRule` instances, and any B/S string the user types becomes a fifth
one at runtime.

`AutomatonRule.apply()` has a generic default that evaluates `next_state`
for every cell, so a new subclass only needs to write the one-cell rule.
`LifeLikeRule` overrides `apply` with a vectorised `np.isin` version. A
test checks that the fast and simple paths agree for every preset.

### Boundaries belong to the grid

Wrapping (toroidal) and dead (bounded) edges change only how a coordinate
maps onto storage and how neighbors are counted. Both of those are `Grid`
responsibilities, so the `Simulation` and the rules don't know which
boundary is in use. The boundary can be switched mid-run.

### Time belongs to the simulation, not the view

The original game loop called `time.sleep()` between generations, which
also froze input handling. Now the view calls
`Simulation.update(elapsed_seconds)` once per frame and keeps rendering at
60 fps. The simulation turns elapsed time into a number of generations at
its current speed (0.5–60 generations per second). It caps catch-up work
after a stall, and pauses itself when the grid dies out or becomes a still
life.

### Patterns are data

Each preset is a plaintext drawing (`.O.` / `..O` / `OOO`) converted into a
frozen set of offsets. Adding a pattern takes one entry and no code. Patterns
record the rule they're known for (for example, the Replicator needs
HighLife), and the UI shows a tip when you place one under a different rule.

## Testing

`tests/` exercises the model only, with no window:

- **Grid:** boundary resolution, neighbor sets, vectorised and scalar counts
  agree, randomisation is reproducible with a seeded generator.
- **Rules:** full transition tables, notation parsing and validation,
  Day & Night's inversion symmetry, a custom `AutomatonRule` subclass.
- **Simulation:** known behaviour of real patterns, used as integration
  tests. The block is still, the blinker, toad, beacon and pulsar have
  their periods, a glider moves one diagonal cell every four generations and
  laps a torus, Diehard vanishes at exactly generation 130, the Gosper gun
  grows, and the Replicator copies itself under HighLife. Also covers
  speed timing, auto-pause and population history.
- **Patterns:** parsing and library lookups.

Run them with `python -m pytest`.
