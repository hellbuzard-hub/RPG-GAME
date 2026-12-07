"""Base class for anything that exists in the world."""

from __future__ import annotations

from dataclasses import dataclass

from rpg.core.geometry import Rect, Vec2


@dataclass(kw_only=True, slots=True)
class Entity:
    """A square object in the world.

    Attributes:
        position: World-space centre point, in pixels.
        size: Width and height of the hitbox, in pixels.
    """

    position: Vec2
    size: int

    @property
    def hitbox(self) -> Rect:
        """The entity's collision rectangle."""
        return Rect.centered(self.position, self.size, self.size)

    def distance_to(self, other: Entity) -> float:
        """Distance between this entity's centre and another's."""
        return self.position.distance_to(other.position)
