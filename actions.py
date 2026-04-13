"""Action types for the puzzle solver."""

from __future__ import annotations

from dataclasses import dataclass

from grid import Pos


@dataclass(frozen=True, slots=True)
class Move:
    """Move the player 1 cell in a direction."""
    target: Pos  # Destination cell


@dataclass(frozen=True, slots=True)
class CastVP:
    """Cast Vibration Paradoxale on a souffle."""
    target_pos: Pos  # Position of the targeted souffle


@dataclass(frozen=True, slots=True)
class CastReciprocite:
    """Cast Réciprocité on a souffle."""
    target_pos: Pos


@dataclass(frozen=True, slots=True)
class EndTurn:
    """End the current turn."""
    pass


# Union type for all actions
Action = Move | CastVP | CastReciprocite | EndTurn


def describe_action(action: Action) -> str:
    """Human-readable description of an action."""
    match action:
        case Move(target=t):
            return f"Se déplacer en ({t[0]}, {t[1]})"
        case CastVP(target_pos=t):
            return f"Vibration Paradoxale sur ({t[0]}, {t[1]})"
        case CastReciprocite(target_pos=t):
            return f"Réciprocité sur ({t[0]}, {t[1]})"
        case EndTurn():
            return "Fin du tour"
