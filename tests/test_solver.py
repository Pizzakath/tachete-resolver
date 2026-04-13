"""Tests for the puzzle solver."""

from state import GameState, Color, make_souffle
from grid import make_diamond_map
from solver import Solver


def _make_map():
    return make_diamond_map(4)


def _state_with(souffles_data, player_pos=(0, 0)):
    souffles = frozenset(make_souffle(pos, color) for pos, color in souffles_data)
    return GameState(souffles=souffles, player_pos=player_pos)


class TestSolverSmall:
    def test_already_solved(self):
        """All same color: solution is empty."""
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((2, 0), Color.BLACK),
        ])
        solver = Solver(_make_map())
        result = solver.solve(state)
        assert result.solved
        assert result.actions == []

    def test_two_souffles_one_vp(self):
        """1 black + 1 white on same line: one VP can solve it."""
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((3, 0), Color.WHITE),
        ])
        solver = Solver(_make_map())
        result = solver.solve(state)
        assert result.solved
        assert len(result.actions) >= 1  # At least one VP needed

    def test_simple_3_souffles(self):
        """3 souffles: should find a solution quickly."""
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((3, 0), Color.BLACK),
            ((0, 1), Color.WHITE),
        ])
        solver = Solver(_make_map())
        result = solver.solve(state, max_nodes=10000)
        assert result.solved
        assert result.actions is not None
        assert len(result.actions) <= 10  # Should be short

    def test_four_souffles_mixed(self):
        """4 souffles 2B/2W: solver should find solution."""
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((-1, 0), Color.BLACK),
            ((0, 1), Color.WHITE),
            ((0, -1), Color.WHITE),
        ])
        solver = Solver(_make_map())
        result = solver.solve(state, max_nodes=50000)
        assert result.solved

    def test_cancel(self):
        """Solver can be cancelled."""
        state = _state_with([
            ((i, 0), Color.BLACK if i % 2 == 0 else Color.WHITE)
            for i in range(-3, 4) if i != 0
        ])
        solver = Solver(_make_map())
        solver.cancel()  # Cancel immediately
        result = solver.solve(state, max_nodes=1)
        # With max_nodes=1 and pre-cancelled, should not explore much
        assert result.nodes_explored <= 1
