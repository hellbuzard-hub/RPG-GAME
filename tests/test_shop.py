import random

import pytest

from rpg.core.errors import ShopError
from rpg.core.geometry import Vec2
from rpg.data.definitions import ItemKind, Rarity
from rpg.data.loader import GameData
from rpg.entities.player import Player
from rpg.systems.itemgen import ItemGenerator, is_generated
from rpg.systems.shop import BUYBACK_LIMIT, Shop, ShopState


@pytest.fixture
def player(game_data: GameData) -> Player:
    p = Player.create(game_data.classes["knight"], game_data, Vec2())
    p.inventory.clear()
    p.gold = 1000
    return p


@pytest.fixture
def gen(game_data: GameData) -> ItemGenerator:
    return ItemGenerator(game_data.itemgen, random.Random(4))


@pytest.fixture
def shop(game_data: GameData, gen: ItemGenerator) -> Shop:
    s = Shop(game_data.shops["merchant"], game_data.items, gen)
    s.restock_if_due(1)
    return s


def staples(game_data: GameData) -> int:
    return len(game_data.shops["merchant"].stock)


def test_stock_has_staples_then_gear(shop: Shop, game_data: GameData) -> None:
    stock = shop.stock()
    n = staples(game_data)
    assert [e.item.id for e in stock[:n]] == list(game_data.shops["merchant"].stock)
    assert all(e.quantity is None for e in stock[:n])
    gear = stock[n:]
    assert len(gear) == game_data.shops["merchant"].random_items
    assert all(is_generated(e.item) and e.quantity == 1 for e in gear)
    assert {e.item.kind for e in gear} == {ItemKind.WEAPON, ItemKind.ARMOR}


def test_prices(shop: Shop, game_data: GameData) -> None:
    sword = game_data.items["iron_sword"]
    assert shop.buy_price(sword) == round(sword.value * 1.25)
    assert shop.sell_price(sword) == round(sword.value * 0.4)
    assert shop.sell_price(sword) < shop.buy_price(sword)


def test_buy_staple(shop: Shop, player: Player) -> None:
    entry = shop.buy(player, 0)
    assert player.inventory.count(entry.item.id) == 1
    assert player.gold == 1000 - entry.price
    assert shop.stock()[0].item is entry.item  # unlimited


def test_buy_gear_removes_it(shop: Shop, player: Player, game_data: GameData) -> None:
    index = staples(game_data)
    before = len(shop.stock())
    entry = shop.buy(player, index)
    assert player.inventory.count(entry.item.id) == 1
    assert len(shop.stock()) == before - 1
    assert entry.item not in [e.item for e in shop.stock()]


def test_cannot_afford(shop: Shop, player: Player) -> None:
    player.gold = 1
    with pytest.raises(ShopError, match="more gold"):
        shop.buy(player, 2)
    assert player.gold == 1
    assert player.inventory.slots == ()


def test_bag_full(shop: Shop, player: Player) -> None:
    player.inventory.add("chainmail", player.inventory.capacity)
    with pytest.raises(ShopError, match="bag is full"):
        shop.buy(player, 2)
    assert player.gold == 1000


def test_invalid_index(shop: Shop, player: Player) -> None:
    with pytest.raises(ShopError):
        shop.buy(player, 99)


def test_sell_and_buy_back(shop: Shop, player: Player, gen: ItemGenerator) -> None:
    item = gen.generate(3, rarity=Rarity.RARE)
    player.inventory.add_item(item)
    sold, price = shop.sell(player, 0)
    assert sold is item and price == shop.sell_price(item)
    assert player.gold == 1000 + price
    assert player.inventory.slots == ()
    assert shop.buyback()[0].item is item

    shop.buy_back(player, 0)
    assert player.gold == 1000
    assert player.inventory.count(item.id) == 1
    assert shop.buyback() == []


def test_selling_stackables_merges_buyback(shop: Shop, player: Player) -> None:
    player.inventory.add("wolf_pelt", 3)
    for _ in range(3):
        shop.sell(player, 0)
    assert [(e.item.id, e.quantity) for e in shop.buyback()] == [("wolf_pelt", 3)]
    shop.buy_back(player, 0)
    assert shop.buyback()[0].quantity == 2


def test_buyback_is_limited(shop: Shop, player: Player, gen: ItemGenerator) -> None:
    for _ in range(BUYBACK_LIMIT + 3):
        player.inventory.add_item(gen.generate(1))
        shop.sell(player, 0)
    assert len(shop.buyback()) == BUYBACK_LIMIT


def test_sell_empty_slot(shop: Shop, player: Player) -> None:
    with pytest.raises(ShopError):
        shop.sell(player, 0)


def test_restock_only_after_level_up(shop: Shop) -> None:
    gear = [e.item for e in shop.stock()]
    assert not shop.restock_if_due(1)
    assert [e.item for e in shop.stock()] == gear
    assert shop.restock_if_due(2)
    assert [e.item for e in shop.stock()] != gear
    assert all(e.item.level == 2 for e in shop.stock() if is_generated(e.item))


def test_reroll_costs_gold(shop: Shop, player: Player) -> None:
    gear = [e.item for e in shop.stock()]
    cost = shop.reroll(player)
    assert cost == shop.reroll_price(player.level) > 0
    assert player.gold == 1000 - cost
    assert [e.item for e in shop.stock()] != gear
    player.gold = 0
    with pytest.raises(ShopError):
        shop.reroll(player)


def test_snapshot_restores(shop: Shop, player: Player, game_data: GameData) -> None:
    player.inventory.add("wolf_pelt")
    shop.sell(player, 0)
    state = shop.snapshot()
    again = Shop(game_data.shops["merchant"], game_data.items, shop._generator, state)
    assert again.stock() == shop.stock()
    assert again.buyback() == shop.buyback()
    assert not again.restock_if_due(1)


def test_fresh_shop_has_no_gear_until_stocked(game_data: GameData, gen: ItemGenerator) -> None:
    shop = Shop(game_data.shops["merchant"], game_data.items, gen, ShopState())
    assert len(shop.stock()) == staples(game_data)
