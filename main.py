"""Fastest maze shortest-path solver.

Hybrid strategy, chosen per maze:
- Wall-free maze: the answer is the Manhattan distance.
- Large maze with a moderate Manhattan distance: bit-parallel BFS.
  The whole grid is one Python int (one bit per cell, the newline at
  each row's end acting as a wall column so shifts never wrap), and
  each BFS level is a handful of big-int shifts/ors/ands done in C.
  If the frontier discovers too few cells per level (long corridors,
  perfect mazes), the bit search is abandoned for the cell search.
- Otherwise (small mazes, very long thin grids, abandoned bit
  searches): bidirectional BFS, a level at a time from both ends,
  always expanding the smaller frontier, over a flat list grid whose
  newline bytes and padding act as walls.

Reads the only file in MAKEFUN_INPUT_DIR (fallback /input) and writes
one answer line per maze to the matching .out file in
MAKEFUN_OUTPUT_DIR (fallback /output).
"""

import os

# Byte translation for the bit grid: '.', 'S', 'E' -> '1', else '0'.
_BITS = bytes(49 if i in (46, 69, 83) else 48 for i in range(256))


def _cell_bfs(chunk, width, start, exit_):
    """Bidirectional level BFS over a flat list grid.

    Cell values: open cells keep their byte ('.'=46, 'S'=83, 'E'=69,
    all > 40); walls '#'=35, newlines 10 and the zero padding are
    <= 40; visited cells are overwritten with the side's mark (1 from
    S, 2 from E).  The stride is width = columns + 1, so the newline
    byte at each row's end blocks left/right wrap, and the padding
    blocks moves off the top and bottom rows.
    """
    grid = [0] * width
    grid += chunk
    grid += [0] * (width + 1)
    start += width
    exit_ += width
    grid[start] = 1
    grid[exit_] = 2
    front_a = [start]
    front_b = [exit_]
    dist_a = dist_b = 0
    while front_a and front_b:
        if len(front_a) <= len(front_b):
            front, mark, other = front_a, 1, 2
            dist_a += 1
        else:
            front, mark, other = front_b, 2, 1
            dist_b += 1
        nxt = []
        append = nxt.append
        for pos in front:
            q = pos - 1
            v = grid[q]
            if v > 40:
                grid[q] = mark
                append(q)
            elif v == other:
                return dist_a + dist_b
            q = pos + 1
            v = grid[q]
            if v > 40:
                grid[q] = mark
                append(q)
            elif v == other:
                return dist_a + dist_b
            q = pos - width
            v = grid[q]
            if v > 40:
                grid[q] = mark
                append(q)
            elif v == other:
                return dist_a + dist_b
            q = pos + width
            v = grid[q]
            if v > 40:
                grid[q] = mark
                append(q)
            elif v == other:
                return dist_a + dist_b
        if mark == 1:
            front_a = nxt
        else:
            front_b = nxt
    return -1


def _box_walls(chunk, width, rows, cols, pos):
    """Walls in the 33x33 box around pos (clipped to the grid)."""
    row, col = divmod(pos, width)
    col_lo = max(0, col - 16)
    col_hi = min(cols, col + 17)
    total = 0
    for r in range(max(0, row - 16), min(rows, row + 17)):
        total += chunk[r * width + col_lo:r * width + col_hi].count(35)
    return total


def _bit_bfs(chunk, width, rows, cols, start, exit_, manhattan, cells):
    """Bit-parallel BFS.  Returns the distance, -1, or None if the
    frontier is discovering cells too slowly for big-int levels to
    pay off (the caller then falls back to the cell search).

    The search starts from whichever of S/E sits in the more walled
    neighbourhood, so a side shut in a small room is exhausted in a
    few levels instead of the whole grid being swept from the other
    side.  The distance is symmetric, so swapping is safe.
    """
    open_mask = int(chunk.translate(_BITS), 2)
    open_cells = open_mask.bit_count()
    if open_cells == cells:
        return manhattan  # no walls at all
    if open_cells * 20 < cells * 11:
        return None  # wall-dense (perfect mazes etc.): cell search wins
    if _box_walls(chunk, width, rows, cols, exit_) \
            > _box_walls(chunk, width, rows, cols, start):
        start, exit_ = exit_, start
    length = len(chunk)
    frontier = 1 << (length - 1 - start)
    exit_bit = 1 << (length - 1 - exit_)
    free = open_mask ^ frontier
    # Minimum discoveries per level for bit levels to beat cell BFS:
    # a level costs O(cells) C work, a discovered cell saves O(1)
    # Python work in the fallback.  The first window is judged at a
    # third of the rate because the frontier is still growing then;
    # corridors and perfect mazes discover ~1-3 cells per level and
    # are abandoned there, open/rooms/lattice grids discover tens
    # rising to hundreds.
    min_rate = cells // 8000 + 4
    prev_free = open_cells - 1
    dist = 0
    while frontier:
        frontier = ((frontier << 1) | (frontier >> 1)
                    | (frontier << width) | (frontier >> width)) & free
        dist += 1
        # Any S-E path has Manhattan's parity and at least its length.
        if dist >= manhattan and (dist - manhattan) & 1 == 0 \
                and frontier & exit_bit:
            return dist
        free ^= frontier
        if dist & 63 == 0:
            free_count = free.bit_count()
            rate = min_rate // 3 if dist == 64 else min_rate
            # The rate test is skipped in the endgame (frontier
            # shrinking into the far corner, most cells discovered):
            # finishing the bit search is cheaper than restarting.
            if free_count * 4 > open_cells \
                    and prev_free - free_count < 64 * rate \
                    or dist * cells > 900_000_000:
                return None
            prev_free = free_count
    return -1


def solve(chunk):
    """Shortest S->E moves in one maze (bytes, rows joined by LF)."""
    nl = chunk.find(b"\n")
    cols = nl if nl >= 0 else len(chunk)
    width = cols + 1
    start = chunk.find(b"S")
    exit_ = chunk.find(b"E")
    s_row, s_col = divmod(start, width)
    e_row, e_col = divmod(exit_, width)
    manhattan = abs(s_row - e_row) + abs(s_col - e_col)
    rows = (len(chunk) + 1) // width
    cells = rows * cols
    if cells >= 2000 and manhattan <= 1500:
        answer = _bit_bfs(chunk, width, rows, cols, start, exit_,
                          manhattan, cells)
        if answer is not None:
            return answer
    elif cells >= 2000 and b"#" not in chunk[:16384] \
            and chunk.count(35) == 0:
        return manhattan  # wall-free long/thin grid
    return _cell_bfs(chunk, width, start, exit_)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = os.listdir(in_dir)
    name = next((n for n in names if n.endswith(".in")), names[0])
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    if data.endswith(b"\n"):
        data = data[:-1]
    answers = [str(solve(chunk)).encode() for chunk in data.split(b"\n\n")]
    out_name = (name[:-3] if name.endswith(".in") else name) + ".out"
    with open(os.path.join(out_dir, out_name), "wb") as fh:
        fh.write(b"\n".join(answers) + b"\n")


if __name__ == "__main__":
    main()
