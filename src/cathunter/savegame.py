"""Persistent save-game manager for CatHunter (desktop JSON + browser localStorage)."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

from cathunter.levels import NUM_LEVELS
from cathunter.storage import delete_entry, is_web_runtime, read_text, write_text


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

    STORAGE_KEY = "cathunter_save_v1"

    def __init__(self, path: Path | None = None) -> None:
        self._explicit_path = path is not None
        self.path = path if path is not None else default_save_path()

    def exists(self) -> bool:
        if not self._explicit_path and is_web_runtime():
            return read_text(self.STORAGE_KEY, self.path, force_file=False) is not None
        return self.path.exists()

    def load(self) -> SaveData | None:
        text = read_text(self.STORAGE_KEY, self.path, force_file=self._explicit_path)
        if text is None:
            return None
        try:
            raw = json.loads(text)
        except json.JSONDecodeError:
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
        payload = {
            "level_index": max(0, min(NUM_LEVELS - 1, data.level_index)),
            "collected_fish_ids": sorted(set(data.collected_fish_ids)),
            "run_time": round(max(0.0, data.run_time), 2),
            "deaths": max(0, data.deaths),
            "rats_hunted": max(0, data.rats_hunted),
        }
        write_text(self.STORAGE_KEY, self.path, json.dumps(payload, indent=2), force_file=self._explicit_path)

    def delete(self) -> bool:
        return delete_entry(self.STORAGE_KEY, self.path, force_file=self._explicit_path)
