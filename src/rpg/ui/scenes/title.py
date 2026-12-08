"""Animated title screen."""

from __future__ import annotations

import math

import pygame

from rpg.ui import navigation, session, theme
from rpg.ui.art.pixelart import glow
from rpg.ui.backdrop import Backdrop
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu


def draw_title(
    surface: pygame.Surface, ctx: AppContext, text: str, center: tuple[int, int], time: float
) -> None:
    """The game logo: glowing, outlined, gently bobbing."""
    font = ctx.fonts.title
    y = center[1] + round(math.sin(time * 1.5) * 3)
    halo = pygame.transform.smoothscale(
        glow((255, 120, 50), 16, 3), (font.size(text)[0] + 160, 150)
    )
    surface.blit(halo, halo.get_rect(center=(center[0], y)), special_flags=pygame.BLEND_ADD)
    theme.draw_text(surface, text, font, (255, 214, 140), (center[0], y), "center", outline=True)


class TitleScene(Scene):
    """Continue, start a new game, or quit."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__(ctx)
        self._actions = (["Continue"] if session.has_save(ctx) else []) + ["New Game", "Quit"]
        self._menu = Menu(self._actions)
        self._error = ""
        cfg = ctx.data.config
        self._backdrop = Backdrop((cfg.window_width, cfg.window_height))
        self._cursor = pygame.transform.scale_by(ctx.sprites.icon("iron_sword"), 2)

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

    def update(self, dt: float) -> None:
        """Animate the backdrop."""
        self._backdrop.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the backdrop, logo and menu."""
        self._backdrop.draw(surface)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        draw_title(
            surface,
            self.ctx,
            self.ctx.data.config.title,
            (w // 2, round(h * 0.24)),
            self._backdrop.time,
        )
        theme.draw_text(
            surface,
            "~ a tale of the vale ~",
            fonts.normal,
            (230, 190, 170),
            (w / 2, h * 0.24 + 56),
            "center",
            shadow=True,
        )
        self._menu.draw(
            surface, fonts.large, (w // 2, int(h * 0.47)), spacing=50, cursor=self._cursor
        )
        if self._error:
            theme.draw_text(
                surface,
                self._error,
                fonts.small,
                theme.DANGER,
                (w / 2, h - 60),
                "center",
                outline=True,
            )
        theme.draw_text(
            surface,
            "Arrows to choose  -  Enter to confirm",
            fonts.small,
            (200, 180, 190),
            (w / 2, h - 26),
            "center",
            shadow=True,
        )
