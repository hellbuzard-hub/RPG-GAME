"""Turn text-grid pixel art into pygame surfaces, plus colour helpers."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from functools import lru_cache

import pygame

Color = tuple[int, int, int]
TRANSPARENT = "."


def parse(rows: Sequence[str], palette: Mapping[str, Color]) -> pygame.Surface:
    """Build a transparent surface from ``rows``, one character per pixel.

    ``.`` is transparent; every other character must be a key of ``palette``.

    Raises:
        ValueError: If the rows are ragged/empty or use a character missing
            from the palette.
    """
    if not rows or not rows[0]:
        raise ValueError("Pixel art must have at least one non-empty row")
    width = len(rows[0])
    surface = pygame.Surface((width, len(rows)), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"Row {y} is {len(row)} pixels wide, expected {width}")
        for x, char in enumerate(row):
            if char == TRANSPARENT:
                continue
            if char not in palette:
                raise ValueError(f"Character {char!r} at ({x}, {y}) is not in the palette")
            surface.set_at((x, y), palette[char])
    return surface


def shade(color: Sequence[int], factor: float) -> Color:
    """Darken (``factor`` < 1) or lighten (``factor`` > 1) a colour, clamped to 0-255."""
    r, g, b = (max(0, min(255, round(c * factor))) for c in color[:3])
    return (r, g, b)


def mix(a: Sequence[int], b: Sequence[int], t: float) -> Color:
    """Linear blend from ``a`` (t=0) to ``b`` (t=1)."""
    r, g, bl = (round(x + (y - x) * t) for x, y in zip(a[:3], b[:3], strict=True))
    return (r, g, bl)


@lru_cache(maxsize=256)
def glow(color: Color, radius: int, level: int = 4) -> pygame.Surface:
    """A soft radial glow for additive blending; ``level`` 1-4 sets its brightness."""
    size = radius * 2 + 1
    surface = pygame.Surface((size, size))
    strength = max(0, min(level, 4)) / 4
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - radius, y - radius) / (radius + 0.5)
            k = max(0.0, 1 - d) ** 2 * strength
            surface.set_at((x, y), (round(color[0] * k), round(color[1] * k), round(color[2] * k)))
    return surface


def silhouette(surface: pygame.Surface, color: Color) -> pygame.Surface:
    """A copy of ``surface`` with every opaque pixel set to ``color`` (for hit flashes)."""
    result = surface.copy()
    result.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    result.fill((*color, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return result


def tinted(surface: pygame.Surface, add: Color) -> pygame.Surface:
    """A copy of ``surface`` brightened towards ``add`` (for telegraph glows)."""
    result = surface.copy()
    result.fill((*add, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return result
