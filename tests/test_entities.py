import pytest

from rpg.core.geometry import Vec2
from rpg.data.loader import GameData
from rpg.entities.enemy import Enemy
from rpg.entities.player import Player


@pytest.fixture
def knight(game_data: GameData) -> Player:
    return Player.create(game_data.classes["knight"], game_data, Vec2(0, 0))


def test_player_starts_with_class_kit(knight: Player, game_data: GameData) -> None:
    assert knight.level == 1
    assert knight.hp == knight.stats.max_hp
    assert knight.inventory.count("health_potion") == 3
    # base attack 10 + rusty sword 2
    assert knight.stats.attack == 12


def test_level_up_applies_growth_and_heals(knight: Player) -> None:
    knight.hp = 1
    gained = knight.gain_xp(50)  # exactly level 1 -> 2 on the default curve
    assert gained == 1
    assert knight.stats.max_hp == 120 + 14
    assert knight.hp == knight.stats.max_hp


def test_take_damage_grants_invulnerability(knight: Player) -> None:
    assert knight.take_damage(10, invulnerability=0.5) == 10
    assert knight.take_damage(10, invulnerability=0.5) == 0
    knight.tick_timers(0.5)
    assert knight.take_damage(10) == 10


def test_damage_cannot_exceed_remaining_hp(game_data: GameData) -> None:
    slime = Enemy.spawn(game_data.enemies["slime"], Vec2(0, 0))
    assert slime.take_damage(999) == 24
    assert not slime.is_alive
    assert slime.take_damage(5) == 0


def test_heal_caps_at_max_and_ignores_dead(knight: Player) -> None:
    knight.hp -= 20
    assert knight.heal(50) == 20
    knight.hp = 0
    assert knight.heal(50) == 0


def test_negative_amounts_rejected(knight: Player) -> None:
    with pytest.raises(ValueError):
        knight.take_damage(-1)
    with pytest.raises(ValueError):
        knight.heal(-1)


def test_knockback_expires(knight: Player) -> None:
    knight.apply_knockback(Vec2(3, 4), speed=100, duration=0.1)
    assert knight.knockback == Vec2(60, 80)
    knight.tick_timers(0.1)
    assert knight.knockback == Vec2()


def test_clamp_hp_after_losing_max_hp_gear(knight: Player, game_data: GameData) -> None:
    knight.equipment.equip(game_data.items["chainmail"])
    knight.hp = knight.stats.max_hp
    knight.equipment.equip(game_data.items["leather_armor"])
    knight.clamp_hp()
    assert knight.hp == knight.stats.max_hp
