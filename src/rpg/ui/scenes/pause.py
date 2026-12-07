"""Pause menu overlay."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from rpg.ui import navigation, theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu

if TYPE_CHECKING:
    from rpg.ui.scenes.gameplay import GameplayScene

OPTIONS = ["Resume", "Save Game", "Load Game", "Quit to Title", "Quit Game"]


class PauseScene(Scene):
    """Resume, save, load or quit. The world is frozen while this is open."""

    overlay = True

    def __init__(self, ctx: AppContext, gameplay: GameplayScene) -> None:
        super().__init__(ctx)
        self._gameplay = gameplay
        self._menu = Menu(OPTIONS)
        self._status = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Run the chosen option; Esc resumes."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.ctx.scenes.pop()
            return
        choice = self._menu.handle_event(event)
        if choice is None:
            return
        option = OPTIONS[choice]
        if option == "Resume":
            self.ctx.scenes.pop()
        elif option == "Save Game":
            self._status = self._gameplay.save()
        elif option == "Load Game":
            self._status = navigation.continue_saved_game(self.ctx) or ""
        elif option == "Quit to Title":
            navigation.show_title(self.ctx)
        else:
            self.ctx.running = False

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the menu over the dimmed game."""
        theme.dim_screen(surface)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        theme.draw_text(surface, "Paused", fonts.large, theme.ACCENT, (w / 2, h * 0.25), "center")
        self._menu.draw(surface, fonts.normal, (w // 2, int(h * 0.36)))
        if self._status:
            theme.draw_text(
                surface, self._status, fonts.normal, theme.TEXT, (w / 2, h * 0.75), "center"
            )
