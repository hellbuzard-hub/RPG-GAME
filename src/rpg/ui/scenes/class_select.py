"""Choose a character class for a new game."""

from __future__ import annotations

import math

import pygame

from rpg.data.definitions import ClassDef
from rpg.ui import navigation, session, theme
from rpg.ui.art.sprites import Facing
from rpg.ui.backdrop import Backdrop
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu

# Bars are drawn relative to these values.
STAT_SCALE = {"HP": 140, "ATK": 14, "DEF": 6, "SPD": 220, "CRIT": 0.2}


class ClassSelectScene(Scene):
    """Side-by-side class cards with a walking preview and stat bars."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__(ctx)
        self._classes = list(ctx.data.classes.values())
        self._menu = Menu([c.name for c in self._classes])
        cfg = ctx.data.config
        self._backdrop = Backdrop((cfg.window_width, cfg.window_height))

    def handle_event(self, event: pygame.event.Event) -> None:
        """Start a game with the chosen class, or go back with Esc."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            navigation.show_title(self.ctx)
            return
        choice = self._menu.handle_event(event)
        if choice is not None:
            navigation.play(self.ctx, session.new_world(self.ctx, self._classes[choice].id))

    def update(self, dt: float) -> None:
        """Animate the backdrop and previews."""
        self._backdrop.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw one card per class."""
        self._backdrop.draw(surface)
        theme.dim_screen(surface, 90)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        theme.draw_text(
            surface,
            "Choose your path",
            fonts.large,
            theme.ACCENT,
            (w / 2, 48),
            "center",
            outline=True,
        )
        card_w, gap = 300, 40
        total = len(self._classes) * card_w + (len(self._classes) - 1) * gap
        for i, class_def in enumerate(self._classes):
            selected = i == self._menu.selected
            rect = pygame.Rect((w - total) // 2 + i * (card_w + gap), 90, card_w, h - 160)
            if selected:
                rect.move_ip(0, -6 + round(math.sin(self._backdrop.time * 3) * 2))
            self._draw_card(surface, rect, class_def, selected)
        theme.draw_hints(
            surface,
            fonts.small,
            [("Left/Right", "Choose"), ("Enter", "Begin"), ("Esc", "Back")],
            (w // 2 - 190, h - 44),
        )

    def _draw_card(
        self, surface: pygame.Surface, rect: pygame.Rect, class_def: ClassDef, selected: bool
    ) -> None:
        fonts = self.ctx.fonts
        theme.draw_panel(surface, rect, alpha=245 if selected else 200)
        if selected:
            pygame.draw.rect(surface, (255, 220, 140), rect.inflate(6, 6), width=2, border_radius=8)
        preview = pygame.Rect(rect.left + 20, rect.top + 20, rect.width - 40, 150)
        theme.draw_slot(surface, preview)
        time = self._backdrop.time
        frame = 1 + int(time * 5) % 2 if selected else 0
        facing = (
            (Facing.DOWN, Facing.RIGHT, Facing.UP, Facing.LEFT)[int(time / 1.5) % 4]
            if selected
            else Facing.DOWN
        )
        sprite = pygame.transform.scale_by(
            self.ctx.sprites.character(class_def.id, facing, frame), 8
        )
        surface.blit(sprite, sprite.get_rect(center=preview.center))
        color = theme.ACCENT if selected else theme.TEXT
        theme.draw_text(
            surface,
            class_def.name,
            fonts.large,
            color,
            (rect.centerx, preview.bottom + 14),
            "midtop",
            shadow=True,
        )
        y = preview.bottom + 54
        for line in theme.wrap_text(class_def.description, fonts.small, rect.width - 40):
            theme.draw_text(surface, line, fonts.small, theme.TEXT, (rect.left + 20, y))
            y += 20
        s = class_def.base_stats
        values = {
            "HP": s.max_hp,
            "ATK": s.attack,
            "DEF": s.defense,
            "SPD": s.speed,
            "CRIT": s.crit_chance,
        }
        y += 10
        for label, value in values.items():
            theme.draw_text(surface, label, fonts.small, theme.TEXT_DIM, (rect.left + 20, y))
            bar = pygame.Rect(rect.left + 72, y + 3, rect.width - 140, 9)
            theme.draw_bar(
                surface,
                bar,
                value / STAT_SCALE[label],
                (226, 182, 72) if selected else (150, 130, 100),
            )
            shown = f"{value:.0%}" if label == "CRIT" else f"{value:.0f}"
            theme.draw_text(
                surface, shown, fonts.small, theme.TEXT, (rect.right - 20, y), "topright"
            )
            y += 22
        gear = ", ".join(self.ctx.data.items[i].name for i in class_def.starting_equipment)
        theme.draw_text(
            surface, gear, fonts.small, theme.TEXT_DIM, (rect.centerx, rect.bottom - 26), "midtop"
        )
