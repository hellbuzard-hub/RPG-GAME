"""Trading with a merchant: buy, sell and buy back, with stat comparisons."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pygame

from rpg.core.errors import ShopError
from rpg.data.definitions import ItemDef
from rpg.systems.shop import Shop
from rpg.ui import item_info, theme
from rpg.ui.art import markers
from rpg.ui.context import AppContext
from rpg.ui.scene import Scene
from rpg.ui.widgets import CONFIRM_KEYS, DOWN_KEYS, LEFT_KEYS, RIGHT_KEYS, UP_KEYS
from rpg.world.world import World

ROW_HEIGHT = 44
LIST_WIDTH = 400
REROLL_KEY = pygame.K_r


class Tab(StrEnum):
    """The shop's three lists."""

    BUY = "Buy"
    SELL = "Sell"
    BUYBACK = "Buyback"


@dataclass(frozen=True, slots=True)
class Row:
    """One line of the current list."""

    item: ItemDef
    price: int
    quantity: int | None


class ShopScene(Scene):
    """A merchant's wares; the game is paused while trading."""

    overlay = True

    def __init__(self, ctx: AppContext, world: World, shop_id: str) -> None:
        """Open ``shop_id``. Its random gear is restocked if the player has levelled up."""
        super().__init__(ctx)
        self.world = world
        self.shop: Shop = world.shops[shop_id]
        self.tab = Tab.BUY
        self.selected = 0
        self.scroll = 0
        self.status = ""
        self.status_color = theme.TEXT
        if self.shop.restock_if_due(world.player.level):
            self._say("New wares have arrived!", theme.ACCENT)

    # --- model -------------------------------------------------------------------

    def rows(self) -> list[Row]:
        """The entries of the current tab."""
        if self.tab is Tab.BUY:
            return [Row(e.item, e.price, e.quantity) for e in self.shop.stock()]
        if self.tab is Tab.BUYBACK:
            return [Row(e.item, e.price, e.quantity) for e in self.shop.buyback()]
        return [
            Row(s.item, self.shop.sell_price(s.item), s.quantity)
            for s in self.world.player.inventory.slots
        ]

    def _say(self, text: str, color: theme.Color) -> None:
        self.status, self.status_color = text, color

    # --- input -------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Navigate, switch tabs, trade, reroll or leave."""
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        count = len(self.rows())
        tabs = list(Tab)
        if key == pygame.K_ESCAPE:
            self.ctx.scenes.pop()
        elif key in LEFT_KEYS or key in RIGHT_KEYS or key == pygame.K_TAB:
            step = -1 if key in LEFT_KEYS else 1
            self.tab = tabs[(tabs.index(self.tab) + step) % len(tabs)]
            self.selected = self.scroll = 0
        elif count and key in UP_KEYS:
            self.selected = (self.selected - 1) % count
        elif count and key in DOWN_KEYS:
            self.selected = (self.selected + 1) % count
        elif count and key in CONFIRM_KEYS:
            self._trade()
        elif key == REROLL_KEY:
            self._reroll()

    def _trade(self) -> None:
        player = self.world.player
        try:
            if self.tab is Tab.BUY:
                entry = self.shop.buy(player, self.selected)
                self._say(f"Bought {entry.item.name} for {entry.price}g", theme.HEAL)
            elif self.tab is Tab.BUYBACK:
                entry = self.shop.buy_back(player, self.selected)
                self._say(f"Bought back {entry.item.name} for {entry.price}g", theme.HEAL)
            else:
                item, price = self.shop.sell(player, self.selected)
                self._say(f"Sold {item.name} for {price}g", theme.ACCENT)
        except ShopError as exc:
            self._say(str(exc), theme.DANGER)
        self.selected = min(self.selected, max(0, len(self.rows()) - 1))

    def _reroll(self) -> None:
        try:
            cost = self.shop.reroll(self.world.player)
        except ShopError as exc:
            self._say(str(exc), theme.DANGER)
            return
        self._say(f"Paid {cost}g for a fresh look at the stock", theme.ACCENT)
        self.tab, self.selected, self.scroll = Tab.BUY, 0, 0

    # --- drawing -----------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the tabs, the item list and the selected item's details."""
        theme.dim_screen(surface, 170)
        fonts = self.ctx.fonts
        player = self.world.player
        w, h = surface.get_size()
        panel = pygame.Rect(40, 36, w - 80, h - 72)
        theme.draw_panel(surface, panel)
        theme.draw_text(
            surface,
            self.shop.name,
            fonts.large,
            theme.ACCENT,
            (panel.left + 26, panel.top + 20),
            shadow=True,
        )
        theme.draw_gold(surface, fonts.normal, player.gold, (panel.right - 26, panel.top + 28))
        self._draw_tabs(surface, panel.left + 26, panel.top + 66)

        rows = self.rows()
        list_box = pygame.Rect(panel.left + 22, panel.top + 106, LIST_WIDTH, panel.height - 196)
        self._draw_list(surface, rows, list_box)
        divider_x = list_box.right + 18
        pygame.draw.line(
            surface, theme.GOLD_DARK, (divider_x, list_box.top), (divider_x, list_box.bottom)
        )
        detail = pygame.Rect(divider_x + 22, list_box.top, panel.right - divider_x - 48, 0)
        if rows:
            self._draw_details(surface, rows[self.selected], detail)
        else:
            empty = {
                Tab.BUY: "Sold out! Come back after you've grown stronger.",
                Tab.SELL: "You have nothing to sell.",
                Tab.BUYBACK: "Items you sell can be bought back here.",
            }[self.tab]
            for i, line in enumerate(theme.wrap_text(empty, fonts.normal, detail.width)):
                theme.draw_text(
                    surface, line, fonts.normal, theme.TEXT_DIM, (detail.x, detail.y + i * 26)
                )

        if self.status:
            theme.draw_text(
                surface,
                self.status,
                fonts.normal,
                self.status_color,
                (panel.left + 26, panel.bottom - 72),
                shadow=True,
            )
        action = {Tab.BUY: "Buy", Tab.SELL: "Sell", Tab.BUYBACK: "Buy back"}[self.tab]
        hints = [("Up/Down", "Select"), ("Left/Right", "Tab"), ("Enter", action)]
        if self.shop.definition.random_items:
            hints.append(("R", f"New stock ({self.shop.reroll_price(player.level)}g)"))
        hints.append(("Esc", "Leave"))
        theme.draw_hints(surface, fonts.small, hints, (panel.left + 26, panel.bottom - 40))

    def _draw_tabs(self, surface: pygame.Surface, x: int, y: int) -> None:
        fonts = self.ctx.fonts
        for tab in Tab:
            label = tab.value
            if tab is Tab.BUYBACK and self.shop.buyback():
                label += f" ({len(self.shop.buyback())})"
            width = fonts.normal.size(label)[0] + 28
            rect = pygame.Rect(x, y, width, 30)
            active = tab is self.tab
            theme.draw_slot(surface, rect, selected=active)
            theme.draw_text(
                surface,
                label,
                fonts.normal,
                theme.ACCENT if active else theme.TEXT_DIM,
                rect.center,
                "center",
                shadow=True,
            )
            x = rect.right + 10

    def _draw_list(self, surface: pygame.Surface, rows: list[Row], box: pygame.Rect) -> None:
        fonts = self.ctx.fonts
        visible = max(1, box.height // ROW_HEIGHT)
        if self.selected < self.scroll:
            self.scroll = self.selected
        elif self.selected >= self.scroll + visible:
            self.scroll = self.selected - visible + 1
        gold = self.world.player.gold
        for offset, row in enumerate(rows[self.scroll : self.scroll + visible]):
            index = self.scroll + offset
            rect = pygame.Rect(box.x, box.y + offset * ROW_HEIGHT, box.width, ROW_HEIGHT - 6)
            if index == self.selected:
                theme.draw_slot(surface, rect, selected=True)
            icon_box = pygame.Rect(rect.x + 4, rect.y + 3, 32, 32)
            theme.draw_slot(surface, icon_box, rarity=row.item.rarity)
            icon = pygame.transform.scale_by(self.ctx.sprites.item_icon(row.item), 2)
            surface.blit(icon, icon.get_rect(center=icon_box.center))
            name = row.item.name
            if row.quantity is not None and row.quantity > 1:
                name += f" x{row.quantity}"
            theme.draw_text(
                surface,
                name,
                fonts.normal,
                item_info.name_color(row.item),
                (icon_box.right + 12, rect.centery),
                "midleft",
                shadow=True,
            )
            buying = self.tab is not Tab.SELL
            color = theme.DANGER if buying and row.price > gold else theme.TEXT
            price = theme.draw_text(
                surface,
                str(row.price),
                fonts.normal,
                color,
                (rect.right - 10, rect.centery),
                "midright",
                shadow=True,
            )
            coin = markers.coin()
            surface.blit(coin, coin.get_rect(midright=(price.left - 6, price.centery)))
        if self.scroll > 0:
            theme.draw_text(surface, "^", fonts.small, theme.GOLD, (box.centerx, box.top - 14))
        if self.scroll + visible < len(rows):
            theme.draw_text(surface, "v", fonts.small, theme.GOLD, (box.centerx, box.bottom - 4))

    def _draw_details(self, surface: pygame.Surface, row: Row, box: pygame.Rect) -> None:
        fonts = self.ctx.fonts
        player = self.world.player
        y = item_info.draw_item_details(surface, fonts, row.item, player, box)
        verb = "Sells for" if self.tab is Tab.SELL else "Price"
        label = theme.draw_text(
            surface, f"{verb}: {row.price} gold", fonts.normal, theme.ACCENT, (box.x, y + 10)
        )
        owned = player.inventory.count(row.item.id)
        if owned and self.tab is not Tab.SELL:
            theme.draw_text(
                surface, f"In bag: {owned}", fonts.small, theme.TEXT_DIM, (box.x, label.bottom + 6)
            )
