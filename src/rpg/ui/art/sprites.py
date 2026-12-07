"""Builds and caches every sprite frame and icon."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

import pygame

from rpg.ui.art.characters import (
    BODY_FRONT,
    BODY_SIDE,
    HEAD_DOWN,
    HEAD_SIDE,
    HEAD_UP,
    LEGS_FRONT,
    LEGS_SIDE,
    CharacterArt,
    HumanoidStyle,
    Pixel,
)
from rpg.ui.art.items import ICONS
from rpg.ui.art.pixelart import parse, silhouette

WALK_FRAMES = 3


class Facing(StrEnum):
    """The four directions a sprite can face."""

    DOWN = "down"
    UP = "up"
    LEFT = "left"
    RIGHT = "right"

    @classmethod
    def from_vector(cls, x: float, y: float) -> Facing:
        """Pick the facing closest to a direction vector (vertical wins ties)."""
        if abs(x) > abs(y):
            return cls.RIGHT if x > 0 else cls.LEFT
        return cls.DOWN if y >= 0 else cls.UP


def _with_extras(rows: Sequence[str], extras: Sequence[Pixel]) -> list[str]:
    grid = [list(row) for row in rows]
    for x, y, key in extras:
        grid[y][x] = key
    return ["".join(row) for row in grid]


class SpriteBank:
    """Creates sprite surfaces on first use and caches them.

    Character frames are 16x16; walking uses frames 1 and 2, standing frame 0.
    Left-facing frames are mirrored right-facing ones.
    """

    def __init__(self, art: CharacterArt | None = None) -> None:
        self.art = art or CharacterArt()
        self._cache: dict[tuple[str, ...], pygame.Surface] = {}

    def has_character(self, key: str) -> bool:
        """True if ``key`` (a class, enemy or NPC id) has art."""
        return self.art.has(key)

    def has_icon(self, item_id: str) -> bool:
        """True if ``item_id`` has an icon."""
        return item_id in ICONS

    def character(self, key: str, facing: Facing, frame: int = 0) -> pygame.Surface:
        """The frame of ``key`` facing ``facing``. Raises KeyError if there is no art."""
        cache_key = ("char", key, facing.value, str(frame))
        if cache_key not in self._cache:
            self._cache[cache_key] = self._build_character(key, facing, frame)
        return self._cache[cache_key]

    def flash(self, key: str, facing: Facing, frame: int = 0) -> pygame.Surface:
        """An all-white version of a frame, shown for an instant when hit."""
        cache_key = ("flash", key, facing.value, str(frame))
        if cache_key not in self._cache:
            self._cache[cache_key] = silhouette(self.character(key, facing, frame), (255, 255, 255))
        return self._cache[cache_key]

    def icon(self, item_id: str) -> pygame.Surface:
        """The 16x16 icon for ``item_id``. Raises KeyError if there is none."""
        cache_key = ("icon", item_id)
        if cache_key not in self._cache:
            icon = ICONS[item_id]
            self._cache[cache_key] = parse(icon.rows, icon.palette)
        return self._cache[cache_key]

    def _build_character(self, key: str, facing: Facing, frame: int) -> pygame.Surface:
        if key in self.art.humanoids:
            surface = self._build_humanoid(self.art.humanoids[key], facing, frame)
        else:
            beast = self.art.beasts[key]
            rows = beast.frames[frame % len(beast.frames)]
            surface = parse(rows, beast.palette)
        if facing is Facing.LEFT:
            surface = pygame.transform.flip(surface, True, False)
        return surface

    @staticmethod
    def _build_humanoid(style: HumanoidStyle, facing: Facing, frame: int) -> pygame.Surface:
        step = frame % WALK_FRAMES
        if facing in (Facing.LEFT, Facing.RIGHT):
            rows = [*HEAD_SIDE, *BODY_SIDE, *LEGS_SIDE[step]]
            extras = style.extras_side
        elif facing is Facing.UP:
            rows = [*HEAD_UP, *BODY_FRONT, *LEGS_FRONT[step]]
            extras = style.extras_back
        else:
            rows = [*HEAD_DOWN, *BODY_FRONT, *LEGS_FRONT[step]]
            extras = style.extras_front
        return parse(_with_extras(rows, extras), style.palette)
