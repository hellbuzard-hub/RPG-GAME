"""Minimal 2D vector and axis-aligned rectangle types.

These are deliberately independent of pygame so that all simulation code can
run (and be tested) headlessly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Vec2:
    """An immutable 2D vector."""

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def length(self) -> float:
        """Return the Euclidean length of the vector."""
        return math.hypot(self.x, self.y)

    def normalized(self) -> Vec2:
        """Return a unit vector in the same direction, or the zero vector."""
        length = self.length()
        if length == 0:
            return Vec2()
        return Vec2(self.x / length, self.y / length)

    def distance_to(self, other: Vec2) -> float:
        """Return the distance between two points."""
        return (other - self).length()


@dataclass(frozen=True, slots=True)
class Rect:
    """An immutable axis-aligned rectangle defined by its top-left corner and size."""

    x: float
    y: float
    width: float
    height: float

    @classmethod
    def centered(cls, center: Vec2, width: float, height: float) -> Rect:
        """Build a rectangle of the given size centred on ``center``."""
        return cls(center.x - width / 2, center.y - height / 2, width, height)

    @property
    def left(self) -> float:
        """X coordinate of the left edge."""
        return self.x

    @property
    def right(self) -> float:
        """X coordinate of the right edge."""
        return self.x + self.width

    @property
    def top(self) -> float:
        """Y coordinate of the top edge."""
        return self.y

    @property
    def bottom(self) -> float:
        """Y coordinate of the bottom edge."""
        return self.y + self.height

    @property
    def center(self) -> Vec2:
        """Centre point of the rectangle."""
        return Vec2(self.x + self.width / 2, self.y + self.height / 2)

    def intersects(self, other: Rect) -> bool:
        """Return True if the two rectangles overlap (touching edges do not count)."""
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )
