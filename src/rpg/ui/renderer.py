"""Pixel-art world renderer.

The world is drawn onto a low-resolution canvas (one canvas pixel per art
pixel) and scaled up with nearest-neighbour filtering, so sprites, tiles and
particles share one crisp pixel grid. Text and the vignette are drawn
afterwards at full resolution for readability.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

import pygame

from rpg.core.geometry import Vec2
from rpg.data.definitions import QuestState
from rpg.entities.character import Character
from rpg.entities.enemy import AiState, Enemy
from rpg.entities.entity import Entity
from rpg.entities.npc import Npc
from rpg.entities.player import Player
from rpg.ui import theme
from rpg.ui.art import markers
from rpg.ui.art.pixelart import Color, glow, mix, shade, tinted
from rpg.ui.art.sprites import RARITY_TINTS, Facing, SpriteBank
from rpg.ui.art.tiles import ART_TILE, TilePainter
from rpg.ui.camera import Camera
from rpg.ui.effects import (
    DeathEffect,
    FloatingText,
    Particle,
    ParticleSystem,
    ScreenShake,
    Slash,
    advance,
)
from rpg.world.world import World

HIT_FLASH_SECONDS = 0.09
FIREFLY_LIMIT = 24


@dataclass(slots=True)
class _Anim:
    """Per-entity animation state, derived from how it moved since last step."""

    last: Vec2
    facing: Facing = Facing.DOWN
    walk_time: float = 0.0
    moving: bool = False

    @property
    def frame(self) -> int:
        """Sprite frame: 0 standing, alternating 1/2 while walking."""
        return 1 + int(self.walk_time * 8) % 2 if self.moving else 0


def sprite_key(entity: Entity) -> str:
    """The art id for an entity (its class, enemy or NPC definition id)."""
    if isinstance(entity, Player):
        return entity.class_def.id
    if isinstance(entity, Enemy | Npc):
        return entity.definition.id
    raise TypeError(f"No sprite for {type(entity).__name__}")


class WorldRenderer:
    """Draws one :class:`World` and owns its visual effects."""

    def __init__(
        self,
        world: World,
        fonts: theme.Fonts,
        rng: random.Random | None = None,
        sprites: SpriteBank | None = None,
    ) -> None:
        cfg = world.data.config
        if cfg.tile_size % ART_TILE:
            raise ValueError(f"tile_size must be a multiple of {ART_TILE} for pixel art")
        self.world = world
        self.fonts = fonts
        self.scale = cfg.tile_size // ART_TILE
        self.canvas = pygame.Surface(
            (math.ceil(cfg.window_width / self.scale), math.ceil(cfg.window_height / self.scale))
        )
        self.sprites = sprites or SpriteBank()
        painter = TilePainter(world.tilemap)
        self._ground = painter.ground()
        self._water = painter.water_frames()
        self._trees = painter.trees()
        self._forest = [
            (c, r)
            for r in range(world.tilemap.rows)
            for c in range(world.tilemap.cols)
            if (tile := world.tilemap.tile_at(c, r)) is not None and tile.style == "forest"
        ]
        self._rng = rng or random.Random()
        self.particles = ParticleSystem(self._rng)
        self.shake = ScreenShake()
        self._slashes: list[Slash] = []
        self._deaths: list[DeathEffect] = []
        self._texts: list[FloatingText] = []
        self._anim: dict[int, _Anim] = {}
        self._flash: dict[int, float] = {}
        self._hurt_overlay = 0.0
        self._time = 0.0
        self._dust_timer = 0.0
        self._shadow_cache: dict[int, pygame.Surface] = {}
        self._small_icons: dict[tuple[str, str], pygame.Surface] = {}
        self._vignette: pygame.Surface | None = None

    # --- reactions to gameplay events -----------------------------------------------

    def show_swing(self) -> None:
        """Start a slash arc in front of the player."""
        player = self.world.player
        reach = self.world.data.config.player_attack_range
        self._slashes.append(Slash(player.position, player.facing, reach + player.size / 2))

    def add_floating_text(
        self, text: str, position: Vec2, color: Color, *, big: bool = False
    ) -> None:
        """Pop a label up from a world position."""
        drift = Vec2(self._rng.uniform(-12, 12), -46)
        self._texts.append(FloatingText(text, position, color, big=big, drift=drift))

    def on_hit(self, target: Character, amount: int, critical: bool) -> None:
        """Flash, spray particles, shake and show the damage number."""
        self._flash[id(target)] = HIT_FLASH_SECONDS
        is_player = target is self.world.player
        color = (220, 50, 50) if is_player else self._blood(target)
        self.particles.burst(
            target.position, color, 10 if critical else 6, gravity=260, speed=(50, 150)
        )
        if critical:
            self.particles.burst(
                target.position, (255, 250, 220), 8, speed=(80, 200), glow=True, life=(0.1, 0.25)
            )
        if is_player:
            self.shake.add(0.45)
            self._hurt_overlay = 0.25
        else:
            self.shake.add(0.3 if critical else 0.1)
        label = f"{amount}!" if critical else str(amount)
        text_color = theme.DANGER if is_player else (theme.ACCENT if critical else theme.TEXT)
        self.add_floating_text(label, target.position, text_color, big=critical)

    def on_enemy_killed(self, enemy: Enemy) -> None:
        """Play the death animation and a burst of particles."""
        self._deaths.append(DeathEffect(sprite_key(enemy), enemy.position, enemy.facing))
        self.particles.burst(enemy.position, self._blood(enemy), 16, gravity=200, speed=(40, 170))
        self.particles.burst(
            enemy.position, (210, 206, 200), 10, speed=(10, 50), life=(0.4, 0.8), size=(2, 3)
        )

    def on_level_up(self) -> None:
        """Golden ring burst and a "LEVEL UP!" label."""
        self.celebrate()
        player = self.world.player
        self.add_floating_text("LEVEL UP!", player.position - Vec2(0, 14), theme.ACCENT, big=True)

    def celebrate(self) -> None:
        """Golden ring burst around the player (level-ups, finished quests)."""
        player = self.world.player
        for i in range(36):
            angle = i / 36 * math.tau
            self.particles.emit(
                Particle(
                    player.position,
                    Vec2(math.cos(angle), math.sin(angle)) * 120,
                    life=0.7,
                    color=(255, 214, 90),
                    size=2,
                    drag=2.5,
                    glow=True,
                )
            )

    def on_pickup(self) -> None:
        """Sparkle when collecting an item."""
        self.particles.burst(
            self.world.player.position,
            (255, 240, 170),
            8,
            speed=(20, 70),
            life=(0.3, 0.6),
            glow=True,
        )

    def _blood(self, character: Character) -> Color:
        if isinstance(character, Enemy):
            return shade(character.definition.color, 0.9)
        return (220, 50, 50)

    # --- update ------------------------------------------------------------------------

    def update(self, dt: float) -> None:
        """Advance animations and effects by ``dt`` seconds."""
        self._time += dt
        self.particles.update(dt)
        self.shake.update(dt)
        advance(self._slashes, dt)
        advance(self._deaths, dt)
        advance(self._texts, dt)
        self._hurt_overlay = max(0.0, self._hurt_overlay - dt)
        self._flash = {k: v - dt for k, v in self._flash.items() if v - dt > 0}

        world = self.world
        live: set[int] = set()
        for entity in (world.player, *world.enemies, *world.npcs):
            live.add(id(entity))
            self._update_anim(entity, dt)
        self._anim = {k: v for k, v in self._anim.items() if k in live}
        self._ambient(dt)

    def _update_anim(self, entity: Entity, dt: float) -> None:
        anim = self._anim.get(id(entity))
        if anim is None:
            anim = self._anim[id(entity)] = _Anim(entity.position)
        delta = entity.position - anim.last
        knocked = isinstance(entity, Character) and entity.knockback_left > 0
        anim.moving = delta.length() > 0.05 and not knocked
        if anim.moving:
            anim.walk_time += dt
            anim.facing = Facing.from_vector(delta.x, delta.y)
        else:
            anim.walk_time = 0.0
            if isinstance(entity, Character):
                anim.facing = Facing.from_vector(entity.facing.x, entity.facing.y)
            elif isinstance(entity, Npc):
                to_player = self.world.player.position - entity.position
                near = to_player.length() < self.world.data.config.interact_radius * 2.5
                anim.facing = Facing.from_vector(to_player.x, to_player.y) if near else Facing.DOWN
        anim.last = entity.position

    def _ambient(self, dt: float) -> None:
        player = self.world.player
        anim = self._anim.get(id(player))
        if anim is not None and anim.moving:
            self._dust_timer -= dt
            if self._dust_timer <= 0:
                self._dust_timer = 0.18
                feet = Vec2(player.position.x, player.hitbox.bottom - 2)
                self.particles.burst(
                    feet,
                    (196, 178, 140),
                    2,
                    speed=(8, 24),
                    life=(0.25, 0.45),
                    direction=Vec2(0, -1),
                    spread=2.0,
                    drag=3.0,
                )
        fireflies = sum(1 for p in self.particles.particles if p.glow and p.life > 2)
        if self._forest and fireflies < FIREFLY_LIMIT and self._rng.random() < dt * 8:
            col, row = self._rng.choice(self._forest)
            ts = self.world.tilemap.tile_size
            pos = Vec2((col + self._rng.random()) * ts, (row + self._rng.random()) * ts)
            vel = Vec2(self._rng.uniform(-8, 8), self._rng.uniform(-10, 2))
            self.particles.emit(
                Particle(
                    pos, vel, life=self._rng.uniform(2.5, 4.5), color=(210, 250, 120), glow=True
                )
            )
        for pickup in self.world.pickups:
            if self._rng.random() < dt * 2.5:
                offset = Vec2(self._rng.uniform(-8, 8), self._rng.uniform(-14, 2))
                self.particles.emit(
                    Particle(
                        pickup.position + offset,
                        Vec2(0, -10),
                        life=0.4,
                        color=(255, 250, 210),
                        glow=True,
                    )
                )

    # --- drawing -------------------------------------------------------------------------

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        """Render the world as seen through ``camera``."""
        s = self.scale
        shake_x, shake_y = self.shake.offset(self._rng)
        ox = round(camera.offset.x / s) - shake_x
        oy = round(camera.offset.y / s) - shake_y
        canvas = self.canvas
        canvas.fill((0, 0, 0))
        canvas.blit(self._ground, (-ox, -oy))
        canvas.blit(self._water[int(self._time * 3) % len(self._water)], (-ox, -oy))

        def to_canvas(point: Vec2) -> tuple[int, int]:
            return round(point.x / s) - ox, round(point.y / s) - oy

        view = canvas.get_rect().inflate(64, 64)
        self._draw_pickups(to_canvas)

        # Depth-sort everything that stands on the ground by its base, so
        # characters walk behind tree canopies and in front of each other.
        drawables: list[tuple[float, Callable[[], object]]] = []
        for tree in self._trees:
            tx, ty = tree.x - ox, tree.bottom - oy
            if view.collidepoint(tx, ty):
                drawables.append(
                    (tree.bottom, partial(canvas.blit, tree.image, (tx - 12, ty - 27)))
                )
        world = self.world
        nearest = world.nearest_npc()
        for npc in world.npcs:
            draw_npc = partial(self._draw_entity, npc, to_canvas, npc is nearest)
            drawables.append((npc.hitbox.bottom / s, draw_npc))
        for enemy in world.enemies:
            drawables.append(
                (enemy.hitbox.bottom / s, partial(self._draw_entity, enemy, to_canvas))
            )
        for death in self._deaths:
            drawables.append((death.position.y / s, partial(self._draw_death, death, to_canvas)))
        player = world.player
        drawables.append((player.hitbox.bottom / s, partial(self._draw_entity, player, to_canvas)))
        for _, draw in sorted(drawables, key=lambda item: item[0]):
            draw()

        for slash in self._slashes:
            self._draw_slash(slash, to_canvas)
        self._draw_particles(to_canvas)

        pygame.transform.scale(canvas, (canvas.get_width() * s, canvas.get_height() * s), surface)
        self._draw_overlays(surface, camera, (shake_x * s, shake_y * s), nearest)

    def _shadow(self, width: int) -> pygame.Surface:
        if width not in self._shadow_cache:
            shadow = pygame.Surface((width, max(3, width // 3)), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 80), shadow.get_rect())
            self._shadow_cache[width] = shadow
        return self._shadow_cache[width]

    def _draw_pickups(self, to_canvas: Callable[[Vec2], tuple[int, int]]) -> None:
        for pickup in self.world.pickups:
            x, y = to_canvas(pickup.position)
            bob = round(math.sin(self._time * 4 + x * 0.3) * 1.5)
            self.canvas.blit(self._shadow(8), (x - 4, y + 2))
            if pickup.item is None:
                coin = markers.coin()
                self.canvas.blit(coin, (x - coin.get_width() // 2, y - 7 + bob))
                continue
            item = pickup.item
            tint = RARITY_TINTS.get(item.rarity)
            if tint is not None:
                # Better loot glows and sends up a faint beam so it can't be missed.
                pulse = 0.7 + 0.3 * math.sin(self._time * 3 + x)
                halo = glow(tint, 9, max(1, round(3 * pulse)))
                r = halo.get_width() // 2
                self.canvas.blit(halo, (x - r, y - 3 - r), special_flags=pygame.BLEND_ADD)
                beam = pygame.Surface((2, 26), pygame.SRCALPHA)
                for i in range(26):
                    beam.fill((*tint, round(90 * pulse * i / 26)), (0, i, 2, 1))
                self.canvas.blit(beam, (x - 1, y - 30), special_flags=pygame.BLEND_ADD)
            key = (item.icon_id, item.rarity.value)
            if key not in self._small_icons:
                self._small_icons[key] = pygame.transform.scale(
                    self.sprites.item_icon(item), (12, 12)
                )
            self.canvas.blit(self._small_icons[key], (x - 6, y - 9 + bob))

    def _draw_entity(
        self,
        entity: Character | Npc,
        to_canvas: Callable[[Vec2], tuple[int, int]],
        talk_target: bool = False,
    ) -> None:
        key = sprite_key(entity)
        anim = self._anim.get(id(entity)) or _Anim(entity.position)
        fx, fy = to_canvas(Vec2(entity.position.x, entity.hitbox.bottom))
        shadow = self._shadow(12)
        self.canvas.blit(shadow, (fx - 6, fy - 3))
        if not self.sprites.has_character(key):
            return
        if isinstance(entity, Player) and entity.is_invulnerable and int(self._time * 20) % 2:
            return
        flashing = id(entity) in self._flash
        image = (self.sprites.flash if flashing else self.sprites.character)(
            key, anim.facing, anim.frame
        )
        winding_up = isinstance(entity, Enemy) and entity.state is AiState.WINDUP
        if winding_up and not flashing:
            pulse = 60 + round(40 * (1 + math.sin(self._time * 30)) / 2)
            image = tinted(image, (pulse, 0, 0))
        beast = self.sprites.art.beasts.get(key)
        if beast is not None and beast.squash:
            stretch = 0.78 if winding_up else 1 + 0.07 * math.sin(self._time * 6 + id(entity) % 7)
            image = pygame.transform.scale(image, (round(16 / stretch), round(16 * stretch)))
        bob = -1 if isinstance(entity, Npc) and int(self._time * 1.5 + id(entity) % 3) % 2 else 0
        w, h = image.get_size()
        top = fy - h + 1 + bob
        self.canvas.blit(image, (fx - w // 2, top))
        if winding_up:
            self.canvas.blit(markers.windup_marker(), (fx - 1, top - 9))
        if isinstance(entity, Enemy) and entity.hp < entity.stats.max_hp:
            fraction = entity.hp / entity.stats.max_hp
            pygame.draw.rect(self.canvas, (20, 16, 22), (fx - 7, top - 4, 14, 3))
            pygame.draw.rect(self.canvas, (70, 24, 28), (fx - 6, top - 3, 12, 1))
            pygame.draw.rect(self.canvas, (226, 64, 64), (fx - 6, top - 3, round(12 * fraction), 1))
        quest = (
            self.world.quests.giver_state(entity.definition.id) if isinstance(entity, Npc) else None
        )
        if quest is not None:
            marker = markers.quest_marker(ready=quest is QuestState.READY)
            mx = fx - marker.get_width() // 2
            my = top - marker.get_height() - 2 + round(math.sin(self._time * 3) * 1.5)
            halo = glow((255, 200, 80), 6, 2)
            r = halo.get_width() // 2
            self.canvas.blit(
                halo, (fx - r, my + marker.get_height() // 2 - r), special_flags=pygame.BLEND_ADD
            )
            self.canvas.blit(marker, (mx, my))
        elif talk_target:
            bob_bubble = round(math.sin(self._time * 4))
            self.canvas.blit(markers.talk_bubble(), (fx - 4, top - 9 + bob_bubble))

    def _draw_death(self, death: DeathEffect, to_canvas: Callable[[Vec2], tuple[int, int]]) -> None:
        progress = death.age / death.duration
        facing = Facing.from_vector(death.facing.x, death.facing.y)
        getter = self.sprites.flash if progress < 0.3 else self.sprites.character
        image = getter(death.sprite_key, facing, 0)
        size = max(1, round(16 * (1 - progress * 0.6)))
        image = pygame.transform.scale(image, (size, size))
        image.set_alpha(round(255 * (1 - progress)))
        x, y = to_canvas(death.position)
        self.canvas.blit(image, (x - size // 2, y - size // 2))

    def _draw_slash(self, slash: Slash, to_canvas: Callable[[Vec2], tuple[int, int]]) -> None:
        if slash.progress >= 0.95:
            return
        cx, cy = to_canvas(slash.origin)
        radius = max(6, round(slash.reach * 0.62 / self.scale))
        angle = math.atan2(-slash.facing.y, slash.facing.x)
        eased = 1 - (1 - slash.progress) ** 3
        head = angle + 1.3 - 2.6 * eased
        tail = min(head + 1.1, angle + 1.3)
        rect = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
        fade = 1 - slash.progress
        outer = mix((120, 90, 60), (255, 226, 150), fade)
        pygame.draw.arc(self.canvas, outer, rect, head, tail, 3)
        pygame.draw.arc(self.canvas, (255, 255, 255), rect.inflate(-2, -2), head + 0.15, tail, 1)

    def _draw_particles(self, to_canvas: Callable[[Vec2], tuple[int, int]]) -> None:
        bounds = self.canvas.get_rect()
        for p in self.particles.particles:
            x, y = to_canvas(p.position)
            if not bounds.collidepoint(x, y):
                continue
            if p.glow:
                twinkle = 0.6 + 0.4 * math.sin(self._time * 9 + x) if p.life > 2 else 1.0
                level = max(1, round(4 * p.remaining * twinkle))
                if p.life > 2:  # fireflies fade in as well as out
                    level = max(1, round(level * min(1.0, p.age / 0.6)))
                glow_image = glow(p.color, 2 + p.size, level)
                r = glow_image.get_width() // 2
                self.canvas.blit(glow_image, (x - r, y - r), special_flags=pygame.BLEND_ADD)
            else:
                color = mix(shade(p.color, 0.5), p.color, p.remaining)
                self.canvas.fill(color, (x, y, p.size, p.size))

    def _draw_overlays(
        self,
        surface: pygame.Surface,
        camera: Camera,
        shake: tuple[int, int],
        nearest: Npc | None,
    ) -> None:
        if self._vignette is None or self._vignette.get_size() != surface.get_size():
            self._vignette = build_vignette(surface.get_size())
        surface.blit(self._vignette, (0, 0))
        if self._hurt_overlay > 0:
            red = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            red.fill((200, 20, 20, round(110 * self._hurt_overlay / 0.25)))
            surface.blit(red, (0, 0))

        def to_screen(point: Vec2) -> tuple[float, float]:
            x, y = camera.to_screen(point)
            return x + shake[0], y + shake[1]

        if nearest is not None:
            x, y = to_screen(nearest.position - Vec2(0, nearest.size + 26))
            theme.draw_text(
                surface,
                nearest.name,
                self.fonts.small,
                theme.TEXT,
                (x, y),
                "midbottom",
                outline=True,
            )
        for text in self._texts:
            t = text.age / text.lifetime
            font = self.fonts.large if text.big else self.fonts.normal
            pos = text.position + text.drift * (1 - (1 - t) ** 2) - Vec2(0, 16)
            x, y = to_screen(pos)
            alpha = 255 if t < 0.6 else round(255 * (1 - (t - 0.6) / 0.4))
            theme.draw_text(
                surface, text.text, font, text.color, (x, y), "center", outline=True, alpha=alpha
            )


def build_vignette(size: tuple[int, int]) -> pygame.Surface:
    """Darkened corners, built small and smoothly upscaled."""
    small = pygame.Surface((96, 64), pygame.SRCALPHA)
    for y in range(64):
        for x in range(96):
            d = math.hypot((x - 47.5) / 47.5, (y - 31.5) / 31.5) / math.sqrt(2)
            alpha = max(0.0, (d - 0.45) / 0.55) ** 1.6 * 170
            small.set_at((x, y), (8, 4, 16, round(alpha)))
    return pygame.transform.smoothscale(small, size)
