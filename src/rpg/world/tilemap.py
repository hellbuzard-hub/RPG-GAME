"""Tile-based map collision queries."""

from __future__ import annotations

import math
from collections.abc import Mapping

from rpg.core.geometry import Rect, Vec2
from rpg.data.definitions import MapDef, TileDef


class TileMap:
    """A grid of tiles with pixel-space collision queries.

    Anything outside the map counts as solid, so entities can never leave it.
    """

    def __init__(self, definition: MapDef, tiles: Mapping[str, TileDef], tile_size: int) -> None:
        self.definition = definition
        self.tile_size = tile_size
        self._grid: list[list[TileDef]] = [[tiles[ch] for ch in row] for row in definition.rows]

    @property
    def cols(self) -> int:
        """Width in tiles."""
        return self.definition.width

    @property
    def rows(self) -> int:
        """Height in tiles."""
        return self.definition.height

    @property
    def pixel_size(self) -> tuple[int, int]:
        """Map size in pixels as ``(width, height)``."""
        return self.cols * self.tile_size, self.rows * self.tile_size

    def tile_at(self, col: int, row: int) -> TileDef | None:
        """The tile at a grid coordinate, or None if out of bounds."""
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self._grid[row][col]
        return None

    def is_solid(self, col: int, row: int) -> bool:
        """True if the tile blocks movement (out-of-bounds tiles are solid)."""
        tile = self.tile_at(col, row)
        return tile is None or tile.solid

    def tile_center(self, col: int, row: int) -> Vec2:
        """Pixel-space centre of a tile."""
        return Vec2((col + 0.5) * self.tile_size, (row + 0.5) * self.tile_size)

    def collides(self, rect: Rect) -> bool:
        """True if ``rect`` overlaps any solid tile."""
        ts = self.tile_size
        first_col, last_col = math.floor(rect.left / ts), math.ceil(rect.right / ts) - 1
        first_row, last_row = math.floor(rect.top / ts), math.ceil(rect.bottom / ts) - 1
        return any(
            self.is_solid(col, row)
            for row in range(first_row, last_row + 1)
            for col in range(first_col, last_col + 1)
        )
