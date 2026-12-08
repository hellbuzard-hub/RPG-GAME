import random

import pytest

from rpg.core.events import Event, EventBus
from rpg.core.geometry import Rect, Vec2
from rpg.core.input import InputState
from rpg.data.definitions import ItemDef, MapDef
from rpg.data.loader import GameData
from rpg.entities.enemy import AiState, Enemy
from rpg.entities.entity import Entity
from rpg.entities.npc import Pickup
from rpg.entities.player import Player
from rpg.systems.ai import EnemyAI
from rpg.systems.combat import ENEMY_WINDUP_SECONDS
from rpg.systems.movement import move_and_collide
from rpg.world.tilemap import TileMap
from rpg.world.world import World

DT = 1 / 60


@pytest.fixture
def box_map(game_data: GameData) -> TileMap:
    """A 5x5 room: walls around a 3x3 floor, 32px tiles."""
    rows = ("#####", "#...#", "#...#", "#...#", "#####")
    return TileMap(MapDef("box", "Box", rows, (2, 2)), game_data.tiles, 32)


class TestTileMap:
    def test_out_of_bounds_is_solid(self, box_map: TileMap) -> None:
        assert box_map.is_solid(-1, 0)
        assert box_map.is_solid(5, 2)
        assert not box_map.is_solid(2, 2)

    def test_collides(self, box_map: TileMap) -> None:
        assert not box_map.collides(Rect(40, 40, 20, 20))
        assert box_map.collides(Rect(20, 40, 20, 20))


class TestMovement:
    def test_free_movement(self, box_map: TileMap) -> None:
        e = Entity(position=Vec2(80, 80), size=20)
        move_and_collide(e, Vec2(5, -3), box_map)
        assert e.position == Vec2(85, 77)

    def test_stops_flush_against_wall(self, box_map: TileMap) -> None:
        e = Entity(position=Vec2(80, 80), size=20)
        move_and_collide(e, Vec2(100, 0), box_map)
        assert e.hitbox.right == pytest.approx(128, abs=0.01)
        assert not box_map.collides(e.hitbox)

    def test_large_move_does_not_tunnel(self, box_map: TileMap) -> None:
        e = Entity(position=Vec2(80, 80), size=20)
        move_and_collide(e, Vec2(-500, 0), box_map)
        assert e.hitbox.left == pytest.approx(32, abs=0.01)

    def test_slides_along_wall_diagonally(self, box_map: TileMap) -> None:
        e = Entity(position=Vec2(117, 80), size=20)
        move_and_collide(e, Vec2(10, 10), box_map)
        assert e.position.y == 90
        assert e.hitbox.right <= 128


@pytest.fixture
def player(game_data: GameData) -> Player:
    return Player.create(game_data.classes["knight"], game_data, Vec2(100, 100))


class TestEnemyAI:
    def test_idle_enemy_notices_player(self, game_data: GameData, player: Player) -> None:
        wolf = Enemy.spawn(game_data.enemies["wolf"], Vec2(200, 100))
        decision = EnemyAI(random.Random(0)).update(wolf, player, DT)
        assert wolf.state is AiState.CHASE
        assert decision.velocity.x < 0

    def test_windup_then_strike(self, game_data: GameData, player: Player) -> None:
        ai = EnemyAI(random.Random(0))
        goblin = Enemy.spawn(game_data.enemies["goblin"], Vec2(120, 100))
        goblin.state = AiState.CHASE
        ai.update(goblin, player, DT)
        assert goblin.state is AiState.WINDUP
        steps = round(ENEMY_WINDUP_SECONDS / DT)
        strikes = [ai.update(goblin, player, DT).strike for _ in range(steps + 1)]
        assert strikes.count(True) == 1
        assert goblin.state is AiState.CHASE
        assert goblin.attack_cooldown_left > 0

    def test_gives_up_and_heals_at_home(self, game_data: GameData, player: Player) -> None:
        ai = EnemyAI(random.Random(0))
        slime = Enemy.spawn(game_data.enemies["slime"], Vec2(100, 100))
        slime.position = Vec2(150, 100)
        slime.state, slime.hp = AiState.CHASE, 1
        player.position = Vec2(5000, 5000)
        decision = ai.update(slime, player, DT)
        assert slime.state is AiState.RETURN
        assert decision.velocity.x < 0
        slime.position = slime.home
        ai.update(slime, player, DT)
        assert slime.state is AiState.IDLE
        assert slime.hp == slime.stats.max_hp


@pytest.fixture
def world(game_data: GameData, player: Player) -> World:
    w = World(game_data, player, game_data.config.starting_map, random.Random(3), EventBus())
    w.place_player_at_start()
    w.enemies.clear()
    return w


def pelt(world: World) -> ItemDef:
    return world.data.items["wolf_pelt"]


class TestWorld:
    def test_player_moves_and_faces_direction(self, world: World) -> None:
        start = world.player.position
        world.update(DT, InputState(move=Vec2(1, 0)))
        assert world.player.position.x > start.x
        assert world.player.facing == Vec2(1, 0)

    def test_killed_enemy_is_remembered(self, world: World, game_data: GameData) -> None:
        p = world.player
        enemy = Enemy.spawn(game_data.enemies["slime"], p.position + Vec2(0, 30), spawn_id=7)
        enemy.hp = 1
        world.enemies.append(enemy)
        p.facing = Vec2(0, 1)
        world.update(DT, InputState(attack=True))
        assert world.enemies == []
        assert 7 in world.defeated

    def test_kills_count_towards_quests(self, world: World, game_data: GameData) -> None:
        world.quests.start("wolf_hunt")
        p = world.player
        wolf = Enemy.spawn(game_data.enemies["wolf"], p.position + Vec2(0, 30), spawn_id=7)
        wolf.hp = 1
        world.enemies.append(wolf)
        p.facing = Vec2(0, 1)
        world.update(DT, InputState(attack=True))
        assert [pr.current for pr in world.quests.progress("wolf_hunt")] == [1]

    def test_defeated_enemies_do_not_respawn(self, game_data: GameData, player: Player) -> None:
        map_id = game_data.config.starting_map
        total = len(game_data.maps[map_id].enemies)
        w = World(game_data, player, map_id, random.Random(), EventBus(), defeated={0, 1})
        assert len(w.enemies) == total - 2

    def test_pickup_collected(self, world: World) -> None:
        seen: list[Event] = []
        world.bus.subscribe("item_picked_up", seen.append)
        world.pickups.append(
            Pickup(position=world.player.position, size=12, item=pelt(world), quantity=3)
        )
        world.update(DT, InputState())
        assert world.pickups == []
        assert world.player.inventory.count("wolf_pelt") == 3
        assert seen[0].data == {"item": pelt(world), "quantity": 3}

    def test_gold_collected(self, world: World) -> None:
        seen: list[Event] = []
        world.bus.subscribe("gold_picked_up", seen.append)
        world.pickups.append(Pickup(position=world.player.position, size=12, item=None, quantity=7))
        world.update(DT, InputState())
        assert world.player.gold == 7
        assert world.pickups == []
        assert seen[0].data == {"amount": 7}

    def test_generated_pickup_collected(self, world: World) -> None:
        item = world.item_generator.generate(2)
        world.pickups.append(Pickup(position=world.player.position, size=12, item=item, quantity=1))
        world.update(DT, InputState())
        assert world.player.inventory.count(item.id) == 1

    def test_kill_drops_gold(self, world: World, game_data: GameData) -> None:
        p = world.player
        enemy = Enemy.spawn(game_data.enemies["skeleton"], p.position + Vec2(0, 30), spawn_id=7)
        enemy.hp = 1
        world.enemies.append(enemy)
        p.facing = Vec2(0, 1)
        world.update(DT, InputState(attack=True))
        assert any(pk.is_gold for pk in world.pickups)

    def test_full_inventory_leaves_pickup_and_warns_once(self, world: World) -> None:
        warnings: list[Event] = []
        world.bus.subscribe("inventory_full", warnings.append)
        inv = world.player.inventory
        while inv.space_for("iron_sword"):
            inv.add("iron_sword")
        world.pickups.append(
            Pickup(
                position=world.player.position,
                size=12,
                item=world.data.items["iron_sword"],
                quantity=1,
            )
        )
        for _ in range(5):
            world.update(DT, InputState())
        assert len(world.pickups) == 1
        assert len(warnings) == 1

    def test_nearest_npc(self, world: World) -> None:
        npc = world.npcs[0]
        world.player.position = npc.position + Vec2(10, 0)
        assert world.nearest_npc() is npc
        world.player.position = Vec2(9999, 9999)
        assert world.nearest_npc() is None

    def test_dead_player_freezes_world(self, world: World) -> None:
        world.player.hp = 0
        start = world.player.position
        world.update(DT, InputState(move=Vec2(1, 0)))
        assert world.player.position == start
