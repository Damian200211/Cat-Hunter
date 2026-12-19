"""The voice that follows the cat up from the drains."""

from bisect import bisect_right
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
    "afternoon": (
        "I spent an hour on the first jump.",
        "You may think that's a long time.",
        "I was deciding where to put it.",
    ),
    "view": (
        "Oh.",
        "I had something quite profound to say",
        "about the view from up there.",
        "It'll keep.",
    ),
    "wider": (
        "I'm trying to think of something helpful.",
        "I suspect you would prefer",
        "a slightly wider ledge.",
    ),
    "almost": (
        "From here, those attempts look identical.",
        "But you know exactly which one",
        "you nearly had.",
    ),
    "escape": (
        "If it's any consolation,",
        "from the fish's point of view,",
        "that went remarkably well.",
    ),
    "count": (
        "There. How long did that take?",
        "A second?",
        "Do we count the times you missed?",
        "I think we ought to.",
    ),
    "time": (
        "I was going to say, take your time.",
        "But of course, it's your time.",
        "I've been spending it rather freely.",
    ),
    "silence": (
        "You're very good at this part.",
        "I keep getting the urge",
        "to fill the silence.",
    ),
    "windows": (
        "At night, I used to count lit windows.",
        "It was a way of counting people.",
        "It took me years to notice",
        "that I never counted my own.",
    ),
    "lift": (
        "I put that lift in to help you.",
        "Then I made you jump to reach it.",
        "I'm sorry about that.",
    ),
    "edge": (
        "When I drew the sky,",
        "I meant the game to end there.",
        "Then I wondered what a cat would do",
        "if it found an edge.",
    ),
    "planet": (
        "I gave you a whole planet to look at.",
        "And here I am,",
        "looking at a very small cat.",
    ),
    "six": (
        "I gave six of the rats names.",
        "It seemed important at the time.",
        "I wonder if any of them named you.",
    ),
    "home": ("Well, little hunter. You made it.", "Which of those lights still feels like home?"),
}

# Each time marks the end of one caption, in seconds from the start of the clip.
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
    "afternoon": (2.55, 4.91, 7.43),
    "view": (1.04, 2.91, 5.51, 6.94),
    "wider": (2.8, 4.36, 6.26),
    "almost": (2.94, 4.67, 5.96),
    "escape": (1.99, 3.7, 5.82),
    "count": (2.18, 3.57, 6.03, 7.76),
    "time": (2.77, 5.12, 7.65),
    "silence": (2.32, 3.56, 5.17),
    "windows": (2.72, 5.22, 7.11, 9.23),
    "lift": (2.3, 4.88, 6.67),
    "edge": (1.64, 3.4, 5.46, 7.13),
    "planet": (2.69, 3.97, 6.12),
    "six": (2.45, 4.98, 7.49),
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
STAGE_STORIES = {0: "afternoon", 6: "windows", 8: "six", 11: "edge", 12: "planet"}
JOKES = {"nose", "sleep", "research", "box", "crown", "evidence", "nine",
         "afternoon", "lift", "escape", "view", "wider"}
REACTION_SILENCE = 40.0


class Narrator:
    def __init__(self):
        self.rng = random.Random()
        self.heard = set()
        self.last = None
        self.key = None
        self.elapsed = 0.0
        self.spoken_acts = set()
        self.silence = REACTION_SILENCE
        self.delay = self.rng.uniform(18, 32)
        self.enter_stage(0)

    def enter_stage(self, index):
        self.local = next(lines for stages, lines in LOCAL_LINES.items() if index in stages)
        self.act = index // 3
        self.story = STAGE_STORIES.get(index)
        self.retries = 0
        self.ground_y = None
        self.reaction = None
        # Carry the quiet period through stage changes and retries.
        self.delay = max(10, self.delay)

    def setback(self, lost_fish):
        self.ground_y = None
        self.retries += 1
        self.reaction = None
        if lost_fish:
            self.react("escape")
        elif self.retries >= 4:
            self.react("almost")
        elif self.retries >= 2:
            self.react("wider")
        else:
            self.react("again")

    def checkpoint(self):
        if self.retries >= 2:
            self.reaction = None
            self.react("count")
        self.retries = 0

    def react(self, key):
        # Give the pickup or respawn its own beat. Never interrupt a line.
        if self.key or self.reaction or key in self.heard or self.silence < REACTION_SILENCE:
            return
        if key in JOKES and self.last in JOKES:
            return
        self.reaction = key
        self.reaction_delay = .8

    def _pick_line(self, idle_time):
        # One unscripted choice per act. Location stories are possibilities,
        # not compulsory speeches on arrival.
        if idle_time >= 8:
            pool = ("time", "silence")
        elif self.rng.random() < .25:
            pool = GENERAL_LINES
        else:
            pool = self.local + ((self.story,) if self.story else ())
        options = [key for key in pool if key not in self.heard
                   and not (self.last in JOKES and key in JOKES)]
        return self.rng.choice(options) if options else None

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
            self.delay = self.rng.uniform(70, 105)

    def update(self, dt, sound, *, can_start=False, idle_time=0.0):
        if self.key:
            self.elapsed += dt
            if self.elapsed >= TIMES[self.key][-1]:
                self.stop(sound)
            return

        self.silence += dt
        self.delay -= dt
        if self.reaction:
            self.reaction_delay -= dt
            if self.reaction_delay < -4:
                self.reaction = None
            elif can_start and self.reaction_delay <= 0:
                self.say(self.reaction, sound)
            return
        if not can_start or self.delay > 0 or self.act in self.spoken_acts:
            return
        if idle_time >= 8 and idle_time < 20:
            return
        line = self._pick_line(idle_time)
        if line:
            self.spoken_acts.add(self.act)
            self.say(line, sound)
        else:
            self.delay = self.rng.uniform(25, 45)

    @property
    def caption(self):
        if self.key:
            return LINES[self.key][bisect_right(TIMES[self.key], self.elapsed)]
        return None
