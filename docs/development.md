# Development history and authorship

Cellular Automata Lab is by **Cai Nowicki**. It is the third iteration of
a Game of Life project. This note explains how it evolved, and how much of
the current code was produced with AI-assisted tooling.

## 1. The original Pygame project (October–December 2020)

[`CaiNowicki/Game_of_Life`](https://github.com/CaiNowicki/Game_of_Life)
was written by hand over 49 commits. It had:

- a `Grid` of `Cell` objects in a NumPy object array, with edges that
  wrapped around;
- a two-pass update (`cells_to_update`), so generations were already
  synchronous;
- a 25×25 Pygame window with image buttons for start, stop, next and reset,
  four speed settings, a randomize button, a rules screen and a tick sound;
- a Windows executable built with cx_Freeze.

Looking back, it had the limitations that shaped this version:

- **State was kept twice.** Live cells were stored as `Cell` objects and
  again as two lists of pixel coordinates, and the event loop copied
  between them every generation.
- **`time.sleep()` controlled speed,** which also froze input handling
  between generations.
- **Hard-coded geometry.** Grid size and every button position were
  hard-coded pixel ranges.
- **Rules lived in the engine.** Conway's rules were written directly into
  `update_grid`, so no other automaton was possible.
- **Help text and code disagreed.** The rules screen said a live cell
  dies with "more than 4" neighbors, while the code (correctly) used more
  than 3. With documentation separate from tested behaviour, that kind of
  drift goes unnoticed.

## 2. The Colab notebook experiments

`Game_of_Life_Simulation.ipynb` reused the same `Grid` and `Cell` classes
and tried two other ways of making the grid clickable in a notebook:

- a Plotly `FigureWidget` with click callbacks, whose handler was left
  unfinished;
- a Matplotlib `ginput` loop that toggled cells.

The conclusion was that interactive notebook rendering fought the problem,
so this version kept Pygame for the interface.

## 3. This repository (December 2026)

The author set the goals and structure:

- the objective (an extensible simulator demonstrating object-oriented
  design, separation of concerns, discrete mathematics and emergent
  behaviour);
- a seven-step plan with a prioritised feature list, the target directory
  layout, the class responsibilities (`Grid`, `AutomatonRule`,
  `LifeLikeRule`, `Simulation`, `PatternLibrary`, `PygameView`), the engine
  test table, the interface layout, and the design questions the
  documentation had to answer;
- the question of whether cells needed to be objects at all;
- explicit review rounds: a bug check and an object-oriented design pass,
  and later CI, the semantics of very small grids, and this note.

### How AI-assisted tooling contributed

The code, tests, documentation and scripts in this repository were written
by **Claude Code**, Anthropic's AI coding agent. It worked in a cloud
session, following that plan step by step and acting on each review
request. Its contributions included:

- **Implementation:** the `automata` model, the Pygame interface, the
  command-line launcher, and all of the tests.
- **Refactoring:** the design pass split a 635-line view into a
  display-independent `LabController`, a `Widget` interface, `Layout` and
  `Painter`. It also introduced the `CellGrid` interface, `StepTimer` and
  `PopulationHistory`, and moved boundary behaviour into `Boundary`. See
  "Interfaces and coupling" in [architecture.md](architecture.md).
- **Bug finding:** it reproduced each suspected bug before fixing it, then
  added a regression test. That review found five bugs in the interface
  and launcher.
- **Measurement:** it wrote the benchmark and profiled the vectorised
  engine. That found `np.isin` was the bottleneck, and a lookup table made
  each step about 5× faster.
- **Verification beyond unit tests:** it drove the real window on a hidden
  display to take screenshots, recorded `docs/demo.gif` with a script,
  rendered the UML diagram to check it displays, installed from a fresh
  clone, and ran the suite on Python 3.9 and 3.13.

The AI also made mistakes, and the tests caught them. Two examples: an
early test expected 6 cells after one Seeds generation of a blinker (the
correct answer is 4), and a small-grid test predicted the wrong neighbor
count on a 1×2 torus. In both cases the engine was right, and checking the
arithmetic showed the expectation was wrong. This is part of why the test
suite leans on independent checks — a plain reference implementation,
known long-run pattern behaviour, and the torus tiling property — rather
than only on expected values written by the same author as the code.

### How the work was reviewed and merged

Each stage reached `main` through a pull request, merged at the author's
direction:

- [#1](https://github.com/CaiNowicki/cellular-automata-lab/pull/1):
  initial architecture and features
- [#2](https://github.com/CaiNowicki/cellular-automata-lab/pull/2): engine
  tests, the new interface, design documentation and the design-pass
  refactor
- A third round: continuous integration, defined behaviour for very small
  grids, and this note

The GitHub Actions workflow (`.github/workflows/tests.yml`) runs the full
suite on every push and pull request, on Python 3.9 to 3.13, with Windows
and macOS on one version.

## What carried over

| From the 2020 project | In this version |
|---|---|
| Wrapping edges via index arithmetic | `Boundary.WRAP`, plus a dead-edge option |
| Two-pass update to stay synchronous | Whole-array update; synchronous by construction, and tested against a reference |
| `Grid` and `Cell` classes | `Grid` kept; `Cell` replaced by a boolean array (the reasons are in [architecture.md](architecture.md)) |
| Start, stop, next, reset, speed, random buttons | Same controls, plus patterns, rules, edges and keyboard shortcuts |
| Generation and live-cell counters | Same, plus a population graph |
| Rules screen | Rule shown in the header; rules explained in the README |
