# CatHunter

A Celeste-inspired 2D side-scrolling platformer in Python (`pygame-ce`) where you play as an agile **black-and-white cat** hunting **mutated rats** across **15 progressively harder levels**—climbing from the **Underground Sewers** up through **Neon Rooftops**, **High Steel Towers**, **Sky & Clouds**, and finally **Outer Space**.

## Features

- **Celeste-Inspired Movement**:
  - Snappy ground/air acceleration, variable jump height, and apex hang-time
  - **Coyote time** and **jump/dash input buffering**
  - **8-directional air dash** (cyan collar indicates dash charge, with afterimages, hitstop, and wavedash/superjump support)
  - **Wall slide, wall jump, and stamina-based wall climb**
  - **Dash Crystals**, **Crumble Blocks**, **Moving Platforms**, **Cat Food Bowl Checkpoints**, and **15 Golden Fish Treats** (follow behind you until you land safely!)
  - **Animated Vertical-Climb Transitions** between every stage
- **15 Elevation-Tiered Levels & Mutated Rat Enemies**:
  - **Sewers (Levels 1–3)**: *Sewer Stalker*, *Acid Spitter*, and *Spiked Hulk* rats
  - **Neon Rooftops (Levels 4–6)**: Introduces swooping *Winged Bat-Rats*
  - **High Steel Towers (Levels 7–10)**: Introduces dashing *Bio-Static Blink Rats* and the **Mutant Rat King** boss
  - **Sky & Clouds (Levels 11–14)**: Introduces *Storm-Cloud Puff Rats* firing twin lightning sparks
  - **Outer Space (Level 15)**: *Cosmic Void-Suit Astro-Rats* (plasma spikes + zero-g plasma bolts) and the **Cosmic Rat Overlord** final boss
- **Procedural Pixel-Art & Chiptune SFX**: Zero external asset files required.

## Controls

| Action | Keys |
| --- | --- |
| Move / Aim Dash | `Arrow Keys` or `WASD` |
| Jump / Wall Jump | `Space`, `Z`, or `C` |
| 8-Dir Air Dash | `X`, `J`, or `Enter` |
| Grab & Climb Walls | `Left/Right Shift` or `K` |
| Restart Stage | `R` |
| Mute SFX | `M` |
| Pause | `Esc` or `P` |

## Running the Game

```bash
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
