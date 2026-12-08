import pytest

from rpg.core.events import EventBus
from rpg.core.geometry import Vec2
from rpg.data.definitions import QuestState
from rpg.data.loader import GameData
from rpg.entities.player import Player
from rpg.systems.dialogue import DialogueSession
from rpg.systems.quests import QuestLog


@pytest.fixture
def player(game_data: GameData) -> Player:
    p = Player.create(game_data.classes["knight"], game_data, Vec2())
    p.inventory.clear()
    return p


@pytest.fixture
def quests(game_data: GameData, player: Player) -> QuestLog:
    return QuestLog(game_data.quests, player, EventBus())


def start(
    game_data: GameData,
    tree_id: str,
    flags: set[str],
    player: Player,
    quests: QuestLog | None = None,
) -> DialogueSession:
    return DialogueSession(
        game_data.dialogues[tree_id], flags, player.inventory, game_data.items, quests
    )


def texts(session: DialogueSession) -> list[str]:
    return [c.text for c in session.choices()]


def pick(session: DialogueSession, text: str) -> list[str]:
    return session.choose(texts(session).index(text))


def test_navigate_to_child_node(game_data: GameData, player: Player, quests: QuestLog) -> None:
    session = start(game_data, "elder_intro", set(), player, quests)
    assert session.node.speaker == "Elder Maren"
    pick(session, "What happened at the ruins?")
    assert session.node.id == "ruins"


def test_gift_given_once(game_data: GameData, player: Player) -> None:
    flags: set[str] = set()
    session = start(game_data, "elder_intro", flags, player)
    pick(session, "Do you have anything to help me?")
    messages = session.choose(0)  # thank you
    assert messages == ["Received 2x Health Potion"]
    assert player.inventory.count("health_potion") == 2
    assert "elder_gift" in flags
    assert session.is_finished

    again = start(game_data, "elder_intro", flags, player)
    assert "Do you have anything to help me?" not in texts(again)


def test_gift_withheld_when_inventory_full(game_data: GameData, player: Player) -> None:
    player.inventory.add("iron_sword", player.inventory.capacity)
    flags: set[str] = set()
    session = start(game_data, "herbalist", flags, player)
    pick(session, "Do you have anything for the road?")
    messages = session.choose(0)
    assert messages[0].startswith("No room for Greater Potion")
    assert "herb_gift" not in flags
    assert session.is_finished


def test_node_without_choices_offers_leave(
    game_data: GameData, player: Player, quests: QuestLog
) -> None:
    session = start(game_data, "elder_intro", set(), player, quests)
    pick(session, "What happened at the ruins?")
    pick(session, "I'll see it done.")
    assert texts(session) == ["(Leave)"]
    session.choose(0)
    assert session.is_finished


def test_quest_choices_hidden_without_quest_log(game_data: GameData, player: Player) -> None:
    session = start(game_data, "guard_warning", set(), player)
    assert texts(session) == ["Understood."]


def test_accept_and_hand_in_quest(game_data: GameData, player: Player, quests: QuestLog) -> None:
    session = start(game_data, "guard_warning", set(), player, quests)
    assert "The pack won't trouble you again." not in texts(session)
    pick(session, "Need a hand with those wolves?")
    pick(session, "Consider it done.")
    assert session.is_finished
    assert quests.state("wolf_hunt") is QuestState.ACTIVE

    session = start(game_data, "guard_warning", set(), player, quests)
    assert texts(session) == ["Understood."]

    for _ in range(3):
        quests.record_kill("wolf")
    session = start(game_data, "guard_warning", set(), player, quests)
    pick(session, "The pack won't trouble you again.")
    assert session.node.id == "thanks"
    assert quests.state("wolf_hunt") is QuestState.COMPLETED
    assert player.gold == game_data.quests["wolf_hunt"].rewards.gold


def test_if_quest_shows_reminder_while_active(
    game_data: GameData, player: Player, quests: QuestLog
) -> None:
    quests.start("clear_ruins")
    session = start(game_data, "elder_intro", set(), player, quests)
    assert "About the ruins..." in texts(session)
    assert "What happened at the ruins?" not in texts(session)


def test_hand_in_without_room_keeps_quest_ready(
    game_data: GameData, player: Player, quests: QuestLog
) -> None:
    for _ in range(2):
        quests.record_kill("skeleton")
    quests.start("clear_ruins")
    player.inventory.add("chainmail", player.inventory.capacity)
    session = start(game_data, "elder_intro", set(), player, quests)
    messages = pick(session, "The Wardens are at rest.")
    assert messages == ["No room for the reward. Make space and come back."]
    assert session.is_finished
    assert quests.state("clear_ruins") is QuestState.READY


def test_invalid_choice(game_data: GameData, player: Player) -> None:
    session = start(game_data, "guard_warning", set(), player)
    with pytest.raises(IndexError):
        session.choose(5)


def test_node_after_finish_raises(game_data: GameData, player: Player) -> None:
    session = start(game_data, "guard_warning", set(), player)
    session.choose(0)
    with pytest.raises(RuntimeError):
        _ = session.node


def test_open_shop_ends_conversation(game_data: GameData, player: Player) -> None:
    session = start(game_data, "merchant", set(), player)
    assert session.requested_shop is None
    pick(session, "Show me your wares.")
    assert session.requested_shop == "merchant"
    assert session.is_finished
