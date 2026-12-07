"""Branching conversations driven by dialogue trees from data."""

from __future__ import annotations

from rpg.data.definitions import DialogueChoice, DialogueNode, DialogueTree, ItemDef
from rpg.systems.inventory import Inventory

_LEAVE = DialogueChoice(text="(Leave)")


class DialogueSession:
    """One playthrough of a dialogue tree.

    Choices can hand out items and set story flags. A choice hidden by a flag
    (``hide_if_flag``) disappears once that flag is set, which is how one-off
    rewards are prevented from being claimed twice.
    """

    def __init__(
        self,
        tree: DialogueTree,
        flags: set[str],
        inventory: Inventory,
        item_defs: dict[str, ItemDef],
    ) -> None:
        """Start a conversation.

        Args:
            tree: The dialogue to run.
            flags: The world's story flags; updated in place by choices.
            inventory: Where given items go.
            item_defs: Item definitions, used for display names.
        """
        self._tree = tree
        self._flags = flags
        self._inventory = inventory
        self._items = item_defs
        self._node: DialogueNode | None = tree.nodes[tree.start]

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
        visible = [
            c
            for c in self.node.choices
            if c.hide_if_flag is None or c.hide_if_flag not in self._flags
        ]
        return visible or [_LEAVE]

    def choose(self, index: int) -> list[str]:
        """Pick a choice and advance the conversation.

        If the choice gives an item the player has no room for, nothing is
        given, no flag is set and the conversation ends, so the reward can be
        claimed later.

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
        self._node = self._tree.nodes[choice.next_node] if choice.next_node else None
        return messages
