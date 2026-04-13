"""Game state model for the Dofus Tacheté puzzle.

Immutable, hashable state representation for use in the solver.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from constants import INITIAL_HP, INITIAL_PA, INITIAL_PM
from grid import Pos


class Color(IntEnum):
    WHITE = 0  # Souffle du Wukang
    BLACK = 1  # Souffle du Wukin

    def toggled(self) -> Color:
        return Color(1 - self.value)

    def __str__(self) -> str:
        return "Noir" if self == Color.BLACK else "Blanc"


# A Souffle is stored as (q, r, color_int) tuple for hashing performance
# Type alias for clarity
SouffleData = tuple[int, int, int]


def souffle_pos(s: SouffleData) -> Pos:
    return (s[0], s[1])


def souffle_color(s: SouffleData) -> Color:
    return Color(s[2])


def make_souffle(pos: Pos, color: Color) -> SouffleData:
    return (pos[0], pos[1], int(color))


@dataclass(frozen=True, slots=True)
class GameState:
    """Immutable game state for the puzzle solver."""

    souffles: frozenset[SouffleData]
    player_pos: Pos
    pa: int = INITIAL_PA
    pm: int = INITIAL_PM
    hp: int = INITIAL_HP
    turn: int = 1
    vp_uses: int = 0
    reciprocite_cd: int = 0

    def is_solved(self) -> bool:
        """Check if all souffles are the same color."""
        if len(self.souffles) == 0:
            return True
        colors = {s[2] for s in self.souffles}
        return len(colors) == 1

    def count_black(self) -> int:
        return sum(1 for s in self.souffles if s[2] == Color.BLACK)

    def count_white(self) -> int:
        return sum(1 for s in self.souffles if s[2] == Color.WHITE)

    def minority_count(self) -> int:
        """Number of souffles of the minority color (0 = solved)."""
        b = self.count_black()
        w = len(self.souffles) - b
        return min(b, w)

    def souffle_at(self, pos: Pos) -> SouffleData | None:
        """Find a souffle at the given position."""
        for s in self.souffles:
            if s[0] == pos[0] and s[1] == pos[1]:
                return s
        return None

    def is_occupied(self, pos: Pos) -> bool:
        """Check if a position has a souffle or the player."""
        if pos == self.player_pos:
            return True
        return self.souffle_at(pos) is not None

    def is_alive(self) -> bool:
        return self.hp > 0
