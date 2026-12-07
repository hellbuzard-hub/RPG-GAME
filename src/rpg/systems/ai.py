"""Enemy behaviour as a small finite-state machine.

IDLE   --player within aggro radius-->           CHASE
CHASE  --in attack range and off cooldown-->     WINDUP
WINDUP --timer ends (strike!)-->                 CHASE
CHASE  --player escapes / leash exceeded-->      RETURN
RETURN --reached home (fully healed)-->          IDLE
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from rpg.core.geometry import Vec2
from rpg.entities.enemy import AiState, Enemy
from rpg.entities.player import Player
from rpg.systems.combat import ENEMY_WINDUP_SECONDS

LEASH_FACTOR = 2.5
"""Enemies give up once this many aggro radii from home."""
ESCAPE_FACTOR = 1.5
"""Enemies give up once the player is this many aggro radii away."""
WANDER_RADIUS = 48.0
WANDER_SPEED_FACTOR = 0.4
ARRIVE_DISTANCE = 4.0


@dataclass(frozen=True, slots=True)
class AiDecision:
    """What an enemy wants to do this step."""

    velocity: Vec2 = field(default_factory=Vec2)
    strike: bool = False


class EnemyAI:
    """Drives every enemy's state machine."""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng

    def update(self, enemy: Enemy, player: Player, dt: float) -> AiDecision:
        """Advance ``enemy``'s state by ``dt`` seconds and return its intent."""
        if not enemy.is_alive:
            return AiDecision()
        handler = {
            AiState.IDLE: self._idle,
            AiState.CHASE: self._chase,
            AiState.WINDUP: self._windup,
            AiState.RETURN: self._return,
        }[enemy.state]
        return handler(enemy, player, dt)

    def _sees(self, enemy: Enemy, player: Player) -> bool:
        return player.is_alive and enemy.distance_to(player) <= enemy.definition.aggro_radius

    def _idle(self, enemy: Enemy, player: Player, dt: float) -> AiDecision:
        if self._sees(enemy, player):
            enemy.state = AiState.CHASE
            enemy.wander_target = None
            return self._chase(enemy, player, dt)
        if enemy.wander_target is None:
            enemy.wander_wait -= dt
            if enemy.wander_wait > 0:
                return AiDecision()
            offset = Vec2(self._rng.uniform(-1, 1), self._rng.uniform(-1, 1)).normalized()
            enemy.wander_target = enemy.home + offset * self._rng.uniform(0, WANDER_RADIUS)
        to_target = enemy.wander_target - enemy.position
        if to_target.length() <= ARRIVE_DISTANCE:
            enemy.wander_target = None
            enemy.wander_wait = self._rng.uniform(1.0, 3.0)
            return AiDecision()
        speed = enemy.stats.speed * WANDER_SPEED_FACTOR
        return AiDecision(to_target.normalized() * speed)

    def _chase(self, enemy: Enemy, player: Player, dt: float) -> AiDecision:
        aggro = enemy.definition.aggro_radius
        too_far_from_home = enemy.position.distance_to(enemy.home) > aggro * LEASH_FACTOR
        if (
            not player.is_alive
            or too_far_from_home
            or enemy.distance_to(player) > aggro * ESCAPE_FACTOR
        ):
            enemy.state = AiState.RETURN
            return self._return(enemy, player, dt)
        to_player = player.position - enemy.position
        enemy.facing = to_player.normalized()
        if to_player.length() <= enemy.definition.attack_range:
            if enemy.can_attack:
                enemy.state = AiState.WINDUP
                enemy.windup_left = ENEMY_WINDUP_SECONDS
            return AiDecision()
        return AiDecision(to_player.normalized() * enemy.stats.speed)

    def _windup(self, enemy: Enemy, player: Player, dt: float) -> AiDecision:
        enemy.windup_left -= dt
        if enemy.windup_left > 0:
            return AiDecision()
        enemy.windup_left = 0.0
        enemy.attack_cooldown_left = enemy.definition.attack_cooldown
        enemy.state = AiState.CHASE
        return AiDecision(strike=True)

    def _return(self, enemy: Enemy, player: Player, dt: float) -> AiDecision:
        to_home = enemy.home - enemy.position
        if to_home.length() <= ARRIVE_DISTANCE:
            enemy.state = AiState.IDLE
            enemy.hp = enemy.stats.max_hp
            return AiDecision()
        return AiDecision(to_home.normalized() * enemy.stats.speed)
