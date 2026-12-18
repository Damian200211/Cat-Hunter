"""WebAssembly (Pygbag) and standalone root entrypoint for CatHunter."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent / "src"
if _SRC_DIR.is_dir():
    src_str = str(_SRC_DIR)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)

from cathunter.game import Game  # noqa: E402


async def main() -> None:
    """Launch CatHunter inside an async loop compatible with desktop and browser runtimes."""
    game = Game(headless=False)
    await game.run_async()


if __name__ == "__main__":
    asyncio.run(main())
