from dataclasses import replace

import pytest

from rpg.core.errors import InventoryError
from rpg.core.geometry import Vec2
from rpg.data.definitions import EquipSlot
from rpg.data.loader import GameData
from rpg.entities.player import Player
from rpg.systems.item_use import unequip, use_item


@pytest.fixture
def knight(game_data: GameData) -> Player:
    return Player.create(game_data.classes["knight"], game_data, Vec2())


def index_of(player: Player, item_id: str) -> int:
    return next(i for i, s in enumerate(player.inventory.slots) if s.item.id == item_id)


def test_potion_heals_and_is_consumed(knight: Player) -> None:
    knight.hp -= 50
    message = use_item(knight, index_of(knight, "health_potion"))
    assert message == "Used Health Potion (+30 HP)"
    assert knight.inventory.count("health_potion") == 2


def test_potion_refused_at_full_health(knight: Player) -> None:
    with pytest.raises(InventoryError, match="full health"):
        use_item(knight, index_of(knight, "health_potion"))
    assert knight.inventory.count("health_potion") == 3


def test_equip_swaps_previous_into_inventory(knight: Player, game_data: GameData) -> None:
    knight.inventory.add("iron_sword")
    use_item(knight, index_of(knight, "iron_sword"))
    assert knight.equipment.get(EquipSlot.WEAPON) is game_data.items["iron_sword"]
    assert knight.inventory.count("rusty_sword") == 1
    assert knight.inventory.count("iron_sword") == 0
    assert knight.stats.attack == 10 + 6


def test_swap_rolled_back_when_no_room_for_old_piece(game_data: GameData) -> None:
    # Stackable weapons: equipping one from a stack of 2 frees no slot.
    items = dict(game_data.items)
    items["throwing_axe"] = replace(items["iron_sword"], id="throwing_axe", max_stack=5)
    data = replace(game_data, items=items)
    knight = Player.create(data.classes["knight"], data, Vec2())
    inv = knight.inventory
    inv.clear()
    inv.add("throwing_axe", 2)
    inv.add("chainmail", inv.capacity - 1)
    snapshot = [(s.item.id, s.quantity) for s in inv.slots]

    with pytest.raises(InventoryError, match="No room to swap out Rusty Sword"):
        use_item(knight, 0)

    assert [(s.item.id, s.quantity) for s in inv.slots] == snapshot
    assert knight.equipment.get(EquipSlot.WEAPON) is data.items["rusty_sword"]


def test_material_cannot_be_used(knight: Player) -> None:
    knight.inventory.add("wolf_pelt")
    with pytest.raises(InventoryError, match="can't be used"):
        use_item(knight, index_of(knight, "wolf_pelt"))


def test_empty_slot(knight: Player) -> None:
    with pytest.raises(InventoryError):
        use_item(knight, 99)


def test_unequip(knight: Player) -> None:
    assert unequip(knight, EquipSlot.ARMOR) == "Unequipped Leather Armor"
    assert knight.equipment.get(EquipSlot.ARMOR) is None
    assert knight.inventory.count("leather_armor") == 1
    with pytest.raises(InventoryError, match="Nothing equipped"):
        unequip(knight, EquipSlot.ARMOR)


def test_unequip_refused_when_full(knight: Player) -> None:
    inv = knight.inventory
    inv.add("iron_sword", inv.capacity)
    with pytest.raises(InventoryError, match="full"):
        unequip(knight, EquipSlot.WEAPON)
    assert knight.equipment.get(EquipSlot.WEAPON) is not None


def test_unequipping_max_hp_gear_clamps_hp(knight: Player) -> None:
    knight.inventory.add("chainmail")
    use_item(knight, index_of(knight, "chainmail"))
    knight.hp = knight.stats.max_hp
    unequip(knight, EquipSlot.ARMOR)
    assert knight.hp == knight.stats.max_hp == 120
