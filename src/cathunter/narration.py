"""The voice that follows the cat up from the drains."""

import random

# Each caption is a breath in the recorded performance.
LINES = {
    "height": ("Little one, look down for a moment.", "That first ledge used to seem so high."),
    "paws": ("When did you learn to trust your paws?", "Was it before the jump, or after?"),
    "quiet": ("Listen, little hunter.", "Can you hear the city breathing?"),
    "window": ("Somewhere, a window is still open.", "Do you think they left it open for you?"),
    "shadow": ("You keep outrunning your shadow.", "It always finds you when you rest."),
    "bowl": ("A bowl of food, all the way up here.", "Someone knew you were coming."),
    "brave": ("You shook a little on that ledge.", "Who told you brave things never tremble?"),
    "nine": ("If you really have nine lives,", "which one would you spend doing nothing?"),
    "stars": ("Even the light of a star takes time", "to get where it's going."),
    "jump": ("For a heartbeat between rooftops,", "the whole city fits beneath your paws."),
    "moon": ("You used to watch the moon from a drain.", "What do you suppose it saw in you?"),
    "home": ("Well, little hunter. You made it.", "Which of those lights still feels like home?"),
}

# Seconds to the second breath and the end of each recording.
TIMES = {
    "height": (2.74, 5.77),
    "paws": (2.59, 5.3),
    "quiet": (2.24, 4.37),
    "window": (3.56, 5.97),
    "shadow": (2.3, 4.73),
    "bowl": (2.77, 4.67),
    "brave": (2.32, 5.07),
    "nine": (2.38, 4.87),
    "stars": (2.94, 4.71),
    "jump": (2.63, 5.61),
    "moon": (2.63, 4.95),
    "home": (2.79, 6.0),
}


class Narrator:
    def __init__(self):
        self.rng = random.Random()
        self.remaining = []
        self.key = None
        self.elapsed = 0.0
        self.delay = self.rng.uniform(9, 16)

    def say(self, key, sound):
        self.key = key
        self.elapsed = 0.0
        sound.speak(key)

    def stop(self, sound):
        if self.key:
            sound.stop_voice()
            self.key = None
            self.delay = self.rng.uniform(28, 48)

    def update(self, dt, sound, *, can_start=False):
        if self.key:
            self.elapsed += dt
            if self.elapsed >= TIMES[self.key][1]:
                self.stop(sound)
        else:
            self.delay -= dt
            if can_start and self.delay <= 0:
                if not self.remaining:
                    self.remaining = [key for key in LINES if key != "home"]
                    self.rng.shuffle(self.remaining)
                self.say(self.remaining.pop(), sound)

    @property
    def caption(self):
        if self.key:
            return LINES[self.key][int(self.elapsed >= TIMES[self.key][0])]
        return None
