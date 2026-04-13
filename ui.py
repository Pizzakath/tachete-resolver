"""UI modes: Setup, Solve, and Replay.

Each mode handles events, updates, and draws independently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pygame

from actions import Action, CastVP, CastReciprocite, Move, EndTurn, describe_action
from constants import (
    BG_COLOR, TEXT_COLOR, TEXT_DIM, HIGHLIGHT_TARGET, HIGHLIGHT_CASCADE,
    SCREEN_W, SCREEN_H, SOLVER_MAX_RESTARTS,
)
from grid import Pos, MapLayout, is_in_line
from renderer import Camera, Renderer
from resolution import apply_action, InvalidAction
from solver import Solver, SolverResult, SolverProgress, solve_threaded
from state import GameState, Color, make_souffle, souffle_pos, souffle_color


# ============================================================
# Setup Mode
# ============================================================

class SetupMode:
    """Interactive placement of souffles and player on the grid."""

    def __init__(self, map_layout: MapLayout):
        self.map_layout = map_layout
        self.transition_to: Optional[object] = None

        # Placement data: pos -> 'black' | 'white'
        self.placements: dict[Pos, Color] = {}
        self.player_pos: Pos | None = None
        self.hover_pos: Pos | None = None

        # Button rects
        self._solve_btn = pygame.Rect(SCREEN_W - 180, SCREEN_H - 60, 160, 44)
        self._clear_btn = pygame.Rect(SCREEN_W - 180, SCREEN_H - 115, 160, 44)

    def handle_event(self, event: pygame.event.Event, camera: Camera, renderer: Renderer):
        camera.handle_event(event)

        if event.type == pygame.MOUSEMOTION:
            self.hover_pos = camera.screen_to_world(*event.pos)
            if not self.map_layout.is_valid(self.hover_pos):
                self.hover_pos = None

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:  # Left click
                # Check buttons first
                if self._solve_btn.collidepoint(event.pos):
                    self._try_solve()
                    return
                if self._clear_btn.collidepoint(event.pos):
                    self.placements.clear()
                    self.player_pos = None
                    return

                # Grid click: cycle empty -> black -> white -> empty
                pos = camera.screen_to_world(*event.pos)
                if self.map_layout.is_valid(pos):
                    if pos == self.player_pos:
                        return  # Don't overwrite player with souffle
                    if pos not in self.placements:
                        self.placements[pos] = Color.BLACK
                    elif self.placements[pos] == Color.BLACK:
                        self.placements[pos] = Color.WHITE
                    else:
                        del self.placements[pos]

            elif event.button == 3:  # Right click: place player
                pos = camera.screen_to_world(*event.pos)
                if self.map_layout.is_valid(pos):
                    # Remove souffle if present
                    self.placements.pop(pos, None)
                    self.player_pos = pos

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                self._try_solve()
            elif event.key == pygame.K_c:
                self.placements.clear()
                self.player_pos = None

    def _try_solve(self):
        if self.player_pos is None:
            return  # Need player position
        if len(self.placements) < 2:
            return  # Need at least 2 souffles
        colors = set(self.placements.values())
        if len(colors) < 2:
            return  # Already all same color

        # Build initial state
        souffles = frozenset(
            make_souffle(pos, color)
            for pos, color in self.placements.items()
        )
        initial_state = GameState(souffles=souffles, player_pos=self.player_pos)
        self.transition_to = SolveMode(self.map_layout, initial_state, self)

    def update(self, dt: int):
        pass

    def draw(self, screen: pygame.Surface, renderer: Renderer, camera: Camera):
        # Draw grid
        renderer.draw_grid(camera, hover_pos=self.hover_pos)

        # Draw placed souffles
        for pos, color in self.placements.items():
            renderer.draw_souffle(camera, pos, color)

        # Draw player
        if self.player_pos is not None:
            renderer.draw_player(camera, self.player_pos)

        # HUD
        n_black = sum(1 for c in self.placements.values() if c == Color.BLACK)
        n_white = sum(1 for c in self.placements.values() if c == Color.WHITE)

        # Info panel background
        panel_rect = pygame.Rect(10, 10, 280, 160)
        pygame.draw.rect(screen, (25, 25, 35), panel_rect, border_radius=8)
        pygame.draw.rect(screen, (60, 60, 80), panel_rect, 1, border_radius=8)

        renderer.draw_text("Placement des souffles", 20, 18,
                           font=renderer.title_font, color=(200, 200, 220))
        renderer.draw_text(f"Noirs: {n_black}  |  Blancs: {n_white}", 20, 55, color=TEXT_COLOR)
        renderer.draw_text("Clic gauche: Noir > Blanc > Vide", 20, 82, color=TEXT_DIM)
        renderer.draw_text("Clic droit: Placer le joueur", 20, 105, color=TEXT_DIM)
        renderer.draw_text("Molette: Zoom | Clic milieu: Pan", 20, 128, color=TEXT_DIM)

        # Buttons
        mx, my = pygame.mouse.get_pos()
        renderer.draw_button("Effacer (C)", self._clear_btn,
                             hover=self._clear_btn.collidepoint(mx, my))

        can_solve = (self.player_pos is not None and len(self.placements) >= 2
                     and len(set(self.placements.values())) >= 2)
        if can_solve:
            renderer.draw_button("Resoudre [Entree]", self._solve_btn,
                                 hover=self._solve_btn.collidepoint(mx, my))
        else:
            pygame.draw.rect(screen, (40, 40, 50), self._solve_btn, border_radius=6)
            surf = renderer.font.render("Resoudre [Entree]", True, (80, 80, 100))
            screen.blit(surf, surf.get_rect(center=self._solve_btn.center))


# ============================================================
# Solve Mode
# ============================================================

class SolveMode:
    """Runs the solver in a background thread, shows progress."""

    def __init__(self, map_layout: MapLayout, initial_state: GameState,
                 setup_mode: SetupMode):
        self.map_layout = map_layout
        self.initial_state = initial_state
        self.setup_mode = setup_mode
        self.transition_to: Optional[object] = None

        self.progress: SolverProgress | None = None
        self.result: SolverResult | None = None

        self._cancel_btn = pygame.Rect(SCREEN_W // 2 - 80, SCREEN_H // 2 + 60, 160, 44)

        # Launch solver
        self.solver = solve_threaded(
            initial_state, map_layout,
            on_progress=self._on_progress,
            on_complete=self._on_complete,
        )

    def _on_progress(self, progress: SolverProgress):
        self.progress = progress

    def _on_complete(self, result: SolverResult):
        self.result = result

    def handle_event(self, event: pygame.event.Event, camera: Camera, renderer: Renderer):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._cancel_btn.collidepoint(event.pos):
                self.solver.cancel()
                self.transition_to = self.setup_mode
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.solver.cancel()
            self.transition_to = self.setup_mode

    def update(self, dt: int):
        if self.result is not None:
            if self.result.solved:
                self.transition_to = ReplayMode(
                    self.map_layout, self.initial_state,
                    self.result.actions, self.setup_mode
                )
            else:
                pass  # Stay and show failure message

    def draw(self, screen: pygame.Surface, renderer: Renderer, camera: Camera):
        # Draw the initial state faded
        renderer.draw_grid(camera)
        for s in self.initial_state.souffles:
            renderer.draw_souffle(camera, (s[0], s[1]), Color(s[2]))
        renderer.draw_player(camera, self.initial_state.player_pos)

        # Overlay
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        screen.blit(overlay, (0, 0))

        cx, cy = SCREEN_W // 2, SCREEN_H // 2

        if self.result is not None and not self.result.solved:
            renderer.draw_text_centered("Pas de solution trouvee", cx, cy - 40,
                                        color=(255, 100, 100), font=renderer.title_font)
            renderer.draw_text_centered(
                f"{self.result.nodes_explored} etats explores en {self.result.elapsed_s:.1f}s",
                cx, cy + 10, color=TEXT_DIM)
            renderer.draw_button("Retour (Esc)", self._cancel_btn,
                                 hover=self._cancel_btn.collidepoint(*pygame.mouse.get_pos()))
        else:
            renderer.draw_text_centered("Resolution en cours...", cx, cy - 40,
                                        color=TEXT_COLOR, font=renderer.title_font)
            if self.progress:
                renderer.draw_text_centered(
                    f"{self.progress.nodes_explored} etats | "
                    f"meilleur: {self.progress.best_minority} restants | "
                    f"tentative {self.progress.restart + 1}/{SOLVER_MAX_RESTARTS} | "
                    f"{self.progress.elapsed_s:.1f}s",
                    cx, cy + 10, color=TEXT_DIM)

            mx, my = pygame.mouse.get_pos()
            renderer.draw_button("Annuler (Esc)", self._cancel_btn,
                                 hover=self._cancel_btn.collidepoint(mx, my))


# ============================================================
# Replay Mode
# ============================================================

class ReplayMode:
    """Step-by-step replay of the solution."""

    def __init__(self, map_layout: MapLayout, initial_state: GameState,
                 actions: list[Action], setup_mode: SetupMode):
        self.map_layout = map_layout
        self.initial_state = initial_state
        self.actions = actions
        self.setup_mode = setup_mode
        self.transition_to: Optional[object] = None

        # Pre-compute all intermediate states
        self.states: list[GameState] = [initial_state]
        state = initial_state
        for action in actions:
            state = apply_action(state, action, map_layout)
            self.states.append(state)

        self.step = 0  # Current step (0 = initial, len(actions) = final)
        self.auto_play = False
        self.auto_timer = 0.0

        # Buttons
        btn_y = SCREEN_H - 60
        self._prev_btn = pygame.Rect(SCREEN_W // 2 - 200, btn_y, 90, 44)
        self._next_btn = pygame.Rect(SCREEN_W // 2 - 100, btn_y, 90, 44)
        self._play_btn = pygame.Rect(SCREEN_W // 2, btn_y, 90, 44)
        self._back_btn = pygame.Rect(SCREEN_W // 2 + 100, btn_y, 110, 44)

    def handle_event(self, event: pygame.event.Event, camera: Camera, renderer: Renderer):
        camera.handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._prev_btn.collidepoint(event.pos):
                self.step = max(0, self.step - 1)
                self.auto_play = False
            elif self._next_btn.collidepoint(event.pos):
                self.step = min(len(self.actions), self.step + 1)
                self.auto_play = False
            elif self._play_btn.collidepoint(event.pos):
                self.auto_play = not self.auto_play
                self.auto_timer = 0.0
            elif self._back_btn.collidepoint(event.pos):
                self.transition_to = self.setup_mode

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self.step = max(0, self.step - 1)
                self.auto_play = False
            elif event.key == pygame.K_RIGHT:
                self.step = min(len(self.actions), self.step + 1)
                self.auto_play = False
            elif event.key == pygame.K_SPACE:
                self.auto_play = not self.auto_play
                self.auto_timer = 0.0
            elif event.key == pygame.K_HOME:
                self.step = 0
                self.auto_play = False
            elif event.key == pygame.K_END:
                self.step = len(self.actions)
                self.auto_play = False
            elif event.key == pygame.K_ESCAPE:
                self.transition_to = self.setup_mode

    def update(self, dt: int):
        if self.auto_play and self.step < len(self.actions):
            self.auto_timer += dt
            if self.auto_timer >= 1200:  # 1.2s per step
                self.auto_timer = 0.0
                self.step += 1
                if self.step >= len(self.actions):
                    self.auto_play = False

    def draw(self, screen: pygame.Surface, renderer: Renderer, camera: Camera):
        state = self.states[self.step]

        # Determine highlights for current action
        highlights: dict[Pos, tuple] = {}
        current_action = self.actions[self.step] if self.step < len(self.actions) else None

        if current_action is not None:
            match current_action:
                case CastVP(target_pos=tp):
                    highlights[tp] = HIGHLIGHT_TARGET
                    # Show cascade targets (souffles in line with arrival)
                    target_s = state.souffle_at(tp)
                    if target_s is not None:
                        next_state = self.states[self.step + 1]
                        # Highlight changed souffles
                        old_set = {(s[0], s[1]): s[2] for s in state.souffles}
                        new_set = {(s[0], s[1]): s[2] for s in next_state.souffles}
                        for pos, old_c in old_set.items():
                            new_c = new_set.get(pos)
                            if new_c is not None and new_c != old_c and pos != tp:
                                highlights[pos] = HIGHLIGHT_CASCADE
                case CastReciprocite(target_pos=tp):
                    highlights[tp] = HIGHLIGHT_TARGET
                case Move(target=t):
                    highlights[t] = (100, 255, 100, 80)

        # Draw grid with highlights
        renderer.draw_grid(camera, highlights=highlights)

        # Draw souffles
        for i, s in enumerate(sorted(state.souffles, key=lambda x: x[0] + x[1])):
            pos = (s[0], s[1])
            color = Color(s[2])
            is_target = False
            if current_action is not None:
                match current_action:
                    case CastVP(target_pos=tp) if tp == pos:
                        is_target = True
                    case CastReciprocite(target_pos=tp) if tp == pos:
                        is_target = True
            renderer.draw_souffle(camera, pos, color, highlight=is_target)

        # Draw player
        renderer.draw_player(camera, state.player_pos)

        # Draw arrow for push/pull
        if current_action is not None:
            match current_action:
                case CastVP(target_pos=tp):
                    next_state = self.states[self.step + 1] if self.step < len(self.actions) else None
                    if next_state:
                        # Find where the target moved
                        old_s = state.souffle_at(tp)
                        if old_s:
                            for ns in next_state.souffles:
                                # Find the souffle that was at tp
                                new_pos = (ns[0], ns[1])
                                if new_pos != tp and new_pos not in {(s[0], s[1]) for s in state.souffles}:
                                    renderer.draw_arrow(camera, tp, new_pos)
                                    break

        # --- HUD ---
        # Info panel
        panel_rect = pygame.Rect(10, 10, 350, 200)
        pygame.draw.rect(screen, (25, 25, 35), panel_rect, border_radius=8)
        pygame.draw.rect(screen, (60, 60, 80), panel_rect, 1, border_radius=8)

        renderer.draw_text("Solution", 20, 18,
                           font=renderer.title_font, color=(100, 255, 150))

        renderer.draw_text(
            f"Etape {self.step}/{len(self.actions)}  |  "
            f"Tour {state.turn}  |  PA:{state.pa}  PM:{state.pm}  PV:{state.hp}",
            20, 55, color=TEXT_COLOR)

        n_black = state.count_black()
        n_white = len(state.souffles) - n_black
        renderer.draw_text(f"Noirs: {n_black}  |  Blancs: {n_white}", 20, 82, color=TEXT_COLOR)

        if current_action is not None:
            desc = describe_action(current_action)
            renderer.draw_text(f">> {desc}", 20, 112,
                               color=(255, 220, 100))
        elif self.step == len(self.actions):
            renderer.draw_text(">> Combat termine !", 20, 112,
                               color=(100, 255, 150))

        # Action list (show 5 around current step)
        list_y = 145
        start = max(0, self.step - 2)
        end = min(len(self.actions), start + 5)
        for i in range(start, end):
            prefix = ">>" if i == self.step else f"{i+1}."
            desc = describe_action(self.actions[i])
            color = (255, 220, 100) if i == self.step else TEXT_DIM
            if i < self.step:
                color = (80, 160, 80)  # Completed steps
            renderer.draw_text(f"  {prefix} {desc}", 20, list_y, color=color)
            list_y += 22

        # Buttons
        mx, my = pygame.mouse.get_pos()
        renderer.draw_button("<< Prev", self._prev_btn,
                             hover=self._prev_btn.collidepoint(mx, my))
        renderer.draw_button("Next >>", self._next_btn,
                             hover=self._next_btn.collidepoint(mx, my))
        play_text = "Pause" if self.auto_play else "Play"
        renderer.draw_button(play_text, self._play_btn,
                             hover=self._play_btn.collidepoint(mx, my))
        renderer.draw_button("Retour (Esc)", self._back_btn,
                             hover=self._back_btn.collidepoint(mx, my))

        # Controls help
        renderer.draw_text(
            "Fleches: prev/next | Espace: play/pause | Home/End: debut/fin",
            10, SCREEN_H - 25, color=TEXT_DIM, font=renderer.small_font)
