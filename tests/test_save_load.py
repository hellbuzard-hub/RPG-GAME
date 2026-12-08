import json
import random
from pathlib import Path

import pytest

from rpg.core.errors import SaveError
from rpg.core.events import EventBus
from rpg.core.geometry import Vec2
from rpg.data.definitions import EquipSlot, ItemKind, QuestState, Rarity
from rpg.data.loader import GameData
from rpg.entities.player import Player
from rpg.systems.save_load import (
    SAVE_DIR_ENV,
    default_save_path,
    load_game,
    save_game,
    snapshot,
)
from rpg.world.world import World


@pytest.fixture
def world(game_data: GameData) -> World:
    player = Player.create(game_data.classes["rogue"], game_data, Vec2())
    w = World(game_data, player, game_data.config.starting_map, random.Random(), EventBus())
    w.place_player_at_start()
    return w


def load(path: Path, game_data: GameData) -> World:
    return load_game(path, game_data, random.Random(), EventBus())


def write_save(path: Path, world: World, **overrides: object) -> None:
    data = snapshot(world)
    data["player"].update(overrides)
    path.write_text(json.dumps(data))


def test_round_trip_preserves_progress(world: World, game_data: GameData, tmp_path: Path) -> None:
    p = world.player
    p.gain_xp(60)
    p.hp -= 10
    p.gold = 42
    p.inventory.add("wolf_pelt", 5)
    p.equipment.equip(game_data.items["chainmail"])
    p.position = p.position + Vec2(8, 0)
    world.flags.add("elder_gift")
    world.defeated.update({0, 3})

    path = tmp_path / "save.json"
    save_game(world, path)
    restored = load(path, game_data)

    q = restored.player
    assert (q.class_def.id, q.level, q.progression.xp, q.hp, q.gold) == (
        "rogue",
        p.level,
        p.progression.xp,
        p.hp,
        42,
    )
    assert q.position == p.position
    assert q.inventory.count("wolf_pelt") == 5
    assert q.inventory.count("health_potion") == 4
    assert q.equipment.get(EquipSlot.ARMOR) is game_data.items["chainmail"]
    assert q.equipment.get(EquipSlot.WEAPON) is game_data.items["twin_daggers"]
    assert restored.flags == {"elder_gift"}
    assert restored.defeated == {0, 3}
    assert len(restored.enemies) == len(world.enemies) - 2


def test_round_trip_preserves_quests(world: World, game_data: GameData, tmp_path: Path) -> None:
    world.quests.record_kill("wolf")
    world.quests.start("wolf_hunt")
    world.quests.start("gel_for_ilsa")
    world.player.inventory.add("slime_gel", 3)
    world.quests.complete("gel_for_ilsa")

    path = tmp_path / "save.json"
    save_game(world, path)
    restored = load(path, game_data)
    assert restored.quests.snapshot() == world.quests.snapshot()
    assert restored.quests.state("wolf_hunt") is QuestState.ACTIVE
    assert restored.quests.state("gel_for_ilsa") is QuestState.COMPLETED


def test_round_trip_preserves_generated_items_and_shops(
    world: World, game_data: GameData, tmp_path: Path
) -> None:
    sword = world.item_generator.generate(3, kind=ItemKind.WEAPON, rarity=Rarity.EPIC)
    cloak = world.item_generator.generate(2, kind=ItemKind.ARMOR)
    world.player.inventory.add_item(sword)
    world.player.equipment.equip(cloak)
    shop = world.shops["merchant"]
    shop.restock_if_due(2)
    world.player.inventory.add("wolf_pelt")
    shop.sell(world.player, len(world.player.inventory.slots) - 1)

    path = tmp_path / "save.json"
    save_game(world, path)
    restored = load(path, game_data)
    assert restored.player.inventory.count(sword.id) == 1
    assert restored.player.inventory.slots[-1].item == sword
    assert restored.player.equipment.get(EquipSlot.ARMOR) == cloak
    again = restored.shops["merchant"]
    assert again.stock() == shop.stock()
    assert again.buyback() == shop.buyback()


def test_version_2_equipment_ids_still_load(
    world: World, game_data: GameData, tmp_path: Path
) -> None:
    path = tmp_path / "save.json"
    data = snapshot(world)
    data["version"] = 2
    data["player"]["equipment"] = {"weapon": "iron_sword"}
    for entry in data["player"]["inventory"]:
        assert "item" in entry
    del data["shops"]
    path.write_text(json.dumps(data))
    restored = load(path, game_data)
    assert restored.player.equipment.get(EquipSlot.WEAPON) is game_data.items["iron_sword"]
    assert len(restored.shops["merchant"].stock()) == len(game_data.shops["merchant"].stock)


def test_invalid_generated_item(world: World, game_data: GameData, tmp_path: Path) -> None:
    path = tmp_path / "save.json"
    write_save(path, world, inventory=[{"generated": {"id": "x", "name": "x"}, "quantity": 1}])
    with pytest.raises(SaveError, match="invalid"):
        load(path, game_data)


def test_version_1_save_loads_without_quests(
    world: World, game_data: GameData, tmp_path: Path
) -> None:
    path = tmp_path / "save.json"
    data = snapshot(world)
    data["version"] = 1
    del data["quests"]
    path.write_text(json.dumps(data))
    restored = load(path, game_data)
    assert restored.quests.in_progress() == []
    assert restored.quests.state("clear_ruins") is QuestState.AVAILABLE


@pytest.mark.parametrize(
    ("quests", "message"),
    [
        ({"started": ["nope"]}, "Unknown quest 'nope'"),
        ({"kills": {"wolf": -1}}, "invalid"),
    ],
)
def test_invalid_quest_progress(
    world: World, game_data: GameData, tmp_path: Path, quests: dict[str, object], message: str
) -> None:
    path = tmp_path / "save.json"
    data = snapshot(world)
    data["quests"] = quests
    path.write_text(json.dumps(data))
    with pytest.raises(SaveError, match=message):
        load(path, game_data)


def test_save_overwrites_atomically(world: World, tmp_path: Path) -> None:
    path = tmp_path / "nested" / "save.json"
    save_game(world, path)
    save_game(world, path)
    assert [f.name for f in path.parent.iterdir()] == ["save.json"]


def test_save_to_unwritable_location(world: World, tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")
    with pytest.raises(SaveError, match="Could not write save"):
        save_game(world, blocker / "save.json")


def test_missing_file(game_data: GameData, tmp_path: Path) -> None:
    with pytest.raises(SaveError, match="No save file"):
        load(tmp_path / "nope.json", game_data)


def test_corrupt_json(game_data: GameData, tmp_path: Path) -> None:
    path = tmp_path / "save.json"
    path.write_text("{ truncated")
    with pytest.raises(SaveError, match="unreadable"):
        load(path, game_data)


def test_unsupported_version(world: World, game_data: GameData, tmp_path: Path) -> None:
    path = tmp_path / "save.json"
    data = snapshot(world)
    data["version"] = 99
    path.write_text(json.dumps(data))
    with pytest.raises(SaveError, match="Unsupported save version 99"):
        load(path, game_data)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"class_id": "necromancer"}, "Unknown class"),
        ({"inventory": [{"item": "ghost_item", "quantity": 1}]}, "Unknown item"),
        ({"equipment": {"weapon": "health_potion"}}, "cannot be equipped"),
        ({"hp": "full"}, "wrong type"),
        ({"position": [1]}, "invalid"),
    ],
)
def test_invalid_contents(
    world: World, game_data: GameData, tmp_path: Path, overrides: dict[str, object], message: str
) -> None:
    path = tmp_path / "save.json"
    write_save(path, world, **overrides)
    with pytest.raises(SaveError, match=message):
        load(path, game_data)


def test_player_saved_inside_wall_is_moved_to_start(
    world: World, game_data: GameData, tmp_path: Path
) -> None:
    path = tmp_path / "save.json"
    write_save(path, world, position=[1.0, 1.0])  # top-left corner is a tree
    restored = load(path, game_data)
    assert not restored.tilemap.collides(restored.player.hitbox)


def test_default_save_path_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SAVE_DIR_ENV, str(tmp_path))
    assert default_save_path() == tmp_path / "save.json"
