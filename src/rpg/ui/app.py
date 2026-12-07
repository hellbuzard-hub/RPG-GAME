"""Window setup and the main loop."""

from __future__ import annotations

from pathlib import Path

import pygame

from rpg.core.clock import FixedTimestep
from rpg.data.loader import GameData
from rpg.ui import navigation, theme
from rpg.ui.context import AppContext


class App:
    """Owns the window and runs the loop: input -> fixed-step updates -> draw."""

    def __init__(self, data: GameData, save_path: Path) -> None:
        pygame.init()
        cfg = data.config
        self.screen = pygame.display.set_mode((cfg.window_width, cfg.window_height))
        pygame.display.set_caption(cfg.title)
        self.ctx = AppContext(data=data, fonts=theme.Fonts(), save_path=save_path)
        self.clock = pygame.time.Clock()
        self.timestep = FixedTimestep(1 / cfg.fps)
        navigation.show_title(self.ctx)

    def tick(self, frame_time: float) -> None:
        """Process one frame: pending events, simulation steps, then rendering."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.ctx.running = False
            elif (top := self.ctx.scenes.top) is not None:
                top.handle_event(event)
        for _ in range(self.timestep.advance(frame_time)):
            if (top := self.ctx.scenes.top) is not None:
                top.update(self.timestep.step)
        self.screen.fill(theme.BACKGROUND)
        for scene in self.ctx.scenes.visible():
            scene.draw(self.screen)
        pygame.display.flip()

    def run(self) -> None:
        """Run until the player quits."""
        fps = self.ctx.data.config.fps
        try:
            while self.ctx.running and self.ctx.scenes.top is not None:
                self.tick(self.clock.tick(fps) / 1000)
        finally:
            pygame.quit()
