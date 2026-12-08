"""Quest journal overlay: quests in progress and completed, with objectives and rewards."""

from __future__ import annotations

import pygame

from rpg.data.definitions import QuestDef, QuestState
from rpg.ui import input as keys
from rpg.ui import theme
from rpg.ui.art import markers
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import DOWN_KEYS, UP_KEYS
from rpg.world.world import World

LIST_WIDTH = 290
ROW_HEIGHT = 34
STATUS_TEXT = {
    QuestState.ACTIVE: ("In progress", theme.TEXT_DIM),
    QuestState.READY: ("Ready to hand in", theme.HEAL),
    QuestState.COMPLETED: ("Completed", theme.ACCENT),
}


class JournalScene(Scene):
    """Lists the player's quests; the game is paused meanwhile."""

    overlay = True

    def __init__(self, ctx: AppContext, world: World) -> None:
        super().__init__(ctx)
        self.world = world
        self.selected = 0

    @property
    def entries(self) -> list[QuestDef]:
        """Quests in display order: in progress first, then completed."""
        quests = self.world.quests
        return quests.in_progress() + quests.completed()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Move the selection or close."""
        if event.type != pygame.KEYDOWN:
            return
        count = len(self.entries)
        if event.key in keys.JOURNAL or event.key in keys.PAUSE:
            self.ctx.scenes.pop()
        elif count and event.key in UP_KEYS:
            self.selected = (self.selected - 1) % count
        elif count and event.key in DOWN_KEYS:
            self.selected = (self.selected + 1) % count

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the quest list and the selected quest's details."""
        theme.dim_screen(surface, 170)
        fonts = self.ctx.fonts
        w, h = surface.get_size()
        panel = pygame.Rect(40, 36, w - 80, h - 72)
        theme.draw_panel(surface, panel)
        theme.draw_text(
            surface,
            "Quest Journal",
            fonts.large,
            theme.ACCENT,
            (panel.left + 26, panel.top + 20),
            shadow=True,
        )
        theme.draw_gold(
            surface, fonts.normal, self.world.player.gold, (panel.right - 26, panel.top + 30)
        )
        theme.draw_hints(
            surface,
            fonts.small,
            [("Arrows", "Select"), ("L", "Close")],
            (panel.left + 26, panel.bottom - 40),
        )

        entries = self.entries
        if not entries:
            theme.draw_text(
                surface,
                "No quests yet. Look for villagers with a ! above their heads.",
                fonts.normal,
                theme.TEXT_DIM,
                panel.center,
                "center",
                shadow=True,
            )
            return
        self.selected = min(self.selected, len(entries) - 1)
        body_top = panel.top + 72
        self._draw_list(surface, entries, pygame.Rect(panel.left + 22, body_top, LIST_WIDTH, 0))
        divider_x = panel.left + 22 + LIST_WIDTH + 18
        pygame.draw.line(
            surface, theme.GOLD_DARK, (divider_x, body_top), (divider_x, panel.bottom - 60)
        )
        detail = pygame.Rect(divider_x + 22, body_top, panel.right - divider_x - 48, 0)
        self._draw_details(surface, entries[self.selected], detail)

    def _draw_list(
        self, surface: pygame.Surface, entries: list[QuestDef], box: pygame.Rect
    ) -> None:
        fonts = self.ctx.fonts
        quests = self.world.quests
        y = box.top
        heading = None
        for index, quest in enumerate(entries):
            state = quests.state(quest.id)
            section = "Completed" if state is QuestState.COMPLETED else "In progress"
            if section != heading:
                heading = section
                if index:
                    y += 10
                theme.draw_text(surface, section.upper(), fonts.small, theme.TEXT_DIM, (box.x, y))
                y += 22
            row = pygame.Rect(box.x, y, box.width, ROW_HEIGHT - 4)
            if index == self.selected:
                theme.draw_slot(surface, row, selected=True)
            done = state is QuestState.COMPLETED
            if not done:
                marker = markers.quest_marker(ready=state is QuestState.READY)
                image = pygame.transform.scale_by(marker, 2)
                surface.blit(image, image.get_rect(center=(row.x + 16, row.centery)))
            else:
                theme.draw_text(
                    surface, "+", fonts.normal, theme.HEAL, (row.x + 16, row.centery), "center"
                )
            theme.draw_text(
                surface,
                quest.name,
                fonts.normal,
                theme.TEXT_DIM if done else theme.TEXT,
                (row.x + 34, row.centery),
                "midleft",
                shadow=True,
            )
            y += ROW_HEIGHT

    def _draw_details(self, surface: pygame.Surface, quest: QuestDef, box: pygame.Rect) -> None:
        fonts = self.ctx.fonts
        data = self.world.data
        quests = self.world.quests
        state = quests.state(quest.id)
        theme.draw_text(surface, quest.name, fonts.large, theme.ACCENT, box.topleft, shadow=True)
        status, color = STATUS_TEXT.get(state, ("", theme.TEXT))
        theme.draw_text(
            surface,
            f"From {data.npcs[quest.giver].name}",
            fonts.small,
            theme.TEXT_DIM,
            (box.x, box.y + 38),
        )
        theme.draw_text(surface, status, fonts.small, color, (box.right, box.y + 38), "topright")
        y = box.y + 70
        for line in theme.wrap_text(quest.summary, fonts.normal, box.width):
            theme.draw_text(surface, line, fonts.normal, theme.TEXT, (box.x, y), shadow=True)
            y += 26

        y = self._heading(surface, "Objectives", box, y + 14)
        for p in quests.progress(quest.id):
            done = p.done or state is QuestState.COMPLETED
            check = pygame.Rect(box.x, y + 3, 14, 14)
            pygame.draw.rect(surface, theme.OUTLINE, check)
            pygame.draw.rect(
                surface, theme.HEAL if done else theme.GOLD_DARK, check.inflate(-4, -4)
            )
            text_color = theme.TEXT_DIM if done else theme.TEXT
            theme.draw_text(surface, p.objective.text, fonts.normal, text_color, (box.x + 24, y))
            count = p.objective.count if state is QuestState.COMPLETED else p.current
            theme.draw_text(
                surface,
                f"{count}/{p.objective.count}",
                fonts.normal,
                theme.HEAL if done else theme.TEXT,
                (box.right, y),
                "topright",
            )
            y += 28
        if state is QuestState.READY:
            giver = data.npcs[quest.giver].name
            theme.draw_text(
                surface, f"Return to {giver}.", fonts.small, theme.HEAL, (box.x + 24, y)
            )
            y += 22

        y = self._heading(surface, "Rewards", box, y + 14)
        self._draw_rewards(surface, quest, box.x, y)

    def _heading(self, surface: pygame.Surface, text: str, box: pygame.Rect, y: int) -> int:
        label = theme.draw_text(surface, text.upper(), self.ctx.fonts.small, theme.GOLD, (box.x, y))
        pygame.draw.line(
            surface, theme.GOLD_DARK, (label.right + 10, label.centery), (box.right, label.centery)
        )
        return y + 26

    def _draw_rewards(self, surface: pygame.Surface, quest: QuestDef, x: int, y: int) -> None:
        fonts = self.ctx.fonts
        rewards = quest.rewards
        for stack in rewards.items:
            slot = pygame.Rect(x, y, 52, 52)
            theme.draw_slot(surface, slot)
            icon = pygame.transform.scale_by(self.ctx.sprites.icon(stack.item_id), 2)
            surface.blit(icon, icon.get_rect(center=slot.center))
            if stack.quantity > 1:
                theme.draw_text(
                    surface,
                    str(stack.quantity),
                    fonts.small,
                    theme.TEXT,
                    (slot.right - 3, slot.bottom - 2),
                    "bottomright",
                    outline=True,
                )
            name = self.world.data.items[stack.item_id].name
            label = theme.draw_text(
                surface, name, fonts.small, theme.TEXT, (slot.right + 10, slot.top + 8)
            )
            x = max(slot.right + 10 + label.width, slot.right) + 22
        extras = []
        if rewards.gold:
            extras.append((f"{rewards.gold} gold", theme.ACCENT))
        if rewards.xp:
            extras.append((f"{rewards.xp} XP", theme.XP))
        for i, (text, color) in enumerate(extras):
            theme.draw_text(surface, text, fonts.normal, color, (x, y + 4 + i * 24), shadow=True)
