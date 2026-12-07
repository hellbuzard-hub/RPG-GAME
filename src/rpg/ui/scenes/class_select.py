"""Choose a character class for a new game."""

from __future__ import annotations

import pygame

from rpg.ui import navigation, session, theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu


class ClassSelectScene(Scene):
    """Lists playable classes with their description and starting stats."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__(ctx)
        self._classes = list(ctx.data.classes.values())
        self._menu = Menu([c.name for c in self._classes])

    def handle_event(self, event: pygame.event.Event) -> None:
        """Start a game with the chosen class, or go back with Esc."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            navigation.show_title(self.ctx)
            return
        choice = self._menu.handle_event(event)
        if choice is not None:
            navigation.play(self.ctx, session.new_world(self.ctx, self._classes[choice].id))

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the class list and details of the highlighted class."""
        surface.fill(theme.BACKGROUND)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        theme.draw_text(
            surface, "Choose your path", fonts.large, theme.ACCENT, (w / 2, 60), "center"
        )
        self._menu.draw(surface, fonts.large, (w // 2, 120), spacing=46)

        chosen = self._classes[self._menu.selected]
        panel = pygame.Rect(w // 2 - 300, h // 2 - 40, 600, 150)
        theme.draw_panel(surface, panel)
        y = panel.top + 16
        for line in theme.wrap_text(chosen.description, fonts.normal, panel.width - 40):
            theme.draw_text(surface, line, fonts.normal, theme.TEXT, (panel.left + 20, y))
            y += 26
        s = chosen.base_stats
        stats = (
            f"HP {s.max_hp}   ATK {s.attack}   DEF {s.defense}   "
            f"SPD {s.speed:.0f}   CRIT {s.crit_chance:.0%}"
        )
        theme.draw_text(surface, stats, fonts.normal, theme.ACCENT, (panel.left + 20, y + 14))
        kit = ", ".join(self.ctx.data.items[i].name for i in chosen.starting_equipment)
        theme.draw_text(
            surface, f"Gear: {kit}", fonts.small, theme.TEXT_DIM, (panel.left + 20, y + 50)
        )
        theme.draw_text(
            surface,
            "Enter to begin, Esc to go back",
            fonts.small,
            theme.TEXT_DIM,
            (w / 2, h - 30),
            "center",
        )
