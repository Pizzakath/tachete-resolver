"""Tests for spell resolution mechanics."""

import pytest
from state import GameState, Color, make_souffle
from actions import CastVP, CastReciprocite, Move, EndTurn
from resolution import apply_action, InvalidAction, legal_actions
from grid import MapLayout, make_diamond_map


def _make_map() -> MapLayout:
    """Simple 5x5 diamond map with no obstacles."""
    return make_diamond_map(4)


def _state_with(souffles_data: list[tuple[tuple[int, int], Color]],
                player_pos=(0, 0), **kwargs) -> GameState:
    """Helper to create a GameState from a list of (pos, color) tuples."""
    souffles = frozenset(make_souffle(pos, color) for pos, color in souffles_data)
    return GameState(souffles=souffles, player_pos=player_pos, **kwargs)


# ===== VP Basic Tests =====

class TestVPBasic:
    def test_toggle_target_color_black_to_white(self):
        """VP on a black souffle should toggle it to white."""
        state = _state_with([((1, 0), Color.BLACK)])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        s = new.souffle_at((2, 0))  # Pushed 1 cell away
        assert s is not None
        assert s[2] == Color.WHITE

    def test_toggle_target_color_white_to_black(self):
        """VP on a white souffle should toggle it to black."""
        # Player at (2, 0), target at (1, 0) -> pull toward player -> arrives at (2, 0)?
        # No, player is at (2, 0), target at (1, 0). Direction is (-1, 0).
        # White -> pull toward player -> target moves +direction = (1+1, 0) = (2, 0)
        # But (2,0) is occupied by player! So blocked.
        # Let me use player at (0, 0), target at (2, 0).
        state = _state_with([((2, 0), Color.WHITE)], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(2, 0)), m)
        # White pull: direction from player to target is (1, 0), pull = -(1,0) = arrival (1, 0)
        s = new.souffle_at((1, 0))
        assert s is not None
        assert s[2] == Color.BLACK

    def test_black_pushed_away(self):
        """Black souffle should be pushed 1 cell away from player."""
        state = _state_with([((1, 0), Color.BLACK)], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        assert new.souffle_at((1, 0)) is None  # Moved away
        assert new.souffle_at((2, 0)) is not None  # Pushed to (2,0)

    def test_white_pulled_toward(self):
        """White souffle should be pulled 1 cell toward player."""
        state = _state_with([((3, 0), Color.WHITE)], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(3, 0)), m)
        assert new.souffle_at((3, 0)) is None
        assert new.souffle_at((2, 0)) is not None  # Pulled to (2,0)


class TestVPCascade:
    def test_cascade_toggles_in_line(self):
        """Souffles in line with arrival cell should be toggled."""
        # Player at (0,0), target black at (1,0) -> pushed to (2,0)
        # Another souffle at (3,0) shares q-line with arrival (2,0) -> toggled
        state = _state_with([
            ((1, 0), Color.BLACK),   # Target: pushed to (2,0), becomes white
            ((3, 0), Color.WHITE),   # In line (same r=0): toggled to black
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        arrival_souffle = new.souffle_at((2, 0))
        assert arrival_souffle is not None
        assert arrival_souffle[2] == Color.WHITE  # Was black, toggled

        cascaded = new.souffle_at((3, 0))
        assert cascaded is not None
        assert cascaded[2] == Color.BLACK  # Was white, toggled by cascade

    def test_cascade_on_both_axes(self):
        """Cascade should affect souffles on same q AND same r."""
        # Player at (0,0), target black at (1,0) -> pushed to (2,0)
        # Souffle at (2, 3): same q=2 as arrival -> toggled
        # Souffle at (4, 0): same r=0 as arrival -> toggled
        # Note: no souffle between player and target to avoid LOS blocking
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((2, 3), Color.WHITE),  # same q as arrival (2,0)
            ((4, 0), Color.WHITE),  # same r as arrival (2,0)
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)

        target_s = new.souffle_at((2, 0))
        assert target_s is not None
        assert target_s[2] == Color.WHITE  # toggled

        q_cascade = new.souffle_at((2, 3))
        assert q_cascade is not None
        assert q_cascade[2] == Color.BLACK  # toggled by cascade

        r_cascade = new.souffle_at((4, 0))
        assert r_cascade is not None
        assert r_cascade[2] == Color.BLACK  # toggled by cascade

    def test_no_cascade_out_of_line(self):
        """Souffles not in line with arrival should NOT be toggled."""
        state = _state_with([
            ((1, 0), Color.BLACK),  # Pushed to (2,0)
            ((3, 1), Color.WHITE),  # NOT in line with (2,0): q=3!=2, r=1!=0
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        untouched = new.souffle_at((3, 1))
        assert untouched is not None
        assert untouched[2] == Color.WHITE  # Unchanged


class TestVPBlocked:
    def test_push_blocked_by_obstacle(self):
        """Push blocked by obstacle: souffle stays, still toggled."""
        cells = {(0, 0), (1, 0), (3, 0)}  # (2,0) is obstacle, not walkable
        obs = {(2, 0)}
        m = MapLayout(cells, obs)
        state = _state_with([((1, 0), Color.BLACK)])
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        # Push target: arrival would be (2,0) but that's an obstacle -> stays at (1,0)
        s = new.souffle_at((1, 0))
        assert s is not None
        assert s[2] == Color.WHITE  # Still toggled even if push blocked

    def test_push_blocked_by_another_souffle(self):
        """Push blocked by another souffle: target stays in place."""
        state = _state_with([
            ((1, 0), Color.BLACK),  # Target
            ((2, 0), Color.WHITE),  # Blocks push
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        # Target stays at (1,0), toggled to white
        s = new.souffle_at((1, 0))
        assert s is not None
        assert s[2] == Color.WHITE
        # The blocking souffle at (2,0) is in line with (1,0) -> cascade toggles it
        blocker = new.souffle_at((2, 0))
        assert blocker is not None
        assert blocker[2] == Color.BLACK  # Toggled by cascade


class TestVPResources:
    def test_pa_deducted(self):
        state = _state_with([((1, 0), Color.BLACK)])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        assert new.pa == state.pa - 1

    def test_hp_deducted(self):
        state = _state_with([((1, 0), Color.BLACK)])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        assert new.hp == state.hp - 1

    def test_vp_uses_incremented(self):
        state = _state_with([((1, 0), Color.BLACK)])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        assert new.vp_uses == 1

    def test_not_in_line_raises(self):
        state = _state_with([((1, 1), Color.BLACK)])
        m = _make_map()
        with pytest.raises(InvalidAction):
            apply_action(state, CastVP(target_pos=(1, 1)), m)


# ===== Réciprocité Tests =====

class TestReciprocite:
    def test_swap_positions(self):
        """Player and target swap positions."""
        state = _state_with([((3, 0), Color.BLACK)], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastReciprocite(target_pos=(3, 0)), m)
        assert new.player_pos == (3, 0)
        s = new.souffle_at((0, 0))
        assert s is not None

    def test_target_toggled(self):
        state = _state_with([((3, 0), Color.BLACK)], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastReciprocite(target_pos=(3, 0)), m)
        s = new.souffle_at((0, 0))
        assert s[2] == Color.WHITE  # Was black, toggled

    def test_cascade_from_player_old_pos(self):
        """Cascade toggles souffles in line with the target's new position
        (player's old position)."""
        state = _state_with([
            ((3, 0), Color.BLACK),   # Target: swaps to (0,0), toggled to white
            ((0, 2), Color.WHITE),   # Same q=0 as player's old pos -> toggled
        ], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, CastReciprocite(target_pos=(3, 0)), m)
        cascaded = new.souffle_at((0, 2))
        assert cascaded is not None
        assert cascaded[2] == Color.BLACK  # Was white, toggled

    def test_out_of_range_raises(self):
        state = _state_with([((1, 0), Color.BLACK)])  # Distance 1 < min 2
        m = _make_map()
        with pytest.raises(InvalidAction):
            apply_action(state, CastReciprocite(target_pos=(1, 0)), m)


# ===== Movement Tests =====

class TestMove:
    def test_move_basic(self):
        state = _state_with([], player_pos=(0, 0))
        m = _make_map()
        new = apply_action(state, Move(target=(1, 0)), m)
        assert new.player_pos == (1, 0)
        assert new.pm == 0

    def test_move_blocked_by_souffle(self):
        state = _state_with([((1, 0), Color.BLACK)])
        m = _make_map()
        with pytest.raises(InvalidAction):
            apply_action(state, Move(target=(1, 0)), m)


# ===== End Turn Tests =====

class TestEndTurn:
    def test_end_turn_resets_resources(self):
        state = _state_with([], pa=3, pm=0, hp=50, turn=1, vp_uses=7)
        m = _make_map()
        new = apply_action(state, EndTurn(), m)
        assert new.pa == 10
        assert new.pm == 1
        assert new.hp == 49  # -1 for turn start
        assert new.turn == 2
        assert new.vp_uses == 0

    def test_cooldowns_decrement(self):
        state = _state_with([], reciprocite_cd=3)
        m = _make_map()
        new = apply_action(state, EndTurn(), m)
        assert new.reciprocite_cd == 2


# ===== Puzzle Scenario Tests =====

class TestPuzzleScenarios:
    def test_example2_from_guide(self):
        """Reproduce Example 2 from the guide: VP on black, push away,
        cascade only toggles the aligned black souffle, not the white one."""
        # Player at (0,0), 3 souffles:
        # - Black at (1,0) : target, pushed to (2,0), toggled white
        # - Black at (3,0) : same r=0 as arrival (2,0) -> toggled to white
        # - White at (0,1) : NOT in line with (2,0) -> unchanged
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((3, 0), Color.BLACK),
            ((0, 1), Color.WHITE),
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)

        # All should be white
        for s in new.souffles:
            assert s[2] == Color.WHITE, f"Souffle at ({s[0]},{s[1]}) is not white"

    def test_solve_simple_2_souffles(self):
        """Two black souffles on same line: one VP should solve it if no cascade issues."""
        # Player at (0,0), black at (1,0) and (3,0)
        # VP on (1,0): pushed to (2,0), becomes white. (3,0) same line: toggled to white.
        # Result: all white!
        state = _state_with([
            ((1, 0), Color.BLACK),
            ((3, 0), Color.BLACK),
        ])
        m = _make_map()
        new = apply_action(state, CastVP(target_pos=(1, 0)), m)
        assert new.is_solved()


# ===== Entity LOS Blocking Tests =====

class TestEntityLOSBlocking:
    def test_souffle_blocks_los(self):
        """A souffle between player and target should block line of sight."""
        # Player at (0,0), blocker at (1,0), target at (2,0)
        state = _state_with([
            ((1, 0), Color.BLACK),  # Blocker
            ((2, 0), Color.WHITE),  # Target — LOS blocked by (1,0)
        ])
        m = _make_map()
        with pytest.raises(InvalidAction, match="No line of sight"):
            apply_action(state, CastVP(target_pos=(2, 0)), m)

    def test_target_does_not_block_itself(self):
        """The target souffle should not block its own LOS."""
        state = _state_with([((2, 0), Color.BLACK)], player_pos=(0, 0))
        m = _make_map()
        # Should succeed — target at (2,0) is excluded from LOS blockers
        new = apply_action(state, CastVP(target_pos=(2, 0)), m)
        assert new.souffle_at((3, 0)) is not None  # Pushed

    def test_souffle_off_axis_does_not_block(self):
        """A souffle not on the shared axis should not block LOS."""
        state = _state_with([
            ((1, 1), Color.WHITE),  # Off axis — not between player and target
            ((3, 0), Color.BLACK),  # Target on same r=0 as player
        ], player_pos=(0, 0))
        m = _make_map()
        # Should succeed — (1,1) is not on the q=0 or r=0 line between player and target
        new = apply_action(state, CastVP(target_pos=(3, 0)), m)
        assert new.souffle_at((4, 0)) is not None  # Pushed

    def test_legal_actions_excludes_blocked_vp(self):
        """legal_actions should not include VP casts blocked by entity LOS."""
        from actions import CastVP as CVP
        state = _state_with([
            ((1, 0), Color.BLACK),  # Blocker
            ((2, 0), Color.WHITE),  # Blocked target
        ])
        m = _make_map()
        actions = legal_actions(state, m)
        vp_targets = [a.target_pos for a in actions if isinstance(a, CVP)]
        assert (2, 0) not in vp_targets  # Blocked by entity
        assert (1, 0) in vp_targets  # Direct LOS, should be available
