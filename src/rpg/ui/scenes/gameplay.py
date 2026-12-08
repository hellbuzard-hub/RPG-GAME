"""The main in-world screen."""

from __future__ import annotations

import pygame

from rpg.core.errors import GameError, SaveError
from rpg.core.events import Event
from rpg.core.geometry import Vec2
from rpg.core.input import InputState
from rpg.data.definitions import ItemDef, ItemKind, QuestDef, Rarity
from rpg.entities.enemy import Enemy
from rpg.systems.item_use import use_item
from rpg.ui import input as keys
from rpg.ui import navigation, session, theme
from rpg.ui.camera import Camera
from rpg.ui.context import AppContext
from rpg.ui.hud import Hud, MessageLog
from rpg.ui.renderer import WorldRenderer
from rpg.ui.scene import Scene
from rpg.ui.scenes.dialogue import DialogueScene
from rpg.ui.scenes.game_over import GameOverScene
from rpg.ui.scenes.inventory import InventoryScene
from rpg.ui.scenes.journal import JournalScene
from rpg.ui.scenes.pause import PauseScene
from rpg.world.world import World

GAME_OVER_DELAY = 1.2


class GameplayScene(Scene):
    """Runs the world simulation, turns gameplay events into feedback, and opens menus."""

    def __init__(self, ctx: AppContext, world: World) -> None:
        super().__init__(ctx)
        self.world = world
        self.renderer = WorldRenderer(world, ctx.fonts, sprites=ctx.sprites)
        self.messages = MessageLog()
        self.hud = Hud(ctx.fonts, ctx.sprites, world)
        cfg = ctx.data.config
        map_w, map_h = world.tilemap.pixel_size
        self.camera = Camera(cfg.window_width, cfg.window_height, map_w, map_h)
        self.camera.follow(world.player.position)
        self._attack_pressed = False
        self._death_time = 0.0
        self._game_over_shown = False
        self._subscribe()

    # --- event feedback ----------------------------------------------------------

    def _subscribe(self) -> None:
        bus = self.world.bus
        bus.subscribe("hit", self._on_hit)
        bus.subscribe("player_swing", lambda _: self.renderer.show_swing())
        bus.subscribe("enemy_killed", self._on_enemy_killed)
        bus.subscribe("level_up", self._on_level_up)
        bus.subscribe("item_picked_up", self._on_item_picked_up)
        bus.subscribe("gold_picked_up", self._on_gold_picked_up)
        bus.subscribe(
            "inventory_full", lambda _: self.messages.add("Inventory full!", theme.DANGER)
        )
        bus.subscribe("quest_started", self._on_quest_started)
        bus.subscribe("quest_progress", self._on_quest_progress)
        bus.subscribe("quest_ready", self._on_quest_ready)
        bus.subscribe("quest_completed", self._on_quest_completed)

    def _on_hit(self, event: Event) -> None:
        self.renderer.on_hit(event.data["target"], event.data["amount"], event.data["critical"])

    def _on_enemy_killed(self, event: Event) -> None:
        enemy: Enemy = event.data["enemy"]
        self.renderer.on_enemy_killed(enemy)
        self.messages.add(f"Defeated {enemy.name} (+{event.data['xp']} XP)")

    def _on_level_up(self, event: Event) -> None:
        self.messages.add(f"Level up! You are now level {event.data['level']}.", theme.ACCENT)
        self.renderer.on_level_up()

    def _on_item_picked_up(self, event: Event) -> None:
        item: ItemDef = event.data["item"]
        quantity = event.data["quantity"]
        if item.rarity is Rarity.COMMON:
            self.messages.add(f"Picked up {quantity}x {item.name}", theme.HEAL)
        else:
            self.messages.add(f"Found {item.name} ({item.rarity.value})", theme.RARITY[item.rarity])
        if item.rarity in (Rarity.EPIC, Rarity.LEGENDARY):
            self.renderer.add_floating_text(
                f"{item.rarity.value.upper()}!",
                self.world.player.position - Vec2(0, 14),
                theme.RARITY[item.rarity],
                big=True,
            )
            self.renderer.celebrate()
        self.renderer.on_pickup()

    def _on_gold_picked_up(self, event: Event) -> None:
        amount = event.data["amount"]
        self.renderer.add_floating_text(
            f"+{amount} gold", self.world.player.position - Vec2(0, 10), theme.ACCENT
        )
        self.renderer.on_pickup()

    def _on_quest_started(self, event: Event) -> None:
        quest: QuestDef = event.data["quest"]
        self.hud.show_banner("New quest", quest.name)
        self.messages.add(f"Quest accepted: {quest.name}  (L to view)", theme.ACCENT)

    def _on_quest_progress(self, event: Event) -> None:
        progress = event.data["progress"]
        objective = progress.objective
        self.messages.add(f"{objective.text}: {progress.current}/{objective.count}")

    def _on_quest_ready(self, event: Event) -> None:
        quest: QuestDef = event.data["quest"]
        giver = self.ctx.data.npcs[quest.giver].name
        self.messages.add(f"{quest.name}: return to {giver}", theme.HEAL)

    def _on_quest_completed(self, event: Event) -> None:
        quest: QuestDef = event.data["quest"]
        self.hud.show_banner("Quest complete", quest.name)
        self.messages.add(f"Quest complete: {quest.name}", theme.ACCENT)
        rewards = quest.rewards
        parts = [f"+{rewards.xp} XP"] if rewards.xp else []
        if rewards.gold:
            parts.append(f"+{rewards.gold} gold")
        items = self.ctx.data.items
        parts += [f"{s.quantity}x {items[s.item_id].name}" for s in rewards.items]
        if parts:
            self.messages.add("Reward: " + ", ".join(parts), theme.HEAL)
        self.renderer.celebrate()

    # --- input -------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle discrete key presses; movement is polled in :meth:`update`."""
        if event.type != pygame.KEYDOWN or not self.world.player.is_alive:
            return
        key = event.key
        if key in keys.ATTACK:
            self._attack_pressed = True
        elif key in keys.INTERACT:
            self._talk()
        elif key in keys.INVENTORY:
            self.ctx.scenes.push(InventoryScene(self.ctx, self.world.player))
        elif key in keys.JOURNAL:
            self.ctx.scenes.push(JournalScene(self.ctx, self.world))
        elif key in keys.QUICK_POTION:
            self._quick_potion()
        elif key in keys.PAUSE:
            self.ctx.scenes.push(PauseScene(self.ctx, self))
        elif key in keys.QUICK_SAVE:
            self.messages.add(self.save())
        elif key in keys.QUICK_LOAD:
            error = navigation.continue_saved_game(self.ctx)
            if error:
                self.messages.add(error, theme.DANGER)

    def _talk(self) -> None:
        npc = self.world.nearest_npc()
        if npc is None:
            return

        self.ctx.scenes.push(DialogueScene(self.ctx, self.world, npc, self.messages.add))

    def _quick_potion(self) -> None:
        player = self.world.player
        for index, slot in enumerate(player.inventory.slots):
            if slot.item.kind is ItemKind.CONSUMABLE:
                try:
                    self.messages.add(use_item(player, index), theme.HEAL)
                except GameError as exc:
                    self.messages.add(str(exc), theme.TEXT_DIM)
                return
        self.messages.add("No potions left!", theme.DANGER)

    def save(self) -> str:
        """Save the game and return a status message."""
        if not self.world.player.is_alive:
            return "Can't save while defeated."
        try:
            session.save_world(self.ctx, self.world)
        except SaveError as exc:
            return str(exc)
        return "Game saved."

    # --- simulation ----------------------------------------------------------------

    def update(self, dt: float) -> None:
        """Step the world with the current input."""
        player = self.world.player
        if player.is_alive:
            inputs = keys.read_input(pygame.key.get_pressed(), self._attack_pressed)
        else:
            inputs = InputState()
        self._attack_pressed = False
        self.world.update(dt, inputs)
        self.renderer.update(dt)
        self.hud.update(dt)
        self.messages.update(dt)
        self.camera.follow_smooth(player.position, dt)
        if not player.is_alive and not self._game_over_shown:
            self._death_time += dt
            if self._death_time >= GAME_OVER_DELAY:
                self._game_over_shown = True
                self.ctx.scenes.push(GameOverScene(self.ctx))

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the world and HUD."""
        surface.fill(theme.BACKGROUND)
        self.renderer.draw(surface, self.camera)
        self.hud.draw(surface, self.world, self.messages, show_prompts=self.ctx.scenes.top is self)
