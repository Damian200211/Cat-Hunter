"""Persistent keybind and audio settings for CatHunter."""

from __future__ import annotations

import json
from pathlib import Path
import pygame

from cathunter.storage import read_text, write_text


ACTION_LABELS: list[tuple[str, str]] = [
    ("move_left", "Move Left"),
    ("move_right", "Move Right"),
    ("aim_up", "Aim Up"),
    ("aim_down", "Aim Down"),
    ("jump", "Jump / Wall Jump"),
    ("dash", "8-Dir Dash"),
    ("grab", "Grab / Climb Wall"),
    ("attack", "Bite Attack"),
    ("restart", "Restart Stage"),
    ("pause", "Pause"),
]

DEFAULT_KEYBINDS: dict[str, list[int]] = {
    "move_left": [pygame.K_LEFT, pygame.K_a],
    "move_right": [pygame.K_RIGHT, pygame.K_d],
    "aim_up": [pygame.K_UP, pygame.K_w],
    "aim_down": [pygame.K_DOWN, pygame.K_s],
    "jump": [pygame.K_SPACE, pygame.K_z],
    "dash": [pygame.K_x, pygame.K_j],
    "grab": [pygame.K_LSHIFT, pygame.K_k],
    "attack": [pygame.K_c, pygame.K_l],
    "restart": [pygame.K_r],
    "pause": [pygame.K_ESCAPE, pygame.K_p],
}

_NICE_KEY_NAMES = {
    pygame.K_LEFT: "LEFT",
    pygame.K_RIGHT: "RIGHT",
    pygame.K_UP: "UP",
    pygame.K_DOWN: "DOWN",
    pygame.K_SPACE: "SPACE",
    pygame.K_LSHIFT: "L-SHIFT",
    pygame.K_RSHIFT: "R-SHIFT",
    pygame.K_LCTRL: "L-CTRL",
    pygame.K_RCTRL: "R-CTRL",
    pygame.K_LALT: "L-ALT",
    pygame.K_RALT: "R-ALT",
    pygame.K_RETURN: "ENTER",
    pygame.K_ESCAPE: "ESC",
    pygame.K_TAB: "TAB",
    pygame.K_BACKSPACE: "BKSP",
}


def format_key_name(key: int) -> str:
    if key in _NICE_KEY_NAMES:
        return _NICE_KEY_NAMES[key]
    return pygame.key.name(key).upper()


def default_settings_path() -> Path:
    return Path.home() / ".config" / "cathunter" / "settings.json"


class SettingsManager:
    """Manages customizable keybinds, touch overlay mode, and audio mute state."""

    STORAGE_KEY = "cathunter_settings_v1"

    def __init__(self, path: Path | None = None) -> None:
        self._explicit_path = path is not None
        self.path = path if path is not None else default_settings_path()
        self.keybinds: dict[str, list[int]] = {k: list(v) for k, v in DEFAULT_KEYBINDS.items()}
        self.muted: bool = False
        self.touch_mode: str = "auto"  # "auto" | "on" | "off"
        self.screen_shake: str = "full"  # "full" | "reduced" | "off"
        self.assist_mode: bool = False
        self.load()

    def load(self) -> None:
        text = read_text(self.STORAGE_KEY, self.path, force_file=self._explicit_path)
        if text is None:
            return
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return

        if isinstance(data.get("muted"), bool):
            self.muted = data["muted"]
        if data.get("touch_mode") in ("auto", "on", "off"):
            self.touch_mode = data["touch_mode"]
        if data.get("screen_shake") in ("full", "reduced", "off"):
            self.screen_shake = data["screen_shake"]
        if isinstance(data.get("assist_mode"), bool):
            self.assist_mode = data["assist_mode"]

        raw_binds = data.get("keybinds")
        if isinstance(raw_binds, dict):
            for action, _ in ACTION_LABELS:
                keys = raw_binds.get(action)
                if isinstance(keys, list):
                    valid = [int(k) for k in keys if isinstance(k, int) and k > 0]
                    if valid:
                        self.keybinds[action] = valid[:2]

    def save(self) -> None:
        payload = {
            "muted": self.muted,
            "touch_mode": self.touch_mode,
            "screen_shake": self.screen_shake,
            "assist_mode": self.assist_mode,
            "keybinds": self.keybinds,
        }
        write_text(self.STORAGE_KEY, self.path, json.dumps(payload, indent=2), force_file=self._explicit_path)

    def cycle_screen_shake(self) -> str:
        order = ("full", "reduced", "off")
        self.screen_shake = order[(order.index(self.screen_shake) + 1) % len(order)]
        self.save()
        return self.screen_shake

    def toggle_assist_mode(self) -> bool:
        self.assist_mode = not self.assist_mode
        self.save()
        return self.assist_mode

    def cycle_touch_mode(self) -> str:
        order = ("auto", "on", "off")
        nxt = order[(order.index(self.touch_mode) + 1) % len(order)]
        self.touch_mode = nxt
        self.save()
        return nxt

    def reset_defaults(self) -> None:
        self.keybinds = {k: list(v) for k, v in DEFAULT_KEYBINDS.items()}
        self.save()

    def rebind(self, action: str, new_key: int) -> None:
        """Bind `action` to `new_key`, removing `new_key` from conflicting actions."""
        if action not in self.keybinds:
            return
        for other_action, keys in self.keybinds.items():
            if other_action == action:
                continue
            if new_key in keys:
                remaining = [k for k in keys if k != new_key]
                # Keep another action from becoming completely unbound if possible
                if remaining:
                    self.keybinds[other_action] = remaining
                else:
                    # Swap old primary key of `action` into `other_action`
                    old_keys = self.keybinds[action]
                    if old_keys:
                        self.keybinds[other_action] = [old_keys[0]]
        self.keybinds[action] = [new_key]
        self.save()

    def is_pressed(self, keys_state: pygame.key.ScancodeWrapper, action: str) -> bool:
        return any(bool(keys_state[k]) for k in self.keybinds.get(action, ()))

    def matches_event_key(self, event_key: int, action: str) -> bool:
        return event_key in self.keybinds.get(action, ())

    def format_binding(self, action: str) -> str:
        keys = self.keybinds.get(action, [])
        if not keys:
            return "UNBOUND"
        return " / ".join(format_key_name(k) for k in keys)
