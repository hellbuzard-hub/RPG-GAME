"""Moving entities through the tile map without passing through walls."""

from __future__ import annotations

import math

from rpg.core.geometry import Rect, Vec2
from rpg.entities.entity import Entity
from rpg.world.tilemap import TileMap

_EPSILON = 0.001


def _resolve_axis(entity: Entity, delta: float, horizontal: bool, tilemap: TileMap) -> Vec2:
    """Move along one axis, snapping flush against the first wall hit."""
    pos = entity.position
    moved = Vec2(pos.x + delta, pos.y) if horizontal else Vec2(pos.x, pos.y + delta)
    half = entity.size / 2
    if not tilemap.collides(Rect.centered(moved, entity.size, entity.size)):
        return moved
    ts = tilemap.tile_size
    leading = (moved.x if horizontal else moved.y) + (half if delta > 0 else -half)
    if delta > 0:
        snapped = math.floor(leading / ts) * ts - half - _EPSILON
    else:
        snapped = (math.floor(leading / ts) + 1) * ts + half + _EPSILON
    candidate = Vec2(snapped, pos.y) if horizontal else Vec2(pos.x, snapped)
    if tilemap.collides(Rect.centered(candidate, entity.size, entity.size)):
        return pos
    return candidate


def move_and_collide(entity: Entity, delta: Vec2, tilemap: TileMap) -> None:
    """Move ``entity`` by ``delta``, resolving each axis separately.

    Resolving X and Y independently lets entities slide along walls instead
    of sticking to them when moving diagonally. Large moves are split into
    sub-steps no longer than half a tile so fast entities cannot tunnel
    through walls on a slow frame.
    """
    max_step = tilemap.tile_size / 2
    steps = max(1, math.ceil(max(abs(delta.x), abs(delta.y)) / max_step))
    step = delta * (1 / steps)
    for _ in range(steps):
        if step.x:
            entity.position = _resolve_axis(entity, step.x, True, tilemap)
        if step.y:
            entity.position = _resolve_axis(entity, step.y, False, tilemap)
