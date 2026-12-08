import random
from dataclasses import replace

from rpg.core.geometry import Vec2
from rpg.data.definitions import GearDrop, LootEntry
from rpg.data.loader import GameData
from rpg.entities.enemy import Enemy
from rpg.systems.itemgen import ItemGenerator, is_generated
from rpg.systems.loot import LootSystem, roll_loot


def loot_system(game_data: GameData, seed: int = 0) -> LootSystem:
    rng = random.Random(seed)
    return LootSystem(game_data.items, ItemGenerator(game_data.itemgen, rng), rng)


def test_roll_loot_respects_chance(game_data: GameData) -> None:
    definition = replace(
        game_data.enemies["slime"],
        loot=(LootEntry("slime_gel", 1.0, 2, 2), LootEntry("health_potion", 0.0)),
    )
    drops = roll_loot(definition, random.Random(0))
    assert [(d.item_id, d.quantity) for d in drops] == [("slime_gel", 2)]


def test_drop_creates_item_gold_and_gear_pickups(game_data: GameData) -> None:
    definition = replace(
        game_data.enemies["slime"],
        loot=(LootEntry("wolf_pelt", 1.0),),
        gold=(5, 5),
        gear=GearDrop(chance=1.0, level=2),
    )
    pickups = loot_system(game_data).drop(Enemy.spawn(definition, Vec2(50, 50)))
    assert pickups[0].item is game_data.items["wolf_pelt"]
    assert pickups[1].item is not None and is_generated(pickups[1].item)
    assert pickups[1].item.level == 2
    assert pickups[2].is_gold and pickups[2].quantity == 5
    assert len({(p.position.x, p.position.y) for p in pickups}) == 3  # scattered


def test_no_gold_or_gear_when_not_configured(game_data: GameData) -> None:
    definition = replace(game_data.enemies["slime"], loot=(), gold=(0, 0), gear=None)
    assert loot_system(game_data).drop(Enemy.spawn(definition, Vec2())) == []


def test_skeletons_usually_drop_gear(game_data: GameData) -> None:
    loot = loot_system(game_data, seed=3)
    gear = sum(
        any(is_generated(i) for i, _ in loot.roll(game_data.enemies["skeleton"]).items)
        for _ in range(400)
    )
    assert 0.65 < gear / 400 < 0.85
