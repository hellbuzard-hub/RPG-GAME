"""Headless smoke tests for the pygame front end (SDL dummy video driver)."""

import os
from collections.abc import Iterator
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from rpg.core.geometry import Vec2
from rpg.data.definitions import QuestState, Rarity
from rpg.data.loader import GameData
from rpg.entities.npc import Pickup
from rpg.ui.app import App
from rpg.ui.camera import Camera
from rpg.ui.scenes.class_select import ClassSelectScene
from rpg.ui.scenes.dialogue import DialogueScene
from rpg.ui.scenes.game_over import GameOverScene
from rpg.ui.scenes.gameplay import GameplayScene
from rpg.ui.scenes.inventory import InventoryScene
from rpg.ui.scenes.journal import JournalScene
from rpg.ui.scenes.pause import PauseScene
from rpg.ui.scenes.shop import ShopScene, Tab
from rpg.ui.scenes.title import TitleScene

FRAME = 1 / 60


@pytest.fixture
def app(game_data: GameData, tmp_path: Path) -> Iterator[App]:
    application = App(game_data, tmp_path / "save.json")
    yield application
    pygame.quit()


def press(app: App, key: int, frames: int = 1) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    for _ in range(frames):
        app.tick(FRAME)


def start_new_game(app: App) -> GameplayScene:
    press(app, pygame.K_RETURN)  # New Game (no save yet, so it's the first option)
    assert isinstance(app.ctx.scenes.top, ClassSelectScene)
    press(app, pygame.K_RETURN)  # first class
    scene = app.ctx.scenes.top
    assert isinstance(scene, GameplayScene)
    return scene


class TestCamera:
    def test_clamped_to_map_edges(self) -> None:
        cam = Camera(100, 100, 1000, 1000)
        cam.follow(Vec2(10, 10))
        assert cam.offset == Vec2(0, 0)
        cam.follow(Vec2(990, 990))
        assert cam.offset == Vec2(900, 900)

    def test_small_map_is_centered(self) -> None:
        cam = Camera(200, 200, 100, 100)
        cam.follow(Vec2(50, 50))
        assert cam.to_screen(Vec2(0, 0)) == (50, 50)


def test_title_to_gameplay(app: App) -> None:
    assert isinstance(app.ctx.scenes.top, TitleScene)
    scene = start_new_game(app)
    for _ in range(30):
        app.tick(FRAME)
    assert scene.world.elapsed > 0


def test_attack_key_swings(app: App) -> None:
    scene = start_new_game(app)
    press(app, pygame.K_SPACE)
    assert scene.world.player.attack_cooldown_left > 0


def test_inventory_overlay_uses_item(app: App) -> None:
    scene = start_new_game(app)
    scene.world.player.hp -= 40
    press(app, pygame.K_i)
    assert isinstance(app.ctx.scenes.top, InventoryScene)
    assert [s.__class__ for s in app.ctx.scenes.visible()] == [GameplayScene, InventoryScene]
    press(app, pygame.K_RETURN)  # first slot is the starting potion stack
    assert scene.world.player.hp == scene.world.player.stats.max_hp - 10
    press(app, pygame.K_ESCAPE)
    assert app.ctx.scenes.top is scene


def test_pause_save_and_continue(app: App) -> None:
    scene = start_new_game(app)
    press(app, pygame.K_ESCAPE)
    assert isinstance(app.ctx.scenes.top, PauseScene)
    press(app, pygame.K_2)  # Save Game
    assert app.ctx.save_path.is_file()
    press(app, pygame.K_4)  # Quit to Title
    assert isinstance(app.ctx.scenes.top, TitleScene)
    press(app, pygame.K_RETURN)  # Continue is now the first option
    loaded = app.ctx.scenes.top
    assert isinstance(loaded, GameplayScene)
    assert loaded.world.player.class_def is scene.world.player.class_def


def test_talk_to_npc(app: App) -> None:
    scene = start_new_game(app)
    elder = next(n for n in scene.world.npcs if n.definition.id == "elder")
    scene.world.player.position = elder.position + Vec2(20, 0)
    press(app, pygame.K_e)
    assert isinstance(app.ctx.scenes.top, DialogueScene)
    press(app, pygame.K_2)  # "Do you have anything to help me?"
    press(app, pygame.K_1)  # "Thank you."
    assert app.ctx.scenes.top is scene
    assert "elder_gift" in scene.world.flags
    assert any("Received" in m for m in scene.messages.texts)


def test_accept_quest_through_dialogue_and_view_journal(app: App) -> None:
    scene = start_new_game(app)
    guard = next(n for n in scene.world.npcs if n.definition.id == "guard")
    scene.world.player.position = guard.position + Vec2(20, 0)
    press(app, pygame.K_e)
    press(app, pygame.K_RETURN)  # finish typing
    press(app, pygame.K_1)  # "Need a hand with those wolves?"
    press(app, pygame.K_RETURN)
    press(app, pygame.K_1)  # "Consider it done."
    assert app.ctx.scenes.top is scene
    assert scene.world.quests.state("wolf_hunt") is QuestState.ACTIVE
    assert any("Quest accepted" in m for m in scene.messages.texts)

    press(app, pygame.K_l)
    journal = app.ctx.scenes.top
    assert isinstance(journal, JournalScene)
    assert [q.id for q in journal.entries] == ["wolf_hunt"]
    press(app, pygame.K_l)
    assert app.ctx.scenes.top is scene


def test_empty_journal_and_quest_hand_in_draws(app: App) -> None:
    scene = start_new_game(app)
    press(app, pygame.K_l)
    assert isinstance(app.ctx.scenes.top, JournalScene)
    press(app, pygame.K_ESCAPE)
    quests = scene.world.quests
    for _ in range(2):
        quests.record_kill("skeleton")
    quests.start("clear_ruins")
    quests.start("wolf_hunt")
    quests.complete("clear_ruins")
    for _ in range(10):
        app.tick(FRAME)  # HUD tracker, banner and journal entries all render
    press(app, pygame.K_l)
    press(app, pygame.K_DOWN)
    assert any("Quest complete" in m for m in scene.messages.texts)


def open_shop(app: App) -> tuple[GameplayScene, ShopScene]:
    scene = start_new_game(app)
    merchant = next(n for n in scene.world.npcs if n.definition.id == "merchant")
    scene.world.player.position = merchant.position + Vec2(20, 0)
    press(app, pygame.K_e)
    press(app, pygame.K_RETURN)  # finish typing
    press(app, pygame.K_1)  # "Show me your wares."
    shop = app.ctx.scenes.top
    assert isinstance(shop, ShopScene)
    return scene, shop


def test_merchant_opens_shop_and_trades(app: App) -> None:
    scene, shop = open_shop(app)
    player = scene.world.player
    assert len(shop.rows()) > len(app.ctx.data.shops["merchant"].stock)  # gear stocked
    player.gold = 500
    press(app, pygame.K_RETURN)  # buy the first staple (a health potion)
    assert player.gold < 500
    assert "Bought" in shop.status

    press(app, pygame.K_RIGHT)
    assert shop.tab is Tab.SELL
    before = player.gold
    press(app, pygame.K_RETURN)
    assert player.gold > before
    press(app, pygame.K_RIGHT)
    assert shop.tab is Tab.BUYBACK
    assert shop.rows()

    press(app, pygame.K_r)  # reroll
    assert shop.tab is Tab.BUY
    press(app, pygame.K_ESCAPE)
    assert app.ctx.scenes.top is scene


def test_shop_reports_errors(app: App) -> None:
    scene, shop = open_shop(app)
    scene.world.player.gold = 0
    press(app, pygame.K_UP)  # last row: random gear
    press(app, pygame.K_RETURN)
    assert "more gold" in shop.status
    for _ in range(3):
        press(app, pygame.K_DOWN)  # scrolling wraps around without errors


def test_generated_items_render_everywhere(app: App) -> None:
    scene = start_new_game(app)
    world = scene.world
    for rarity in Rarity:
        world.player.inventory.add_item(world.item_generator.generate(3, rarity=rarity))
    world.pickups.extend(
        Pickup(position=world.player.position + Vec2(60, 0), size=12, item=item, quantity=1)
        for item in (world.item_generator.generate(2, rarity=Rarity.LEGENDARY), None)
    )
    for _ in range(5):
        app.tick(FRAME)
    press(app, pygame.K_i, 3)
    for _ in range(6):
        press(app, pygame.K_RIGHT)


def test_death_shows_game_over(app: App) -> None:
    scene = start_new_game(app)
    scene.world.player.hp = 0
    for _ in range(90):
        app.tick(FRAME)
    assert isinstance(app.ctx.scenes.top, GameOverScene)
    press(app, pygame.K_RETURN)  # no save: "Return to Title"
    assert isinstance(app.ctx.scenes.top, TitleScene)


def test_quit_event_stops_app(app: App) -> None:
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.tick(FRAME)
    assert not app.ctx.running


def test_dialogue_types_out_and_confirm_skips(app: App) -> None:
    scene = start_new_game(app)
    elder = next(n for n in scene.world.npcs if n.definition.id == "elder")
    scene.world.player.position = elder.position + Vec2(20, 0)
    press(app, pygame.K_e)
    dialogue = app.ctx.scenes.top
    assert isinstance(dialogue, DialogueScene)
    assert dialogue._typing
    press(app, pygame.K_RETURN)  # first confirm only finishes the line
    assert not dialogue._typing
    assert app.ctx.scenes.top is dialogue


def test_inventory_grid_navigation(app: App) -> None:
    scene = start_new_game(app)
    for item in ("iron_sword", "wolf_pelt", "bone_shard", "slime_gel", "chainmail"):
        scene.world.player.inventory.add(item)
    press(app, pygame.K_i)
    inventory = app.ctx.scenes.top
    assert isinstance(inventory, InventoryScene)
    press(app, pygame.K_DOWN)
    assert inventory.selected == 4
    press(app, pygame.K_LEFT)
    assert inventory.selected == 3
    press(app, pygame.K_UP)
    assert inventory.selected == 0


def test_item_effect_summaries(game_data: GameData) -> None:
    from rpg.ui.item_info import summary

    assert summary(game_data.items["health_potion"]) == "Restores 30 HP"
    assert summary(game_data.items["chainmail"]) == "DEF +5   HP +15   SPD -10"
    assert summary(game_data.items["iron_sword"]) == "ATK +6   CRIT +5%"
