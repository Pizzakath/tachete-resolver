"""Dofus isometric grid model with axial coordinates.

Coordinate system:
- (q, r) axial coordinates
- 'In line' means same q OR same r
- 4 cardinal directions: (+1,0), (-1,0), (0,+1), (0,-1)
- Screen conversion: isometric diamond projection
"""

from __future__ import annotations

from typing import Optional

from constants import TILE_HALF_W, TILE_HALF_H

# Type alias
Pos = tuple[int, int]

# 4 cardinal directions on the isometric grid
DIRECTIONS: list[Pos] = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def neighbors(pos: Pos) -> list[Pos]:
    """Return the 4 cardinal neighbors of a cell."""
    q, r = pos
    return [(q + dq, r + dr) for dq, dr in DIRECTIONS]


def is_in_line(a: Pos, b: Pos) -> bool:
    """Check if two cells share the same q or r axis (are 'in line')."""
    return a[0] == b[0] or a[1] == b[1]


def direction_from(origin: Pos, target: Pos) -> Optional[Pos]:
    """Unit direction vector from origin toward target along their shared axis.

    Returns None if not in line.
    """
    dq = target[0] - origin[0]
    dr = target[1] - origin[1]
    if dq == 0 and dr == 0:
        return None
    if dq == 0:
        return (0, 1 if dr > 0 else -1)
    if dr == 0:
        return (1 if dq > 0 else -1, 0)
    return None  # Not in line


def axial_distance(a: Pos, b: Pos) -> int:
    """Manhattan distance on the axial grid (minimum moves to reach b from a)."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def cells_between(a: Pos, b: Pos) -> list[Pos]:
    """All cells strictly between a and b along their shared axis.

    Returns empty list if not in line or adjacent.
    """
    d = direction_from(a, b)
    if d is None:
        return []
    result = []
    q, r = a[0] + d[0], a[1] + d[1]
    while (q, r) != b:
        result.append((q, r))
        q += d[0]
        r += d[1]
    return result


def has_line_of_sight(origin: Pos, target: Pos, obstacles: frozenset[Pos]) -> bool:
    """Check if origin can see target along their shared axis (no obstacle between)."""
    if not is_in_line(origin, target):
        return False
    return all(c not in obstacles for c in cells_between(origin, target))


# --- Screen conversion ---

def axial_to_screen(pos: Pos, origin_x: float, origin_y: float) -> tuple[float, float]:
    """Convert axial (q, r) to screen (x, y) coordinates."""
    q, r = pos
    sx = origin_x + (q - r) * TILE_HALF_W
    sy = origin_y + (q + r) * TILE_HALF_H
    return (sx, sy)


def screen_to_axial(sx: float, sy: float, origin_x: float, origin_y: float) -> Pos:
    """Convert screen (x, y) to the nearest axial (q, r) cell."""
    rx = (sx - origin_x) / TILE_HALF_W
    ry = (sy - origin_y) / TILE_HALF_H
    q_f = (rx + ry) / 2
    r_f = (ry - rx) / 2
    return (round(q_f), round(r_f))


# --- Map layout ---

class MapLayout:
    """Defines the combat map with three cell types:

    - walkable (valid_cells): entities can stand here, souffles can be placed
    - obstacles: block line of sight AND movement (raised blocks)
    - voids: non-walkable but do NOT block line of sight (dark/empty cells)

    Pre-computes lookup tables for fast cascade resolution.
    """

    def __init__(self, valid_cells: set[Pos],
                 obstacles: set[Pos] | None = None,
                 voids: set[Pos] | None = None):
        self.valid_cells: frozenset[Pos] = frozenset(valid_cells)
        self.obstacles: frozenset[Pos] = frozenset(obstacles) if obstacles else frozenset()
        self.voids: frozenset[Pos] = frozenset(voids) if voids else frozenset()
        # All renderable cells
        self.all_cells: frozenset[Pos] = self.valid_cells | self.obstacles | self.voids

        # Pre-compute cells grouped by q and r for fast cascade lookups
        self._cells_on_q: dict[int, list[Pos]] = {}
        self._cells_on_r: dict[int, list[Pos]] = {}
        for pos in self.valid_cells:
            q, r = pos
            self._cells_on_q.setdefault(q, []).append(pos)
            self._cells_on_r.setdefault(r, []).append(pos)

    def cells_in_line_with(self, pos: Pos) -> list[Pos]:
        """All valid cells sharing q or r with pos (excluding pos itself)."""
        q, r = pos
        result = []
        for c in self._cells_on_q.get(q, []):
            if c != pos:
                result.append(c)
        for c in self._cells_on_r.get(r, []):
            if c != pos:
                result.append(c)
        return result

    def is_valid(self, pos: Pos) -> bool:
        """Check if a position is a walkable cell (not obstacle, not void)."""
        return pos in self.valid_cells

    def q_range(self) -> tuple[int, int]:
        qs = [p[0] for p in self.all_cells]
        return (min(qs), max(qs))

    def r_range(self) -> tuple[int, int]:
        rs = [p[1] for p in self.all_cells]
        return (min(rs), max(rs))


def make_diamond_map(radius: int) -> MapLayout:
    """Create a diamond-shaped map with given radius (no obstacles)."""
    cells = set()
    for q in range(-radius, radius + 1):
        for r in range(-radius, radius + 1):
            if abs(q) + abs(r) <= radius:
                cells.add((q, r))
    return MapLayout(cells)


def _parse_map_string(map_str: str) -> tuple[set[Pos], set[Pos], set[Pos]]:
    """Parse a visual map definition string into cell sets.

    Format: each line is a depth row. Characters at their raw string position
    determine the horizontal coordinate. Only '.', '#', 'X' are meaningful.
    Spaces are ignored (off-map).

    Coordinate mapping:
    - depth (d) = line index = q + r
    - col (c) = character position in string = q - r
    - q = (d + c) / 2,  r = (d - c) / 2
    - Only valid when (d + c) is even
    """
    walkable = set()
    obstacles = set()
    voids = set()

    lines = map_str.strip('\n').split('\n')

    for depth, line in enumerate(lines):
        for col, ch in enumerate(line):
            if ch not in '.#X':
                continue
            if (depth + col) % 2 != 0:
                continue  # Invalid parity, skip
            q = (depth + col) // 2
            r = (depth - col) // 2
            pos = (q, r)
            if ch == '.':
                walkable.add(pos)
            elif ch == '#':
                obstacles.add(pos)
            elif ch == 'X':
                voids.add(pos)

    return walkable, obstacles, voids


def make_default_combat_map() -> MapLayout:
    """Create the combat map for the Dofus Tacheté fight.

    Parsed from the exact 18×20 matrix provided by the user:
      o = obstacle (blocks LOS + movement)
      x = void (non-walkable, does NOT block LOS)
      a = walkable cell
    """
    _MAP_MATRIX = [
        "xxxxxxxxxxaaaxxxxxxx",  # r=0
        "xaaxxxxxxoaaaaaoxxxx",  # r=1
        "xaaaxxxxxoaaaaaoxxxx",  # r=2
        "xaaaaaaaaaaaaaaaxxxx",  # r=3
        "xaaaaaaaaaaaaaaaxxxx",  # r=4
        "xaaaaaaaaaaaaaaaaaoo",  # r=5
        "oaaaaaaaaxxxaaaaaaaa",  # r=6
        "oaaaaaaaaaaaaaaaaaaa",  # r=7
        "aaaaaaaaaaaaaaaaaxxx",  # r=8
        "aaaaaaaaaaaaaaaaaaaa",  # r=9
        "aaaaaoooxaaaaaaaaaaa",  # r=10
        "xaaaaoooaaaaaooxaaaa",  # r=11
        "xooaaooaaaaaaooaaaxx",  # r=12
        "xxxaaaaaaaaaaaaaaaxx",  # r=13
        "xxxaaaaaaaaaaaaaaxxx",  # r=14
        "xxxxxaaaaxaaaaaaxxxx",  # r=15
        "xxxxxaaaaoaaaaxxxxxx",  # r=16
        "xxxxxxxxooaaaaxxxxxx",  # r=17
    ]

    walkable: set[Pos] = set()
    obstacles: set[Pos] = set()
    voids: set[Pos] = set()

    for r, row in enumerate(_MAP_MATRIX):
        for q, ch in enumerate(row):
            pos = (q, r)
            if ch == 'a':
                walkable.add(pos)
            elif ch == 'o':
                obstacles.add(pos)
            elif ch == 'x':
                voids.add(pos)

    return MapLayout(walkable, obstacles, voids)
