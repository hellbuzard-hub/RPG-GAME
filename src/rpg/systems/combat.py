"""Real-time melee combat: hit detection, damage, knockback, XP and loot."""

from __future__ import annotations

import random
from dataclasses import dataclass

from rpg.core.events import EventBus
from rpg.core.geometry import Rect, Vec2
from rpg.data.definitions import EnemyDef, GameConfig, ItemStack
from rpg.entities.character import Character
from rpg.entities.enemy import Enemy
from rpg.entities.npc import Pickup
from rpg.entities.player import Player
from rpg.systems.damage import DamageResult, DamageRules, calculate_damage

ENEMY_WINDUP_SECONDS = 0.35
"""How long an enemy telegraphs an attack before it lands."""
STRIKE_LEEWAY = 12.0
"""Extra reach when a telegraphed attack lands, so a small nudge during the windup
doesn't always make it whiff."""


@dataclass(frozen=True, slots=True)
class Hit:
    """One successful hit on a target."""

    target: Character
    result: DamageResult
    killed: bool


def attack_area(position: Vec2, facing: Vec2, attacker_size: int, reach: float) -> Rect:
    """The square in front of an attacker that a melee swing covers."""
    offset = facing.normalized() * (attacker_size / 2 + reach / 2)
    return Rect.centered(position + offset, reach, reach)


def roll_loot(definition: EnemyDef, rng: random.Random) -> list[ItemStack]:
    """Roll each loot entry independently and return what dropped."""
    drops = []
    for entry in definition.loot:
        if rng.random() < entry.chance:
            drops.append(ItemStack(entry.item_id, rng.randint(entry.min_qty, entry.max_qty)))
    return drops


class CombatSystem:
    """Resolves attacks between the player and enemies, publishing events as it goes.

    Events published:
        ``hit`` (target, amount, critical), ``player_hurt`` (amount),
        ``player_died``, ``enemy_killed`` (enemy, xp), ``level_up`` (level).
    """

    def __init__(self, config: GameConfig, rng: random.Random, bus: EventBus) -> None:
        self._config = config
        self._rules = DamageRules.from_config(config)
        self._rng = rng
        self._bus = bus

    def _strike(self, attacker: Character, target: Character) -> Hit | None:
        a, d = attacker.stats, target.stats
        result = calculate_damage(a.attack, d.defense, a.crit_chance, self._rules, self._rng)
        lost = target.take_damage(result.amount, self._config.invulnerability_time)
        if lost == 0:
            return None
        direction = target.position - attacker.position
        target.apply_knockback(direction, self._config.knockback_speed, self._config.knockback_time)
        self._bus.publish("hit", target=target, amount=lost, critical=result.critical)
        return Hit(target, DamageResult(lost, result.critical), not target.is_alive)

    def player_attack(self, player: Player, enemies: list[Enemy]) -> list[Hit]:
        """Swing the player's weapon, hitting every enemy in the attack area.

        Does nothing if the attack is on cooldown. Killed enemies award XP;
        call :meth:`drop_loot` to spawn their drops.
        """
        if not player.can_attack:
            return []
        player.attack_cooldown_left = self._config.player_attack_cooldown
        self._bus.publish("player_swing", player=player)
        area = attack_area(
            player.position, player.facing, player.size, self._config.player_attack_range
        )
        hits = []
        for enemy in enemies:
            if enemy.is_alive and area.intersects(enemy.hitbox):
                hit = self._strike(player, enemy)
                if hit:
                    hits.append(hit)
                    if hit.killed:
                        self._on_enemy_killed(player, enemy)
        return hits

    def enemy_strike(self, enemy: Enemy, player: Player) -> Hit | None:
        """Land an enemy's telegraphed attack if the player is still in range."""
        reach = enemy.definition.attack_range + STRIKE_LEEWAY
        if not enemy.is_alive or enemy.distance_to(player) > reach:
            return None
        hit = self._strike(enemy, player)
        if hit:
            self._bus.publish("player_hurt", amount=hit.result.amount)
            if hit.killed:
                self._bus.publish("player_died")
        return hit

    def _on_enemy_killed(self, player: Player, enemy: Enemy) -> None:
        xp = enemy.definition.xp_reward
        self._bus.publish("enemy_killed", enemy=enemy, xp=xp)
        if player.gain_xp(xp):
            self._bus.publish("level_up", level=player.level)

    def drop_loot(self, enemy: Enemy) -> list[Pickup]:
        """Roll an enemy's loot table and return pickups scattered around its body."""
        pickups = []
        for i, stack in enumerate(roll_loot(enemy.definition, self._rng)):
            offset = Vec2((i % 3 - 1) * 12, (i // 3) * 12)
            pickups.append(
                Pickup(
                    position=enemy.position + offset,
                    size=12,
                    item_id=stack.item_id,
                    quantity=stack.quantity,
                )
            )
        return pickups
