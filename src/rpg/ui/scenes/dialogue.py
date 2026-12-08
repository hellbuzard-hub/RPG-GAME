"""Conversation overlay with portrait and typewriter text."""

from __future__ import annotations

import math
from collections.abc import Callable

import pygame

from rpg.entities.npc import Npc
from rpg.systems.dialogue import DialogueSession
from rpg.ui import theme
from rpg.ui.art.sprites import Facing
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.scenes.shop import ShopScene
from rpg.ui.widgets import CONFIRM_KEYS, Menu
from rpg.world.world import World

CHARACTERS_PER_SECOND = 55


class DialogueScene(Scene):
    """Shows an NPC's lines letter by letter and lets the player pick responses.

    Confirm skips the typing; number keys choose immediately.
    """

    overlay = True

    def __init__(
        self, ctx: AppContext, world: World, npc: Npc, notify: Callable[[str], None]
    ) -> None:
        """Open a conversation with ``npc``; ``notify`` receives reward messages."""
        super().__init__(ctx)
        tree = ctx.data.dialogues[npc.definition.dialogue_id]
        self._session = DialogueSession(
            tree, world.flags, world.player.inventory, ctx.data.items, world.quests
        )
        self._npc = npc
        self._world = world
        self._notify = notify
        self._menu = self._build_menu()
        self._revealed = 0.0
        self._time = 0.0

    def _build_menu(self) -> Menu:
        return Menu([c.text for c in self._session.choices()])

    @property
    def _typing(self) -> bool:
        return self._revealed < len(self._session.node.text)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Skip typing, pick a response, or leave with Esc."""
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self.ctx.scenes.pop()
            return
        if self._typing and event.key in CONFIRM_KEYS:
            self._revealed = len(self._session.node.text)
            return
        choice = self._menu.handle_event(event)
        if choice is None:
            return
        for message in self._session.choose(choice):
            self._notify(message)
        if self._session.requested_shop is not None:
            self.ctx.scenes.pop()
            self.ctx.scenes.push(ShopScene(self.ctx, self._world, self._session.requested_shop))
        elif self._session.is_finished:
            self.ctx.scenes.pop()
        else:
            self._menu = self._build_menu()
            self._revealed = 0.0

    def update(self, dt: float) -> None:
        """Reveal more of the current line."""
        self._time += dt
        self._revealed = min(
            len(self._session.node.text), self._revealed + CHARACTERS_PER_SECOND * dt
        )

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the dialogue box along the bottom of the screen."""
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        panel = pygame.Rect(30, h - 236, w - 60, 210)
        theme.draw_panel(surface, panel)
        portrait = pygame.Rect(panel.left + 20, panel.top + 22, 112, 112)
        theme.draw_slot(surface, portrait)
        talking = self._typing and int(self._time * 8) % 2
        sprite = self.ctx.sprites.character(
            self._npc.definition.id, Facing.DOWN, 1 if talking else 0
        )
        image = pygame.transform.scale_by(sprite, 6)
        surface.blit(image, image.get_rect(center=portrait.center).move(0, 4))
        node = self._session.node
        theme.draw_text(
            surface,
            node.speaker,
            fonts.small,
            theme.ACCENT,
            (portrait.centerx, portrait.bottom + 10),
            "midtop",
            shadow=True,
        )

        x = portrait.right + 22
        text = node.text[: int(self._revealed)]
        y = panel.top + 24
        for line in theme.wrap_text(text, fonts.normal, panel.right - x - 24):
            theme.draw_text(surface, line, fonts.normal, theme.TEXT, (x, y), shadow=True)
            y += 28
        if self._typing:
            return
        cursor = pygame.transform.scale_by(self.ctx.sprites.icon("iron_sword"), 1.25)
        self._menu.draw(
            surface,
            fonts.normal,
            (x + 26, max(y + 10, panel.top + 96)),
            centered=False,
            spacing=28,
            cursor=cursor,
        )
        if math.sin(self._time * 5) > 0:
            theme.draw_text(
                surface,
                "v",
                fonts.small,
                theme.GOLD,
                (panel.right - 22, panel.bottom - 22),
                "center",
            )
