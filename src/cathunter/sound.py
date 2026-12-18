"""Procedural retro sound effects for CatHunter (no external audio assets required)."""

from __future__ import annotations

import array
import math
import sys
import pygame


class SoundManager:
    """Synthesizes and plays lightweight chiptune/retro sound effects."""

    def __init__(self, enabled: bool = True) -> None:
        self._allow_audio = enabled
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        if enabled and sys.platform != "emscripten":
            self.ensure_initialized()

    def ensure_initialized(self) -> None:
        """Initialize pygame.mixer safely (useful after first browser user gesture)."""
        if not self._allow_audio or self.enabled:
            return
        try:
            if not pygame.mixer.get_init():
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
        self.sounds["step"] = self._synth(0.035, 165.0, 95.0, "noise", 0.07)
        self.sounds["land"] = self._synth(0.065, 145.0, 58.0, "triangle", 0.14)
        self.sounds["jump"] = self._synth(0.11, 240.0, 520.0, "square", 0.16)
        self.sounds["walljump"] = self._synth(0.12, 310.0, 620.0, "square", 0.17)
        self.sounds["dash"] = self._synth(0.15, 580.0, 140.0, "noise", 0.22)
        self.sounds["bite"] = self._synth(0.095, 440.0, 140.0, "square", 0.20)
        self.sounds["crystal"] = self._synth(0.18, 520.0, 1040.0, "triangle", 0.22)
        self.sounds["rat_hit"] = self._synth(0.14, 290.0, 90.0, "noise", 0.24)
        self.sounds["hurt"] = self._synth(0.24, 220.0, 75.0, "square", 0.25)
        self.sounds["fish"] = self._synth(0.25, 587.0, 1174.0, "triangle", 0.24)
        self.sounds["checkpoint"] = self._synth(0.22, 440.0, 880.0, "triangle", 0.20)
        self.sounds["spit"] = self._synth(0.10, 380.0, 190.0, "square", 0.12)
        self.sounds["win"] = self._synth(0.45, 440.0, 1320.0, "triangle", 0.26)
        self.sounds["bounce"] = self._synth(0.16, 260.0, 780.0, "triangle", 0.22)
        self.sounds["orb_bounce"] = self._synth(0.18, 340.0, 960.0, "square", 0.16)

    def play(self, name: str) -> None:
        if self.enabled and not self.muted:
            snd = self.sounds.get(name)
            if snd is not None:
                snd.play()
