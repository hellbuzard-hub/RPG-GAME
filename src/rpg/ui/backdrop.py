"""Animated dusk backdrop for the title and menu screens: sky, stars, mountains, embers."""

from __future__ import annotations

import itertools
import math
import random

import pygame

from rpg.core.geometry import Vec2
from rpg.ui.art.pixelart import Color, glow, mix, silhouette
from rpg.ui.art.tiles import build_tree
from rpg.ui.effects import Particle, ParticleSystem

_SKY: list[tuple[float, Color]] = [
    (0.0, (12, 8, 28)),
    (0.45, (52, 26, 66)),
    (0.72, (188, 88, 60)),
    (1.0, (60, 26, 34)),
]
_EMBERS: list[Color] = [(255, 150, 60), (255, 190, 90), (240, 110, 50)]


def _sky_color(t: float) -> Color:
    for (t0, c0), (t1, c1) in itertools.pairwise(_SKY):
        if t <= t1:
            return mix(c0, c1, (t - t0) / (t1 - t0))
    return _SKY[-1][1]


def _ridge(
    width: int, height: int, base: float, amplitude: float, color: Color, seed: int
) -> pygame.Surface:
    """A seamlessly tiling mountain silhouette, ``width`` wide."""
    rng = random.Random(seed)
    harmonics = [
        (k, rng.uniform(0.3, 1.0) / k**0.8, rng.uniform(0, math.tau)) for k in (2, 3, 5, 8, 13, 21)
    ]
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    points = [(0, height)]
    for x in range(0, width + 1, 3):
        y = base + amplitude * sum(
            a * math.sin(math.tau * k * x / width + p) for k, a, p in harmonics
        )
        points.append((x, round(y)))
    points.append((width, height))
    pygame.draw.polygon(surface, color, points)
    return surface


class Backdrop:
    """Owns its own animation; call :meth:`update` then :meth:`draw` each frame."""

    def __init__(self, size: tuple[int, int], seed: int = 7) -> None:
        width, height = size
        self.size = size
        self._rng = random.Random(seed)
        self._sky = pygame.Surface(size)
        for y in range(height):
            pygame.draw.line(self._sky, _sky_color(y / height), (0, y), (width, y))
        sun = pygame.transform.smoothscale(glow((255, 150, 80), 24), (520, 520))
        self._sky.blit(
            sun, (width // 2 - 260, round(height * 0.72) - 260), special_flags=pygame.BLEND_ADD
        )
        self._stars = [
            (
                self._rng.randrange(width),
                self._rng.randrange(round(height * 0.5)),
                self._rng.uniform(0, math.tau),
            )
            for _ in range(90)
        ]
        self._layers = [
            (_ridge(width * 2, height, height * 0.6, height * 0.09, (70, 36, 72), seed), 6.0),
            (_ridge(width * 2, height, height * 0.7, height * 0.07, (44, 22, 50), seed + 1), 14.0),
            (self._forest(width * 2, height, seed + 2), 28.0),
        ]
        self.particles = ParticleSystem(self._rng, limit=220)
        self.time = 0.0
        for _ in range(240):  # pre-warm so embers are already drifting on the first frame
            self.update(1 / 30)

    def _forest(self, width: int, height: int, seed: int) -> pygame.Surface:
        rng = random.Random(seed)
        surface = _ridge(width, height, height * 0.86, height * 0.03, (18, 10, 22), seed)
        trees = [silhouette(build_tree(v, (40, 40, 40)), (18, 10, 22)) for v in range(4)]
        x = 0
        while x < width:
            tree = pygame.transform.scale_by(rng.choice(trees), rng.choice((4, 5, 6)))
            surface.blit(tree, (x, round(height * 0.86) - tree.get_height() + rng.randint(10, 40)))
            x += rng.randint(40, 110)
        return surface

    def update(self, dt: float) -> None:
        """Drift the mountains and embers."""
        self.time += dt
        width, height = self.size
        rng = self._rng
        for _ in range(rng.randint(0, 2) if rng.random() < dt * 40 else 0):
            self.particles.emit(
                Particle(
                    position=Vec2(rng.uniform(0, width), height + 4),
                    velocity=Vec2(rng.uniform(-18, 18), rng.uniform(-70, -30)),
                    life=rng.uniform(3, 7),
                    color=rng.choice(_EMBERS),
                    size=rng.randint(1, 3),
                    glow=True,
                )
            )
        for p in self.particles.particles:
            p.velocity = Vec2(
                p.velocity.x + math.sin(self.time * 2 + p.position.y * 0.02) * 8 * dt, p.velocity.y
            )
        self.particles.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Paint the backdrop over the whole surface."""
        width, _ = self.size
        surface.blit(self._sky, (0, 0))
        for x, y, phase in self._stars:
            level = 0.5 + 0.5 * math.sin(self.time * 2 + phase)
            c = round(140 + 115 * level)
            surface.fill((c, c, min(255, c + 20)), (x, y, 2, 2))
        for layer, speed in self._layers:
            offset = -round(self.time * speed) % width
            surface.blit(layer, (offset - width, 0))
            surface.blit(layer, (offset, 0))
        for p in self.particles.particles:
            fade = min(1.0, p.age / 0.5) * p.remaining
            image = glow(p.color, 3 + p.size * 2, max(1, round(4 * fade)))
            r = image.get_width() // 2
            surface.blit(
                image,
                (round(p.position.x) - r, round(p.position.y) - r),
                special_flags=pygame.BLEND_ADD,
            )
