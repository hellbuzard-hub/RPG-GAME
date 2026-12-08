"""Quest tracking: accepting quests, counting progress, and handing them in.

Kill objectives count every kill since the start of the game, not just kills
made after accepting the quest. Enemies don't respawn, so this is what keeps a
quest finishable when the player cleared an area before talking to its giver.
Collect objectives look at what the player is carrying right now; the items are
taken when the quest is handed in.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field

from rpg.core.errors import InventoryError, QuestError
from rpg.core.events import EventBus
from rpg.data.definitions import (
    ItemStack,
    ObjectiveKind,
    QuestDef,
    QuestObjective,
    QuestState,
)
from rpg.entities.player import Player


@dataclass(frozen=True, slots=True)
class ObjectiveProgress:
    """How far along one objective is."""

    objective: QuestObjective
    current: int

    @property
    def done(self) -> bool:
        """True once the objective's count is reached."""
        return self.current >= self.objective.count


@dataclass(slots=True)
class QuestProgress:
    """The saveable part of the quest log."""

    started: list[str] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)
    kills: dict[str, int] = field(default_factory=dict)


class QuestLog:
    """The player's quests and everything needed to judge their progress.

    Events published:
        ``quest_started`` (quest), ``quest_progress`` (quest, progress),
        ``quest_ready`` (quest), ``quest_completed`` (quest), ``level_up`` (level).
    """

    def __init__(
        self,
        quests: Mapping[str, QuestDef],
        player: Player,
        bus: EventBus,
        progress: QuestProgress | None = None,
    ) -> None:
        """Create the log.

        Args:
            quests: All quest definitions.
            player: Whose inventory collect objectives check, and who gets rewards.
            bus: Where quest events are published.
            progress: Saved progress to resume from.

        Raises:
            QuestError: If ``progress`` names a quest that doesn't exist.
        """
        self._quests = quests
        self._player = player
        self._bus = bus
        saved = progress or QuestProgress()
        for quest_id in (*saved.started, *saved.completed):
            self.definition(quest_id)
        self._started: list[str] = list(dict.fromkeys(saved.started))
        self._completed: set[str] = set(saved.completed)
        self._kills: Counter[str] = Counter(saved.kills)
        # Quests already announced as ready, so the announcement isn't repeated.
        self._announced: set[str] = {q for q in self._started if self._all_done(q)}

    def definition(self, quest_id: str) -> QuestDef:
        """The definition of ``quest_id``.

        Raises:
            QuestError: If there is no such quest.
        """
        try:
            return self._quests[quest_id]
        except KeyError:
            raise QuestError(f"Unknown quest '{quest_id}'") from None

    # --- queries -----------------------------------------------------------------

    def state(self, quest_id: str) -> QuestState:
        """Where ``quest_id`` stands right now."""
        self.definition(quest_id)
        if quest_id in self._completed:
            return QuestState.COMPLETED
        if quest_id not in self._started:
            return QuestState.AVAILABLE
        return QuestState.READY if self._all_done(quest_id) else QuestState.ACTIVE

    def progress(self, quest_id: str) -> list[ObjectiveProgress]:
        """Progress on each of the quest's objectives, capped at the required count."""
        return [
            ObjectiveProgress(o, min(self._current(o), o.count))
            for o in self.definition(quest_id).objectives
        ]

    def _current(self, objective: QuestObjective) -> int:
        if objective.kind is ObjectiveKind.KILL:
            return self._kills[objective.target]
        return self._player.inventory.count(objective.target)

    def _all_done(self, quest_id: str) -> bool:
        return all(p.done for p in self.progress(quest_id))

    def in_progress(self) -> list[QuestDef]:
        """Accepted quests not yet handed in, oldest first."""
        return [self._quests[q] for q in self._started if q not in self._completed]

    def completed(self) -> list[QuestDef]:
        """Handed-in quests, oldest first."""
        return [self._quests[q] for q in self._started if q in self._completed]

    def giver_state(self, npc_id: str) -> QuestState | None:
        """What an NPC has to offer: READY beats AVAILABLE; None if nothing to do."""
        states = {self.state(q.id) for q in self._quests.values() if q.giver == npc_id}
        for wanted in (QuestState.READY, QuestState.AVAILABLE):
            if wanted in states:
                return wanted
        return None

    def snapshot(self) -> QuestProgress:
        """A copy of the saveable progress."""
        return QuestProgress(
            started=list(self._started),
            completed=[q for q in self._started if q in self._completed],
            kills=dict(sorted(self._kills.items())),
        )

    # --- changes -----------------------------------------------------------------

    def start(self, quest_id: str) -> None:
        """Accept a quest.

        Raises:
            QuestError: If the quest is unknown or was already accepted.
        """
        if self.state(quest_id) is not QuestState.AVAILABLE:
            raise QuestError(f"'{self.definition(quest_id).name}' was already accepted")
        self._started.append(quest_id)
        self._bus.publish("quest_started", quest=self._quests[quest_id])
        self.refresh()

    def record_kill(self, enemy_id: str) -> None:
        """Count a kill, and report progress on quests that wanted it."""
        self._kills[enemy_id] += 1
        for quest in self.in_progress():
            for p in self.progress(quest.id):
                wanted = p.objective.kind is ObjectiveKind.KILL and p.objective.target == enemy_id
                if wanted and self._kills[enemy_id] <= p.objective.count:
                    self._bus.publish("quest_progress", quest=quest, progress=p)
        self.refresh()

    def refresh(self) -> None:
        """Announce quests that just became ready (call after the inventory changes)."""
        for quest in self.in_progress():
            if self._all_done(quest.id):
                if quest.id not in self._announced:
                    self._announced.add(quest.id)
                    self._bus.publish("quest_ready", quest=quest)
            else:
                self._announced.discard(quest.id)

    def complete(self, quest_id: str) -> None:
        """Hand in a finished quest: take collected items and give the rewards.

        Nothing changes if it fails.

        Raises:
            QuestError: If the quest isn't ready, or the rewards don't fit in
                the inventory.
        """
        quest = self.definition(quest_id)
        if self.state(quest_id) is not QuestState.READY:
            raise QuestError(f"'{quest.name}' isn't finished yet")
        handed_over = [
            ItemStack(o.target, o.count)
            for o in quest.objectives
            if o.kind is ObjectiveKind.COLLECT
        ]
        try:
            self._player.inventory.exchange(handed_over, quest.rewards.items)
        except InventoryError:
            raise QuestError("No room for the reward. Make space and come back.") from None
        self._player.gold += quest.rewards.gold
        self._completed.add(quest_id)
        self._announced.discard(quest_id)
        self._bus.publish("quest_completed", quest=quest)
        if self._player.gain_xp(quest.rewards.xp):
            self._bus.publish("level_up", level=self._player.level)
