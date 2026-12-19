"""The voice that follows the cat up from the drains."""

import random

# Each caption is a breath in the recorded performance.
LINES = {
    "height": ("Look down a second.", "Remember how high that first ledge seemed?"),
    "paws": ("When did you learn to trust your paws?", "Before you jumped, or after?"),
    "quiet": ("Listen, little hunter.", "Can you hear the city breathing?"),
    "window": ("Someone's left a window open.", "Think it's for you?"),
    "shadow": ("Funny thing about your shadow.", "It only catches up when you stop."),
    "bowl": ("A bowl of food? Up here?", "Someone knew you were coming."),
    "brave": ("Of course you were scared.", "Who told you brave things never tremble?"),
    "nine": ("If you've really got nine lives,", "can we spend one doing absolutely nothing?"),
    "stars": ("Even the light from a star", "takes a while to get here."),
    "jump": ("For a second there,", "you had the whole city under your paws."),
    "moon": ("You used to watch the moon from a drain.", "I wonder what it saw in you."),
    "hunt": ("Hang on a minute.", "What if the rats are trying to get out too?"),
    "nose": ("Bit of advice, down here.", "Breathe through somebody else's nose."),
    "poison": ("Whoever made that poison got to go home.", "The rats had to live in it."),
    "sleep": ("These machines never sleep.", "How very badly designed."),
    "names": ("They gave the rats numbers in here.", "I wonder what they called each other."),
    "research": ("Some poor scientist has to write,", '"The cat has eaten our research."'),
    "chase": ("Say you caught the very last rat.", "What would you chase tomorrow?"),
    "box": ("All that money on a rocket,", "and you'd have been happy with the box."),
    "sill": ("The whole world fits behind one paw.", "How can you miss a single windowsill?"),
    "crown": ("Still just a rat under that crown.", "Bit crunchier, I suppose."),
    "evidence": ("Was it worth it?", "Oh, you've swallowed the evidence."),
    "again": ("The ledge hasn't changed.", "You have."),
    "home": ("Well, little hunter. You made it.", "Which of those lights still feels like home?"),
}

# Seconds to the second breath and the end of each recording.
TIMES = {
    "height": (1.41, 3.94),
    "paws": (2.33, 4.46),
    "quiet": (2.19, 4.23),
    "window": (2.08, 3.5),
    "shadow": (1.71, 3.9),
    "bowl": (2.12, 3.94),
    "brave": (1.92, 4.42),
    "nine": (1.98, 4.62),
    "stars": (1.73, 3.52),
    "jump": (1.2, 3.53),
    "moon": (2.52, 4.57),
    "hunt": (1.52, 4.1),
    "nose": (1.86, 4.15),
    "poison": (2.84, 4.84),
    "sleep": (2.38, 4.25),
    "names": (2.6, 4.81),
    "research": (2.43, 4.78),
    "chase": (2.35, 4.21),
    "box": (1.77, 3.88),
    "sill": (2.75, 5.45),
    "crown": (2.45, 4.26),
    "evidence": (1.36, 3.52),
    "again": (2.15, 3.21),
    "home": (3.11, 5.78),
}

# Zero-based stages. Leave the lab dialogue until the cat is inside.
LOCAL_LINES = {
    range(3): ("hunt", "nose"),
    range(3, 6): ("poison", "sleep"),
    range(6, 7): ("jump", "window", "quiet"),
    range(7, 9): ("names", "research"),
    range(9, 12): ("chase", "box"),
    range(12, 15): ("sill", "crown"),
}
GENERAL_LINES = ("height", "paws", "shadow", "bowl", "brave", "nine", "stars", "moon")
JOKES = {"nose", "sleep", "research", "box", "crown", "evidence", "nine"}
MIN_SILENCE = 12.0


class Narrator:
    def __init__(self):
        self.rng = random.Random()
        self.heard = set()
        self.last = None
        self.key = None
        self.elapsed = 0.0
        self.silence = MIN_SILENCE
        self.enter_stage(0)

    def enter_stage(self, index):
        self.local = next(lines for stages, lines in LOCAL_LINES.items() if index in stages)
        self.reaction = None
        self.delay = self.rng.uniform(5, 9)

    def react(self, key):
        # Give the pickup or respawn its own beat. Never interrupt a line.
        if self.key or key in self.heard or self.silence < MIN_SILENCE:
            return
        if key in JOKES and self.last in JOKES:
            return
        self.reaction = key
        self.delay = .8

    def _pick_line(self):
        # Local observations and reactions play once per run. Only cycle
        # the general musings if the player spends a long time exploring.
        for pool in (self.local, GENERAL_LINES):
            options = [key for key in pool if key not in self.heard
                       and not (self.last in JOKES and key in JOKES)]
            if options:
                return self.rng.choice(options)
        self.heard.difference_update(GENERAL_LINES)
        return self.rng.choice([key for key in GENERAL_LINES if key != self.last and key not in JOKES])

    def say(self, key, sound):
        self.reaction = None
        self.heard.add(key)
        self.last = key
        self.key = key
        self.elapsed = 0.0
        sound.speak(key)

    def stop(self, sound):
        self.reaction = None
        if self.key:
            sound.stop_voice()
            self.key = None
            self.silence = 0.0
            self.delay = self.rng.uniform(28, 48)

    def update(self, dt, sound, *, can_start=False):
        if self.key:
            self.elapsed += dt
            if self.elapsed >= TIMES[self.key][1]:
                self.stop(sound)
        else:
            self.silence += dt
            self.delay -= dt
            if self.reaction and self.delay < -4:
                # The next safe landing came too late for this reaction.
                self.reaction = None
            if can_start and self.delay <= 0 and self.silence >= MIN_SILENCE:
                self.say(self.reaction or self._pick_line(), sound)

    @property
    def caption(self):
        if self.key:
            return LINES[self.key][int(self.elapsed >= TIMES[self.key][0])]
        return None
