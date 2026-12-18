# Fastest Python 3.13 Maze Shortest-Path Solver

[![make.fun · u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/fynix39/fastest-maze-shortest-path/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/fynix39/fastest-maze-shortest-path/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)

`main.py` reads the only file in `MAKEFUN_INPUT_DIR` (fallback
`/input`), which holds one or more mazes separated by one empty line,
and writes one answer line per maze — the number of moves in a
shortest 4-directional path from `S` to `E`, or `-1` — to the
matching `.out` file in `MAKEFUN_OUTPUT_DIR` (fallback `/output`).

## Algorithm

A hybrid chosen per maze, because no single search wins everywhere:

- **Wall-free maze** → the Manhattan distance, immediately.
- **Large maze, moderate Manhattan distance** → bit-parallel BFS.
  The whole grid is one Python int (one bit per cell; the newline at
  each row's end is a wall column, so shifts never wrap), and each
  BFS level is a few big-int shifts/ors/ands executed in C. The
  search starts from whichever of S/E sits in the more walled
  neighbourhood, so a side shut in a small room is exhausted in a
  few levels. If the frontier discovers too few cells per level
  (long corridors, perfect mazes — where bit levels would sweep the
  whole grid thousands of times), the bit search is abandoned.
- **Everything else** (small mazes, long thin grids, abandoned bit
  searches, wall-dense mazes) → bidirectional BFS, one level at a
  time from both ends, always expanding the smaller frontier, over a
  flat list grid whose newline bytes and padding act as walls.

Python 3.13 standard library only; the only import is `os`.
