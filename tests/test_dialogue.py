import pytest

from rpg.data.loader import GameData
from rpg.systems.dialogue import DialogueSession
from rpg.systems.inventory import Inventory


@pytest.fixture
def inventory(game_data: GameData) -> Inventory:
    return Inventory(game_data.items, capacity=4)


def start(game_data: GameData, tree_id: str, flags: set[str], inv: Inventory) -> DialogueSession:
    return DialogueSession(game_data.dialogues[tree_id], flags, inv, game_data.items)


def choice_texts(session: DialogueSession) -> list[str]:
    return [c.text for c in session.choices()]


def test_navigate_to_child_node(game_data: GameData, inventory: Inventory) -> None:
    session = start(game_data, "elder_intro", set(), inventory)
    assert session.node.speaker == "Elder Maren"
    session.choose(0)  # "What happened at the ruins?"
    assert session.node.id == "ruins"


def test_gift_given_once(game_data: GameData, inventory: Inventory) -> None:
    flags: set[str] = set()
    session = start(game_data, "elder_intro", flags, inventory)
    session.choose(1)  # ask for help
    messages = session.choose(0)  # thank you
    assert messages == ["Received 2x Health Potion"]
    assert inventory.count("health_potion") == 2
    assert "elder_gift" in flags
    assert session.is_finished

    again = start(game_data, "elder_intro", flags, inventory)
    assert "Do you have anything to help me?" not in choice_texts(again)


def test_gift_withheld_when_inventory_full(game_data: GameData, inventory: Inventory) -> None:
    inventory.add("iron_sword", inventory.capacity)
    flags: set[str] = set()
    session = start(game_data, "herbalist", flags, inventory)
    messages = session.choose(0)
    assert messages[0].startswith("No room for Greater Potion")
    assert "herb_gift" not in flags
    assert session.is_finished


def test_all_choices_hidden_falls_back_to_leave(game_data: GameData, inventory: Inventory) -> None:
    session = start(game_data, "herbalist", {"herb_gift"}, inventory)
    assert choice_texts(session) == ["Maybe later."]


def test_invalid_choice(game_data: GameData, inventory: Inventory) -> None:
    session = start(game_data, "guard_warning", set(), inventory)
    with pytest.raises(IndexError):
        session.choose(5)


def test_node_after_finish_raises(game_data: GameData, inventory: Inventory) -> None:
    session = start(game_data, "guard_warning", set(), inventory)
    session.choose(0)
    with pytest.raises(RuntimeError):
        _ = session.node
