"""Conversation overlay."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from rpg.entities.npc import Npc
from rpg.systems.dialogue import DialogueSession
from rpg.ui import theme
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import Menu
from rpg.world.world import World


class DialogueScene(Scene):
    """Shows an NPC's lines and lets the player pick responses."""

    overlay = True

    def __init__(
        self, ctx: AppContext, world: World, npc: Npc, notify: Callable[[str], None]
    ) -> None:
        """Open a conversation with ``npc``; ``notify`` receives reward messages."""
        super().__init__(ctx)
        tree = ctx.data.dialogues[npc.definition.dialogue_id]
        self._session = DialogueSession(tree, world.flags, world.player.inventory, ctx.data.items)
        self._notify = notify
        self._menu = self._build_menu()

    def _build_menu(self) -> Menu:
        return Menu([c.text for c in self._session.choices()])

    def handle_event(self, event: pygame.event.Event) -> None:
        """Pick a response, or leave with Esc."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.ctx.scenes.pop()
            return
        choice = self._menu.handle_event(event)
        if choice is None:
            return
        for message in self._session.choose(choice):
            self._notify(message)
        if self._session.is_finished:
            self.ctx.scenes.pop()
        else:
            self._menu = self._build_menu()

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the dialogue box along the bottom of the screen."""
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        panel = pygame.Rect(40, h - 250, w - 80, 220)
        theme.draw_panel(surface, panel)
        node = self._session.node
        theme.draw_text(
            surface, node.speaker, fonts.normal, theme.ACCENT, (panel.left + 20, panel.top + 14)
        )
        y = panel.top + 44
        for line in theme.wrap_text(node.text, fonts.normal, panel.width - 40):
            theme.draw_text(surface, line, fonts.normal, theme.TEXT, (panel.left + 20, y))
            y += 26
        self._menu.draw(
            surface, fonts.normal, (panel.left + 30, y + 12), centered=False, spacing=28
        )
