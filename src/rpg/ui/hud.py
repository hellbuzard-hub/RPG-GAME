"""Heads-up display: portrait, health/XP, quests, minimap, quick item, prompts and messages."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from rpg.data.definitions import ItemKind, QuestState
from rpg.ui import theme
from rpg.ui.art import markers
from rpg.ui.art.pixelart import shade
from rpg.ui.art.sprites import Facing, SpriteBank
from rpg.world.world import World

MESSAGE_LIFETIME = 4.0
MAX_MESSAGES = 5
MINIMAP_TILE = 3
BANNER_TIME = 3.2
MAX_TRACKED_QUESTS = 3


@dataclass(slots=True)
class _Banner:
    title: str
    subtitle: str
    color: theme.Color
    age: float = 0.0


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
        bottom = surface.get_height() - 30
        for i, message in enumerate(reversed(self._messages)):
            fade = 1.0 - max(0.0, message.age - (MESSAGE_LIFETIME - 1.0))
            theme.draw_text(
                surface,
                message.text,
                font,
                message.color,
                (18, bottom - i * 24),
                "topleft",
                shadow=True,
                alpha=round(255 * fade),
            )


class Hud:
    """Draws the gameplay HUD. Static parts (minimap terrain, portrait) are built once."""

    def __init__(self, fonts: theme.Fonts, sprites: SpriteBank, world: World) -> None:
        self.fonts = fonts
        self.sprites = sprites
        self._time = 0.0
        self._banner: _Banner | None = None
        self._minimap = self._build_minimap(world)
        key = world.player.class_def.id
        self._portrait = pygame.transform.scale_by(sprites.character(key, Facing.DOWN), 3)

    @staticmethod
    def _build_minimap(world: World) -> pygame.Surface:
        tm = world.tilemap
        surface = pygame.Surface((tm.cols * MINIMAP_TILE, tm.rows * MINIMAP_TILE))
        for row in range(tm.rows):
            for col in range(tm.cols):
                tile = tm.tile_at(col, row)
                assert tile is not None
                color = shade(tile.color, 0.7 if tile.solid else 1.0)
                surface.fill(
                    color, (col * MINIMAP_TILE, row * MINIMAP_TILE, MINIMAP_TILE, MINIMAP_TILE)
                )
        return surface

    def show_banner(self, title: str, subtitle: str, color: theme.Color = theme.ACCENT) -> None:
        """Announce something big (a quest started or finished) across the top of the screen."""
        self._banner = _Banner(title, subtitle, color)

    def update(self, dt: float) -> None:
        """Advance HUD animations."""
        self._time += dt
        if self._banner is not None:
            self._banner.age += dt
            if self._banner.age >= BANNER_TIME:
                self._banner = None

    def draw(
        self, surface: pygame.Surface, world: World, log: MessageLog, *, show_prompts: bool = True
    ) -> None:
        """Draw the HUD over the world. ``show_prompts`` is False while a menu is open."""
        self._draw_status(surface, world)
        self._draw_quests(surface, world)
        self._draw_minimap(surface, world)
        self._draw_quick_item(surface, world)
        npc = world.nearest_npc()
        if show_prompts and npc is not None and world.player.is_alive:
            self._draw_prompt(surface, f"Talk to {npc.name}")
        log.draw(surface, self.fonts.small)
        self._draw_banner(surface)

    def _draw_status(self, surface: pygame.Surface, world: World) -> None:
        player = world.player
        stats = player.stats
        fonts = self.fonts
        panel = pygame.Rect(10, 10, 300, 88)
        theme.draw_panel(surface, panel)
        portrait = pygame.Rect(panel.left + 12, panel.top + 12, 64, 64)
        theme.draw_slot(surface, portrait)
        surface.blit(self._portrait, self._portrait.get_rect(center=portrait.center).move(0, -2))
        x = portrait.right + 12
        theme.draw_text(
            surface, player.name, fonts.normal, theme.TEXT, (x, panel.top + 14), shadow=True
        )
        theme.draw_text(
            surface,
            f"Lv {player.level}",
            fonts.normal,
            theme.ACCENT,
            (panel.right - 16, panel.top + 14),
            "topright",
            shadow=True,
        )
        low = player.hp / stats.max_hp < 0.3
        pulse = 0.75 + 0.25 * math.sin(self._time * 8) if low else 1.0
        hp_color = shade((210, 52, 58), pulse)
        theme.draw_bar(
            surface,
            pygame.Rect(x, panel.top + 40, panel.right - x - 16, 16),
            player.hp / stats.max_hp,
            hp_color,
            label=f"{player.hp} / {stats.max_hp}",
            font=fonts.small,
        )
        progression = player.progression
        needed = progression.xp + progression.xp_to_next_level()
        xp = 1.0 if progression.is_max_level else progression.xp / needed
        theme.draw_bar(
            surface, pygame.Rect(x, panel.top + 66, panel.right - x - 16, 7), xp, (226, 182, 72)
        )

    def _draw_minimap(self, surface: pygame.Surface, world: World) -> None:
        mm = self._minimap
        panel = pygame.Rect(
            surface.get_width() - mm.get_width() - 34, 10, mm.get_width() + 24, mm.get_height() + 24
        )
        theme.draw_panel(surface, panel)
        origin = (panel.left + 12, panel.top + 12)
        surface.blit(mm, origin)
        scale = MINIMAP_TILE / world.tilemap.tile_size

        def dot(x: float, y: float, color: theme.Color, size: int = 3) -> None:
            px, py = origin[0] + round(x * scale), origin[1] + round(y * scale)
            surface.fill(color, (px - size // 2, py - size // 2, size, size))

        for npc in world.npcs:
            dot(npc.position.x, npc.position.y, (250, 220, 90))
        for enemy in world.enemies:
            dot(enemy.position.x, enemy.position.y, (230, 60, 60))
        if int(self._time * 3) % 3:
            dot(world.player.position.x, world.player.position.y, (255, 255, 255), 4)
        pygame.draw.rect(surface, theme.OUTLINE, (*origin, mm.get_width(), mm.get_height()), 1)

    def _draw_quick_item(self, surface: pygame.Surface, world: World) -> None:
        inventory = world.player.inventory
        potions = [s for s in inventory.slots if s.item.kind is ItemKind.CONSUMABLE]
        count = sum(s.quantity for s in potions)
        right = surface.get_width() - 10
        slot = pygame.Rect(right - 58, 10 + self._minimap.get_height() + 34, 48, 48)
        theme.draw_slot(surface, slot)
        item_id = potions[0].item.id if potions else "health_potion"
        icon = pygame.transform.scale_by(self.sprites.icon(item_id), 2)
        if not potions:
            icon.set_alpha(70)
        surface.blit(icon, icon.get_rect(center=slot.center))
        theme.draw_text(
            surface,
            f"x{count}",
            self.fonts.small,
            theme.TEXT,
            (slot.right - 2, slot.bottom - 2),
            "bottomright",
            outline=True,
        )
        theme.draw_key(surface, self.fonts.small, "1", (slot.left - 30, slot.top + 13))
        theme.draw_gold(surface, self.fonts.small, world.player.gold, (right - 2, slot.bottom + 10))
        theme.draw_hints(
            surface,
            self.fonts.small,
            [("I", "Bag"), ("L", "Quests"), ("Esc", "Menu")],
            (surface.get_width() - 16, surface.get_height() - 34),
            align_right=True,
        )

    def _draw_prompt(self, surface: pygame.Surface, text: str) -> None:
        fonts = self.fonts
        width = fonts.normal.size(text)[0] + 70
        rect = pygame.Rect(0, 0, width, 40)
        rect.midbottom = (
            surface.get_width() // 2,
            surface.get_height() - 24 + round(math.sin(self._time * 3) * 2),
        )
        theme.draw_panel(surface, rect)
        cap = theme.draw_key(surface, fonts.small, "E", (rect.left + 14, rect.top + 9))
        theme.draw_text(
            surface,
            text,
            fonts.normal,
            theme.TEXT,
            (cap.right + 10, rect.centery),
            "midleft",
            shadow=True,
        )

    def _draw_quests(self, surface: pygame.Surface, world: World) -> None:
        quests = world.quests
        tracked = quests.in_progress()[:MAX_TRACKED_QUESTS]
        if not tracked:
            return
        fonts = self.fonts
        lines: list[tuple[str, pygame.font.Font, theme.Color, int]] = []
        for quest in tracked:
            lines.append((quest.name, fonts.small, theme.ACCENT, 0))
            if quests.state(quest.id) is QuestState.READY:
                giver = world.data.npcs[quest.giver].name
                lines.append((f"Return to {giver}", fonts.small, theme.HEAL, 14))
                continue
            for p in quests.progress(quest.id):
                color = theme.HEAL if p.done else theme.TEXT
                text = f"{p.objective.text}  {p.current}/{p.objective.count}"
                lines.append((text, fonts.small, color, 14))
        panel = pygame.Rect(10, 106, 300, 22 + len(lines) * 19)
        theme.draw_panel(surface, panel, alpha=190)
        y = panel.top + 11
        for text, font, color, indent in lines:
            x = panel.left + 16 + indent
            if indent:
                theme.draw_text(surface, "-", font, theme.TEXT_DIM, (x - 11, y))
            else:
                marker = markers.quest_marker(ready=False)
                surface.blit(pygame.transform.scale_by(marker, 1.5), (x - 9, y + 1))
                x += 4
            theme.draw_text(surface, text, font, color, (x, y), shadow=True)
            y += 19

    def _draw_banner(self, surface: pygame.Surface) -> None:
        banner = self._banner
        if banner is None:
            return
        fade_in = min(1.0, banner.age / 0.25)
        fade_out = min(1.0, (BANNER_TIME - banner.age) / 0.6)
        alpha = max(0.0, min(fade_in, fade_out))
        fonts = self.fonts
        cx = surface.get_width() // 2
        top = 120 - round((1 - fade_in) * 16)
        width = max(fonts.large.size(banner.subtitle)[0], fonts.normal.size(banner.title)[0]) + 120
        rect = pygame.Rect(0, 0, width, 84)
        rect.midtop = (cx, top)
        backing = pygame.Surface(rect.size, pygame.SRCALPHA)
        theme.draw_panel(backing, backing.get_rect())
        backing.set_alpha(round(255 * alpha))
        surface.blit(backing, rect)
        theme.draw_text(
            surface,
            banner.title.upper(),
            fonts.normal,
            banner.color,
            (cx, rect.top + 14),
            "midtop",
            shadow=True,
            alpha=round(255 * alpha),
        )
        theme.draw_text(
            surface,
            banner.subtitle,
            fonts.large,
            theme.TEXT,
            (cx, rect.top + 40),
            "midtop",
            outline=True,
            alpha=round(255 * alpha),
        )
