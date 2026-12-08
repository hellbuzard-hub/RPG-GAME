"""Describing items for the UI: stat lines, comparisons and rarity labels."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from rpg.data.definitions import ItemDef, ItemKind
from rpg.entities.player import Player
from rpg.entities.stats import Stats
from rpg.ui import theme

STATS: tuple[tuple[str, str], ...] = (
    ("attack", "ATK"),
    ("defense", "DEF"),
    ("max_hp", "HP"),
    ("speed", "SPD"),
    ("crit_chance", "CRIT"),
)


@dataclass(frozen=True, slots=True)
class StatLine:
    """One stat of an item, and how it compares with what is equipped."""

    label: str
    value: str
    change: str
    change_color: theme.Color


def _format(stat: str, value: float) -> str:
    if stat == "crit_chance":
        return f"{value:+.0%}"
    return f"{round(value):+d}"


def _get(stats: Stats, stat: str) -> float:
    value: float = getattr(stats, stat)
    return value


def stat_lines(item: ItemDef, equipped: ItemDef | None) -> list[StatLine]:
    """An equipment item's bonuses, each with the change versus ``equipped``.

    Stats the item doesn't have are listed only if equipping it would lose them.
    """
    mine = item.bonus
    theirs = equipped.bonus if equipped is not None else Stats()
    lines = []
    for stat, label in STATS:
        value, other = _get(mine, stat), _get(theirs, stat)
        if not value and not other:
            continue
        delta = value - other
        shown = round(delta * 100) if stat == "crit_chance" else round(delta)
        if equipped is None or item is equipped or shown == 0:
            change, color = "", theme.TEXT_DIM
        else:
            change = _format(stat, delta)
            color = theme.HEAL if delta > 0 else theme.DANGER
        lines.append(StatLine(label, _format(stat, value), change, color))
    return lines


def summary(item: ItemDef) -> str:
    """One-line description of what an item does."""
    if item.kind is ItemKind.CONSUMABLE:
        return f"Restores {item.heal} HP"
    if item.kind is ItemKind.MATERIAL:
        return f"Crafting material - worth {item.value}g"
    return "   ".join(f"{line.label} {line.value}" for line in stat_lines(item, None))


def rarity_label(item: ItemDef) -> str:
    """E.g. "Rare weapon - level 3", or "Weapon" for a content item."""
    kind = item.kind.value.title()
    if item.level:
        return f"{item.rarity.value.title()} {kind.lower()} - level {item.level}"
    return kind


def name_color(item: ItemDef) -> theme.Color:
    """Colour for an item's name: always its rarity, so colours mean one thing everywhere."""
    return theme.RARITY[item.rarity]


def equipped_for(player: Player, item: ItemDef) -> ItemDef | None:
    """What the player has in the slot ``item`` would go into."""
    return player.equipment.get(item.slot) if item.slot is not None else None


def draw_item_details(
    surface: pygame.Surface,
    fonts: theme.Fonts,
    item: ItemDef,
    player: Player,
    box: pygame.Rect,
) -> int:
    """Name, type, stats (compared with the equipped piece) and description.

    Returns:
        The y coordinate just below what was drawn.
    """
    theme.draw_text(surface, item.name, fonts.large, name_color(item), box.topleft, shadow=True)
    y = box.top + 36
    theme.draw_text(surface, rarity_label(item), fonts.small, theme.TEXT_DIM, (box.left, y))
    y += 24
    if item.slot is not None:
        equipped = equipped_for(player, item)
        lines = stat_lines(item, equipped)
        for i, line in enumerate(lines):
            x = box.left + (i % 2) * (box.width // 2)
            row_y = y + (i // 2) * 22
            theme.draw_text(surface, line.label, fonts.small, theme.TEXT_DIM, (x, row_y))
            value = theme.draw_text(surface, line.value, fonts.small, theme.TEXT, (x + 44, row_y))
            if line.change:
                theme.draw_text(
                    surface,
                    f"({line.change})",
                    fonts.small,
                    line.change_color,
                    (value.right + 6, row_y),
                )
        y += ((len(lines) + 1) // 2) * 22 + 4
        if equipped is not None and equipped is not item and lines:
            theme.draw_text(
                surface, f"vs. {equipped.name}", fonts.small, theme.TEXT_DIM, (box.left, y)
            )
            y += 22
    else:
        theme.draw_text(surface, summary(item), fonts.small, theme.ACCENT, (box.left, y))
        y += 24
    for text in theme.wrap_text(item.description, fonts.small, box.width):
        theme.draw_text(surface, text, fonts.small, theme.TEXT, (box.left, y))
        y += 20
    return y
