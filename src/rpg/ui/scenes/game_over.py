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
        self._fade = 0.0
        self._cursor = pygame.transform.scale_by(ctx.sprites.icon("rusty_sword"), 2)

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

    def update(self, dt: float) -> None:
        """Fade in."""
        self._fade = min(1.0, self._fade + dt * 1.5)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the defeat screen."""
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((40, 0, 6, round(200 * self._fade)))
        surface.blit(shade, (0, 0))
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        alpha = round(255 * self._fade)
        theme.draw_text(
            surface,
            "You have fallen",
            fonts.title,
            (226, 70, 60),
            (w / 2, h * 0.3),
            "center",
            outline=True,
            alpha=alpha,
        )
        theme.draw_text(
            surface,
            "The vale grows darker...",
            fonts.normal,
            (220, 180, 170),
            (w / 2, h * 0.3 + 54),
            "center",
            shadow=True,
            alpha=alpha,
        )
        self._menu.draw(
            surface, fonts.large, (w // 2, int(h * 0.5)), spacing=50, cursor=self._cursor
        )
        if self._error:
            theme.draw_text(
                surface,
                self._error,
                fonts.small,
                theme.DANGER,
                (w / 2, h - 50),
                "center",
                outline=True,
            )
