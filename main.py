"""Solveur de Combat Tactique - Dofus Tachete

Main entry point. Launch with: python main.py
"""

from __future__ import annotations

import sys

import pygame

from constants import SCREEN_W, SCREEN_H, FPS, BG_COLOR
from grid import make_default_combat_map
from renderer import Camera, Renderer
from ui import SetupMode


def main():
    pygame.init()
    pygame.display.set_caption("Dofus Tachete - Solveur Tactique")
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.RESIZABLE)
    clock = pygame.time.Clock()

    map_layout = make_default_combat_map()
    camera = Camera(SCREEN_W, SCREEN_H)
    renderer = Renderer(screen, map_layout)

    mode = SetupMode(map_layout)

    running = True
    while running:
        dt = clock.tick(FPS)
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
                renderer = Renderer(screen, map_layout)
            else:
                mode.handle_event(event, camera, renderer)

        mode.update(dt)

        # Check mode transition
        if mode.transition_to is not None:
            mode = mode.transition_to
            mode.transition_to = None

        # Render
        screen.fill(BG_COLOR)
        mode.draw(screen, renderer, camera)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
