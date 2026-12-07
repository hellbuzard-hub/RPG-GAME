"""Title screen."""

from __future__ import annotations

import pygame

from rpg.ui import navigation, session, theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu


class TitleScene(Scene):
    """Continue, start a new game, or quit."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__(ctx)
        self._actions = (["Continue"] if session.has_save(ctx) else []) + ["New Game", "Quit"]
        self._menu = Menu(self._actions)
        self._error = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Run the chosen menu action."""
        choice = self._menu.handle_event(event)
        if choice is None:
            return
        action = self._actions[choice]
        if action == "Continue":
            self._error = navigation.continue_saved_game(self.ctx) or ""
        elif action == "New Game":
            navigation.show_class_select(self.ctx)
        else:
            self.ctx.running = False

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the title and menu."""
        surface.fill(theme.BACKGROUND)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        theme.draw_text(
            surface,
            self.ctx.data.config.title,
            fonts.title,
            theme.ACCENT,
            (w / 2, h * 0.22),
            "center",
        )
        theme.draw_text(
            surface,
            "A tale of the vale",
            fonts.normal,
            theme.TEXT_DIM,
            (w / 2, h * 0.22 + 52),
            "center",
        )
        self._menu.draw(surface, fonts.large, (w // 2, int(h * 0.48)), spacing=48)
        if self._error:
            theme.draw_text(
                surface, self._error, fonts.small, theme.DANGER, (w / 2, h - 60), "center"
            )
        theme.draw_text(
            surface,
            "Arrows/WASD to choose, Enter to confirm",
            fonts.small,
            theme.TEXT_DIM,
            (w / 2, h - 30),
            "center",
        )
