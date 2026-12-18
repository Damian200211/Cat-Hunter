# /// script
# dependencies = ["pygame-ce"]
# ///
"""WebAssembly (Pygbag) and standalone root entrypoint for CatHunter."""

import asyncio
import sys
from pathlib import Path

import pygame

try:
    from cathunter.game import Game
except ModuleNotFoundError:
    _src_dir = Path(__file__).resolve().parent / "src"
    if _src_dir.is_dir() and str(_src_dir) not in sys.path:
        sys.path.insert(0, str(_src_dir))
    from cathunter.game import Game


async def main() -> None:
    """Launch CatHunter inside an async loop compatible with desktop and browser runtimes."""
    print("CH: initializing game")
    game = Game(headless=False)
    print("CH: entering main loop")
    await game.run_async()


if __name__ == "__main__":
    asyncio.run(main())
