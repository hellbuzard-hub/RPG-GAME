"""Inventory and equipment overlay."""

from __future__ import annotations

import math
from collections.abc import Callable

import pygame

from rpg.core.errors import GameError
from rpg.data.definitions import EquipSlot, ItemDef, ItemKind
from rpg.entities.player import Player
from rpg.systems.item_use import unequip, use_item
from rpg.ui import input as keys
from rpg.ui import theme
from rpg.ui.art.sprites import Facing
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import CONFIRM_KEYS, DOWN_KEYS, LEFT_KEYS, RIGHT_KEYS, UP_KEYS

UNEQUIP_KEYS = {pygame.K_z: EquipSlot.WEAPON, pygame.K_x: EquipSlot.ARMOR}
GRID_COLUMNS = 4
SLOT_SIZE = 64
SLOT_GAP = 8


def describe_effect(item: ItemDef) -> str:
    """One-line summary of what an item does, e.g. "ATK +6  CRIT +5%"."""
    if item.kind is ItemKind.CONSUMABLE:
        return f"Restores {item.heal} HP"
    if item.kind is ItemKind.MATERIAL:
        return f"Crafting material - worth {item.value}g"
    b = item.bonus
    parts = [
        (b.attack, "ATK", "{:+d}"),
        (b.defense, "DEF", "{:+d}"),
        (b.max_hp, "HP", "{:+d}"),
        (round(b.speed), "SPD", "{:+d}"),
    ]
    text = [f"{name} {fmt.format(value)}" for value, name, fmt in parts if value]
    if b.crit_chance:
        text.append(f"CRIT {b.crit_chance:+.0%}")
    return "   ".join(text)


class InventoryScene(Scene):
    """Browse items, use or equip them, and unequip gear. The game is paused meanwhile."""

    overlay = True

    def __init__(self, ctx: AppContext, player: Player) -> None:
        super().__init__(ctx)
        self.player = player
        self.selected = 0
        self.status = ""
        self._time = 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        """Move around the grid, use, unequip or close."""
        if event.type != pygame.KEYDOWN:
            return
        count = len(self.player.inventory.slots)
        key = event.key
        if key in keys.INVENTORY or key in keys.PAUSE:
            self.ctx.scenes.pop()
        elif count and key in LEFT_KEYS:
            self.selected = (self.selected - 1) % count
        elif count and key in RIGHT_KEYS:
            self.selected = (self.selected + 1) % count
        elif count and key in UP_KEYS:
            self.selected = max(0, self.selected - GRID_COLUMNS)
        elif count and key in DOWN_KEYS:
            self.selected = min(count - 1, self.selected + GRID_COLUMNS)
        elif count and key in CONFIRM_KEYS:
            self._run(lambda: use_item(self.player, self.selected))
        elif key in UNEQUIP_KEYS:
            slot = UNEQUIP_KEYS[key]
            self._run(lambda: unequip(self.player, slot))

    def _run(self, action: Callable[[], str]) -> None:
        try:
            self.status = action()
        except GameError as exc:
            self.status = str(exc)
        count = len(self.player.inventory.slots)
        self.selected = min(self.selected, max(0, count - 1))

    def update(self, dt: float) -> None:
        """Animate the character preview."""
        self._time += dt

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the item grid, character, equipment, stats and item details."""
        theme.dim_screen(surface, 170)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        panel = pygame.Rect(40, 36, w - 80, h - 72)
        theme.draw_panel(surface, panel)
        inventory = self.player.inventory
        theme.draw_text(
            surface,
            "Inventory",
            fonts.large,
            theme.ACCENT,
            (panel.left + 26, panel.top + 20),
            shadow=True,
        )
        theme.draw_text(
            surface,
            f"{len(inventory.slots)}/{inventory.capacity}",
            fonts.small,
            theme.TEXT_DIM,
            (panel.left + 26 + GRID_COLUMNS * (SLOT_SIZE + SLOT_GAP) - SLOT_GAP, panel.top + 30),
            "topright",
        )
        theme.draw_gold(surface, fonts.normal, self.player.gold, (panel.right - 26, panel.top + 30))
        grid_top = panel.top + 66
        for i in range(inventory.capacity):
            col, row = i % GRID_COLUMNS, i // GRID_COLUMNS
            rect = pygame.Rect(
                panel.left + 26 + col * (SLOT_SIZE + SLOT_GAP),
                grid_top + row * (SLOT_SIZE + SLOT_GAP),
                SLOT_SIZE,
                SLOT_SIZE,
            )
            filled = i < len(inventory.slots)
            theme.draw_slot(surface, rect, selected=filled and i == self.selected)
            if filled:
                slot = inventory.slots[i]
                icon = pygame.transform.scale_by(self.ctx.sprites.icon(slot.item.id), 3)
                surface.blit(icon, icon.get_rect(center=rect.center))
                if slot.quantity > 1:
                    theme.draw_text(
                        surface,
                        str(slot.quantity),
                        fonts.small,
                        theme.TEXT,
                        (rect.right - 4, rect.bottom - 3),
                        "bottomright",
                        outline=True,
                    )

        right = panel.left + 26 + GRID_COLUMNS * (SLOT_SIZE + SLOT_GAP) + 24
        self._draw_character(surface, pygame.Rect(right, grid_top, 120, 136))
        self._draw_equipment(surface, right + 136, grid_top)
        self._draw_stats(surface, right + 136, grid_top + 136)
        if inventory.slots:
            self._draw_details(
                surface,
                inventory.slots[self.selected].item,
                pygame.Rect(right, grid_top + 200, panel.right - right - 24, 110),
            )

        if self.status:
            theme.draw_text(
                surface,
                self.status,
                fonts.normal,
                theme.HEAL,
                (panel.left + 26, panel.bottom - 72),
                shadow=True,
            )
        theme.draw_hints(
            surface,
            fonts.small,
            [
                ("Arrows", "Select"),
                ("Enter", "Use / Equip"),
                ("Z", "Unequip weapon"),
                ("X", "Unequip armor"),
                ("I", "Close"),
            ],
            (panel.left + 26, panel.bottom - 40),
        )

    def _draw_character(self, surface: pygame.Surface, box: pygame.Rect) -> None:
        theme.draw_slot(surface, box)
        frame = 1 + int(self._time * 4) % 2
        sprite = self.ctx.sprites.character(self.player.class_def.id, Facing.DOWN, frame)
        image = pygame.transform.scale_by(sprite, 6)
        bob = round(math.sin(self._time * 2) * 2)
        surface.blit(image, image.get_rect(center=box.center).move(0, bob))

    def _draw_equipment(self, surface: pygame.Surface, x: int, y: int) -> None:
        fonts = self.ctx.fonts
        for row, slot_kind in enumerate(EquipSlot):
            rect = pygame.Rect(x, y + row * 70, SLOT_SIZE, SLOT_SIZE)
            theme.draw_slot(surface, rect)
            item = self.player.equipment.get(slot_kind)
            label_x = rect.right + 12
            theme.draw_text(
                surface,
                slot_kind.value.title(),
                fonts.small,
                theme.TEXT_DIM,
                (label_x, rect.top + 12),
            )
            if item is None:
                theme.draw_text(
                    surface, "(empty)", fonts.normal, theme.TEXT_DIM, (label_x, rect.top + 32)
                )
                continue
            icon = pygame.transform.scale_by(self.ctx.sprites.icon(item.id), 3)
            surface.blit(icon, icon.get_rect(center=rect.center))
            theme.draw_text(
                surface, item.name, fonts.normal, theme.TEXT, (label_x, rect.top + 32), shadow=True
            )

    def _draw_stats(self, surface: pygame.Surface, x: int, y: int) -> None:
        fonts = self.ctx.fonts
        p = self.player
        s = p.stats
        rows = [
            ("HP", f"{p.hp}/{s.max_hp}"),
            ("ATK", str(s.attack)),
            ("DEF", str(s.defense)),
            ("SPD", f"{s.speed:.0f}"),
            ("CRIT", f"{s.crit_chance:.0%}"),
            ("NEXT", f"{p.progression.xp_to_next_level()} xp"),
        ]
        for i, (label, value) in enumerate(rows):
            cx, cy = x + (i % 2) * 130, y + (i // 2) * 22
            theme.draw_text(surface, label, fonts.small, theme.TEXT_DIM, (cx, cy))
            theme.draw_text(surface, value, fonts.small, theme.TEXT, (cx + 46, cy))

    def _draw_details(self, surface: pygame.Surface, item: ItemDef, box: pygame.Rect) -> None:
        fonts = self.ctx.fonts
        pygame.draw.line(surface, theme.GOLD_DARK, box.topleft, box.topright)
        colors = {
            ItemKind.CONSUMABLE: theme.HEAL,
            ItemKind.WEAPON: theme.ACCENT,
            ItemKind.ARMOR: (140, 180, 240),
        }
        theme.draw_text(
            surface,
            item.name,
            fonts.large,
            colors.get(item.kind, theme.TEXT),
            (box.left, box.top + 12),
            shadow=True,
        )
        theme.draw_text(
            surface, describe_effect(item), fonts.small, theme.ACCENT, (box.left, box.top + 46)
        )
        y = box.top + 70
        for line in theme.wrap_text(item.description, fonts.small, box.width):
            theme.draw_text(surface, line, fonts.small, theme.TEXT, (box.left, y))
            y += 20
