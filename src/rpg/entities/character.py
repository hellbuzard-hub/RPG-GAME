"""Shared behaviour for living, fighting entities (the player and enemies)."""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, field

from rpg.core.geometry import Vec2
from rpg.entities.entity import Entity
from rpg.entities.stats import Stats


@dataclass(kw_only=True, slots=True)
class Character(Entity):
    """An entity with hit points, combat timers and knockback.

    Subclasses provide :attr:`stats`, which may change over time (levelling,
    equipment), so ``hp`` is kept within ``[0, stats.max_hp]`` by the methods
    here rather than by the subclasses.
    """

    name: str
    hp: int
    facing: Vec2 = field(default_factory=lambda: Vec2(0, 1))
    attack_cooldown_left: float = 0.0
    invulnerable_left: float = 0.0
    knockback: Vec2 = field(default_factory=Vec2)
    knockback_left: float = 0.0

    @property
    @abstractmethod
    def stats(self) -> Stats:
        """Current effective stats."""

    @property
    def knockback_resist(self) -> float:
        """Fraction (0-1) of incoming knockback ignored. Characters resist none by default."""
        return 0.0

    @property
    def is_alive(self) -> bool:
        """True while the character has hit points left."""
        return self.hp > 0

    @property
    def can_attack(self) -> bool:
        """True if alive and the attack cooldown has elapsed."""
        return self.is_alive and self.attack_cooldown_left <= 0

    @property
    def is_invulnerable(self) -> bool:
        """True during the brief immunity window after being hit."""
        return self.invulnerable_left > 0

    def take_damage(self, amount: int, invulnerability: float = 0.0) -> int:
        """Lose up to ``amount`` HP unless currently invulnerable.

        Args:
            amount: Non-negative damage to apply.
            invulnerability: Seconds of immunity granted if damage is taken.

        Returns:
            The HP actually lost (0 if invulnerable or already dead).
        """
        if amount < 0:
            raise ValueError("Damage must be non-negative")
        if self.is_invulnerable or not self.is_alive:
            return 0
        lost = min(amount, self.hp)
        self.hp -= lost
        self.invulnerable_left = invulnerability
        return lost

    def heal(self, amount: int) -> int:
        """Restore up to ``amount`` HP without exceeding max HP. Returns HP restored."""
        if amount < 0:
            raise ValueError("Heal amount must be non-negative")
        if not self.is_alive:
            return 0
        restored = min(amount, self.stats.max_hp - self.hp)
        self.hp += restored
        return restored

    def apply_knockback(self, direction: Vec2, speed: float, duration: float) -> None:
        """Push the character along ``direction`` for ``duration`` seconds.

        The push is reduced by :attr:`knockback_resist`.
        """
        self.knockback = direction.normalized() * (speed * (1.0 - self.knockback_resist))
        self.knockback_left = duration

    def clamp_hp(self) -> None:
        """Keep HP within the current maximum (e.g. after removing gear)."""
        self.hp = max(0, min(self.hp, self.stats.max_hp))

    def tick_timers(self, dt: float) -> None:
        """Advance cooldown, invulnerability and knockback timers by ``dt`` seconds."""
        self.attack_cooldown_left = max(0.0, self.attack_cooldown_left - dt)
        self.invulnerable_left = max(0.0, self.invulnerable_left - dt)
        self.knockback_left = max(0.0, self.knockback_left - dt)
        if self.knockback_left == 0:
            self.knockback = Vec2()
