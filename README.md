# CatHunter

**The Journey to the Top** — a precision 2D side-scrolling action-platformer built from scratch in Python with `pygame-ce`, featuring custom physics, procedural pixel-art rendering, synthesized retro audio, and a 15-stage vertical ascent from underground sewers into outer space.

![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)
![pygame-ce](https://img.shields.io/badge/Engine-pygame--ce%202.5.8-2E8B57)
![Tests](https://img.shields.io/badge/Tests-61%20Passing-brightgreen)
![Web](https://img.shields.io/badge/Play-Browser%20%26%20Mobile-FF6B9D)
![License](https://img.shields.io/badge/License-MIT-blue)

**[Play Live in Browser](https://damian200211.github.io/Cat-Hunter/)** · **[Level Design Notes](docs/level-design.md)** · **[Source](src/cathunter/)**

![CatHunter Gameplay Demo](assets/demo.gif)

---

## Story

Deep beneath the city streets, a toxic bio-leak has mutated the underground rat population into an aggressive, evolving swarm. No longer confined to the drains, the mutant rats have begun scaling the city—overtaking fire escapes, construction cranes, storm clouds, and even an orbital lunar citadel.

You play as a sharp-eyed black-and-white cat on a relentless climb to the top. Armed with lightning-fast 8-directional dashes, razor-sharp wall-climbing agility, and an instinct for golden fish treats, you must fight your way out of the sewers, cross rain-slick neon rooftops, leap across high-altitude cloud banks, and defeat six escalating bosses—from the **Sewer Brute** to the 3-phase **Rat Emperor**—to end the outbreak for good.

---

## Key Gameplay Features

- **Responsive Precision Platforming**:
  - Tuned horizontal acceleration/friction, variable jump height, apex hang-time, coyote time, jump/dash input buffering, and corner-nudging collision correction.
  - **8-Directional Air Dash** with directional animations (horizontal, vertical, diagonal), ghost afterimages, hitstop frames, and wavedash momentum transfers.
  - **Wall Slide, Wall Jump & Stamina-Managed Climbing** with animated paw-scramble and landing crouch poses.
  - **Expressive Character & Enemy Animations**: Multi-frame cat sprites (standing idle, stand-to-sit transition, sitting, walk, head-low prowl, airborne-suspension sprint, jump/apex/fall, cushioned landing, wall slide/climb, bite, and slam) alongside outlined quadruped mutant rats with idle/walk/attack/hurt/6-frame death collapse states.
  - **Interactive Traversal & World Elements**: Mid-air Dash Crystals, Crumble Blocks, Moving Platforms (`crate`, `train`, `debris`, `hive`), Balloon Jump Pads, Energy Bounce Orbs, Breakable Cracked Walls (`X`), Knockable Props (cans, crates, pots, mutagen barrels), Valves/Levers/Consoles (`SwitchGate`), `GravityField` zones, Cat Food Bowl Checkpoints, and 15 Golden Fish Treats.
- **Golden fish** require a bite and a landing. Face the fish and press C or L (or tap Bite) as you reach it. In the air, release Down first to avoid a slam. Finish on a stable surface to keep the catch.
- **Narration** comes from the fellow who put the ledges there. He has a few regrets. He tells stories as you climb, notices big drops and lost fish, and remembers how many tries it took to reach the next checkpoint. He offers at most one unprompted observation per three-stage act. Reactions have a separate 40-second quiet period after any line. The music dips as he speaks, and the subtitles follow his delivery. The final hatch opens a short ending after the Rat Emperor fight. Tap or press Space or Enter to skip to the results.
- **15 Handcrafted Stages Across 5 Elevation Biomes**:
  - **Levels 1–3 · Sewers** teach jumping, dashing, airborne fish catches, valves, and wall kicks before the Sewer Brute.
  - **Levels 4–6 · Industrial Underground** introduce trains, conveyors, chemical vats, shutdown levers, and fan shafts leading to the Mechanized Rat.
  - **Levels 7–9 · Above the City** take the cat from balloon jumps and cat-vents on neon roofs into containment labs and Experiment R-09.
  - **Levels 10–12 · Launch Facility** connect the Gantry Defender, the windy launch tower, and the Flight Commander in low gravity.
  - **Levels 13–15 · Orbit** lead through a low-gravity docking station and the Cosmic Hive to the 3-phase Rat Emperor.
- **Original Soundtrack & Distinct Foley**: Each of the 15 stages has a quiet looping score. Each of the six bosses has a separate encounter theme. Reaching a checkpoint after a defeat or clearing the fight restores the stage music. Run `python scripts/soundtrack.py` to render the stage music and first five encounters, or `python scripts/score.py` to include the title music and 27 sound effects. Both scripts leave the Rat Emperor recording (`theme7.mp3`) untouched. Rendering requires NumPy and FFmpeg.
- **World-Anchored Tips & Ascent Sequences**: In-game tips stay locked to their world positions and scroll naturally off-screen instead of sticking to the camera. Between stages, ascent transitions showcase wall kicks, shifting scenery, and elevation readouts (skip with Space, Enter, or tap).
- **Predetermined Enemy Patrol & AI**: Ground and winged enemies follow safe, platform-computed patrol bounds (`patrol_min_x` / `patrol_max_x`) so they dynamically chase, telegraph, or charge without walking off ledges into gaps or hazards.
- **Persistent Progression, Custom Controls & Mobile Exit UX**:
  - Auto-saves run state (current stage, collected fish treats, timer, deaths, and rats hunted) to `~/.config/cathunter/save.json`, supporting **Continue**, **New Game**, and **Delete Save**.
  - The rooftop title scene shows your selected cat skin, a changing skyline palette for each act, and your saved stage and fish count.
  - Full in-game **Settings** and **Stage Select** menus with keybind rebinding, conflict resolution, assist mode, screen-shake toggle, **prominent top-right `< BACK` buttons**, and **tap-outside-to-exit** for touch devices (`~/.config/cathunter/settings.json`).

---

## Engineering & Architecture

Designed with clean separation of concerns, zero external asset dependencies, and automated headless verification:

- **Decoupled Simulation & Rendering**: `Game` ([game.py](src/cathunter/game.py)) orchestrates an async-capable state machine, fixed-timestep simulation, combat, and keyboard + multi-touch input, while [renderer.py](src/cathunter/renderer.py) handles multi-layer biome parallax, tile styling, weather effects, boss HUD bars, and ascent transitions.
- **Desktop & Browser Cross-Platform**: Runs natively via SDL2 or compiles to WebAssembly via Pygbag ([main.py](main.py)), automatically switching persistence between local JSON files and browser `localStorage` ([storage.py](src/cathunter/storage.py)) and rendering virtual multi-touch controls ([touch.py](src/cathunter/touch.py)) on mobile browsers.
- **Data-Driven Entities & Physics**: [entities.py](src/cathunter/entities.py) implements axis-separated AABB collision, corner correction, coyote/buffer timers, and table-driven enemy specifications (`RAT_SPECS`).
- **Performance-Optimized Rendering**: [renderer.py](src/cathunter/renderer.py) caches static per-stage tile layers (`#`, `-`, `^` and moving-platform tracks), sky gradients, scrolling sewer brickwork, Earth horizon strips, and composited outlined text surfaces, while [sprites.py](src/cathunter/sprites.py) caches compiled ASCII pixel grids (`_PIXEL_ROW_CACHE`). In a 300-frame headless benchmark across 5 stages, total frame time dropped from `0.694s` to `0.382s` (**1.82× faster**, cutting `pygame.draw.rect` calls by 78%).
- **Procedural Assets & Audio**: [sprites.py](src/cathunter/sprites.py) renders pixel-art character animations and props onto `480×270` virtual surfaces scaled cleanly to the window, and [score.py](scripts/score.py) renders layered synthesizers, percussion, and sound effects to the bundled audio files.
- **Automated Verification**: [test_mechanics.py](tests/test_mechanics.py) validates physics, combat, persistence, interactive objects, mobile menu navigation, and graph reachability across all 15 maps. [test_level_routes.py](tests/test_level_routes.py) replays movement inputs across all 15 stages, checks fish collection and safe landings, rides each elevator through both turnarounds, and checks every moving-platform track. [test_presentation.py](tests/test_presentation.py) verifies animation poses, audio recordings, title-screen music switching, and boss-engaged music triggers. See the [level design notes](docs/level-design.md) for the campaign audit and testing limits.

### Project Structure

```text
Cat-Hunter/
├── .github/workflows/  # Automated WebAssembly (GitHub Pages) deployment
├── assets/             # README demo GIF and social demo video
├── docs/               # Campaign design and playtest notes (level-design.md)
├── main.py             # Async WebAssembly (Pygbag) and standalone root entrypoint
├── pyproject.toml      # Project metadata, dependencies, and CLI entrypoint
├── scripts/            # Asset/audio synthesis (score.py, soundtrack.py, loader_art.py)
│                       # and WebAssembly HTML/WebAudio post-processor (polish_web_html.py)
├── src/cathunter/
│   ├── __init__.py     # Package entrypoint
│   ├── __main__.py     # `python -m cathunter` runner
│   ├── constants.py    # Physics tuning constants and biome color palettes
│   ├── ending.py       # Orbital observation deck finale
│   ├── entities.py     # Player physics, MutatedRat AI/routes, and interactive objects
│   ├── game.py         # State machine, simulation loop, menus, and input handling
│   ├── levels.py       # 15 handcrafted ASCII levels and safe patrol-route computation
│   ├── narration.py    # Voice timing, line selection, and subtitles
│   ├── renderer.py     # Cached biome parallax, terrain tiles, HUD, and ascent transitions
│   ├── savegame.py     # Persistent run save/load/delete manager
│   ├── settings.py     # Persistent keybind, assist, and audio settings manager
│   ├── sound.py        # Per-stage, per-boss, and SFX audio router
│   ├── sprites.py      # Cached procedural pixel-art cat, rats, props, and orbs
│   ├── storage.py      # Cross-platform persistence (JSON file / browser localStorage)
│   ├── title.py        # Animated rooftop title scene and pixel lettering
│   └── touch.py        # Multi-touch virtual D-pad, action buttons, and tap controls
└── tests/              # 61 headless tests: mechanics, routes, audio, and presentation
```

---

## Play in Browser (Desktop & Mobile)

CatHunter compiles to **WebAssembly** via Pygbag and deploys automatically via GitHub Pages:

- **Live Web Link**: [https://damian200211.github.io/Cat-Hunter/](https://damian200211.github.io/Cat-Hunter/) *(published automatically on push to `master` via [.github/workflows/deploy.yml](.github/workflows/deploy.yml))*
- **Desktop Browsers**: Use keyboard controls directly in the browser window (`Arrow Keys`/`WASD`, `Space`/`Z`, `X`/`J`, `C`/`L`, `Shift`/`K`).
- **Phone & Tablet Browsers**: Tap anywhere to reveal the **multi-touch virtual D-pad** and **Jump / Dash / Bite / Climb** buttons, plus on-screen **Pause** (`||`), **Restart** (`R`), and **`< BACK`** buttons in **Settings** and **Stage Select** (you can also tap outside either panel to close it). Force touch controls `ON`, `OFF`, or `AUTO` in **Settings → Touch Controls**.
- **Browser Saves**: Run progress and settings automatically persist in your browser's `localStorage`.

---

## Controls

All keyboard bindings and touch visibility can be configured in **Settings** from the Main Menu or Pause Menu (`S`).

| Action | Default Keys |
| --- | --- |
| Move / Aim Dash | `Arrow Keys` or `WASD` |
| Jump / Wall Jump | `Space` or `Z` |
| 8-Dir Air Dash | `X` or `J` |
| Bite Attack / Downward Slam (air) | `C` or `L` (`Down + C/L` in air) |
| Grab & Climb Walls | `Left Shift` or `K` |
| Restart Stage | `R` |
| Mute / Unmute SFX | `M` |
| Pause | `Esc` or `P` |

---

## Getting Started

Requires **Python 3.13+** and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Damian200211/Cat-Hunter.git
cd Cat-Hunter
uv sync
uv run cathunter
```

Or run the module directly:

```bash
uv run python -m cathunter
```

## Running Tests

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run python -m unittest discover -s tests -v
```

---

## License

MIT License — see [LICENSE](LICENSE).

## Narration credits

The narrator speaks the [original dialogue](src/cathunter/narration.py) in a synthetic British English voice. The recordings were generated offline with [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) using the [ONNX conversion](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) and a blend of the [voice presets](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) `bm_lewis`, `bm_george` and `bm_fable`.

Each line has its own pacing, emphasis and pauses. Only the finished MP3s ship with the game. Playback works offline.
