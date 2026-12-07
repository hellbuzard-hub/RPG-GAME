"""Inventory and equipment overlay."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from rpg.core.errors import GameError
from rpg.data.definitions import EquipSlot
from rpg.entities.player import Player
from rpg.systems.item_use import unequip, use_item
from rpg.ui import input as keys
from rpg.ui import theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS

UNEQUIP_KEYS = {pygame.K_z: EquipSlot.WEAPON, pygame.K_x: EquipSlot.ARMOR}


class InventoryScene(Scene):
    """Browse items, use or equip them, and unequip gear. The game is paused meanwhile."""

    overlay = True

    def __init__(self, ctx: AppContext, player: Player) -> None:
        super().__init__(ctx)
        self.player = player
        self.selected = 0
        self.status = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Navigate, use, unequip or close."""
        if event.type != pygame.KEYDOWN:
            return
        count = len(self.player.inventory.slots)
        if event.key in keys.INVENTORY or event.key in keys.PAUSE:
            self.ctx.scenes.pop()
        elif event.key in UP_KEYS and count:
            self.selected = (self.selected - 1) % count
        elif event.key in DOWN_KEYS and count:
            self.selected = (self.selected + 1) % count
        elif event.key in CONFIRM_KEYS and count:
            self._run(lambda: use_item(self.player, self.selected))
        elif event.key in UNEQUIP_KEYS:
            slot = UNEQUIP_KEYS[event.key]
            self._run(lambda: unequip(self.player, slot))

    def _run(self, action: Callable[[], str]) -> None:
        try:
            self.status = action()
        except GameError as exc:
            self.status = str(exc)
        count = len(self.player.inventory.slots)
        self.selected = min(self.selected, max(0, count - 1))

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the item list, details and equipment panel."""
        theme.dim_screen(surface)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        panel = pygame.Rect(60, 50, w - 120, h - 100)
        theme.draw_panel(surface, panel)
        theme.draw_text(
            surface, "Inventory", fonts.large, theme.ACCENT, (panel.left + 24, panel.top + 16)
        )

        inventory = self.player.inventory
        list_x, y = panel.left + 24, panel.top + 64
        theme.draw_text(
            surface,
            f"{len(inventory.slots)}/{inventory.capacity} slots",
            fonts.small,
            theme.TEXT_DIM,
            (panel.left + 220, panel.top + 28),
        )
        if not inventory.slots:
            theme.draw_text(
                surface, "Your bag is empty.", fonts.normal, theme.TEXT_DIM, (list_x, y)
            )
        for i, slot in enumerate(inventory.slots):
            chosen = i == self.selected
            label = slot.item.name + (f" x{slot.quantity}" if slot.quantity > 1 else "")
            color = theme.ACCENT if chosen else theme.TEXT
            theme.draw_text(
                surface, ("> " if chosen else "  ") + label, fonts.normal, color, (list_x, y)
            )
            y += 26

        right = panel.left + panel.width // 2 + 20
        theme.draw_text(surface, "Equipped", fonts.normal, theme.ACCENT, (right, panel.top + 64))
        for row, slot_kind in enumerate(EquipSlot):
            item = self.player.equipment.get(slot_kind)
            text = f"{slot_kind.value.title()}: {item.name if item else '-'}"
            theme.draw_text(
                surface, text, fonts.normal, theme.TEXT, (right, panel.top + 94 + row * 26)
            )
        s = self.player.stats
        lines = [
            f"HP {self.player.hp}/{s.max_hp}",
            f"Attack {s.attack}   Defense {s.defense}",
            f"Speed {s.speed:.0f}   Crit {s.crit_chance:.0%}",
            f"Level {self.player.level}   XP to next {self.player.progression.xp_to_next_level()}",
        ]
        for row, line in enumerate(lines):
            theme.draw_text(
                surface, line, fonts.small, theme.TEXT, (right, panel.top + 170 + row * 22)
            )

        if inventory.slots:
            item = inventory.slots[self.selected].item
            desc_y = panel.top + 280
            theme.draw_text(surface, item.name, fonts.normal, theme.ACCENT, (right, desc_y))
            for line in theme.wrap_text(item.description, fonts.small, panel.right - right - 24):
                desc_y += 22
                theme.draw_text(surface, line, fonts.small, theme.TEXT, (right, desc_y))

        if self.status:
            theme.draw_text(
                surface, self.status, fonts.normal, theme.HEAL, (panel.left + 24, panel.bottom - 64)
            )
        theme.draw_text(
            surface,
            "Enter: use/equip   Z: unequip weapon   X: unequip armor   I/Esc: close",
            fonts.small,
            theme.TEXT_DIM,
            (panel.left + 24, panel.bottom - 30),
        )
