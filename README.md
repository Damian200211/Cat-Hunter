# CatHunter

**The Journey to the Top** — a Celeste-inspired 2D side-scrolling platformer built in Python with `pygame-ce`. Control an agile black-and-white cat climbing 15 progressively harder levels from the underground sewers up into outer space while hunting mutated rats.

## Highlights

- **Celeste-Inspired Platforming**:
  - Crisp ground/air movement, variable jump height, apex hang-time, coyote time, jump/dash input buffering, and corner correction
  - **8-directional air dash** with directional animations, ghost afterimages, hitstop, and wavedash/superjump support
  - **Wall slide, wall jump, and stamina-limited wall climb** with alternating climb animations
  - **Dash Crystals**, **Crumble Blocks**, **Moving Platforms**, **Balloon Jump Pads**, **Celeste-style Bounce Orbs**, **Cat Food Bowl Checkpoints**, and **15 Golden Fish Treats**
- **15 Elevation-Tiered Levels Across 5 Biomes**:
  1. **Underground Sewers (Levels 1–3)**: Mossy drains, acid cisterns, and brick shafts (*Sewer Stalker*, *Acid Spitter*, *Spiked Hulk*)
  2. **Neon Rooftops (Levels 4–6)**: Rain-slick alleys, rooftop catwalks, and the Clocktower Spire (*Winged Bat-Rats*)
  3. **High Steel Towers (Levels 7–10)**: Riveted girders, high-voltage beams, cranes, Balloons, and the **Mutant Rat King** boss (*Bio-Static Blink Rats*)
  4. **Sky & Clouds (Levels 11–14)**: Sculpted cloud platforms, thunderheads, Balloons, and Celeste Bounce Orbs (*Storm-Cloud Puff Rats*)
  5. **Outer Space (Level 15)**: Lunar orbital station with stars, ringed planet, Earth below, and the **Cosmic Rat Overlord** boss (*Astro-Rats*)
- **Save System & Custom Keybinds**:
  - Auto-saves progress to `~/.config/cathunter/save.json` (`Continue`, `New Game`, and `Delete Save` on the main menu)
  - Main menu background and platform dynamically match the biome of your saved stage
  - In-game **Settings** menu to rebind all controls and toggle SFX (`~/.config/cathunter/settings.json`)
- **Zero External Assets**: All pixel-art sprites, biome backgrounds, and retro chiptune sound effects are generated procedurally in code.

## Default Controls

All controls can be customized in **Settings (Keybinds)** from the Main Menu or Pause Menu (`S`).

| Action | Default Keys |
| --- | --- |
| Move / Aim Dash | `Arrow Keys` or `WASD` |
| Jump / Wall Jump | `Space` or `Z` |
| 8-Dir Air Dash | `X` or `J` |
| Grab & Climb Walls | `Left Shift` or `K` |
| Restart Stage | `R` |
| Mute SFX | `M` |
| Pause | `Esc` or `P` |

## Getting Started

Requires Python `>=3.13` and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone <your-repo-url>
cd cathunter
uv sync
uv run cathunter
```

Or run the module directly:

```bash
uv run python -m cathunter
```

## Project Structure

```text
src/cathunter/
├── __init__.py      # Package entrypoint
├── __main__.py      # `python -m cathunter` runner
├── constants.py     # Physics tuning and biome/entity color palettes
├── entities.py      # Player physics, MutatedRat AI/routes, and interactive objects
├── game.py          # Game controller, state machine, simulation loop, and menus
├── levels.py        # 15 ASCII-defined levels and patrol-route computation
├── renderer.py      # Biome backgrounds, terrain tiles, HUD, and transitions
├── savegame.py      # Persistent JSON run save/load/delete manager
├── settings.py      # Persistent keybind and audio settings manager
├── sound.py         # Procedural chiptune/retro SFX synthesizer
└── sprites.py       # Pixel-art cat, mutated rats, food bowls, beds, and orbs
tests/
└── test_mechanics.py
```

## Running Tests

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
