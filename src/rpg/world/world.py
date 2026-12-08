"""The world simulation: one map, its inhabitants, and the per-step update."""

from __future__ import annotations

import random

from rpg.core.events import EventBus
from rpg.core.input import InputState
from rpg.data.loader import GameData
from rpg.entities.enemy import Enemy
from rpg.entities.npc import Npc, Pickup
from rpg.entities.player import Player
from rpg.systems.ai import EnemyAI
from rpg.systems.combat import CombatSystem
from rpg.systems.itemgen import ItemGenerator
from rpg.systems.loot import LootSystem
from rpg.systems.movement import move_and_collide
from rpg.systems.quests import QuestLog, QuestProgress
from rpg.systems.shop import Shop, ShopState
from rpg.world.tilemap import TileMap


class World:
    """Owns everything on the current map and advances it in fixed steps.

    Events published (in addition to the combat system's and quest log's):
        ``item_picked_up`` (item, quantity), ``gold_picked_up`` (amount),
        ``inventory_full`` (item).
    """

    def __init__(
        self,
        data: GameData,
        player: Player,
        map_id: str,
        rng: random.Random,
        bus: EventBus,
        *,
        flags: set[str] | None = None,
        defeated: set[int] | None = None,
        quests: QuestProgress | None = None,
        shops: dict[str, ShopState] | None = None,
    ) -> None:
        """Create the world and spawn the map's NPCs and surviving enemies.

        Args:
            data: Loaded game content.
            player: The player, already positioned (or to be placed at map start).
            map_id: Which map to load.
            rng: Shared random source.
            bus: Event bus for gameplay events.
            flags: Story flags already set (from a save).
            defeated: Placement indices of enemies already killed on this map.
            quests: Quest progress already made (from a save).
            shops: Shop stock (from a save); shops not listed start fresh.
        """
        self.data = data
        self.player = player
        self.map_id = map_id
        self.bus = bus
        self.flags: set[str] = set(flags or ())
        self.defeated: set[int] = set(defeated or ())
        self.combat = CombatSystem(data.config, rng, bus)
        self.ai = EnemyAI(rng)
        self.quests = QuestLog(data.quests, player, bus, quests)
        self.item_generator = ItemGenerator(data.itemgen, rng)
        self.loot = LootSystem(data.items, self.item_generator, rng)
        saved_shops = shops or {}
        self.shops: dict[str, Shop] = {
            shop_id: Shop(shop, data.items, self.item_generator, saved_shops.get(shop_id))
            for shop_id, shop in data.shops.items()
        }

        map_def = data.maps[map_id]
        self.tilemap = TileMap(map_def, data.tiles, data.config.tile_size)
        self.enemies: list[Enemy] = [
            Enemy.spawn(data.enemies[p.def_id], self.tilemap.tile_center(p.col, p.row), i)
            for i, p in enumerate(map_def.enemies)
            if i not in self.defeated
        ]
        self.npcs: list[Npc] = [
            Npc(
                position=self.tilemap.tile_center(p.col, p.row),
                size=data.config.player_size,
                definition=data.npcs[p.def_id],
            )
            for p in map_def.npcs
        ]
        self.pickups: list[Pickup] = []
        self.elapsed = 0.0

    def place_player_at_start(self) -> None:
        """Move the player to the map's starting tile."""
        self.player.position = self.tilemap.tile_center(*self.data.maps[self.map_id].player_start)

    def update(self, dt: float, inputs: InputState) -> None:
        """Advance the simulation by one fixed step of ``dt`` seconds."""
        self.elapsed += dt
        player = self.player
        if not player.is_alive:
            return

        self._move_player(dt, inputs)
        if inputs.attack:
            for hit in self.combat.player_attack(player, self.enemies):
                if hit.killed and isinstance(hit.target, Enemy):
                    self.defeated.add(hit.target.spawn_id)
                    self.quests.record_kill(hit.target.definition.id)
                    self.pickups.extend(self.loot.drop(hit.target))
        self._update_enemies(dt)
        self._collect_pickups()
        # Collect objectives depend on the inventory, which can change many ways.
        self.quests.refresh()
        player.tick_timers(dt)

    def _move_player(self, dt: float, inputs: InputState) -> None:
        player = self.player
        direction = inputs.move.normalized()
        if direction.length():
            player.facing = direction
        velocity = direction * player.stats.speed + player.knockback
        move_and_collide(player, velocity * dt, self.tilemap)

    def _update_enemies(self, dt: float) -> None:
        for enemy in self.enemies:
            decision = self.ai.update(enemy, self.player, dt)
            move_and_collide(enemy, (decision.velocity + enemy.knockback) * dt, self.tilemap)
            if decision.strike:
                self.combat.enemy_strike(enemy, self.player)
            enemy.tick_timers(dt)
        self.enemies = [e for e in self.enemies if e.is_alive]

    def _collect_pickups(self) -> None:
        radius = self.data.config.pickup_radius
        remaining: list[Pickup] = []
        for pickup in self.pickups:
            if self.player.distance_to(pickup) > radius:
                pickup.warned_full = False
                remaining.append(pickup)
                continue
            if pickup.item is None:
                self.player.gold += pickup.quantity
                self.bus.publish("gold_picked_up", amount=pickup.quantity)
                continue
            leftover = self.player.inventory.add_item(pickup.item, pickup.quantity)
            taken = pickup.quantity - leftover
            if taken:
                self.bus.publish("item_picked_up", item=pickup.item, quantity=taken)
            if leftover:
                pickup.quantity = leftover
                remaining.append(pickup)
                if not pickup.warned_full:
                    pickup.warned_full = True
                    self.bus.publish("inventory_full", item=pickup.item)
        self.pickups = remaining

    def nearest_npc(self) -> Npc | None:
        """The closest NPC within interaction range of the player, if any."""
        radius = self.data.config.interact_radius
        in_range = [n for n in self.npcs if self.player.distance_to(n) <= radius]
        return min(in_range, key=self.player.distance_to, default=None)
