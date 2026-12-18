"""Procedural retro sound effects for CatHunter (no external audio assets required)."""

from __future__ import annotations

import array
import math
import sys
import pygame


SOUND_SPECS: dict[str, tuple[float, float, float, str, float]] = {
    "step": (0.035, 165.0, 95.0, "noise", 0.07),
    "land": (0.065, 145.0, 58.0, "triangle", 0.14),
    "jump": (0.11, 240.0, 520.0, "square", 0.16),
    "walljump": (0.12, 310.0, 620.0, "square", 0.17),
    "dash": (0.15, 580.0, 140.0, "noise", 0.22),
    "bite": (0.095, 440.0, 140.0, "square", 0.20),
    "crystal": (0.18, 520.0, 1040.0, "triangle", 0.22),
    "rat_hit": (0.14, 290.0, 90.0, "noise", 0.24),
    "hurt": (0.24, 220.0, 75.0, "square", 0.25),
    "fish": (0.25, 587.0, 1174.0, "triangle", 0.24),
    "checkpoint": (0.22, 440.0, 880.0, "triangle", 0.20),
    "spit": (0.10, 380.0, 190.0, "square", 0.12),
    "win": (0.45, 440.0, 1320.0, "triangle", 0.26),
    "bounce": (0.16, 260.0, 780.0, "triangle", 0.22),
    "orb_bounce": (0.18, 340.0, 960.0, "square", 0.16),
    "crumble": (0.14, 150.0, 65.0, "noise", 0.16),
    "switch": (0.16, 330.0, 660.0, "square", 0.19),
    "break": (0.18, 220.0, 55.0, "noise", 0.24),
    "gravity": (0.24, 190.0, 520.0, "triangle", 0.18),
    "train_warn": (0.18, 440.0, 440.0, "square", 0.11),
    "boss_warn": (0.22, 165.0, 110.0, "square", 0.20),
}

# Act-themed procedural loops: (step_hz_tuple, wave, step_dur, vol)
_ACT_MUSIC_PATTERNS: dict[int, tuple[tuple[float, ...], str, float, float]] = {
    1: ((110.0, 130.8, 146.8, 130.8, 98.0, 110.0, 130.8, 110.0), "triangle", 0.36, 0.085),
    2: ((130.8, 155.6, 174.6, 196.0, 155.6, 130.8, 146.8, 196.0), "square", 0.26, 0.065),
    3: ((220.0, 261.6, 329.6, 293.7, 261.6, 293.7, 392.0, 329.6), "triangle", 0.24, 0.075),
    4: ((196.0, 246.9, 293.7, 392.0, 293.7, 329.6, 392.0, 493.9), "square", 0.21, 0.060),
    5: ((146.8, 220.0, 261.6, 329.6, 349.2, 329.6, 261.6, 220.0), "triangle", 0.28, 0.085),
}


class SoundManager:
    """Synthesizes and plays lightweight chiptune SFX and Act-evolving music."""

    def __init__(self, enabled: bool = True) -> None:
        self._allow_audio = enabled
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.act_tracks: dict[int, pygame.mixer.Sound] = {}
        self.current_act: int = 0
        self._music_channel: pygame.mixer.Channel | None = None
        self._web_window = None
        if enabled and sys.platform != "emscripten":
            self.ensure_initialized()

    def ensure_initialized(self) -> None:
        """Initialize desktop pygame.mixer or browser WebAudio safely after user gesture."""
        if not self._allow_audio:
            return
        if sys.platform == "emscripten":
            try:
                import platform

                win = getattr(platform, "window", None)
                if win is not None:
                    self._web_window = win
                    if hasattr(win, "chUnlockAudio"):
                        win.chUnlockAudio()
                    if hasattr(win, "chPlaySfx"):
                        self.enabled = True
                    if self.current_act > 0 and hasattr(win, "chSetActMusic"):
                        win.chSetActMusic(self.current_act, self.muted)
            except Exception:
                pass
        if self.sounds:
            return
        try:
            if not pygame.mixer.get_init():
                if sys.platform == "emscripten":
                    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
                else:
                    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_sounds()
            if sys.platform != "emscripten":
                self._music_channel = pygame.mixer.Channel(7)
                if self.current_act > 0 and not self.muted:
                    self.set_act(self.current_act, force=True)
        except pygame.error:
            if self._web_window is None:
                self.enabled = False

    def _synth(
        self,
        duration: float,
        freq_start: float,
        freq_end: float,
        wave: str = "square",
        volume: float = 0.22,
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = max(1, int(sample_rate * duration))
        buf = array.array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / n_samples
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            if wave == "square":
                val = 1.0 if math.sin(phase) >= 0.0 else -1.0
            elif wave == "triangle":
                val = 2.0 / math.pi * math.asin(math.sin(phase))
            elif wave == "noise":
                # Deterministic pseudo-noise using high-freq sine hash
                val = math.sin(i * 12.9898 + phase * 0.5) * 43758.5453
                val = (val - math.floor(val)) * 2.0 - 1.0
            else:
                val = math.sin(phase)

            env = (1.0 - t) ** 1.35
            sample = int(max(-1.0, min(1.0, val * env * volume)) * 32767)
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _synth_loop(self, notes: tuple[float, ...], wave: str, step_dur: float, volume: float) -> pygame.mixer.Sound:
        sample_rate = 22050
        buf = array.array("h")
        step_samples = max(1, int(sample_rate * step_dur))
        phase = 0.0
        for freq in notes:
            for i in range(step_samples):
                t = i / step_samples
                phase += 2.0 * math.pi * freq / sample_rate
                if wave == "square":
                    val = 1.0 if math.sin(phase) >= 0.0 else -1.0
                else:
                    val = 2.0 / math.pi * math.asin(math.sin(phase))
                env = min(1.0, t * 10.0) * ((1.0 - t) ** 0.55)
                buf.append(int(max(-1.0, min(1.0, val * env * volume)) * 32767))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _build_sounds(self) -> None:
        self.sounds = {name: self._synth(*spec) for name, spec in SOUND_SPECS.items()}
        if sys.platform != "emscripten":
            self.act_tracks = {
                act: self._synth_loop(*pat) for act, pat in _ACT_MUSIC_PATTERNS.items()
            }

    def set_act(self, act: int, force: bool = False) -> None:
        """Switch procedural background music mood for Act 1..5."""
        act = max(1, min(5, int(act)))
        if act == self.current_act and not force:
            return
        self.current_act = act
        if not self.enabled:
            return
        if self._web_window is not None and hasattr(self._web_window, "chSetActMusic"):
            try:
                self._web_window.chSetActMusic(act, self.muted)
                return
            except Exception:
                pass
        if self._music_channel is not None:
            if self.muted:
                self._music_channel.stop()
            else:
                track = self.act_tracks.get(act)
                if track is not None:
                    self._music_channel.play(track, loops=-1)

    def sync_muted(self, muted: bool) -> None:
        self.muted = muted
        if self._web_window is not None and hasattr(self._web_window, "chSetActMusic"):
            try:
                if self.current_act > 0:
                    self._web_window.chSetActMusic(self.current_act, muted)
            except Exception:
                pass
        if self._music_channel is not None:
            if muted:
                self._music_channel.stop()
            elif self.current_act > 0:
                self.set_act(self.current_act, force=True)

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        if self._web_window is not None and hasattr(self._web_window, "chPlaySfx"):
            spec = SOUND_SPECS.get(name)
            if spec is not None:
                try:
                    if self._web_window.chPlaySfx(*spec):
                        return
                except Exception:
                    pass
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()
