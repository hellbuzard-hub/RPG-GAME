"""Colours, fonts and small drawing helpers shared by every screen."""

from __future__ import annotations

from typing import Literal

import pygame

from rpg.data.definitions import Rarity
from rpg.ui.art.markers import coin

Color = tuple[int, int, int]

BACKGROUND: Color = (16, 14, 20)
TEXT: Color = (236, 230, 214)
TEXT_DIM: Color = (150, 144, 132)
ACCENT: Color = (232, 170, 70)
DANGER: Color = (214, 70, 60)
HEAL: Color = (110, 210, 120)
XP: Color = (90, 150, 230)
RARITY: dict[Rarity, Color] = {
    Rarity.COMMON: TEXT,
    Rarity.UNCOMMON: (120, 220, 130),
    Rarity.RARE: (110, 165, 255),
    Rarity.EPIC: (205, 130, 255),
    Rarity.LEGENDARY: (255, 176, 60),
}
"""Text and frame colour for each item rarity."""
PANEL: tuple[int, int, int, int] = (20, 18, 26, 225)
PANEL_BORDER: Color = (120, 100, 70)
OUTLINE: Color = (16, 12, 20)
_OUTLINE_OFFSETS = ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1))

Anchor = Literal[
    "topleft", "midtop", "center", "topright", "midleft", "midright", "midbottom", "bottomright"
]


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


GOLD: Color = (196, 156, 84)
GOLD_DARK: Color = (110, 82, 44)
PANEL_TOP: Color = (40, 32, 48)
PANEL_BOTTOM: Color = (22, 18, 28)
SLOT: Color = (16, 13, 20)

_panel_cache: dict[tuple[int, int, int], pygame.Surface] = {}


def _build_panel(width: int, height: int, alpha: int) -> pygame.Surface:
    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        t = y / max(1, height - 1)
        row = tuple(round(a + (b - a) * t) for a, b in zip(PANEL_TOP, PANEL_BOTTOM, strict=True))
        pygame.draw.line(panel, (*row, alpha), (0, y), (width - 1, y))
    rect = panel.get_rect()
    pygame.draw.rect(panel, OUTLINE, rect, width=2, border_radius=6)
    pygame.draw.rect(panel, GOLD_DARK, rect.inflate(-4, -4), width=1, border_radius=5)
    pygame.draw.rect(panel, GOLD, rect.inflate(-6, -6), width=1, border_radius=4)
    pygame.draw.line(panel, (255, 255, 255, 18), (8, 4), (width - 9, 4))
    for cx, cy in ((5, 5), (width - 6, 5), (5, height - 6), (width - 6, height - 6)):
        pygame.draw.polygon(panel, GOLD, [(cx, cy - 3), (cx + 3, cy), (cx, cy + 3), (cx - 3, cy)])
    return panel


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 238) -> None:
    """Draw a framed panel with a gradient fill, gold trim and corner studs (cached by size)."""
    key = (rect.width, rect.height, alpha)
    if key not in _panel_cache:
        _panel_cache[key] = _build_panel(rect.width, rect.height, alpha)
    surface.blit(_panel_cache[key], rect.topleft)


def draw_slot(
    surface: pygame.Surface,
    rect: pygame.Rect,
    *,
    selected: bool = False,
    rarity: Rarity = Rarity.COMMON,
) -> None:
    """A recessed square for an item or portrait; uncommon and better items get a coloured frame."""
    pygame.draw.rect(surface, SLOT, rect, border_radius=4)
    pygame.draw.line(surface, (0, 0, 0), rect.topleft, (rect.right - 1, rect.top), 2)
    if rarity is not Rarity.COMMON:
        glow_color = RARITY[rarity]
        inner = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(inner, (*glow_color, 40), inner.get_rect(), border_radius=4)
        surface.blit(inner, rect)
        pygame.draw.rect(surface, glow_color, rect.inflate(-4, -4), width=1, border_radius=3)
    pygame.draw.rect(
        surface,
        GOLD if selected else (70, 58, 74),
        rect,
        width=2 if selected else 1,
        border_radius=4,
    )
    if selected:
        pygame.draw.rect(surface, (255, 226, 150), rect.inflate(4, 4), width=1, border_radius=6)


def draw_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fraction: float,
    color: Color,
    *,
    label: str = "",
    font: pygame.font.Font | None = None,
) -> None:
    """A bevelled fill bar (health, XP) with an optional centred label."""
    pygame.draw.rect(surface, OUTLINE, rect.inflate(4, 4), border_radius=4)
    pygame.draw.rect(surface, (48, 36, 46), rect, border_radius=3)
    width = round(rect.width * max(0.0, min(fraction, 1.0)))
    if width:
        fill = pygame.Rect(rect.left, rect.top, width, rect.height)
        pygame.draw.rect(surface, color, fill, border_radius=3)
        light = tuple(min(255, round(c * 1.35)) for c in color)
        dark = tuple(round(c * 0.7) for c in color)
        pygame.draw.line(
            surface, light, (fill.left + 2, fill.top + 1), (fill.right - 3, fill.top + 1)
        )
        bottom = fill.bottom - 2
        pygame.draw.line(surface, dark, (fill.left + 2, bottom), (fill.right - 3, bottom))
    if label and font is not None:
        draw_text(surface, label, font, TEXT, rect.center, "center", outline=True)


def draw_key(
    surface: pygame.Surface, font: pygame.font.Font, key: str, pos: tuple[int, int]
) -> pygame.Rect:
    """A small keyboard keycap with ``key`` on it; ``pos`` is its top-left. Returns its rect."""
    label = font.render(key, True, OUTLINE)
    rect = pygame.Rect(pos, (max(22, label.get_width() + 10), 22))
    pygame.draw.rect(surface, (110, 100, 96), rect.move(0, 2), border_radius=4)
    pygame.draw.rect(surface, (232, 224, 208), rect, border_radius=4)
    surface.blit(label, label.get_rect(center=rect.center))
    return rect


HINT_GAP = 18


def hints_width(font: pygame.font.Font, hints: list[tuple[str, str]]) -> int:
    """Width in pixels of the row :func:`draw_hints` would draw."""
    widths = [max(22, font.size(k)[0] + 10) + 6 + font.size(a)[0] for k, a in hints]
    return sum(widths) + HINT_GAP * (len(hints) - 1)


def draw_hints(
    surface: pygame.Surface,
    font: pygame.font.Font,
    hints: list[tuple[str, str]],
    pos: tuple[int, int],
    *,
    align_right: bool = False,
) -> None:
    """A row of ``[key] action`` hints starting at ``pos`` (or ending there if ``align_right``)."""
    x, y = pos
    if align_right:
        x -= hints_width(font, hints)
    for key, action in hints:
        cap = draw_key(surface, font, key, (x, y))
        text = draw_text(surface, action, font, TEXT_DIM, (cap.right + 6, cap.centery), "midleft")
        x = text.right + HINT_GAP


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


def draw_gold(
    surface: pygame.Surface, font: pygame.font.Font, amount: int, topright: tuple[int, int]
) -> pygame.Rect:
    """Draw "<coin> N gold" right-aligned at ``topright``; returns the area used."""
    label = draw_text(surface, f"{amount} gold", font, TEXT, topright, "topright", shadow=True)
    icon = pygame.transform.scale_by(coin(), 2)
    icon_rect = icon.get_rect(midright=(label.left - 8, label.centery))
    surface.blit(icon, icon_rect)
    return label.union(icon_rect)
