"""Tests for the grid module."""

from grid import (
    Pos, neighbors, is_in_line, direction_from, axial_distance,
    cells_between, has_line_of_sight, axial_to_screen, screen_to_axial,
    MapLayout, make_diamond_map,
)


def test_neighbors():
    n = neighbors((0, 0))
    assert set(n) == {(1, 0), (-1, 0), (0, 1), (0, -1)}

    n2 = neighbors((3, -2))
    assert set(n2) == {(4, -2), (2, -2), (3, -1), (3, -3)}


def test_is_in_line():
    assert is_in_line((0, 0), (3, 0))   # Same q... wait no, same r=0
    assert is_in_line((0, 0), (0, 5))   # Same q=0
    assert is_in_line((2, 3), (2, -1))  # Same q=2
    assert is_in_line((2, 3), (5, 3))   # Same r=3
    assert not is_in_line((1, 2), (3, 4))  # Neither same q nor r
    assert is_in_line((0, 0), (0, 0))   # Same cell


def test_direction_from():
    assert direction_from((0, 0), (3, 0)) == (1, 0)
    assert direction_from((0, 0), (-2, 0)) == (-1, 0)
    assert direction_from((0, 0), (0, 4)) == (0, 1)
    assert direction_from((0, 0), (0, -1)) == (0, -1)
    assert direction_from((1, 2), (3, 4)) is None  # Not in line
    assert direction_from((0, 0), (0, 0)) is None  # Same cell


def test_axial_distance():
    assert axial_distance((0, 0), (0, 0)) == 0
    assert axial_distance((0, 0), (1, 0)) == 1
    assert axial_distance((0, 0), (3, 2)) == 5
    assert axial_distance((-1, 2), (2, -3)) == 8


def test_cells_between():
    assert cells_between((0, 0), (3, 0)) == [(1, 0), (2, 0)]
    assert cells_between((0, 0), (0, 1)) == []  # Adjacent, nothing between
    assert cells_between((0, 0), (0, 4)) == [(0, 1), (0, 2), (0, 3)]
    assert cells_between((1, 2), (3, 4)) == []  # Not in line
    assert cells_between((0, 0), (0, 0)) == []  # Same cell


def test_line_of_sight():
    obstacles = frozenset([(1, 0)])
    assert not has_line_of_sight((0, 0), (2, 0), obstacles)  # Blocked
    assert has_line_of_sight((0, 0), (0, 3), obstacles)      # Different axis, clear
    assert has_line_of_sight((0, 0), (1, 0), obstacles)      # Target IS the obstacle cell (but between is empty)
    # Actually (1,0) is in obstacles, cells_between((0,0),(1,0)) is empty, so LOS is clear
    assert not has_line_of_sight((0, 0), (3, 0), frozenset([(2, 0)]))

    no_obs: frozenset[Pos] = frozenset()
    assert has_line_of_sight((0, 0), (5, 0), no_obs)
    assert not has_line_of_sight((0, 0), (1, 1), no_obs)  # Not in line


def test_screen_conversion_roundtrip():
    ox, oy = 640.0, 400.0
    for q in range(-5, 6):
        for r in range(-5, 6):
            sx, sy = axial_to_screen((q, r), ox, oy)
            rq, rr = screen_to_axial(sx, sy, ox, oy)
            assert (rq, rr) == (q, r), f"Roundtrip failed for ({q},{r}): got ({rq},{rr})"


def test_diamond_map():
    m = make_diamond_map(2)
    assert (0, 0) in m.valid_cells
    assert (2, 0) in m.valid_cells
    assert (0, 2) in m.valid_cells
    assert (1, 1) in m.valid_cells
    assert (2, 1) not in m.valid_cells  # abs(2)+abs(1) = 3 > 2
    assert len(m.valid_cells) == 13  # Diamond radius 2: 1+2+3+2+1 * but 2D: 13 cells


def test_map_cells_in_line():
    m = make_diamond_map(2)
    inline = m.cells_in_line_with((0, 0))
    # Same q=0: (0,-2),(0,-1),(0,1),(0,2) and same r=0: (-2,0),(-1,0),(1,0),(2,0)
    expected = {(0, -2), (0, -1), (0, 1), (0, 2), (-2, 0), (-1, 0), (1, 0), (2, 0)}
    assert set(inline) == expected


def test_map_is_valid():
    cells = {(0, 0), (1, 0), (0, 1)}
    obs = {(2, 0)}
    voids = {(3, 0)}
    m = MapLayout(cells, obs, voids)
    assert m.is_valid((0, 0))
    assert m.is_valid((1, 0))
    assert not m.is_valid((2, 0))  # Obstacle
    assert not m.is_valid((3, 0))  # Void
    assert not m.is_valid((5, 5))  # Not in any set


def test_void_does_not_block_los():
    """Void cells should NOT block line of sight."""
    cells = {(0, 0), (3, 0)}
    voids = {(1, 0), (2, 0)}  # Voids between, not obstacles
    m = MapLayout(cells, obstacles=set(), voids=voids)
    assert has_line_of_sight((0, 0), (3, 0), m.obstacles)  # LOS clear


def test_obstacle_blocks_los():
    """Obstacles SHOULD block line of sight."""
    cells = {(0, 0), (3, 0)}
    obs = {(1, 0)}
    m = MapLayout(cells, obs)
    assert not has_line_of_sight((0, 0), (3, 0), m.obstacles)


def test_all_cells_includes_everything():
    cells = {(0, 0), (1, 0)}
    obs = {(2, 0)}
    voids = {(3, 0)}
    m = MapLayout(cells, obs, voids)
    assert m.all_cells == {(0, 0), (1, 0), (2, 0), (3, 0)}
