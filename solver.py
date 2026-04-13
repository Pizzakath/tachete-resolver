"""Puzzle solver using beam-pruned best-first search with restarts.

Finds a sequence of actions to make all souffles the same color.
"""

from __future__ import annotations

import heapq
import random
import threading
import time
from dataclasses import dataclass
from typing import Optional

from actions import Action, CastVP, CastReciprocite, EndTurn, Move
from constants import (
    SOLVER_MAX_NODES, SOLVER_TIMEOUT_S, SOLVER_BEAM_WIDTH, SOLVER_MAX_RESTARTS,
)
from grid import MapLayout
from resolution import apply_action, InvalidAction, legal_actions
from state import GameState, souffle_pos, souffle_color, Color


@dataclass
class SolverResult:
    """Result of a solve attempt."""
    actions: list[Action] | None  # None if no solution found
    nodes_explored: int
    elapsed_s: float
    solved: bool


@dataclass
class SolverProgress:
    """Progress update from the solver."""
    nodes_explored: int
    best_minority: int
    elapsed_s: float
    restart: int = 0


class Solver:
    """Puzzle solver with cancellation support for UI integration."""

    def __init__(self, map_layout: MapLayout):
        self.map_layout = map_layout
        self._cancel = threading.Event()
        self._progress_callback: Optional[callable] = None
        self._last_progress_time: float = 0.0

    def cancel(self):
        self._cancel.set()

    def solve(self, initial_state: GameState,
              on_progress: Optional[callable] = None,
              max_nodes: int = SOLVER_MAX_NODES,
              timeout_s: float = SOLVER_TIMEOUT_S) -> SolverResult:
        """Find a solution using beam-pruned best-first with random restarts.

        Each restart uses the same budget share but randomizes action ordering
        to escape local minima.
        """
        self._cancel.clear()
        self._progress_callback = on_progress
        start_time = time.monotonic()

        if initial_state.is_solved():
            return SolverResult(actions=[], nodes_explored=0,
                                elapsed_s=0.0, solved=True)

        total_explored = 0
        nodes_per_restart = max_nodes // SOLVER_MAX_RESTARTS

        for restart in range(SOLVER_MAX_RESTARTS):
            if self._cancel.is_set():
                break
            elapsed = time.monotonic() - start_time
            if elapsed > timeout_s:
                break

            time_left = timeout_s - elapsed
            randomize = restart > 0  # First attempt is deterministic

            result = self._single_search(
                initial_state,
                max_nodes=nodes_per_restart,
                timeout_s=time_left,
                start_time=start_time,
                randomize=randomize,
                restart_num=restart,
            )
            total_explored += result.nodes_explored

            if result.solved:
                return SolverResult(
                    actions=result.actions,
                    nodes_explored=total_explored,
                    elapsed_s=time.monotonic() - start_time,
                    solved=True,
                )

        elapsed = time.monotonic() - start_time
        return SolverResult(actions=None, nodes_explored=total_explored,
                            elapsed_s=elapsed, solved=False)

    def _single_search(
        self, initial_state: GameState, *,
        max_nodes: int, timeout_s: float, start_time: float,
        randomize: bool, restart_num: int,
    ) -> SolverResult:
        """Single best-first search attempt with beam pruning."""
        counter = 0
        open_set: list[tuple[float, int, GameState, list[Action]]] = []
        h = _heuristic(initial_state, self.map_layout)
        heapq.heappush(open_set, (h, counter, initial_state, []))

        closed: set[int] = set()
        closed.add(_state_key(initial_state))

        nodes_explored = 0
        best_minority = initial_state.minority_count()

        while open_set:
            if self._cancel.is_set():
                break

            elapsed = time.monotonic() - start_time
            if elapsed > timeout_s:
                break
            if nodes_explored >= max_nodes:
                break

            _, _, state, path = heapq.heappop(open_set)
            nodes_explored += 1

            # Progress reporting (every 200ms)
            if elapsed - self._last_progress_time > 0.2:
                self._last_progress_time = elapsed
                if self._progress_callback:
                    self._progress_callback(SolverProgress(
                        nodes_explored=nodes_explored,
                        best_minority=best_minority,
                        elapsed_s=elapsed,
                        restart=restart_num,
                    ))

            # Generate and evaluate all actions
            candidates = self._evaluate_actions(state, path, randomize)

            # Beam pruning: keep only top-K candidates
            for h_val, new_state, new_path in candidates[:SOLVER_BEAM_WIDTH]:
                if new_state.is_solved():
                    elapsed = time.monotonic() - start_time
                    return SolverResult(
                        actions=new_path,
                        nodes_explored=nodes_explored,
                        elapsed_s=elapsed,
                        solved=True,
                    )

                key = _state_key(new_state)
                if key in closed:
                    continue
                closed.add(key)

                mc = new_state.minority_count()
                best_minority = min(best_minority, mc)

                counter += 1
                heapq.heappush(open_set, (h_val, counter, new_state, new_path))

        elapsed = time.monotonic() - start_time
        return SolverResult(actions=None, nodes_explored=nodes_explored,
                            elapsed_s=elapsed, solved=False)

    def _evaluate_actions(
        self, state: GameState, path: list[Action], randomize: bool,
    ) -> list[tuple[float, GameState, list[Action]]]:
        """Simulate all legal actions, return sorted (heuristic, state, path) list."""
        actions = legal_actions(state, self.map_layout)

        if randomize:
            random.shuffle(actions)

        candidates: list[tuple[float, GameState, list[Action]]] = []

        for action in actions:
            try:
                new_state = apply_action(state, action, self.map_layout)
            except InvalidAction:
                continue

            if not new_state.is_alive():
                continue

            h = _heuristic(new_state, self.map_layout)
            new_path = path + [action]
            candidates.append((h, new_state, new_path))

        # Sort by heuristic (lowest = most promising)
        candidates.sort(key=lambda c: c[0])
        return candidates


def _heuristic(state: GameState, map_layout: MapLayout) -> float:
    """Heuristic estimating closeness to solution. Lower = better.

    Components:
    - minority_count: base estimate of VPs needed
    - cascade_potential: how many minority souffles share axes (can cascade-fix)
    - resource penalty: flag near-dead states
    - turn penalty: prefer fewer turns
    - path length: slight penalty to prefer shorter solutions
    """
    minority = state.minority_count()

    if minority == 0:
        return -1.0  # Solved

    h = float(minority)

    # --- Cascade potential: reduce estimate if minority souffles cluster on axes ---
    n_black = state.count_black()
    n_white = len(state.souffles) - n_black
    minority_color = Color.BLACK if n_black < n_white else Color.WHITE

    # Count how many minority souffles share a q or r with at least one other
    minority_positions = [
        (s[0], s[1]) for s in state.souffles if Color(s[2]) == minority_color
    ]

    if minority_positions:
        # Find the best axis: max minority souffles on a single q or single r
        q_counts: dict[int, int] = {}
        r_counts: dict[int, int] = {}
        for q, r in minority_positions:
            q_counts[q] = q_counts.get(q, 0) + 1
            r_counts[r] = r_counts.get(r, 0) + 1

        best_axis = max(
            max(q_counts.values(), default=0),
            max(r_counts.values(), default=0),
        )
        # If many minority souffles share an axis, a single cascade could fix them
        if best_axis >= 2:
            cascade_bonus = (best_axis - 1) * 0.4
            h -= cascade_bonus

    # Penalize low HP (can't cast enough VPs)
    vp_possible = min(state.hp - 1, state.pa)  # Rough upper bound on VPs castable
    if vp_possible < minority:
        h += 50.0  # Likely need end-turn, heavy penalty

    # Slight turn penalty
    h += state.turn * 0.05

    return h


def _state_key(state: GameState) -> int:
    """Hash key for the closed set.

    Includes souffles, player position, and turn to distinguish
    across resource resets.
    """
    return hash((state.souffles, state.player_pos, state.turn))


def solve_threaded(initial_state: GameState, map_layout: MapLayout,
                   on_progress: Optional[callable] = None,
                   on_complete: Optional[callable] = None) -> Solver:
    """Launch the solver in a background thread.

    Returns the Solver instance (call .cancel() to stop).
    """
    solver = Solver(map_layout)

    def _run():
        result = solver.solve(initial_state, on_progress=on_progress)
        if on_complete:
            on_complete(result)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return solver
