"""Persistent save-game manager for CatHunter."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

from cathunter.levels import NUM_LEVELS


@dataclass
class SaveData:
    level_index: int = 0
    collected_fish_ids: list[str] = field(default_factory=list)
    run_time: float = 0.0
    deaths: int = 0
    rats_hunted: int = 0


def default_save_path() -> Path:
    return Path.home() / ".config" / "cathunter" / "save.json"


class SaveManager:
    """Loads, writes, and deletes the player's persistent run save."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path if path is not None else default_save_path()

    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> SaveData | None:
        if not self.path.exists():
            return None
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

        if not isinstance(raw, dict):
            return None

        lvl = raw.get("level_index", 0)
        if not isinstance(lvl, int):
            lvl = 0
        lvl = max(0, min(NUM_LEVELS - 1, lvl))

        fish = raw.get("collected_fish_ids", [])
        if not isinstance(fish, list):
            fish = []
        fish_clean = [str(f) for f in fish]

        run_time = raw.get("run_time", 0.0)
        run_time = float(run_time) if isinstance(run_time, (int, float)) else 0.0

        deaths = raw.get("deaths", 0)
        deaths = int(deaths) if isinstance(deaths, int) and deaths >= 0 else 0

        rats = raw.get("rats_hunted", 0)
        rats = int(rats) if isinstance(rats, int) and rats >= 0 else 0

        return SaveData(
            level_index=lvl,
            collected_fish_ids=fish_clean,
            run_time=max(0.0, run_time),
            deaths=deaths,
            rats_hunted=rats,
        )

    def save(self, data: SaveData) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "level_index": max(0, min(NUM_LEVELS - 1, data.level_index)),
                "collected_fish_ids": sorted(set(data.collected_fish_ids)),
                "run_time": round(max(0.0, data.run_time), 2),
                "deaths": max(0, data.deaths),
                "rats_hunted": max(0, data.rats_hunted),
            }
            self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            pass

    def delete(self) -> bool:
        try:
            if self.path.exists():
                self.path.unlink()
                return True
        except OSError:
            pass
        return False
