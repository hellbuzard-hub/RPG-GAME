"""Branching conversations driven by dialogue trees from data."""

from __future__ import annotations

from rpg.core.errors import QuestError
from rpg.data.definitions import DialogueChoice, DialogueNode, DialogueTree, ItemDef, QuestState
from rpg.systems.inventory import Inventory
from rpg.systems.quests import QuestLog

_LEAVE = DialogueChoice(text="(Leave)")


class DialogueSession:
    """One playthrough of a dialogue tree.

    Choices can hand out items and set story flags. A choice hidden by a flag
    (``hide_if_flag``) disappears once that flag is set, which is how one-off
    rewards are prevented from being claimed twice.

    Choices can also start a quest (shown only while it is available), hand one
    in (shown only while it is ready), or be shown only while a quest is in a
    given state. Without a quest log, every quest-related choice is hidden.
    """

    def __init__(
        self,
        tree: DialogueTree,
        flags: set[str],
        inventory: Inventory,
        item_defs: dict[str, ItemDef],
        quests: QuestLog | None = None,
    ) -> None:
        """Start a conversation.

        Args:
            tree: The dialogue to run.
            flags: The world's story flags; updated in place by choices.
            inventory: Where given items go.
            item_defs: Item definitions, used for display names.
            quests: The player's quest log, for quest choices.
        """
        self._tree = tree
        self._flags = flags
        self._inventory = inventory
        self._items = item_defs
        self._quests = quests
        self._node: DialogueNode | None = tree.nodes[tree.start]
        self.requested_shop: str | None = None
        """Set when a choice asks to open a shop; the conversation ends at the same time."""

    @property
    def is_finished(self) -> bool:
        """True once the conversation has ended."""
        return self._node is None

    @property
    def node(self) -> DialogueNode:
        """The current line of dialogue.

        Raises:
            RuntimeError: If the conversation has finished.
        """
        if self._node is None:
            raise RuntimeError("Dialogue has finished")
        return self._node

    def choices(self) -> list[DialogueChoice]:
        """Choices currently available; a lone "(Leave)" if none are."""
        visible = [c for c in self.node.choices if self._visible(c)]
        return visible or [_LEAVE]

    def _visible(self, choice: DialogueChoice) -> bool:
        if choice.hide_if_flag is not None and choice.hide_if_flag in self._flags:
            return False
        required = [
            (choice.start_quest, QuestState.AVAILABLE),
            (choice.complete_quest, QuestState.READY),
        ]
        if choice.if_quest is not None:
            required.append((choice.if_quest.quest_id, choice.if_quest.state))
        for quest_id, state in required:
            if quest_id is None:
                continue
            if self._quests is None or self._quests.state(quest_id) is not state:
                return False
        return True

    def choose(self, index: int) -> list[str]:
        """Pick a choice and advance the conversation.

        If the player has no room for an item the choice gives, or for the
        reward of a quest it hands in, nothing changes and the conversation
        ends, so the reward can be claimed later.

        Returns:
            Notification messages for the UI (e.g. items received).

        Raises:
            IndexError: If ``index`` is not a valid choice.
        """
        options = self.choices()
        if not 0 <= index < len(options):
            raise IndexError(f"No dialogue choice {index}")
        choice = options[index]
        messages: list[str] = []
        if choice.complete_quest is not None and self._quests is not None:
            try:
                self._quests.complete(choice.complete_quest)
            except QuestError as exc:
                self._node = None
                return [str(exc)]
        if choice.give_item is not None:
            stack = choice.give_item
            name = self._items[stack.item_id].name
            if self._inventory.space_for(stack.item_id) < stack.quantity:
                self._node = None
                return [f"No room for {name}. Make space and come back."]
            self._inventory.add(stack.item_id, stack.quantity)
            messages.append(f"Received {stack.quantity}x {name}")
        if choice.set_flag is not None:
            self._flags.add(choice.set_flag)
        if choice.start_quest is not None and self._quests is not None:
            self._quests.start(choice.start_quest)
        if choice.open_shop is not None:
            self.requested_shop = choice.open_shop
            self._node = None
            return messages
        self._node = self._tree.nodes[choice.next_node] if choice.next_node else None
        return messages
