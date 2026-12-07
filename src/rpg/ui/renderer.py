"""Draws the world with simple shapes, so the game needs no art assets."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from rpg.core.geometry import Rect, Vec2
from rpg.entities.character import Character
from rpg.entities.enemy import AiState
from rpg.systems.combat import attack_area
from rpg.ui import theme
from rpg.ui.camera import Camera
from rpg.world.world import World

SWING_DURATION = 0.12
FLOATING_TEXT_LIFETIME = 0.9


@dataclass(slots=True)
class FloatingText:
    """A short-lived label (damage numbers, "LEVEL UP") that drifts upward."""

    text: str
    position: Vec2
    color: theme.Color
    age: float = 0.0


class WorldRenderer:
    """Renders one :class:`World`. The static tile map is pre-rendered once."""

    def __init__(self, world: World, fonts: theme.Fonts) -> None:
        self.world = world
        self.fonts = fonts
        self._map_surface = self._render_map()
        self._swing_left = 0.0
        self._floating: list[FloatingText] = []

    # --- effects ---------------------------------------------------------------

    def show_swing(self) -> None:
        """Flash the player's attack area."""
        self._swing_left = SWING_DURATION

    def add_floating_text(self, text: str, position: Vec2, color: theme.Color) -> None:
        """Spawn a floating label at a world position."""
        self._floating.append(FloatingText(text, position, color))

    def update(self, dt: float) -> None:
        """Advance visual effects."""
        self._swing_left = max(0.0, self._swing_left - dt)
        for label in self._floating:
            label.age += dt
        self._floating = [f for f in self._floating if f.age < FLOATING_TEXT_LIFETIME]

    # --- drawing ---------------------------------------------------------------

    def _render_map(self) -> pygame.Surface:
        tilemap = self.world.tilemap
        ts = tilemap.tile_size
        surface = pygame.Surface(tilemap.pixel_size)
        for row in range(tilemap.rows):
            for col in range(tilemap.cols):
                tile = tilemap.tile_at(col, row)
                assert tile is not None
                rect = pygame.Rect(col * ts, row * ts, ts, ts)
                self._draw_tile(surface, rect, tile.name, tile.color, (col * 7 + row * 13) % 5)
        return surface

    @staticmethod
    def _draw_tile(
        surface: pygame.Surface, rect: pygame.Rect, name: str, color: theme.Color, noise: int
    ) -> None:
        """Draw one tile. Known tile names get a little decoration; others are flat."""
        shade = tuple(max(0, min(255, c + (noise - 2) * 3)) for c in color)
        pygame.draw.rect(surface, shade, rect)
        dark = tuple(max(0, c - 25) for c in color)
        if name == "Tree":
            pygame.draw.rect(surface, (60, 104, 54), rect)
            pygame.draw.circle(surface, color, rect.center, rect.width // 2 - 1)
            pygame.draw.circle(surface, dark, rect.center, rect.width // 2 - 1, width=2)
        elif name == "Wall":
            for y in range(rect.top + 8, rect.bottom, 8):
                pygame.draw.line(surface, dark, (rect.left, y), (rect.right - 1, y))
        elif name == "Water":
            y = rect.top + 8 + noise * 3
            pygame.draw.line(surface, (90, 140, 200), (rect.left + 6, y), (rect.left + 18, y), 2)
        elif name == "Bridge":
            for x in range(rect.left, rect.right, 8):
                pygame.draw.line(surface, dark, (x, rect.top), (x, rect.bottom - 1))
        elif name == "Grass" and noise == 0:
            pygame.draw.line(
                surface, dark, (rect.left + 10, rect.top + 20), (rect.left + 12, rect.top + 15)
            )

    def _screen_rect(self, rect: Rect, camera: Camera) -> pygame.Rect:
        x, y = camera.to_screen(Vec2(rect.x, rect.y))
        return pygame.Rect(x, y, round(rect.width), round(rect.height))

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        """Draw the map, entities and effects as seen through ``camera``."""
        surface.blit(self._map_surface, camera.to_screen(Vec2()))
        for pickup in self.world.pickups:
            cx, cy = camera.to_screen(pickup.position)
            bob = math.sin(self.world.elapsed * 5) * 2
            points = [
                (cx, cy - 7 + bob),
                (cx + 6, cy + bob),
                (cx, cy + 7 + bob),
                (cx - 6, cy + bob),
            ]
            pygame.draw.polygon(surface, (250, 220, 90), points)
            pygame.draw.polygon(surface, (120, 90, 20), points, width=1)
        nearest = self.world.nearest_npc()
        for npc in self.world.npcs:
            center = camera.to_screen(npc.position)
            pygame.draw.circle(surface, npc.definition.color, center, npc.size // 2)
            pygame.draw.circle(surface, (30, 24, 30), center, npc.size // 2, width=2)
            if npc is nearest:
                theme.draw_text(
                    surface,
                    npc.name,
                    self.fonts.small,
                    theme.TEXT,
                    (center[0], center[1] - npc.size),
                    "midbottom",
                )
        for enemy in self.world.enemies:
            winding_up = enemy.state is AiState.WINDUP
            self._draw_character(surface, camera, enemy, enemy.definition.color, winding_up)
            if enemy.hp < enemy.stats.max_hp:
                box = self._screen_rect(enemy.hitbox, camera)
                bar = pygame.Rect(box.left, box.top - 7, box.width, 4)
                theme.draw_bar(surface, bar, enemy.hp / enemy.stats.max_hp, theme.DANGER)
        player = self.world.player
        if self._swing_left > 0:
            area = attack_area(
                player.position,
                player.facing,
                player.size,
                self.world.data.config.player_attack_range,
            )
            swing = pygame.Surface((round(area.width), round(area.height)), pygame.SRCALPHA)
            swing.fill((255, 240, 200, 110))
            surface.blit(swing, self._screen_rect(area, camera))
        self._draw_character(
            surface, camera, player, player.class_def.color, False, border=theme.ACCENT
        )
        for label in self._floating:
            rise = label.age * 40
            pos = camera.to_screen(label.position - Vec2(0, 18 + rise))
            theme.draw_text(surface, label.text, self.fonts.normal, label.color, pos, "center")

    def _draw_character(
        self,
        surface: pygame.Surface,
        camera: Camera,
        character: Character,
        color: theme.Color,
        highlight: bool,
        border: theme.Color = (20, 16, 20),
    ) -> None:
        # Flicker while invulnerable so hits are readable.
        if character.is_invulnerable and int(character.invulnerable_left * 20) % 2:
            return
        if not character.is_alive:
            color = (80, 70, 70)
        rect = self._screen_rect(character.hitbox, camera)
        pygame.draw.rect(surface, color, rect, border_radius=4)
        if highlight:
            border = theme.DANGER
        pygame.draw.rect(surface, border, rect, width=3 if highlight else 2, border_radius=4)
        eye = character.position + character.facing.normalized() * (character.size / 3)
        pygame.draw.circle(surface, (20, 16, 20), camera.to_screen(eye), 3)
