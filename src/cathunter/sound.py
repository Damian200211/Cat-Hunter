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
}


class SoundManager:
    """Synthesizes and plays lightweight chiptune/retro sound effects."""

    def __init__(self, enabled: bool = True) -> None:
        self._allow_audio = enabled
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._web_sfx_fn = None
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
                    unlock = getattr(win, "__cathunterUnlockAudio", None)
                    if unlock is not None:
                        unlock()
                    sfx_fn = getattr(win, "__cathunterPlaySfx", None)
                    if sfx_fn is not None:
                        self._web_sfx_fn = sfx_fn
                        self.enabled = True
                        return
            except Exception:
                pass
        if self.enabled:
            return
        try:
            if not pygame.mixer.get_init():
                if sys.platform == "emscripten":
                    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
                else:
                    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_sounds()
        except pygame.error:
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

    def _build_sounds(self) -> None:
        self.sounds = {name: self._synth(*spec) for name, spec in SOUND_SPECS.items()}

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        if self._web_sfx_fn is not None:
            spec = SOUND_SPECS.get(name)
            if spec is not None:
                try:
                    if self._web_sfx_fn(*spec):
                        return
                except Exception:
                    pass
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()
