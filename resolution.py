"""Spell resolution: apply actions to game states.

This is the most critical module — correctness here determines
whether the solver finds valid solutions.
"""

from __future__ import annotations

from dataclasses import replace

from actions import Action, CastVP, CastReciprocite, Move, EndTurn
from constants import (
    VP_PA_COST, VP_HP_COST, VP_MAX_USES_PER_TURN,
    RECIPROCITE_PA_COST, RECIPROCITE_HP_COST, RECIPROCITE_MIN_RANGE,
    RECIPROCITE_MAX_RANGE, RECIPROCITE_COOLDOWN,
    INITIAL_PA, INITIAL_PM, TURN_START_HP_LOSS,
)
from grid import (
    Pos, MapLayout, is_in_line, direction_from, has_line_of_sight,
    axial_distance, neighbors,
)
from state import (
    GameState, Color, SouffleData, souffle_pos, souffle_color,
    make_souffle,
)


class InvalidAction(Exception):
    pass


def _los_blockers(state: GameState, map_layout: MapLayout,
                  exclude_pos: Pos | None = None) -> frozenset[Pos]:
    """Build the full set of positions that block line of sight.

    Includes map obstacles AND other souffles (entities block LOS in Dofus).
    Optionally excludes one position (the target being checked).
    """
    souffle_positions = frozenset(
        (s[0], s[1]) for s in state.souffles
        if exclude_pos is None or (s[0], s[1]) != exclude_pos
    )
    return map_layout.obstacles | souffle_positions


def apply_action(state: GameState, action: Action, map_layout: MapLayout) -> GameState:
    """Apply an action to a state and return the new state.

    Raises InvalidAction if the action is not legal.
    """
    match action:
        case CastVP(target_pos=target_pos):
            return _apply_vp(state, target_pos, map_layout)
        case CastReciprocite(target_pos=target_pos):
            return _apply_reciprocite(state, target_pos, map_layout)
        case Move(target=target):
            return _apply_move(state, target, map_layout)
        case EndTurn():
            return _apply_end_turn(state)
    raise InvalidAction(f"Unknown action type: {action}")


def _apply_vp(state: GameState, target_pos: Pos, map_layout: MapLayout) -> GameState:
    """Apply Vibration Paradoxale.

    1. Validate constraints
    2. Toggle target color
    3. Push (if was black) or pull (if was white) 1 cell
    4. Toggle all souffles in line with arrival cell
    5. Deduct resources
    """
    # --- Validation ---
    target = state.souffle_at(target_pos)
    if target is None:
        raise InvalidAction(f"No souffle at {target_pos}")
    if state.pa < VP_PA_COST:
        raise InvalidAction("Not enough PA")
    if state.hp < VP_HP_COST + 1:  # Need to survive
        raise InvalidAction("Not enough HP")
    if state.vp_uses >= VP_MAX_USES_PER_TURN:
        raise InvalidAction("Max VP uses this turn")
    if not is_in_line(state.player_pos, target_pos):
        raise InvalidAction("Target not in line with player")
    blockers = _los_blockers(state, map_layout, exclude_pos=target_pos)
    if not has_line_of_sight(state.player_pos, target_pos, blockers):
        raise InvalidAction("No line of sight")

    # --- Resolution ---
    original_color = souffle_color(target)
    new_color = original_color.toggled()

    # Compute arrival cell
    d = direction_from(state.player_pos, target_pos)
    if d is None:
        raise InvalidAction("Cannot determine direction")

    if original_color == Color.BLACK:
        # Push: away from player
        arrival = (target_pos[0] + d[0], target_pos[1] + d[1])
    else:
        # Pull: toward player
        arrival = (target_pos[0] - d[0], target_pos[1] - d[1])

    # Check if arrival is valid (walkable, not occupied by another entity)
    arrival_blocked = (
        not map_layout.is_valid(arrival)
        or arrival == state.player_pos
        or (state.souffle_at(arrival) is not None and arrival != target_pos)
    )
    if arrival_blocked:
        arrival = target_pos  # Stays in place

    # Build new souffles set
    new_souffles = set(state.souffles)

    # Remove old target, add with new color and position
    new_souffles.discard(target)
    moved_target = make_souffle(arrival, new_color)
    new_souffles.add(moved_target)

    # Cascade: toggle all OTHER souffles in line with arrival cell
    new_souffles = _apply_cascade(new_souffles, arrival, exclude=moved_target)

    return replace(
        state,
        souffles=frozenset(new_souffles),
        pa=state.pa - VP_PA_COST,
        hp=state.hp - VP_HP_COST,
        vp_uses=state.vp_uses + 1,
    )


def _apply_reciprocite(state: GameState, target_pos: Pos, map_layout: MapLayout) -> GameState:
    """Apply Réciprocité.

    1. Validate constraints
    2. Toggle target color
    3. Swap player and target positions
    4. Toggle all souffles in line with target's new position (player's old pos)
    5. Deduct resources
    """
    target = state.souffle_at(target_pos)
    if target is None:
        raise InvalidAction(f"No souffle at {target_pos}")
    if state.pa < RECIPROCITE_PA_COST:
        raise InvalidAction("Not enough PA")
    if state.hp < RECIPROCITE_HP_COST + 1:
        raise InvalidAction("Not enough HP")
    if state.reciprocite_cd > 0:
        raise InvalidAction("Réciprocité on cooldown")

    dist = axial_distance(state.player_pos, target_pos)
    if dist < RECIPROCITE_MIN_RANGE or dist > RECIPROCITE_MAX_RANGE:
        raise InvalidAction(f"Target out of range ({dist})")

    # --- Resolution ---
    new_color = souffle_color(target).toggled()
    old_player_pos = state.player_pos
    new_player_pos = target_pos  # Player goes to target's position

    # Target goes to player's old position with toggled color
    new_souffles = set(state.souffles)
    new_souffles.discard(target)
    swapped_target = make_souffle(old_player_pos, new_color)
    new_souffles.add(swapped_target)

    # Cascade: toggle all souffles in line with the target's NEW position
    # (which is the player's old position)
    new_souffles = _apply_cascade(new_souffles, old_player_pos, exclude=swapped_target)

    return replace(
        state,
        souffles=frozenset(new_souffles),
        player_pos=new_player_pos,
        pa=state.pa - RECIPROCITE_PA_COST,
        hp=state.hp - RECIPROCITE_HP_COST,
        reciprocite_cd=RECIPROCITE_COOLDOWN + 1,  # +1 because it decrements at end of turn
    )


def _apply_move(state: GameState, target: Pos, map_layout: MapLayout) -> GameState:
    """Move the player 1 cell."""
    if state.pm < 1:
        raise InvalidAction("Not enough PM")
    if target not in neighbors(state.player_pos):
        raise InvalidAction("Target not adjacent")
    if not map_layout.is_valid(target):
        raise InvalidAction("Target cell not walkable")
    if state.souffle_at(target) is not None:
        raise InvalidAction("Target cell occupied by a souffle")

    return replace(
        state,
        player_pos=target,
        pm=state.pm - 1,
    )


def _apply_end_turn(state: GameState) -> GameState:
    """End the current turn: reset resources, apply start-of-turn effects."""
    new_hp = state.hp - TURN_START_HP_LOSS
    new_cd = max(0, state.reciprocite_cd - 1)

    return replace(
        state,
        pa=INITIAL_PA,
        pm=INITIAL_PM,
        hp=new_hp,
        turn=state.turn + 1,
        vp_uses=0,
        reciprocite_cd=new_cd,
    )


def _apply_cascade(
    souffles: set[SouffleData], arrival: Pos, exclude: SouffleData
) -> set[SouffleData]:
    """Toggle color of all souffles sharing q or r with arrival (except exclude)."""
    to_toggle = []
    for s in souffles:
        if s == exclude:
            continue
        if s[0] == arrival[0] or s[1] == arrival[1]:
            to_toggle.append(s)

    for s in to_toggle:
        souffles.discard(s)
        toggled = make_souffle(souffle_pos(s), souffle_color(s).toggled())
        souffles.add(toggled)

    return souffles


# --- Legal action generation (for solver) ---

def legal_actions(state: GameState, map_layout: MapLayout) -> list[Action]:
    """Generate all legal actions from the current state."""
    actions: list[Action] = []

    # Movement
    if state.pm > 0:
        for n in neighbors(state.player_pos):
            if map_layout.is_valid(n) and state.souffle_at(n) is None:
                actions.append(Move(target=n))

    # Vibration Paradoxale
    if (state.pa >= VP_PA_COST
            and state.hp >= VP_HP_COST + 1
            and state.vp_uses < VP_MAX_USES_PER_TURN):
        for s in state.souffles:
            s_pos = souffle_pos(s)
            if is_in_line(state.player_pos, s_pos) and s_pos != state.player_pos:
                blockers = _los_blockers(state, map_layout, exclude_pos=s_pos)
                if has_line_of_sight(state.player_pos, s_pos, blockers):
                    actions.append(CastVP(target_pos=s_pos))

    # Réciprocité
    if (state.pa >= RECIPROCITE_PA_COST
            and state.hp >= RECIPROCITE_HP_COST + 1
            and state.reciprocite_cd == 0):
        for s in state.souffles:
            s_pos = souffle_pos(s)
            dist = axial_distance(state.player_pos, s_pos)
            if RECIPROCITE_MIN_RANGE <= dist <= RECIPROCITE_MAX_RANGE:
                actions.append(CastReciprocite(target_pos=s_pos))

    # End turn (if alive after turn-start damage)
    if state.hp > TURN_START_HP_LOSS:
        actions.append(EndTurn())

    return actions
