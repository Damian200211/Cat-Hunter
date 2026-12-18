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
    unlocked_level: int = 0
    cleared_levels: list[int] = field(default_factory=list)
    best_times: dict[str, float] = field(default_factory=dict)
    selected_skin: str = "tuxedo"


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

        unlocked = raw.get("unlocked_level", lvl)
        unlocked = max(lvl, min(NUM_LEVELS - 1, int(unlocked))) if isinstance(unlocked, int) else lvl

        cleared = [
            int(c) for c in raw.get("cleared_levels", [])
            if isinstance(c, int) and 0 <= c < NUM_LEVELS
        ] if isinstance(raw.get("cleared_levels"), list) else []

        best_times: dict[str, float] = {}
        if isinstance(raw.get("best_times"), dict):
            for k, v in raw["best_times"].items():
                if isinstance(v, (int, float)) and v > 0:
                    best_times[str(k)] = float(v)

        skin = raw.get("selected_skin", "tuxedo")
        if not isinstance(skin, str):
            skin = "tuxedo"

        return SaveData(
            level_index=lvl,
            collected_fish_ids=fish_clean,
            run_time=max(0.0, run_time),
            deaths=deaths,
            rats_hunted=rats,
            unlocked_level=unlocked,
            cleared_levels=sorted(set(cleared)),
            best_times=best_times,
            selected_skin=skin,
        )

    def save(self, data: SaveData) -> None:
        payload = {
            "level_index": max(0, min(NUM_LEVELS - 1, data.level_index)),
            "collected_fish_ids": sorted(set(data.collected_fish_ids)),
            "run_time": round(max(0.0, data.run_time), 2),
            "deaths": max(0, data.deaths),
            "rats_hunted": max(0, data.rats_hunted),
            "unlocked_level": max(0, min(NUM_LEVELS - 1, max(data.level_index, data.unlocked_level))),
            "cleared_levels": sorted(set(c for c in data.cleared_levels if 0 <= c < NUM_LEVELS)),
            "best_times": {k: round(float(v), 2) for k, v in data.best_times.items()},
            "selected_skin": data.selected_skin,
        }
        write_text(self.STORAGE_KEY, self.path, json.dumps(payload, indent=2), force_file=self._explicit_path)

    def delete(self) -> bool:
        return delete_entry(self.STORAGE_KEY, self.path, force_file=self._explicit_path)
