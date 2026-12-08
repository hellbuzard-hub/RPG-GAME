"""Procedural tile painting with neighbour-aware edges.

Each tile style has a painter that draws one 16x16 tile, looking at its
neighbours to blend edges (grass fringes on paths, foam along shorelines,
roof ridges and eaves, the front face of walls). Results are baked into
a static ground layer plus a few animated water frames, so the per-frame
cost is a couple of blits.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from rpg.ui.art.pixelart import Color, mix, shade
from rpg.world.tilemap import TileMap

ART_TILE = 16
"""Native tile size of the pixel art, in canvas pixels."""
WATER_FRAMES = 4
GRASSY = frozenset({"grass", "forest", "tree"})


@dataclass(frozen=True, slots=True)
class TileContext:
    """Everything a painter needs to know about one tile and its surroundings."""

    col: int
    row: int
    color: Color
    style_at: Callable[[int, int], str | None]
    color_at: Callable[[int, int], Color | None]
    rng: random.Random

    def neighbour(self, dx: int, dy: int) -> str | None:
        """Style of the tile offset by (dx, dy), or None outside the map."""
        return self.style_at(self.col + dx, self.row + dy)


Painter = Callable[[pygame.Surface, TileContext], None]


def _speckle(surface: pygame.Surface, rng: random.Random, colors: list[Color], count: int) -> None:
    for _ in range(count):
        surface.set_at((rng.randrange(16), rng.randrange(16)), rng.choice(colors))


# --- ground painters ---------------------------------------------------------------


def paint_grass(s: pygame.Surface, t: TileContext) -> None:
    """Grass with speckles, tufts and the odd flower."""
    s.fill(t.color)
    _speckle(s, t.rng, [shade(t.color, 1.1), shade(t.color, 0.9)], 14)
    for _ in range(t.rng.randint(0, 2)):
        x, y = t.rng.randrange(1, 13), t.rng.randrange(3, 15)
        dark, light = shade(t.color, 0.72), shade(t.color, 1.22)
        for px, py, c in ((x, y, dark), (x + 1, y - 1, light), (x + 2, y, dark), (x + 1, y, dark)):
            s.set_at((px, py), c)
    if t.rng.random() < 0.05:
        x, y = t.rng.randrange(2, 13), t.rng.randrange(2, 13)
        petal = t.rng.choice([(226, 224, 214), (222, 194, 86), (204, 104, 110), (156, 140, 206)])
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            s.set_at((x + dx, y + dy), petal)
        s.set_at((x, y), (250, 230, 120))
    _blend_edges(s, t)


def _blend_edges(s: pygame.Surface, t: TileContext) -> None:
    """Dither neighbouring ground colours in, and darken banks next to water."""
    sides = {(0, -1): "n", (0, 1): "s", (-1, 0): "w", (1, 0): "e"}
    for (dx, dy), side in sides.items():
        neighbour = t.neighbour(dx, dy)
        if neighbour == "water":
            bank = shade(t.color, 0.62)
            for i in range(16):
                for d in range(1 + (t.rng.random() < 0.5)):
                    x, y = {"n": (i, d), "s": (i, 15 - d), "w": (d, i), "e": (15 - d, i)}[side]
                    s.set_at((x, y), bank)
        elif neighbour in ("grass", "forest") and neighbour != t.style_at(t.col, t.row):
            other = t.color_at(t.col + dx, t.row + dy) or t.color
            for i in range(16):
                for d in range(6):
                    if t.rng.random() < 0.5 * (1 - d / 6) ** 1.5:
                        x, y = {"n": (i, d), "s": (i, 15 - d), "w": (d, i), "e": (15 - d, i)}[side]
                        s.set_at((x, y), mix(other, t.color, 0.35))


def paint_forest(s: pygame.Surface, t: TileContext) -> None:
    """Shady forest floor with leaf litter."""
    s.fill(t.color)
    _speckle(s, t.rng, [shade(t.color, 0.85), shade(t.color, 1.1)], 16)
    _speckle(s, t.rng, [(120, 86, 46), (150, 104, 50), (96, 70, 40)], t.rng.randint(2, 6))
    _blend_edges(s, t)


def _fringe(s: pygame.Surface, t: TileContext, grass_color: Color, side: str) -> None:
    """Ragged grass edge creeping in from ``side``."""
    for i in range(16):
        depth = t.rng.choice((1, 1, 2, 2, 3))
        for d in range(depth):
            x, y = {"n": (i, d), "s": (i, 15 - d), "w": (d, i), "e": (15 - d, i)}[side]
            s.set_at((x, y), grass_color if d < depth - 1 else shade(grass_color, 0.85))


def paint_path(s: pygame.Surface, t: TileContext) -> None:
    """Packed dirt with pebbles and grassy edges."""
    s.fill(t.color)
    _speckle(s, t.rng, [shade(t.color, 0.9), shade(t.color, 1.08)], 18)
    for _ in range(t.rng.randint(1, 3)):
        x, y = t.rng.randrange(2, 14), t.rng.randrange(2, 14)
        s.set_at((x, y), (176, 170, 160))
        s.set_at((x, y + 1), shade(t.color, 0.7))
    for side, (dx, dy) in {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}.items():
        if t.neighbour(dx, dy) in GRASSY:
            neighbour_color = t.color_at(t.col + dx, t.row + dy) or t.color
            if t.neighbour(dx, dy) == "tree":
                neighbour_color = (86, 142, 70)
            _fringe(s, t, neighbour_color, side)


def paint_stone_floor(s: pygame.Surface, t: TileContext) -> None:
    """Worn flagstones with mortar lines and cracks."""
    mortar = shade(t.color, 0.6)
    s.fill(mortar)
    for sx in (0, 8):
        for sy in (0, 8):
            stone = shade(t.color, t.rng.uniform(0.9, 1.1))
            pygame.draw.rect(s, stone, (sx, sy, 7, 7))
            pygame.draw.line(s, shade(stone, 1.15), (sx, sy), (sx + 6, sy))
            pygame.draw.line(s, shade(stone, 0.82), (sx, sy + 6), (sx + 6, sy + 6))
            if t.rng.random() < 0.25:
                x = sx + t.rng.randrange(1, 5)
                pygame.draw.line(s, mortar, (x, sy + 1), (x + 2, sy + 4))


def paint_bridge(s: pygame.Surface, t: TileContext) -> None:
    """Wooden planks across the water with rails along the edges."""
    s.fill(t.color)
    for x in range(0, 16, 4):
        plank = shade(t.color, t.rng.uniform(0.92, 1.08))
        pygame.draw.rect(s, plank, (x, 2, 3, 12))
        pygame.draw.line(s, shade(t.color, 0.6), (x + 3, 2), (x + 3, 13))
        s.set_at((x + 1, t.rng.randrange(4, 12)), shade(t.color, 0.7))
    rail = shade(t.color, 0.62)
    pygame.draw.rect(s, rail, (0, 0, 16, 2))
    pygame.draw.rect(s, rail, (0, 14, 16, 2))
    pygame.draw.line(s, shade(t.color, 1.2), (0, 0), (15, 0))


def paint_water_base(s: pygame.Surface, t: TileContext) -> None:
    """Deep water; the animated surface is drawn separately."""
    s.fill(shade(t.color, 0.85))
    _speckle(s, t.rng, [shade(t.color, 0.78)], 6)


def paint_wall(s: pygame.Surface, t: TileContext) -> None:
    """Stone wall in 3/4 view: mossy top surface, brick front face where exposed."""
    top = shade(t.color, 1.12)
    s.fill(shade(t.color, 0.62))  # mortar between the capstones
    for row, y in enumerate(range(0, 16, 4)):
        for x in range(-2 * (row % 2), 16, 5):
            stone = shade(top, t.rng.uniform(0.86, 1.08))
            pygame.draw.rect(s, stone, (x, y, 4, 3))
            s.set_at((max(0, x), y), shade(stone, 1.18))
    for _ in range(t.rng.randint(0, 3)):  # moss clumps
        x, y = t.rng.randrange(1, 14), t.rng.randrange(1, 7)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (2, 0)):
            s.set_at((x + dx, y + dy), t.rng.choice([(84, 128, 66), (70, 110, 56), (102, 146, 78)]))
    face_top = 16
    if t.neighbour(0, 1) != "wall":
        face_top = 8
        face = shade(t.color, 0.82)
        pygame.draw.rect(s, face, (0, face_top, 16, 16 - face_top))
        for i, y in enumerate(range(face_top, 16, 3)):
            pygame.draw.line(s, shade(t.color, 0.55), (0, y), (15, y))
            for x in range(-2 + (i % 2) * 3, 16, 6):
                pygame.draw.line(s, shade(t.color, 0.55), (x, y), (x, min(15, y + 2)))
        pygame.draw.line(s, shade(top, 1.15), (0, face_top - 1), (15, face_top - 1))
    edge = shade(t.color, 0.5)
    if t.neighbour(0, -1) != "wall":
        pygame.draw.line(s, edge, (0, 0), (15, 0))
    if t.neighbour(-1, 0) != "wall":
        pygame.draw.line(s, edge, (0, 0), (0, 15))
    if t.neighbour(1, 0) != "wall":
        pygame.draw.line(s, edge, (15, 0), (15, 15))


def paint_roof(s: pygame.Surface, t: TileContext) -> None:
    """Clay shingles in staggered rows, with ridge, verge and eave detailing."""
    s.fill(t.color)
    dark, light = shade(t.color, 0.68), shade(t.color, 1.18)
    for i, y in enumerate(range(3, 16, 4)):
        pygame.draw.line(s, dark, (0, y), (15, y))
        for x in range((i % 2) * 2, 16, 4):
            s.set_at((x, y - 1), dark)
            s.set_at((x + 1, y - 3), light)
    if t.neighbour(0, -1) != "roof":
        pygame.draw.rect(s, shade(t.color, 0.55), (0, 0, 16, 2))
        pygame.draw.line(s, light, (0, 2), (15, 2))
    if t.neighbour(0, 1) != "roof":
        pygame.draw.rect(s, shade(t.color, 0.45), (0, 14, 16, 2))
    if t.neighbour(-1, 0) != "roof":
        pygame.draw.line(s, shade(t.color, 0.45), (0, 0), (0, 15))
    if t.neighbour(1, 0) != "roof":
        pygame.draw.line(s, shade(t.color, 0.45), (15, 0), (15, 15))


def _house_wall_base(s: pygame.Surface, t: TileContext) -> None:
    s.fill(t.color)
    _speckle(s, t.rng, [shade(t.color, 0.94)], 10)
    beam = (96, 64, 42)
    pygame.draw.rect(s, beam, (0, 0, 16, 2))
    pygame.draw.rect(s, shade(t.color, 0.62), (0, 14, 16, 2))
    walls = ("house_wall", "door")
    if t.neighbour(-1, 0) not in walls:
        pygame.draw.rect(s, beam, (0, 0, 2, 14))
    if t.neighbour(1, 0) not in walls:
        pygame.draw.rect(s, beam, (14, 0, 2, 14))


def paint_house_wall(s: pygame.Surface, t: TileContext) -> None:
    """Timber-framed plaster with a lit window on alternating tiles."""
    _house_wall_base(s, t)
    if t.col % 2 == 0:
        frame, glass = (96, 64, 42), (150, 200, 230)
        pygame.draw.rect(s, frame, (4, 4, 8, 7))
        pygame.draw.rect(s, glass, (5, 5, 6, 5))
        pygame.draw.line(s, frame, (8, 5), (8, 9))
        pygame.draw.line(s, frame, (5, 7), (10, 7))
        s.set_at((5, 5), (230, 246, 255))
        s.set_at((9, 5), (230, 246, 255))
        pygame.draw.line(s, shade(frame, 0.7), (3, 11), (12, 11))


def paint_door(s: pygame.Surface, t: TileContext) -> None:
    """A wooden door set into the house wall."""
    _house_wall_base(s, t)
    wood = t.color
    pygame.draw.rect(s, shade(wood, 0.6), (3, 3, 10, 11))
    pygame.draw.rect(s, wood, (4, 4, 8, 10))
    for x in (6, 9):
        pygame.draw.line(s, shade(wood, 0.72), (x, 4), (x, 13))
    pygame.draw.line(s, shade(wood, 1.25), (4, 4), (11, 4))
    s.set_at((10, 9), (232, 196, 80))


def paint_flat(s: pygame.Surface, t: TileContext) -> None:
    """Fallback for unknown styles: plain colour."""
    s.fill(t.color)


PAINTERS: dict[str, Painter] = {
    "grass": paint_grass,
    "forest": paint_forest,
    "path": paint_path,
    "stone_floor": paint_stone_floor,
    "bridge": paint_bridge,
    "water": paint_water_base,
    "wall": paint_wall,
    "roof": paint_roof,
    "house_wall": paint_house_wall,
    "door": paint_door,
    "flat": paint_flat,
    # Trees are drawn as sprites over the ground they stand on (see TilePainter).
    "tree": paint_grass,
}
KNOWN_STYLES = frozenset(PAINTERS)


# --- trees ---------------------------------------------------------------------------


def build_tree(variant: int, base: Color) -> pygame.Surface:
    """A 24x28 tree: trunk plus a shaded, clumpy canopy. ``variant`` changes its shape."""
    rng = random.Random(variant * 7919)
    surface = pygame.Surface((24, 28), pygame.SRCALPHA)
    outline = shade(base, 0.45)
    mid, light, dark = base, shade(base, 1.35), shade(base, 0.75)
    pygame.draw.rect(surface, (64, 44, 30), (10, 18, 4, 9))
    pygame.draw.rect(surface, (96, 66, 42), (10, 18, 2, 9))
    pygame.draw.line(surface, (40, 28, 20), (9, 27), (14, 27))
    blobs = [(12, 11, 10)] + [
        (12 + rng.randint(-6, 6), 11 + rng.randint(-5, 4), rng.randint(5, 7)) for _ in range(4)
    ]
    for x, y, r in blobs:
        pygame.draw.circle(surface, outline, (x, y), r + 1)
    for x, y, r in blobs:
        pygame.draw.circle(surface, dark, (x, y), r)
    for x, y, r in blobs:
        pygame.draw.circle(surface, mid, (x - 1, y - 1), max(1, r - 2))
    for x, y, r in blobs[:3]:
        pygame.draw.circle(surface, light, (x - 3, y - 3), max(1, r // 3))
    for _ in range(10):
        x, y = rng.randrange(4, 20), rng.randrange(3, 19)
        if surface.get_at((x, y)).a and surface.get_at((x, y))[:3] == mid:
            surface.set_at((x, y), mix(mid, dark, 0.6))
    return surface


@dataclass(frozen=True, slots=True)
class TreeSprite:
    """A tree to draw in the depth-sorted pass: canvas-space anchor and its image."""

    x: int
    bottom: int
    image: pygame.Surface


class TilePainter:
    """Bakes a :class:`TileMap` into canvas-resolution layers."""

    def __init__(self, tilemap: TileMap, seed: int = 0) -> None:
        self.tilemap = tilemap
        self.seed = seed

    def _style(self, col: int, row: int) -> str | None:
        tile = self.tilemap.tile_at(col, row)
        return None if tile is None else tile.style

    def _color(self, col: int, row: int) -> Color | None:
        tile = self.tilemap.tile_at(col, row)
        return None if tile is None else tile.color

    def _context(self, col: int, row: int, color: Color, salt: int = 0) -> TileContext:
        rng = random.Random((col * 73856093) ^ (row * 19349663) ^ (self.seed + salt))
        return TileContext(col, row, color, self._style, self._color, rng)

    def ground(self) -> pygame.Surface:
        """The static ground layer, including tree shadows."""
        tm = self.tilemap
        surface = pygame.Surface((tm.cols * ART_TILE, tm.rows * ART_TILE))
        for row in range(tm.rows):
            for col in range(tm.cols):
                tile = tm.tile_at(col, row)
                assert tile is not None
                color = tile.color
                painter: Painter
                if tile.style == "tree":
                    # Draw whatever ground the tree stands on.
                    near = {
                        self._style(col + dx, row + dy)
                        for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1))
                    }
                    color = (58, 100, 56) if "forest" in near else (86, 142, 70)
                    painter = paint_forest if "forest" in near else paint_grass
                else:
                    painter = PAINTERS.get(tile.style, paint_flat)
                rect = pygame.Rect(col * ART_TILE, row * ART_TILE, ART_TILE, ART_TILE)
                painter(surface.subsurface(rect), self._context(col, row, color))
        shadows = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        for tree in self.trees():
            pygame.draw.ellipse(shadows, (0, 0, 0, 70), (tree.x - 9, tree.bottom - 5, 18, 7))
        surface.blit(shadows, (0, 0))
        return surface

    def water_frames(self) -> list[pygame.Surface]:
        """Transparent overlays animating the water surface and shoreline foam."""
        tm = self.tilemap
        frames = []
        for frame in range(WATER_FRAMES):
            surface = pygame.Surface((tm.cols * ART_TILE, tm.rows * ART_TILE), pygame.SRCALPHA)
            for row in range(tm.rows):
                for col in range(tm.cols):
                    tile = tm.tile_at(col, row)
                    if tile is None or tile.style != "water":
                        continue
                    self._paint_water_frame(surface, col, row, tile.color, frame)
            frames.append(surface)
        return frames

    def _paint_water_frame(
        self, surface: pygame.Surface, col: int, row: int, color: Color, frame: int
    ) -> None:
        t = self._context(col, row, color, salt=1)
        ox, oy = col * ART_TILE, row * ART_TILE
        phase = frame / WATER_FRAMES * math.tau
        highlight = (*shade(color, 1.45), 200)
        for i in range(3):
            base_x = t.rng.randrange(16)
            y = 3 + i * 5 + t.rng.randrange(2)
            x = (base_x + round(math.sin(phase + i) * 2)) % 14
            pygame.draw.line(surface, highlight, (ox + x, oy + y), (ox + x + 2, oy + y))
        foam = (226, 240, 250, 220)
        sides = {(0, -1): "n", (0, 1): "s", (-1, 0): "w", (1, 0): "e"}
        for (dx, dy), side in sides.items():
            neighbour = t.neighbour(dx, dy)
            if neighbour in (None, "water"):
                continue
            wobble = frame % 2
            for i in range(16):
                depth = 1 + ((i + frame + t.rng.randrange(2)) % 3 == 0) + wobble * (i % 5 == 0)
                for d in range(depth):
                    x, y = {"n": (i, d), "s": (i, 15 - d), "w": (d, i), "e": (15 - d, i)}[side]
                    surface.set_at((ox + x, oy + y), foam)
        self._round_corners(surface, t, ox, oy)

    @staticmethod
    def _round_corners(surface: pygame.Surface, t: TileContext, ox: int, oy: int) -> None:
        """Round off convex water corners with land and a foam edge."""
        radius = 5
        foam = (226, 240, 250, 220)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            side, vertical = t.neighbour(dx, 0), t.neighbour(0, dy)
            if side in (None, "water", "bridge") or vertical in (None, "water", "bridge"):
                continue
            land = t.color_at(t.col + dx, t.row) or t.color
            for y in range(radius):
                for x in range(radius):
                    d = math.hypot(x + 0.5 - radius, y + 0.5 - radius)
                    px = x if dx < 0 else 15 - x
                    py = y if dy < 0 else 15 - y
                    if d > radius:
                        surface.set_at((ox + px, oy + py), (*shade(land, 0.62), 255))
                    elif d > radius - 1.6:
                        surface.set_at((ox + px, oy + py), foam)

    def trees(self) -> list[TreeSprite]:
        """Every tree on the map, ready for depth-sorted drawing."""
        variants = [build_tree(v, (52, 112, 60)) for v in range(4)]
        dark_variants = [build_tree(v + 10, (40, 92, 52)) for v in range(4)]
        result = []
        tm = self.tilemap
        for row in range(tm.rows):
            for col in range(tm.cols):
                if self._style(col, row) != "tree":
                    continue
                pick = (col * 31 + row * 17) % 4
                forest = "forest" in {
                    self._style(col + 1, row),
                    self._style(col - 1, row),
                    self._style(col, row + 1),
                }
                image = (dark_variants if forest else variants)[pick]
                result.append(TreeSprite(col * ART_TILE + 8, row * ART_TILE + 15, image))
        return result
