"""Original score and sound cues, shared by the desktop and WebAudio players."""

from pathlib import Path
import sys

import pygame

AUDIO = Path(__file__).resolve().parent / "assets" / "audio"
TITLE_THEME = 0
BOSS_THEME = 6
FINAL_BOSS_THEME = 7
BOSS_THEMES: dict[str, int] = {
    "Sewer Brute": 6,
    "Mechanized Rat": 8,
    "Experiment R-09": 9,
    "Gantry Defender": 10,
    "Flight Commander": 11,
    "Rat Emperor": FINAL_BOSS_THEME,
}
# Keep the menu, boss tracks and first slot of each act at their original IDs.
STAGE_THEMES = (1, 12, 13, 2, 14, 15, 3, 16, 17, 4, 18, 19, 5, 20, 21)
MAX_THEME = max(STAGE_THEMES)


class SoundManager:
    def __init__(self, enabled: bool = True, muted: bool = False) -> None:
        self._allow_audio = enabled
        self.enabled = False
        self.muted = muted
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.current_act = TITLE_THEME
        self._web_window = None
        self._voice = None
        if enabled and sys.platform != "emscripten":
            self.ensure_initialized()

    def ensure_initialized(self) -> None:
        """Browsers require a user gesture before playback. Desktop streams one track."""
        if not self._allow_audio or self.enabled:
            return
        if sys.platform == "emscripten":
            import platform

            win = getattr(platform, "window", None)
            if win is not None and hasattr(win, "chPlaySfx"):
                self._web_window = win
                win.chUnlockAudio()
                self.enabled = True
                self.set_act(self.current_act, force=True)
                return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_reserved(1)
            self._voice = pygame.mixer.Channel(0)
            self.sounds = {p.stem: pygame.mixer.Sound(str(p)) for p in AUDIO.glob("*.wav")}
            self.enabled = True
            self.set_act(self.current_act, force=True)
        except pygame.error:
            self.enabled = False

    def set_stage(self, index: int) -> None:
        self.set_act(STAGE_THEMES[index])

    def set_act(self, act: int, force: bool = False) -> None:
        """Stream one score by its asset ID, including title and encounter music."""
        act = max(TITLE_THEME, min(MAX_THEME, int(act)))
        if act == self.current_act and not force:
            return
        self.current_act = act
        if not self.enabled:
            return
        if self._web_window is not None:
            if hasattr(self._web_window, "chSetActMusic"):
                self._web_window.chSetActMusic(act, self.muted)
        elif not self.muted:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.load(str(AUDIO / f"theme{act}.mp3"))
                pygame.mixer.music.play(loops=-1, fade_ms=350)
            except (OSError, pygame.error):
                # An unavailable music decoder should not disable gameplay cues.
                pygame.mixer.music.stop()

    def sync_muted(self, muted: bool) -> None:
        if self.muted == muted:
            return
        self.muted = muted
        if muted:
            self.stop_voice()
        if not self.enabled:
            return
        if muted and self._web_window is None:
            pygame.mixer.music.stop()
            pygame.mixer.stop()
        else:
            self.set_act(self.current_act, force=True)

    def speak(self, key: str) -> None:
        if self.muted or not self.enabled:
            return
        if self._web_window is not None:
            self._web_window.chNarrate(key)
        elif self._voice is not None:
            try:
                line = pygame.mixer.Sound(str(AUDIO / f"voice_{key}.mp3"))
                pygame.mixer.music.set_volume(.35)
                self._voice.play(line)
            except (pygame.error, OSError):
                # Subtitles remain available if a decoder is missing.
                self.stop_voice()

    def stop_voice(self) -> None:
        if self._web_window is not None:
            self._web_window.chNarrate("")
        elif self._voice is not None:
            self._voice.stop()
            pygame.mixer.music.set_volume(1.0)

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        if self._web_window is not None:
            self._web_window.chPlaySfx(name)
        elif name in self.sounds:
            self.sounds[name].play()
