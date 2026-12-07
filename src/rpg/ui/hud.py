"""Heads-up display: health, XP, quick items, messages and prompts."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from rpg.data.definitions import ItemKind
from rpg.ui import theme
from rpg.world.world import World

MESSAGE_LIFETIME = 4.0
MAX_MESSAGES = 5


@dataclass(slots=True)
class _Message:
    text: str
    color: theme.Color
    age: float = 0.0


class MessageLog:
    """Recent notifications that fade out after a few seconds."""

    def __init__(self) -> None:
        self._messages: list[_Message] = []

    def add(self, text: str, color: theme.Color = theme.TEXT) -> None:
        """Show a new message."""
        self._messages.append(_Message(text, color))
        self._messages = self._messages[-MAX_MESSAGES:]

    def update(self, dt: float) -> None:
        """Age messages and drop expired ones."""
        for message in self._messages:
            message.age += dt
        self._messages = [m for m in self._messages if m.age < MESSAGE_LIFETIME]

    @property
    def texts(self) -> list[str]:
        """Current message texts, oldest first."""
        return [m.text for m in self._messages]

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        """Draw messages stacked above the bottom-left corner."""
        bottom = surface.get_height() - 16
        for i, message in enumerate(reversed(self._messages)):
            fade = 1.0 - max(0.0, message.age - (MESSAGE_LIFETIME - 1.0))
            r, g, b = (round(c * fade) for c in message.color)
            color = (r, g, b)
            theme.draw_text(surface, message.text, font, color, (16, bottom - i * 22), "topleft")


def draw_hud(
    surface: pygame.Surface,
    fonts: theme.Fonts,
    world: World,
    log: MessageLog,
    *,
    show_prompts: bool = True,
) -> None:
    """Draw the gameplay HUD on top of the world.

    ``show_prompts`` hides contextual prompts (e.g. "Talk to") while a menu is open.
    """
    player = world.player
    stats = player.stats
    panel = pygame.Rect(10, 10, 250, 74)
    theme.draw_panel(surface, panel)
    theme.draw_text(
        surface, f"{player.name}  Lv {player.level}", fonts.normal, theme.TEXT, (22, 18)
    )
    theme.draw_bar(surface, pygame.Rect(22, 42, 226, 14), player.hp / stats.max_hp, theme.DANGER)
    theme.draw_text(
        surface, f"{player.hp}/{stats.max_hp}", fonts.small, theme.TEXT, (135, 43), "midtop"
    )
    progression = player.progression
    needed = progression.xp + progression.xp_to_next_level()
    xp_fraction = 1.0 if progression.is_max_level else progression.xp / needed
    theme.draw_bar(surface, pygame.Rect(22, 62, 226, 10), xp_fraction, theme.XP)

    potions = sum(s.quantity for s in player.inventory.slots if s.item.kind is ItemKind.CONSUMABLE)
    width = surface.get_width()
    theme.draw_text(
        surface, f"[1] Potions x{potions}", fonts.normal, theme.TEXT, (width - 16, 16), "topright"
    )
    theme.draw_text(
        surface, "[I] Bag   [Esc] Menu", fonts.small, theme.TEXT_DIM, (width - 16, 42), "topright"
    )

    npc = world.nearest_npc()
    if show_prompts and npc is not None and player.is_alive:
        theme.draw_text(
            surface,
            f"[E] Talk to {npc.name}",
            fonts.normal,
            theme.ACCENT,
            (width / 2, surface.get_height() - 40),
            "midtop",
        )
    log.draw(surface, fonts.small)
