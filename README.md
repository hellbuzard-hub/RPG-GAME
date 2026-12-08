# Emberfall

A real-time, top-down fantasy action RPG written in Python with
[pygame-ce](https://pyga.me/).

Pick a Knight or a Rogue, explore Emberfall Vale, talk to the villagers, and
fight slimes, goblins, wolves and the Skeleton Wardens haunting the old ruins.
All the pixel art is generated in code at startup, so the repository contains
no image files.

## Features

- **Pixel-art graphics with no asset files**: animated 16×16 sprites built
  from text grids and recoloured by palette. Tiles are painted procedurally and
  blend into their neighbours (grassy path edges, shoreline foam, roof ridges,
  mossy ruin walls), and the water is animated. Trees are depth-sorted, so
  characters can walk behind them.
- **Combat effects**: slash arcs, white hit flashes, particle sprays, screen
  shake, damage numbers, death animations, and a red pulse with a "!" before an
  enemy attacks.
- **Atmosphere**: fireflies in the forest, footstep dust, soft shadows, a
  vignette, a smooth-following camera, and an animated dusk title screen with
  parallax mountains and drifting embers.
- **Polished UI**: framed panels, a HUD with a portrait, a minimap and a
  quick-use potion slot, an inventory grid with icons, dialogue with speaker
  portraits and text that types itself out, and class-select cards with stat bars.
- **Real-time melee combat**: directional swings, crits, knockback, short
  invulnerability after a hit, and enemies that *telegraph* their attacks
  (a red outline) so you can step out of reach.
- **Enemy AI**: a state machine (idle/wander, chase, wind-up, return-home)
  with a leash. Enemies that lose interest walk home and heal.
- **Character progression**: two classes, XP and levels with per-class stat
  growth, and a full heal on level-up.
- **Inventory and equipment**: 16 stacking slots, weapons and armor with stat
  bonuses (including trade-offs such as heavy armor slowing you down),
  potions, and loot drops. Item details compare each stat with what you have
  equipped.
- **Randomly generated gear**: weapons and armor rolled from 10 base types
  and 13 affixes in five rarities: Common, Uncommon, Rare, Epic and Legendary.
  For example, *Keen Longsword of the Bear*. Legendary items get names of their
  own, such as *Dawnveil*. Stats scale with item level, and rarity shows as
  colour on names, slot frames and icons. Good drops glow on the ground.
- **Gold and a shop**: enemies drop gold and sometimes random gear (the
  Skeleton Wardens usually do). Bram the Merchant sells potions and staple
  gear alongside random stock that restocks when you level up, or sooner if
  you pay. He buys anything you carry, and you can buy back what you sold.
- **Quests**: three villagers have jobs for you, with kill and gather
  objectives and rewards of gold, XP and gear. Givers show a **!** (quest
  available) or **?** (ready to hand in) over their heads. The HUD tracks
  progress, and the journal (`L`) has the details.
- **Branching dialogue**: NPCs with choices, item rewards, story flags and
  quests. One-time rewards can't be claimed twice.
- **Save/load**: versioned JSON saves, written atomically, checked on load.
  Defeated enemies stay defeated, and quest progress, generated items and shop
  stock are all kept. Older saves are upgraded when loaded.
- **Data-driven content**: every item, class, enemy, NPC, line of dialogue,
  tile and map lives in JSON and is checked at startup.

## Quick start

Requires **Python 3.12+**.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

emberfall                          # or: python -m rpg
```

Command-line options:

| Option | Purpose |
|---|---|
| `--check-data` | Check all game content and exit (no window) |
| `--data-dir PATH` | Load content from another folder (for modding and balancing) |
| `--save-file PATH` | Use a specific save file |
| `--version` | Print the version |

Saves go to `~/.emberfall/save.json` by default. Set `EMBERFALL_SAVE_DIR` to
change the folder.

## Controls

| Action | Keys |
|---|---|
| Move | `W A S D` / arrow keys |
| Attack (hold to keep swinging) | `Space` / `J` |
| Talk to a nearby NPC | `E` |
| Drink a potion | `1` / `Q` |
| Inventory | `I` / `Tab` |
| Quest journal | `L` |
| Pause menu (save, load, quit) | `Esc` |
| Quick save / quick load | `F5` / `F9` |

In the shop: `Up`/`Down` to choose, `Left`/`Right` to switch between Buy,
Sell and Buyback, `Enter` to trade, and `R` to pay for fresh stock.

In menus: arrows or `W`/`S` to move, `Enter`/`Space`/`E` to confirm, and number
keys `1`–`9` to pick an option directly. In the inventory, `Enter` uses or
equips the selected item, `Z` unequips your weapon and `X` your armor.

## Project structure

```
.
├── pyproject.toml            # dependencies and ruff / mypy / pytest config
├── .github/workflows/ci.yml  # lint, type-check, check data, run tests
├── src/rpg/
│   ├── __main__.py           # command-line entry point
│   ├── core/                 # engine pieces with no game rules and no pygame
│   │   ├── clock.py          #   fixed-timestep accumulator
│   │   ├── errors.py         #   GameError > DataError / InventoryError / SaveError
│   │   ├── events.py         #   publish/subscribe EventBus
│   │   ├── geometry.py       #   Vec2, Rect
│   │   └── input.py          #   InputState: player intent, independent of any device
│   ├── data/                 # content, and the code that loads it
│   │   ├── *.json            #   items, classes, enemies, npcs, dialogue, tiles, maps, config
│   │   ├── definitions.py    #   typed, immutable templates (ItemDef, EnemyDef, ...)
│   │   ├── reader.py         #   JsonReader: typed field access with error locations
│   │   └── loader.py         #   load_game_data(): parse, check, cross-reference
│   ├── entities/             # things in the world
│   │   ├── stats.py          #   Stats (additive), XpCurve, Progression
│   │   ├── entity.py         #   position and hitbox
│   │   ├── character.py      #   HP, cooldowns, invulnerability, knockback
│   │   ├── player.py
│   │   ├── enemy.py
│   │   └── npc.py            #   Npc and Pickup (dropped items)
│   ├── systems/              # rules that act on entities
│   │   ├── damage.py         #   pure damage formula
│   │   ├── combat.py         #   hit detection, kills, XP
│   │   ├── ai.py             #   enemy state machine
│   │   ├── movement.py       #   tile collision with wall sliding
│   │   ├── inventory.py      #   Inventory (stacking) and Equipment
│   │   ├── itemgen.py        #   random gear: rarity, base, affixes, stats
│   │   ├── loot.py           #   enemy drops: loot tables, gold, random gear
│   │   ├── shop.py           #   buying, selling, buyback, restocking
│   │   ├── item_use.py       #   use / equip / unequip
│   │   ├── dialogue.py       #   DialogueSession
│   │   ├── quests.py         #   QuestLog: progress, hand-in, rewards
│   │   └── save_load.py      #   versioned, atomic saves
│   ├── world/
│   │   ├── tilemap.py        #   map grid and collision queries
│   │   └── world.py          #   the simulation: World.update(dt, InputState)
│   └── ui/                   # the ONLY package that imports pygame
│       ├── app.py            #   window and main loop
│       ├── scene.py          #   Scene base class and SceneManager stack
│       ├── navigation.py     #   switching between screens
│       ├── art/              #   generated pixel art
│       │   ├── pixelart.py   #     text grid -> Surface, colour helpers, glows
│       │   ├── characters.py #     humanoid template + palettes, beasts
│       │   ├── items.py      #     item icons
│       │   ├── sprites.py    #     SpriteBank: builds and caches frames
│       │   └── tiles.py      #     neighbour-aware tile painters, trees, water
│       ├── renderer.py       #   low-res canvas, depth sorting, effects
│       ├── effects.py        #   particles, screen shake, slashes, death animations
│       ├── backdrop.py       #   animated title/menu background
│       ├── hud.py, camera.py, input.py, theme.py, widgets.py, session.py, context.py
│       └── scenes/           #   title, class_select, gameplay, inventory, dialogue, pause, game_over
└── tests/                    # pytest, including headless UI and architecture tests
```

## Architecture

### Layers

```
        ui  (pygame: scenes, rendering, input devices)
         │
       world  (World: owns one map's entities, steps the simulation)
         │
      systems  (combat, AI, movement, inventory, dialogue, save/load)
         │
  entities ── data  (runtime objects / JSON content and typed templates)
         │
        core  (geometry, events, clock, errors, InputState)
```

Each layer imports only from the layers below it, with one deliberate exception:
`Player` owns an `Inventory` and `Equipment` (`systems/inventory.py`), which
depend only on `data` and `stats`, so no import cycle can form.
`tests/test_architecture.py` fails the build if a lower layer imports pygame or
a higher layer. The result is that **all game
logic runs without a window**: tests build a `World`, feed it `InputState`s, and
check the outcome.

### Key design decisions

- **Fixed-timestep simulation.** `App` renders every frame, but `World.update`
  always advances in identical 1/60 s steps (`core/clock.py`). Combat timing
  therefore doesn't depend on frame rate, and a long stall can't trigger a
  burst of catch-up steps.
- **Input as data.** The UI turns key presses into an `InputState`
  (a move direction plus an attack flag). The simulation never reads a keyboard.
- **Events instead of coupling.** Combat publishes `hit`, `enemy_killed`,
  `level_up` and so on to an `EventBus`. The gameplay screen subscribes to show
  damage numbers and messages, and combat knows nothing about the UI.
- **Randomness is injected.** Every random roll goes through a
  `random.Random` passed in at construction, so tests seed it and get the same
  result every time.
- **Templates vs instances.** `data/definitions.py` holds immutable templates
  (`EnemyDef`). `entities/` holds mutable instances built from them
  (`Enemy.spawn(definition, position)`).
- **Generated items are ordinary items.** The generator returns a normal
  `ItemDef` with a unique `gen-...` id, so the inventory, equipment, shops and
  combat handle it like any other item. Saves refer to content items by id and
  write generated items out in full, so a saved sword keeps its exact stats
  even if the generation tables change later.
- **Errors are typed and caught at the edges.** Expected failures raise a
  `GameError` subclass. Bad content fails at startup with
  `enemies.json.slime: missing required field 'xp_reward'`. A bad save raises
  `SaveError`, which the UI reports instead of crashing. Failed inventory
  operations leave state unchanged.

### Rendering pipeline

1. **Bake once per map.** `TilePainter` paints every tile at its native 16 px
   into one static ground layer (tree shadows included) and four animated
   water layers. A tile's `style` in `tiles.json` picks its painter.
2. **Each frame, draw on a low-res canvas** (480×320, one pixel per art pixel):
   ground, water, pickups, then everything that stands on the ground, sorted
   by how far down the screen its base is (trees, NPCs, enemies, the player,
   death animations), then slashes and particles.
3. **Scale up 2×** with nearest-neighbour filtering, so sprites, tiles and
   particles all sit on the same crisp pixel grid.
4. **Draw text and overlays at full resolution** (vignette, damage numbers,
   name labels, HUD) so they stay readable.

Visual reactions are driven by the same `EventBus` events as gameplay
(`hit`, `enemy_killed`, `level_up`, ...), so the simulation knows nothing about
graphics. A median frame takes about 2 ms.

To add art for a new enemy or NPC, add an entry with the same id to
`ui/art/characters.py`. Usually that's just a palette on the humanoid template.
`tests/test_art.py` fails if any content id has no art.

### Damage formula

```
base   = attack² / (attack + defense)   # defense never fully cancels an attack
damage = base × uniform(1 − variance, 1 + variance)
damage × crit_multiplier on a critical hit, then max(round(damage), minimum_damage)
```

Tuning values live in `data/config.json`.

## Adding content

All content is JSON in `src/rpg/data/`. After editing, run
`emberfall --check-data` to check it without launching the game.

- **New item**: add an entry to `items.json` with `kind` set to `consumable`,
  `weapon`, `armor` or `material`. Equipment takes a `bonus` stat block, and
  bonuses may be negative.
- **Random gear**: `itemgen.json` holds the rarity tiers (odds, affix count,
  stat and value multipliers), the base types and the affixes. Each stat roll
  is `[low, high]` plus `per_level` for every item level above 1, so a new
  affix is a single line. A base's `icon` must exist in `ui/art/items.py`, and
  `tests/test_art.py` checks that it does.
- **Drops**: give an enemy `"gold": [min, max]` and
  `"gear": {"chance": 0.25, "level": 2, "luck": 0.5}`. Luck makes better
  rarities more likely.
- **Shops**: define them in `shops.json` (staple `stock`, number of
  `random_items`, `luck`, `buy_markup`, `sell_rate`, `reroll_cost` per player
  level) and open one from dialogue with `"open_shop": "<shop id>"`.
- **New enemy**: add it to `enemies.json` (stats, AI radii, `knockback_resist`,
  `loot` table), then place it in `maps.json` with `{"id": "...", "at": [col, row]}`.
- **New NPC**: add it to `npcs.json`, pointing at a dialogue tree in
  `dialogue.json`. Choices can use `next`, `give_item`, `set_flag`,
  `hide_if_flag`, `start_quest`, `complete_quest` and
  `if_quest: {"quest": ..., "state": "available" | "active" | "ready" | "completed"}`.
- **New quest**: add it to `quests.json` with a `giver` NPC, one or more
  objectives (`kill` an enemy id or `collect` an item id, with a `count`) and
  `rewards` (`xp`, `gold`, `items`). Then give the giver two dialogue choices:
  one with `start_quest` and one with `complete_quest`. Each choice appears
  only when it applies. Kills count from the start of the game, because enemies
  don't respawn, and the loader rejects any kill objective that asks for more
  enemies than the maps contain. Collected items are handed over on completion.
- **Map edits**: maps are rows of tile symbols defined in `tiles.json`. The
  loader rejects rows of different lengths, unknown symbols, and anything
  placed on a solid tile or outside the map.

## Development

```bash
pytest                    # 256 tests: logic, data, save/load, art coverage, headless UI
ruff check . && ruff format --check .
mypy                      # strict, covering src and tests
```

Conventions:

- `snake_case` for modules, functions and variables, `PascalCase` for classes,
  `UPPER_CASE` for constants. Full type hints everywhere (mypy `--strict`).
- Google-style docstrings on all public modules, classes and functions
  (enforced by ruff's `D` rules).
- Game logic is pure Python; pygame stays in `rpg.ui`.
- [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `refactor:`, `test:`, `build:`, `ci:`, `docs:`), one
  logical change per commit, each passing all checks.

## Ideas for next steps

- Ranged attacks and projectiles
- Multiple maps connected by exits
- Crafting with slime gel, pelts and bone shards
- Unique legendary effects (lifesteal, burning hits) beyond plain stats
- Repeatable quests and quest chains (`requires` another quest)
- Sound effects and music
- Day/night cycle using the existing vignette and glow helpers
