"""Small indicator glyphs drawn above characters and in the HUD.

Glyph shapes are drawn without an outline; :func:`outlined` adds a one-pixel
dark border around them so they read on any background.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache

import pygame

from rpg.ui.art.pixelart import TRANSPARENT, Color, parse

OUTLINE = "o"

WINDUP = ("y", "y", "y", ".", "y")
"""Shown over an enemy that is about to strike."""
TALK = (".ooooooo.", "owwwwwwwo", "owdwdwdwo", "owwwwwwwo", ".oooowoo.", "....oo...")
"""Speech bubble over the NPC the player can talk to."""
QUEST_AVAILABLE = ("yyy", "yyy", "yyy", "yYy", ".Y.", "...", "yYy", "yYy")
QUEST_READY = (
    ".yyy.",
    "yY.yY",
    "...yY",
    "..yY.",
    ".yY..",
    ".....",
    ".yY..",
    ".yY..",
)
COIN = ("..yyy..", ".yywyY.", "yywyyYY", "yyyyyYY", "yyyyyYY", ".yYYYY.", "..YYY..")

_GOLD: dict[str, Color] = {"o": (60, 30, 14), "y": (255, 214, 80), "Y": (214, 150, 40)}
_ALERT: dict[str, Color] = {"o": (90, 20, 20), "y": (255, 214, 80)}
_COIN: dict[str, Color] = {**_GOLD, "w": (255, 250, 220)}
_BUBBLE: dict[str, Color] = {"o": (40, 34, 44), "w": (244, 240, 230), "d": (40, 34, 44)}


def outlined(rows: Sequence[str]) -> list[str]:
    """Return ``rows`` grown by one pixel per side, with an outline around every pixel."""
    width, height = len(rows[0]) + 2, len(rows) + 2
    grid = [[TRANSPARENT] * width for _ in range(height)]
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char == TRANSPARENT:
                continue
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if grid[y + 1 + dy][x + 1 + dx] == TRANSPARENT:
                        grid[y + 1 + dy][x + 1 + dx] = OUTLINE
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char != TRANSPARENT:
                grid[y + 1][x + 1] = char
    return ["".join(row) for row in grid]


@cache
def windup_marker() -> pygame.Surface:
    """Red-outlined "!" for an enemy winding up an attack."""
    return parse(outlined(WINDUP), _ALERT)


@cache
def talk_bubble() -> pygame.Surface:
    """Speech bubble for the NPC in talking range."""
    return parse(TALK, _BUBBLE)


@cache
def quest_marker(ready: bool) -> pygame.Surface:
    """Gold "?" over a giver with a quest to hand in, or "!" over one with a quest to give."""
    return parse(outlined(QUEST_READY if ready else QUEST_AVAILABLE), _GOLD)


@cache
def coin() -> pygame.Surface:
    """A small gold coin for showing money."""
    return parse(outlined(COIN), _COIN)
