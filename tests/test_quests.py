import pytest

from rpg.core.errors import QuestError
from rpg.core.events import Event, EventBus
from rpg.core.geometry import Vec2
from rpg.data.definitions import QuestState
from rpg.data.loader import GameData
from rpg.entities.player import Player
from rpg.systems.quests import QuestLog, QuestProgress


class Recorder:
    def __init__(self, bus: EventBus) -> None:
        self.events: list[Event] = []
        for name in ("quest_started", "quest_progress", "quest_ready", "quest_completed"):
            bus.subscribe(name, self.events.append)
        bus.subscribe("level_up", self.events.append)

    @property
    def names(self) -> list[str]:
        return [e.name for e in self.events]


@pytest.fixture
def player(game_data: GameData) -> Player:
    return Player.create(game_data.classes["knight"], game_data, Vec2())


@pytest.fixture
def bus() -> EventBus:
    return EventBus()


@pytest.fixture
def quests(game_data: GameData, player: Player, bus: EventBus) -> QuestLog:
    return QuestLog(game_data.quests, player, bus)


def test_new_quests_are_available(quests: QuestLog) -> None:
    assert quests.state("wolf_hunt") is QuestState.AVAILABLE
    assert quests.in_progress() == []


def test_start_makes_quest_active(quests: QuestLog, bus: EventBus) -> None:
    events = Recorder(bus)
    quests.start("wolf_hunt")
    assert quests.state("wolf_hunt") is QuestState.ACTIVE
    assert [q.id for q in quests.in_progress()] == ["wolf_hunt"]
    assert events.names == ["quest_started"]


def test_cannot_start_twice(quests: QuestLog) -> None:
    quests.start("wolf_hunt")
    with pytest.raises(QuestError, match="already accepted"):
        quests.start("wolf_hunt")


def test_unknown_quest(quests: QuestLog) -> None:
    with pytest.raises(QuestError, match="Unknown quest"):
        quests.state("slay_the_dragon")


def test_kills_report_progress_then_ready(quests: QuestLog, bus: EventBus) -> None:
    quests.start("wolf_hunt")
    events = Recorder(bus)
    quests.record_kill("slime")  # irrelevant
    quests.record_kill("wolf")
    quests.record_kill("wolf")
    assert quests.state("wolf_hunt") is QuestState.ACTIVE
    quests.record_kill("wolf")
    assert quests.state("wolf_hunt") is QuestState.READY
    assert events.names == ["quest_progress"] * 3 + ["quest_ready"]
    assert [e.data["progress"].current for e in events.events[:3]] == [1, 2, 3]


def test_kills_before_accepting_still_count(quests: QuestLog, bus: EventBus) -> None:
    # Enemies don't respawn, so a cleared area must not make the quest impossible.
    for _ in range(3):
        quests.record_kill("wolf")
    events = Recorder(bus)
    quests.start("wolf_hunt")
    assert quests.state("wolf_hunt") is QuestState.READY
    assert events.names == ["quest_started", "quest_ready"]


def test_progress_is_capped(quests: QuestLog) -> None:
    for _ in range(5):
        quests.record_kill("skeleton")
    quests.start("clear_ruins")
    assert [p.current for p in quests.progress("clear_ruins")] == [2]


def test_collect_objective_follows_inventory(
    quests: QuestLog, player: Player, bus: EventBus
) -> None:
    quests.start("gel_for_ilsa")
    events = Recorder(bus)
    player.inventory.add("slime_gel", 3)
    quests.refresh()
    quests.refresh()
    assert quests.state("gel_for_ilsa") is QuestState.READY
    player.inventory.remove("slime_gel", 1)
    quests.refresh()
    assert quests.state("gel_for_ilsa") is QuestState.ACTIVE
    player.inventory.add("slime_gel", 1)
    quests.refresh()
    assert events.names == ["quest_ready", "quest_ready"]


def test_complete_gives_rewards_and_takes_items(
    quests: QuestLog, player: Player, game_data: GameData, bus: EventBus
) -> None:
    quests.start("gel_for_ilsa")
    player.inventory.add("slime_gel", 5)
    potions_before = player.inventory.count("greater_potion")
    events = Recorder(bus)
    quests.complete("gel_for_ilsa")
    rewards = game_data.quests["gel_for_ilsa"].rewards
    assert quests.state("gel_for_ilsa") is QuestState.COMPLETED
    assert player.inventory.count("slime_gel") == 2
    assert player.inventory.count("greater_potion") == potions_before + 2
    assert player.gold == rewards.gold
    assert player.progression.xp == rewards.xp
    assert events.names == ["quest_completed"]
    assert quests.in_progress() == []
    assert [q.id for q in quests.completed()] == ["gel_for_ilsa"]


def test_complete_can_level_up(quests: QuestLog, player: Player, bus: EventBus) -> None:
    for _ in range(2):
        quests.record_kill("skeleton")
    quests.start("clear_ruins")
    events = Recorder(bus)
    quests.complete("clear_ruins")
    assert player.level > 1
    assert events.names == ["quest_completed", "level_up"]


def test_cannot_complete_unfinished(quests: QuestLog) -> None:
    quests.start("wolf_hunt")
    with pytest.raises(QuestError, match="isn't finished"):
        quests.complete("wolf_hunt")


def test_complete_with_full_inventory_changes_nothing(quests: QuestLog, player: Player) -> None:
    for _ in range(2):
        quests.record_kill("skeleton")
    quests.start("clear_ruins")
    inv = player.inventory
    inv.clear()
    inv.add("chainmail", inv.capacity)  # unstackable: every slot used
    with pytest.raises(QuestError, match="No room"):
        quests.complete("clear_ruins")
    assert quests.state("clear_ruins") is QuestState.READY
    assert player.gold == 0
    assert inv.count("chainmail") == inv.capacity


def test_handed_over_items_make_room_for_reward(quests: QuestLog, player: Player) -> None:
    inv = player.inventory
    inv.clear()
    inv.add("chainmail", inv.capacity - 1)
    inv.add("slime_gel", 3)  # last slot; handed over, then reused by the reward
    quests.start("gel_for_ilsa")
    quests.complete("gel_for_ilsa")
    assert inv.count("greater_potion") == 2


def test_giver_state(quests: QuestLog) -> None:
    assert quests.giver_state("guard") is QuestState.AVAILABLE
    quests.start("wolf_hunt")
    assert quests.giver_state("guard") is None
    for _ in range(3):
        quests.record_kill("wolf")
    assert quests.giver_state("guard") is QuestState.READY
    quests.complete("wolf_hunt")
    assert quests.giver_state("guard") is None


def test_snapshot_round_trip(game_data: GameData, player: Player, quests: QuestLog) -> None:
    quests.record_kill("wolf")
    quests.start("wolf_hunt")
    quests.start("gel_for_ilsa")
    player.inventory.add("slime_gel", 3)
    quests.complete("gel_for_ilsa")
    restored = QuestLog(game_data.quests, player, EventBus(), quests.snapshot())
    assert restored.snapshot() == quests.snapshot()
    assert restored.state("wolf_hunt") is QuestState.ACTIVE
    assert restored.state("gel_for_ilsa") is QuestState.COMPLETED


def test_restoring_unknown_quest_fails(game_data: GameData, player: Player) -> None:
    with pytest.raises(QuestError):
        QuestLog(game_data.quests, player, EventBus(), QuestProgress(started=["nope"]))


def test_restored_ready_quest_is_not_announced_again(
    game_data: GameData, player: Player, bus: EventBus
) -> None:
    progress = QuestProgress(started=["wolf_hunt"], kills={"wolf": 3})
    log = QuestLog(game_data.quests, player, bus, progress)
    events = Recorder(bus)
    log.refresh()
    assert events.names == []
