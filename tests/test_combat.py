import random
from dataclasses import replace

import pytest

from rpg.core.events import Event, EventBus
from rpg.core.geometry import Vec2
from rpg.data.definitions import EnemyDef, LootEntry
from rpg.data.loader import GameData
from rpg.entities.enemy import Enemy
from rpg.entities.player import Player
from rpg.systems.combat import CombatSystem, attack_area, roll_loot


@pytest.fixture
def bus() -> EventBus:
    return EventBus()


@pytest.fixture
def events(bus: EventBus) -> list[Event]:
    seen: list[Event] = []
    for name in ("hit", "enemy_killed", "level_up", "player_hurt", "player_died"):
        bus.subscribe(name, seen.append)
    return seen


@pytest.fixture
def combat(game_data: GameData, rng: random.Random, bus: EventBus) -> CombatSystem:
    return CombatSystem(game_data.config, rng, bus)


@pytest.fixture
def player(game_data: GameData) -> Player:
    p = Player.create(game_data.classes["knight"], game_data, Vec2(100, 100))
    p.facing = Vec2(1, 0)
    return p


def spawn(game_data: GameData, enemy_id: str, at: Vec2) -> Enemy:
    return Enemy.spawn(game_data.enemies[enemy_id], at)


def test_attack_area_is_in_front() -> None:
    area = attack_area(Vec2(0, 0), Vec2(1, 0), attacker_size=20, reach=40)
    assert area.center == Vec2(30, 0)
    assert area.left == 10


def test_player_hits_enemy_in_front_only(
    combat: CombatSystem, player: Player, game_data: GameData
) -> None:
    front = spawn(game_data, "skeleton", Vec2(130, 100))
    behind = spawn(game_data, "skeleton", Vec2(70, 100))
    hits = combat.player_attack(player, [front, behind])
    assert [h.target for h in hits] == [front]
    assert front.hp < front.stats.max_hp
    assert behind.hp == behind.stats.max_hp
    assert front.knockback.x > 0


def test_attack_respects_cooldown(
    combat: CombatSystem, player: Player, game_data: GameData
) -> None:
    enemy = spawn(game_data, "skeleton", Vec2(130, 100))
    assert combat.player_attack(player, [enemy])
    enemy.tick_timers(10)  # clear invulnerability, but not the player's cooldown
    assert combat.player_attack(player, [enemy]) == []


def test_kill_awards_xp_and_publishes_events(
    combat: CombatSystem, player: Player, game_data: GameData, events: list[Event]
) -> None:
    slime = spawn(game_data, "slime", Vec2(130, 100))
    slime.hp = 1
    hits = combat.player_attack(player, [slime])
    assert hits[0].killed
    assert player.progression.xp == game_data.enemies["slime"].xp_reward
    assert [e.name for e in events] == ["hit", "enemy_killed"]


def test_kill_can_level_up(
    combat: CombatSystem, player: Player, game_data: GameData, events: list[Event]
) -> None:
    player.progression.xp = 49
    slime = spawn(game_data, "slime", Vec2(130, 100))
    slime.hp = 1
    combat.player_attack(player, [slime])
    assert player.level == 2
    assert events[-1] == Event("level_up", {"level": 2})


def test_enemy_strike_requires_range(
    combat: CombatSystem, player: Player, game_data: GameData, events: list[Event]
) -> None:
    far = spawn(game_data, "goblin", Vec2(300, 100))
    assert combat.enemy_strike(far, player) is None
    near = spawn(game_data, "goblin", Vec2(120, 100))
    hit = combat.enemy_strike(near, player)
    assert hit is not None
    assert player.hp == player.stats.max_hp - hit.result.amount
    assert "player_hurt" in [e.name for e in events]


def test_player_death_event(
    combat: CombatSystem, player: Player, game_data: GameData, events: list[Event]
) -> None:
    player.hp = 1
    combat.enemy_strike(spawn(game_data, "skeleton", Vec2(120, 100)), player)
    assert not player.is_alive
    assert events[-1].name == "player_died"


def test_roll_loot_respects_chance(game_data: GameData) -> None:
    definition: EnemyDef = replace(
        game_data.enemies["slime"],
        loot=(LootEntry("slime_gel", 1.0, 2, 2), LootEntry("health_potion", 0.0)),
    )
    drops = roll_loot(definition, random.Random(0))
    assert [(d.item_id, d.quantity) for d in drops] == [("slime_gel", 2)]


def test_drop_loot_creates_pickups(combat: CombatSystem, game_data: GameData) -> None:
    definition = replace(game_data.enemies["slime"], loot=(LootEntry("wolf_pelt", 1.0),))
    pickups = combat.drop_loot(Enemy.spawn(definition, Vec2(50, 50)))
    assert len(pickups) == 1
    assert pickups[0].item_id == "wolf_pelt"


def test_heavy_enemies_resist_knockback(game_data: GameData) -> None:
    skeleton = spawn(game_data, "skeleton", Vec2(0, 0))
    slime = spawn(game_data, "slime", Vec2(0, 0))
    skeleton.apply_knockback(Vec2(1, 0), speed=100, duration=0.1)
    slime.apply_knockback(Vec2(1, 0), speed=100, duration=0.1)
    assert skeleton.knockback.x == pytest.approx(15)
    assert slime.knockback.x == pytest.approx(100)


def test_strike_lands_with_small_leeway(
    combat: CombatSystem, player: Player, game_data: GameData
) -> None:
    goblin = spawn(game_data, "goblin", player.position + Vec2(28 + 10, 0))  # range 28
    assert combat.enemy_strike(goblin, player) is not None


def test_enemy_is_not_stun_locked(game_data: GameData) -> None:
    """Regression: knockback from repeated player hits used to push enemies out of
    range before every telegraphed strike, so a hero holding attack took no damage."""
    from rpg.core.input import InputState
    from rpg.world.world import World

    bus = EventBus()
    hurt: list[Event] = []
    bus.subscribe("player_hurt", hurt.append)
    player = Player.create(game_data.classes["knight"], game_data, Vec2())
    world = World(game_data, player, game_data.config.starting_map, random.Random(1), bus)
    world.enemies.clear()
    player.position = world.tilemap.tile_center(16, 16)
    player.facing = Vec2(1, 0)
    world.enemies.append(spawn(game_data, "skeleton", player.position + Vec2(30, 0)))
    for _ in range(5 * 60):
        world.update(1 / 60, InputState(attack=True))
    assert hurt
