"""Short-lived visual effects: particles, screen shake, slashes, deaths, floating text.

All positions are in world pixels; the renderer converts them to canvas space.
The simulation logic here is pygame-free so it can be unit tested.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Protocol

from rpg.core.geometry import Vec2

Color = tuple[int, int, int]


@dataclass(slots=True)
class Particle:
    """A single moving, fading point."""

    position: Vec2
    velocity: Vec2
    life: float
    color: Color
    size: int = 1
    gravity: float = 0.0
    drag: float = 0.0
    glow: bool = False
    age: float = 0.0

    @property
    def remaining(self) -> float:
        """Fraction of life left, 1 -> 0."""
        return max(0.0, 1.0 - self.age / self.life)


class ParticleSystem:
    """Owns, updates and expires particles."""

    def __init__(self, rng: random.Random | None = None, limit: int = 600) -> None:
        self.particles: list[Particle] = []
        self._rng = rng or random.Random()
        self._limit = limit

    def emit(self, particle: Particle) -> None:
        """Add one particle (the oldest is dropped beyond the limit)."""
        self.particles.append(particle)
        if len(self.particles) > self._limit:
            del self.particles[0]

    def burst(
        self,
        position: Vec2,
        color: Color,
        count: int,
        *,
        speed: tuple[float, float] = (40, 120),
        life: tuple[float, float] = (0.25, 0.6),
        gravity: float = 0.0,
        drag: float = 2.0,
        size: tuple[int, int] = (1, 2),
        glow: bool = False,
        direction: Vec2 | None = None,
        spread: float = math.tau,
    ) -> None:
        """Emit ``count`` particles outwards from ``position``.

        ``direction`` and ``spread`` (radians) restrict the emission cone.
        """
        rng = self._rng
        base = math.atan2(direction.y, direction.x) if direction else 0.0
        for _ in range(count):
            angle = base + rng.uniform(-spread / 2, spread / 2)
            magnitude = rng.uniform(*speed)
            self.emit(
                Particle(
                    position=position,
                    velocity=Vec2(math.cos(angle) * magnitude, math.sin(angle) * magnitude),
                    life=rng.uniform(*life),
                    color=color,
                    size=rng.randint(*size),
                    gravity=gravity,
                    drag=drag,
                    glow=glow,
                )
            )

    def update(self, dt: float) -> None:
        """Move particles and drop expired ones."""
        alive = []
        for p in self.particles:
            p.age += dt
            if p.age >= p.life:
                continue
            damping = max(0.0, 1.0 - p.drag * dt)
            p.velocity = Vec2(p.velocity.x * damping, p.velocity.y * damping + p.gravity * dt)
            p.position = p.position + p.velocity * dt
            alive.append(p)
        self.particles = alive


class ScreenShake:
    """Trauma-based shake: hits add trauma, which decays; offset grows with trauma squared."""

    def __init__(self, max_offset: float = 4.0, decay: float = 2.2) -> None:
        self.trauma = 0.0
        self.max_offset = max_offset
        self.decay = decay

    def add(self, amount: float) -> None:
        """Add trauma (0-1 scale, capped at 1)."""
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt: float) -> None:
        """Let the shake settle."""
        self.trauma = max(0.0, self.trauma - self.decay * dt)

    def offset(self, rng: random.Random) -> tuple[int, int]:
        """Current offset in canvas pixels."""
        power = self.trauma * self.trauma * self.max_offset
        return round(rng.uniform(-power, power)), round(rng.uniform(-power, power))


@dataclass(slots=True)
class Slash:
    """A weapon swing arc around ``origin`` towards ``facing``."""

    origin: Vec2
    facing: Vec2
    reach: float
    duration: float = 0.16
    age: float = 0.0

    @property
    def progress(self) -> float:
        """0 -> 1 over the swing."""
        return min(1.0, self.age / self.duration)

    @property
    def done(self) -> bool:
        """True once the effect has finished."""
        return self.age >= self.duration


@dataclass(slots=True)
class DeathEffect:
    """A defeated enemy flashing and shrinking away."""

    sprite_key: str
    position: Vec2
    facing: Vec2
    duration: float = 0.45
    age: float = 0.0

    @property
    def done(self) -> bool:
        """True once the effect has finished."""
        return self.age >= self.duration


@dataclass(slots=True)
class FloatingText:
    """A label (damage, "LEVEL UP") that pops and drifts upward."""

    text: str
    position: Vec2
    color: Color
    big: bool = False
    lifetime: float = 0.9
    age: float = 0.0
    drift: Vec2 = field(default_factory=lambda: Vec2(0, -40))

    @property
    def done(self) -> bool:
        """True once the effect has finished."""
        return self.age >= self.lifetime


class Timed(Protocol):
    """Anything with an age that eventually finishes."""

    age: float

    @property
    def done(self) -> bool:
        """True once the effect has finished."""
        ...


def advance[TimedT: Timed](effects: list[TimedT], dt: float) -> None:
    """Age each effect and remove finished ones, in place."""
    for effect in effects:
        effect.age += dt
    effects[:] = [e for e in effects if not e.done]
