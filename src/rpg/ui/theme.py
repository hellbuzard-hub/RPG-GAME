"""Colours, fonts and small drawing helpers shared by every screen."""

from __future__ import annotations

from typing import Literal

import pygame

Color = tuple[int, int, int]

BACKGROUND: Color = (16, 14, 20)
TEXT: Color = (236, 230, 214)
TEXT_DIM: Color = (150, 144, 132)
ACCENT: Color = (232, 170, 70)
DANGER: Color = (214, 70, 60)
HEAL: Color = (110, 210, 120)
XP: Color = (90, 150, 230)
PANEL: tuple[int, int, int, int] = (20, 18, 26, 225)
PANEL_BORDER: Color = (120, 100, 70)
OUTLINE: Color = (16, 12, 20)
_OUTLINE_OFFSETS = ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1))

Anchor = Literal["topleft", "midtop", "center", "topright", "midleft", "midbottom"]


class Fonts:
    """The game's font sizes, using pygame's built-in font so no assets are needed."""

    def __init__(self) -> None:
        self.small = pygame.font.Font(None, 20)
        self.normal = pygame.font.Font(None, 26)
        self.large = pygame.font.Font(None, 40)
        self.title = pygame.font.Font(None, 84)


def draw_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: Color,
    pos: tuple[float, float],
    anchor: Anchor = "topleft",
    *,
    shadow: bool = False,
    outline: bool = False,
    alpha: int = 255,
) -> pygame.Rect:
    """Render ``text`` with its ``anchor`` point at ``pos``; returns the drawn rect.

    ``shadow`` adds a drop shadow and ``outline`` a dark border, both for
    legibility over busy backgrounds. ``alpha`` fades the whole label.
    """
    image = font.render(text, True, color)
    rect = image.get_rect(**{anchor: (round(pos[0]), round(pos[1]))})
    if shadow or outline:
        dark = font.render(text, True, OUTLINE)
        if alpha < 255:
            dark.set_alpha(alpha)
        offsets = _OUTLINE_OFFSETS if outline else ((2, 2),)
        for dx, dy in offsets:
            surface.blit(dark, rect.move(dx, dy))
    if alpha < 255:
        image.set_alpha(alpha)
    surface.blit(image, rect)
    return rect


def draw_panel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Draw a translucent framed panel."""
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill(PANEL)
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, PANEL_BORDER, rect, width=2, border_radius=4)


def draw_bar(surface: pygame.Surface, rect: pygame.Rect, fraction: float, color: Color) -> None:
    """Draw a horizontal fill bar (health, XP) with ``fraction`` in 0-1 filled."""
    pygame.draw.rect(surface, (40, 36, 44), rect, border_radius=3)
    filled = rect.copy()
    filled.width = round(rect.width * max(0.0, min(fraction, 1.0)))
    if filled.width:
        pygame.draw.rect(surface, color, filled, border_radius=3)
    pygame.draw.rect(surface, PANEL_BORDER, rect, width=1, border_radius=3)


def wrap_text(text: str, font: pygame.font.Font, width: int) -> list[str]:
    """Split ``text`` into lines that fit within ``width`` pixels."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if font.size(candidate)[0] <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def dim_screen(surface: pygame.Surface, alpha: int = 150) -> None:
    """Darken everything already drawn, used behind overlays."""
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, alpha))
    surface.blit(shade, (0, 0))
