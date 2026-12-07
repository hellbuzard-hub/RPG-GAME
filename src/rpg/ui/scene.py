"""Scene base class and the stack that manages screens and overlays."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from rpg.ui.context import AppContext


class Scene:
    """One screen of the game (title, gameplay, a menu...).

    Only the top scene receives input and updates. Scenes with
    ``overlay = True`` are drawn on top of the scene beneath them.
    """

    overlay = False

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    def handle_event(self, event: pygame.event.Event) -> None:
        """React to one pygame event."""

    def update(self, dt: float) -> None:
        """Advance by one fixed step of ``dt`` seconds."""

    def draw(self, surface: pygame.Surface) -> None:
        """Render to ``surface``."""


class SceneManager:
    """A stack of scenes: push for overlays/menus, replace to change screens."""

    def __init__(self) -> None:
        self._stack: list[Scene] = []

    @property
    def top(self) -> Scene | None:
        """The active scene, if any."""
        return self._stack[-1] if self._stack else None

    def push(self, scene: Scene) -> None:
        """Put ``scene`` on top of the current one."""
        self._stack.append(scene)

    def pop(self) -> None:
        """Close the top scene."""
        if self._stack:
            self._stack.pop()

    def replace(self, scene: Scene) -> None:
        """Clear the whole stack and show ``scene``."""
        self._stack = [scene]

    def visible(self) -> list[Scene]:
        """Scenes to draw, bottom to top: the topmost opaque scene and overlays above it."""
        start = 0
        for i in range(len(self._stack) - 1, -1, -1):
            if not self._stack[i].overlay:
                start = i
                break
        return self._stack[start:]
