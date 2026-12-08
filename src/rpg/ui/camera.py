"""Viewport that follows the player across a map larger than the window."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from rpg.core.geometry import Vec2


@dataclass(slots=True)
class Camera:
    """Converts world coordinates to screen coordinates.

    The view is clamped to the map edges; a map smaller than the view is centred.
    """

    view_width: int
    view_height: int
    world_width: int
    world_height: int
    offset: Vec2 = field(default_factory=Vec2)

    def follow_smooth(self, target: Vec2, dt: float, rate: float = 10.0) -> None:
        """Ease towards centring ``target``; ``rate`` sets how quickly (per second)."""
        previous = self.offset
        self.follow(target)
        goal = self.offset
        t = 1 - math.exp(-rate * dt)
        self.offset = previous + (goal - previous) * t

    def follow(self, target: Vec2) -> None:
        """Centre the view on ``target`` as far as the map edges allow."""
        self.offset = Vec2(
            self._clamp(target.x - self.view_width / 2, self.world_width, self.view_width),
            self._clamp(target.y - self.view_height / 2, self.world_height, self.view_height),
        )

    @staticmethod
    def _clamp(value: float, world: int, view: int) -> float:
        if world <= view:
            return (world - view) / 2
        return max(0.0, min(value, world - view))

    def to_screen(self, point: Vec2) -> tuple[int, int]:
        """Screen pixel position of a world point."""
        return round(point.x - self.offset.x), round(point.y - self.offset.y)
