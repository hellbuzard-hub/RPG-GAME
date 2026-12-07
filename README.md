# Emberfall

A real-time, top-down fantasy action RPG written in Python with
[pygame-ce](https://pyga.me/).

Pick a Knight or a Rogue, explore Emberfall Vale, talk to the villagers, and
fight slimes, goblins, wolves and the Skeleton Wardens haunting the old ruins.
Everything is drawn with simple shapes, so the game needs no art assets.

## Features

- **Real-time melee combat**: directional swings, crits, knockback, short
  invulnerability after a hit, and enemies that *telegraph* their attacks
  (a red outline) so you can step out of reach.
- **Enemy AI**: a state machine (idle/wander, chase, wind-up, return-home)
  with a leash. Enemies that lose interest walk home and heal.
- **Character progression**: two classes, XP and levels with per-class stat
  growth, and a full heal on level-up.
- **Inventory and equipment**: 16 stacking slots, weapons and armor with stat
  bonuses (including trade-offs such as heavy armor slowing you down),
  potions, and loot drops.
- **Branching dialogue**: NPCs with choices, item rewards and story flags.
  One-time rewards can't be claimed twice.
- **Save/load**: versioned JSON saves, written atomically, checked on load.
  Defeated enemies stay defeated.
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
| Pause menu (save, load, quit) | `Esc` |
| Quick save / quick load | `F5` / `F9` |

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
│   │   ├── combat.py         #   hit detection, kills, XP, loot
│   │   ├── ai.py             #   enemy state machine
│   │   ├── movement.py       #   tile collision with wall sliding
│   │   ├── inventory.py      #   Inventory (stacking) and Equipment
│   │   ├── item_use.py       #   use / equip / unequip
│   │   ├── dialogue.py       #   DialogueSession
│   │   └── save_load.py      #   versioned, atomic saves
│   ├── world/
│   │   ├── tilemap.py        #   map grid and collision queries
│   │   └── world.py          #   the simulation: World.update(dt, InputState)
│   └── ui/                   # the ONLY package that imports pygame
│       ├── app.py            #   window and main loop
│       ├── scene.py          #   Scene base class and SceneManager stack
│       ├── navigation.py     #   switching between screens
│       ├── renderer.py       #   draws the world with shapes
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
- **Errors are typed and caught at the edges.** Expected failures raise a
  `GameError` subclass. Bad content fails at startup with
  `enemies.json.slime: missing required field 'xp_reward'`. A bad save raises
  `SaveError`, which the UI reports instead of crashing. Failed inventory
  operations leave state unchanged.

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
- **New enemy**: add it to `enemies.json` (stats, AI radii, `knockback_resist`,
  `loot` table), then place it in `maps.json` with `{"id": "...", "at": [col, row]}`.
- **New NPC**: add it to `npcs.json`, pointing at a dialogue tree in
  `dialogue.json`. Choices can use `next`, `give_item`, `set_flag` and
  `hide_if_flag`.
- **Map edits**: maps are rows of tile symbols defined in `tiles.json`. The
  loader rejects rows of different lengths, unknown symbols, and anything
  placed on a solid tile or outside the map.

## Development

```bash
pytest                    # 140 tests: logic, data validation, save/load, headless UI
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
- A shop for spending gold (selling slime gel, pelts and bone shards)
- Quest tracking built on story flags
- Sprite art and sound behind the existing renderer interface
