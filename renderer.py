"""Isometric grid renderer using Pygame.

Handles drawing the diamond grid, souffles, player, and highlights.
"""

from __future__ import annotations

import pygame

from constants import (
    TILE_HALF_W, TILE_HALF_H,
    GRID_LINE_COLOR, GRID_FILL_COLOR, OBSTACLE_COLOR,
    SOUFFLE_BLACK, SOUFFLE_BLACK_OUTLINE,
    SOUFFLE_WHITE, SOUFFLE_WHITE_OUTLINE,
    PLAYER_COLOR, PLAYER_OUTLINE,
    HIGHLIGHT_TARGET, HIGHLIGHT_CASCADE, HIGHLIGHT_VALID,
    VALID_CELL_HOVER,
)
from grid import Pos, MapLayout, axial_to_screen, screen_to_axial
from state import Color


class Camera:
    """Handles pan and zoom for the isometric view."""

    def __init__(self, screen_w: int, screen_h: int):
        self.offset_x = screen_w / 2
        self.offset_y = screen_h / 2 - 50  # Slightly above center
        self.zoom = 1.0
        self._dragging = False
        self._drag_start = (0, 0)
        self._drag_offset_start = (0.0, 0.0)

    def world_to_screen(self, pos: Pos) -> tuple[float, float]:
        sx, sy = axial_to_screen(pos, 0, 0)
        return (sx * self.zoom + self.offset_x, sy * self.zoom + self.offset_y)

    def screen_to_world(self, sx: float, sy: float) -> Pos:
        wx = (sx - self.offset_x) / self.zoom
        wy = (sy - self.offset_y) / self.zoom
        return screen_to_axial(wx, wy, 0, 0)

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 2:  # Middle click
            self._dragging = True
            self._drag_start = event.pos
            self._drag_offset_start = (self.offset_x, self.offset_y)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 2:
            self._dragging = False
        elif event.type == pygame.MOUSEMOTION and self._dragging:
            dx = event.pos[0] - self._drag_start[0]
            dy = event.pos[1] - self._drag_start[1]
            self.offset_x = self._drag_offset_start[0] + dx
            self.offset_y = self._drag_offset_start[1] + dy
        elif event.type == pygame.MOUSEWHEEL:
            old_zoom = self.zoom
            self.zoom = max(0.3, min(3.0, self.zoom + event.y * 0.1))
            # Zoom toward mouse position
            mx, my = pygame.mouse.get_pos()
            self.offset_x = mx - (mx - self.offset_x) * self.zoom / old_zoom
            self.offset_y = my - (my - self.offset_y) * self.zoom / old_zoom


class Renderer:
    """Renders the isometric grid and entities."""

    def __init__(self, screen: pygame.Surface, map_layout: MapLayout):
        self.screen = screen
        self.map_layout = map_layout
        self.font = None
        self.small_font = None
        self._init_fonts()

    def _init_fonts(self):
        self.font = pygame.font.SysFont("Segoe UI", 18)
        self.small_font = pygame.font.SysFont("Segoe UI", 13)
        self.title_font = pygame.font.SysFont("Segoe UI", 28, bold=True)

    def _diamond_points(self, cx: float, cy: float, zoom: float) -> list[tuple[float, float]]:
        """Get the 4 vertices of a diamond tile centered at (cx, cy)."""
        hw = TILE_HALF_W * zoom
        hh = TILE_HALF_H * zoom
        return [
            (cx, cy - hh),  # Top
            (cx + hw, cy),   # Right
            (cx, cy + hh),  # Bottom
            (cx - hw, cy),   # Left
        ]

    def draw_grid(self, camera: Camera,
                  hover_pos: Pos | None = None,
                  highlights: dict[Pos, tuple[int, int, int, int]] | None = None):
        """Draw all grid cells with distinct visuals for walkable/obstacle/void."""
        highlights = highlights or {}

        # Sort ALL cells by depth for correct rendering order
        sorted_cells = sorted(self.map_layout.all_cells, key=lambda p: p[0] + p[1])

        for pos in sorted_cells:
            sx, sy = camera.world_to_screen(pos)
            pts = self._diamond_points(sx, sy, camera.zoom)

            # Skip if off-screen
            if sx < -100 or sx > self.screen.get_width() + 100:
                continue
            if sy < -100 or sy > self.screen.get_height() + 100:
                continue

            # Determine cell type and color
            if pos in self.map_layout.obstacles:
                # Obstacle: raised white/light block (blocks LOS)
                fill = OBSTACLE_COLOR
                outline = (90, 90, 100)
                # Draw a slightly raised look
                raise_pts = [(x, y - 4 * camera.zoom) for x, y in pts]
                pygame.draw.polygon(self.screen, (60, 60, 70), pts)  # Shadow/base
                pygame.draw.polygon(self.screen, fill, raise_pts)
                pygame.draw.polygon(self.screen, outline, raise_pts, 1)
                continue
            elif pos in self.map_layout.voids:
                # Void: dark cell (doesn't block LOS)
                fill = (18, 18, 24)
                outline = (35, 35, 45)
            elif pos in highlights:
                fill = highlights[pos][:3]
                outline = GRID_LINE_COLOR
            elif pos == hover_pos:
                fill = VALID_CELL_HOVER
                outline = (110, 110, 140)
            else:
                # Walkable cell
                fill = GRID_FILL_COLOR
                outline = GRID_LINE_COLOR

            pygame.draw.polygon(self.screen, fill, pts)
            pygame.draw.polygon(self.screen, outline, pts, 1)

    def draw_souffle(self, camera: Camera, pos: Pos, color: Color,
                     label: str | None = None, highlight: bool = False):
        """Draw a souffle (colored circle) at the given grid position."""
        sx, sy = camera.world_to_screen(pos)
        radius = int(14 * camera.zoom)

        if color == Color.BLACK:
            fill = SOUFFLE_BLACK
            outline = SOUFFLE_BLACK_OUTLINE
        else:
            fill = SOUFFLE_WHITE
            outline = SOUFFLE_WHITE_OUTLINE

        if highlight:
            # Pulsing highlight ring
            pygame.draw.circle(self.screen, HIGHLIGHT_TARGET[:3],
                               (int(sx), int(sy - 4 * camera.zoom)), radius + 4, 3)

        # Shadow
        pygame.draw.circle(self.screen, (0, 0, 0, 80),
                           (int(sx + 2), int(sy + 2)), radius)
        # Body
        pygame.draw.circle(self.screen, fill, (int(sx), int(sy - 4 * camera.zoom)), radius)
        pygame.draw.circle(self.screen, outline, (int(sx), int(sy - 4 * camera.zoom)), radius, 2)

        # Label
        if label and camera.zoom > 0.5:
            text_color = SOUFFLE_WHITE if color == Color.BLACK else SOUFFLE_BLACK
            surf = self.small_font.render(label, True, text_color)
            rect = surf.get_rect(center=(int(sx), int(sy - 4 * camera.zoom)))
            self.screen.blit(surf, rect)

    def draw_player(self, camera: Camera, pos: Pos):
        """Draw the player marker at the given grid position."""
        sx, sy = camera.world_to_screen(pos)
        size = int(10 * camera.zoom)

        # Diamond shape for the player
        pts = [
            (sx, sy - size - 4 * camera.zoom),
            (sx + size, sy - 4 * camera.zoom),
            (sx, sy + size - 4 * camera.zoom),
            (sx - size, sy - 4 * camera.zoom),
        ]
        pygame.draw.polygon(self.screen, PLAYER_COLOR, pts)
        pygame.draw.polygon(self.screen, PLAYER_OUTLINE, pts, 2)

    def draw_arrow(self, camera: Camera, from_pos: Pos, to_pos: Pos,
                   color: tuple[int, int, int] = (255, 200, 50)):
        """Draw an arrow between two grid positions."""
        sx1, sy1 = camera.world_to_screen(from_pos)
        sx2, sy2 = camera.world_to_screen(to_pos)
        sy1 -= 4 * camera.zoom
        sy2 -= 4 * camera.zoom
        pygame.draw.line(self.screen, color, (int(sx1), int(sy1)),
                         (int(sx2), int(sy2)), max(2, int(2 * camera.zoom)))
        # Arrowhead
        import math
        angle = math.atan2(sy2 - sy1, sx2 - sx1)
        head_len = 8 * camera.zoom
        for da in [2.5, -2.5]:
            hx = sx2 - head_len * math.cos(angle + da)
            hy = sy2 - head_len * math.sin(angle + da)
            pygame.draw.line(self.screen, color, (int(sx2), int(sy2)),
                             (int(hx), int(hy)), max(2, int(2 * camera.zoom)))

    def draw_text(self, text: str, x: int, y: int,
                  color=None, font=None) -> pygame.Rect:
        """Draw text and return its rect."""
        color = color or (220, 220, 230)
        font = font or self.font
        surf = font.render(text, True, color)
        rect = surf.get_rect(topleft=(x, y))
        self.screen.blit(surf, rect)
        return rect

    def draw_text_centered(self, text: str, x: int, y: int,
                           color=None, font=None) -> pygame.Rect:
        color = color or (220, 220, 230)
        font = font or self.font
        surf = font.render(text, True, color)
        rect = surf.get_rect(center=(x, y))
        self.screen.blit(surf, rect)
        return rect

    def draw_button(self, text: str, rect: pygame.Rect,
                    hover: bool = False) -> pygame.Rect:
        """Draw a button and return its rect."""
        from constants import BUTTON_COLOR, BUTTON_HOVER, BUTTON_TEXT
        color = BUTTON_HOVER if hover else BUTTON_COLOR
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        pygame.draw.rect(self.screen, (100, 100, 120), rect, 1, border_radius=6)
        surf = self.font.render(text, True, BUTTON_TEXT)
        text_rect = surf.get_rect(center=rect.center)
        self.screen.blit(surf, text_rect)
        return rect
