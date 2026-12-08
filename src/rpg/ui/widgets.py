"""Reusable UI widgets."""

from __future__ import annotations

import pygame

from rpg.ui import theme

CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_e)
UP_KEYS = (pygame.K_UP, pygame.K_w)
DOWN_KEYS = (pygame.K_DOWN, pygame.K_s)
LEFT_KEYS = (pygame.K_LEFT, pygame.K_a)
RIGHT_KEYS = (pygame.K_RIGHT, pygame.K_d)


class Menu:
    """A vertical list of options navigated with arrows/WASD and confirmed with Enter/Space/E.

    Number keys 1-9 pick an option directly.
    """

    def __init__(self, options: list[str]) -> None:
        if not options:
            raise ValueError("Menu needs at least one option")
        self.options = options
        self.selected = 0

    def handle_event(self, event: pygame.event.Event) -> int | None:
        """Process input; return the index of a confirmed option, else None."""
        if event.type != pygame.KEYDOWN:
            return None
        if event.key in UP_KEYS or event.key in LEFT_KEYS:
            self.selected = (self.selected - 1) % len(self.options)
        elif event.key in DOWN_KEYS or event.key in RIGHT_KEYS:
            self.selected = (self.selected + 1) % len(self.options)
        elif event.key in CONFIRM_KEYS:
            return self.selected
        elif pygame.K_1 <= event.key <= pygame.K_9:
            index = int(event.key) - pygame.K_1
            if index < len(self.options):
                self.selected = index
                return index
        return None

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        pos: tuple[int, int],
        *,
        centered: bool = True,
        spacing: int = 36,
        cursor: pygame.Surface | None = None,
    ) -> None:
        """Draw the options starting at ``pos`` (their centre or left edge).

        ``cursor`` is drawn beside the selected option (e.g. a sword icon).
        """
        anchor: theme.Anchor = "midtop" if centered else "topleft"
        for i, option in enumerate(self.options):
            chosen = i == self.selected
            color = theme.ACCENT if chosen else theme.TEXT_DIM
            y = pos[1] + i * spacing
            rect = theme.draw_text(surface, option, font, color, (pos[0], y), anchor, shadow=True)
            if chosen:
                if cursor is not None:
                    surface.blit(cursor, cursor.get_rect(midright=(rect.left - 10, rect.centery)))
                else:
                    theme.draw_text(
                        surface, ">", font, color, (rect.left - 12, rect.centery), "midright"
                    )
