import random
from collections import Counter

import pytest

from rpg.data.definitions import ItemKind, Rarity
from rpg.data.loader import GameData
from rpg.systems.itemgen import ItemGenerator, is_generated


@pytest.fixture
def gen(game_data: GameData) -> ItemGenerator:
    return ItemGenerator(game_data.itemgen, random.Random(11))


def test_same_seed_same_item(game_data: GameData) -> None:
    a = ItemGenerator(game_data.itemgen, random.Random(5)).generate(3)
    b = ItemGenerator(game_data.itemgen, random.Random(5)).generate(3)
    assert a == b


def test_items_are_unique_and_marked(gen: ItemGenerator) -> None:
    items = [gen.generate(2) for _ in range(200)]
    assert len({i.id for i in items}) == 200
    assert all(is_generated(i) for i in items)
    assert all(i.kind in (ItemKind.WEAPON, ItemKind.ARMOR) and i.max_stack == 1 for i in items)


def test_forced_kind_and_rarity(gen: ItemGenerator) -> None:
    item = gen.generate(4, kind=ItemKind.ARMOR, rarity=Rarity.EPIC)
    assert item.kind is ItemKind.ARMOR
    assert item.rarity is Rarity.EPIC
    assert item.level == 4


def test_bases_unlock_with_level(gen: ItemGenerator, game_data: GameData) -> None:
    low_icons = {gen.generate(1).icon for _ in range(300)}
    bases = game_data.itemgen.bases.values()
    assert low_icons <= {b.icon for b in bases if b.min_level <= 1}
    assert "gen_plate" not in low_icons


def test_affixes_follow_rarity(gen: ItemGenerator, game_data: GameData) -> None:
    base_names = {b.name for b in game_data.itemgen.bases.values()}
    for _ in range(50):
        assert gen.generate(3, rarity=Rarity.COMMON).name in base_names
        assert gen.generate(3, rarity=Rarity.RARE).name not in base_names


def test_legendary_has_unique_name(gen: ItemGenerator, game_data: GameData) -> None:
    item = gen.generate(5, rarity=Rarity.LEGENDARY)
    names = game_data.itemgen
    assert any(item.name.startswith(first) for first in names.legendary_first)
    assert "legendary" in item.description


def test_higher_level_is_stronger_on_average(game_data: GameData) -> None:
    def mean_attack(level: int) -> float:
        g = ItemGenerator(game_data.itemgen, random.Random(level))
        items = [g.generate(level, kind=ItemKind.WEAPON, rarity=Rarity.COMMON) for _ in range(300)]
        return sum(i.bonus.attack for i in items) / len(items)

    assert mean_attack(5) > mean_attack(1) + 2


def test_rarer_items_are_worth_more(game_data: GameData) -> None:
    def mean_value(rarity: Rarity) -> float:
        g = ItemGenerator(game_data.itemgen, random.Random(3))
        return sum(g.generate(3, rarity=rarity).value for _ in range(200)) / 200

    values = [mean_value(r) for r in Rarity]
    assert values == sorted(values)


def test_penalties_are_not_amplified(gen: ItemGenerator) -> None:
    axes = [
        item
        for item in (
            gen.generate(2, kind=ItemKind.WEAPON, rarity=Rarity.COMMON) for _ in range(300)
        )
        if item.icon == "gen_axe"
    ]
    assert axes
    assert all(-14 <= axe.bonus.speed <= -8 for axe in axes)  # common: no affixes, no scaling
    assert min(a.bonus.speed for a in axes) < -12  # the full penalty range does occur


def test_luck_shifts_rarity(game_data: GameData) -> None:
    def rare_share(luck: float) -> float:
        g = ItemGenerator(game_data.itemgen, random.Random(9))
        counts = Counter(g.roll_rarity(luck) for _ in range(4000))
        return 1 - counts[Rarity.COMMON] / 4000

    assert rare_share(1.0) > rare_share(0.0) + 0.15


def test_invalid_level(gen: ItemGenerator) -> None:
    with pytest.raises(ValueError):
        gen.generate(0)
