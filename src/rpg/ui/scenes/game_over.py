"""Shown when the player falls."""

from __future__ import annotations

import pygame

from rpg.ui import navigation, session, theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu


class GameOverScene(Scene):
    """Load the last save, return to the title screen, or quit."""

    overlay = True

    def __init__(self, ctx: AppContext) -> None:
        super().__init__(ctx)
        self._options = (["Load Last Save"] if session.has_save(ctx) else []) + [
            "Return to Title",
            "Quit Game",
        ]
        self._menu = Menu(self._options)
        self._error = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Run the chosen option."""
        choice = self._menu.handle_event(event)
        if choice is None:
            return
        option = self._options[choice]
        if option == "Load Last Save":
            self._error = navigation.continue_saved_game(self.ctx) or ""
        elif option == "Return to Title":
            navigation.show_title(self.ctx)
        else:
            self.ctx.running = False

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the defeat message and options."""
        theme.dim_screen(surface, 190)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        theme.draw_text(
            surface, "You have fallen", fonts.title, theme.DANGER, (w / 2, h * 0.3), "center"
        )
        self._menu.draw(surface, fonts.large, (w // 2, int(h * 0.48)), spacing=48)
        if self._error:
            theme.draw_text(
                surface, self._error, fonts.small, theme.DANGER, (w / 2, h - 50), "center"
            )
