"""CatHunter stage and encounter scores. Run with Python, NumPy and FFmpeg."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
import subprocess

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "src/cathunter/assets/audio"
RATE = 32000
TAU = 2 * np.pi
MAJOR = (0, 2, 4, 5, 7, 9, 11)


@dataclass(frozen=True)
class Piece:
    title: str
    tonic: int  # MIDI pitch of the parent major scale
    bpm: int
    solo: str
    reply: str
    texture: str
    chords: str
    melody: str


# Each group is a bar, each character an eighth note. 1..7 are scale
# degrees, 8..e the next octave. Dashes tie notes, dots leave space.
# Write the answering eight bars separately so each tune has a destination.
STAGES = {
    1: Piece("Between the Bricks", 60, 68, "felt", "drop", "pool",
        "6415 6245 4136 2451",
        "..8-65-- 3---..5- 2-3-5-.. 2-------  ..3-56-8 9---8-6- 5-3--2.. 2---.... "
        "6--589-- 8--53--- 7-5-32-. 3---..5-  6--321-- 5---.6-5 2---3-2- 1---...."),
    12: Piece("Float Valve", 62, 75, "wood", "felt", "waltz",
        "1425 1465 3625 4211",
        "3-5.6- 5---.. 2-3.4- 2-----  3-5.8- 9-8-6- 3---5- 2---.. "
        "7--5-3 6--8-- 9-6.4- 5---..  6--543 2-4-6- 5-2-3- 1-----"),
    13: Piece("A Nest of String", 58, 62, "nylon", "flute", "lullaby",
        "6243 6415 4625 3246",
        "6---3-2- 4---..2- 1-2-4--- 3-------  .3-6-8-- 6---5-4- 3--2-1-- 2---.... "
        "4--68-9- 8---6--- 4-6-9-.. 7-5---2-  3---7-5- 4-2---1- 1---2-4- 3---...."),
    2: Piece("Last Train Home", 61, 80, "keys", "vibes", "rail",
        "2536 4251 3625 4145",
        ".4-6--9- 7---5-.. .3-5--8- 6---..3-  4--5-6-- 9---.6-4 2--5-7-- 5---.... "
        ".7-9--a- 8--6-3-- .6-9-a-- 7----.5-  6-5-4-.. 3---5--3 1--2-4-- 2---...."),
    14: Piece("Moss on Steel", 59, 70, "vibes", "nylon", "clock",
        "4625 4136 2453 6245",
        "1---.56- 3----.1- 2---.46- 5---2---  1---.68- 5---3-.. 7--53--- 6------- "
        "2--4-6-- 8---9-.. 7-5--2-- 3---5-7-  6-3--1-- 2-4-6--- 5--41--- 2---...."),
    15: Piece("Updraft", 63, 72, "flute", "harp", "breeze",
        "1524 6524 3615 2451",
        "..3-5- 7---.. 6-4-2- 1-----  ..3-6- 7---9- 6---4- 5---.. "
        "7-9-a- 8---6- 5--32- 2-----  4---6- 8--6-- 7-5-2- 3-----"),
    3: Piece("Kitchen Lights", 57, 78, "keys", "flute", "swing",
        "4136 4251 2463 4251",
        "..6--8-9 a---85-- ..7--5-3 6---....  .6--5-4- 2---.4-6 7--9--5- 3------- "
        "....4-6- 8---.9-8 a--86--- 7---5-3-  ..4--6-5 4--2--1- 2---5-2- 1---...."),
    16: Piece("Under Glass", 64, 64, "drop", "keys", "glass",
        "6314 2365 4136 2544",
        "8-7-3-.. ....5-7- 8---5--- 6---....  9-8-4-.. ....3-5- 6---3--- 2---.... "
        "1---4-6- 5---..3- 7--53-2- 3---....  4-6-9--- 7--5--2- 1-2-4--- 6---...."),
    17: Piece("Petri Dish Moon", 60, 76, "harp", "choir", "orbit",
        "6253 6415 4236 2516",
        "3-68-- 9--64- 2-57-- 3---..  3-68-- 6---4- 5-3-1- 2---.. "
        "6-8-b- 9---6- 7-9-a- 8---..  6-4-2- 5--7-- 8--53- 6-----"),
    4: Piece("Paper Rockets", 65, 82, "nylon", "felt", "strum",
        "1456 1425 3641 2451",
        "5---3-12 4--6-5-- 2---5-7- 6---....  5---3-12 4--6-8-- 9---4-6- 5---.... "
        "7-5---3- 6--8-9-- 8---6-4- 5-3--1--  4--62--- 1---4-6- 2-5-72-- 3---...."),
    18: Piece("Kites on the Gantry", 59, 71, "flute", "wood", "waltz",
        "5164 5211 4625 3451",
        "2-5-7- 8----- 6--53- 4---..  2-5-9- 6---4- 3-2-1- 5---.. "
        "6--8-9 a----- 9--6-- 7-5-2-  3-5-7- 8---6- 5--32- 1-----"),
    19: Piece("Above the Weather", 62, 77, "choir", "vibes", "cloud",
        "1645 3625 4146 2511",
        "3---1-5- 6------- 8---6--- 5---....  7---5-3- 6--8---- 9---6-4- 2---.... "
        "..6-8-9- a---5--- ..8-9-b- a---8---  6---9--- 7--5-2-- 3---2--- 1-------"),
    5: Piece("Blue Marble", 62, 60, "felt", "choir", "orbit",
        "6415 2364 1524 3651",
        "3-1-5--- ....6-8- 5---..3- 2-------  4-2-6--- ....5-7- 6---3--- 1------- "
        "8---5--3 2-----.. 6---9--6 4-----..  3-5-7--- 8---6--- 5-3-2--- 1---...."),
    20: Piece("Pollen in Vacuum", 58, 66, "vibes", "drop", "glass",
        "2463 4516 3624 1536",
        ".6-9-- .8-6-- 3---1- 2-3---  .6-8-- .7-5-- 3---2- 1----- "
        "7---9- a--86- 4---6- 8--54-  3-5-8- 7--52- 3----- ......"),
    21: Piece("The Last Windowsill", 60, 58, "felt", "flute", "still",
        "6415 4136 2541 2456",
        "..8-65-- 3------- ..3-21-- 2---....  ..4-56-- 5------- 3---5-7- 6---.... "
        "4---6-9- 7---..5- 6-5-4--- 3-------  2---1-2- 4-----.. 5---3-2- 3---...."),
}

# A, B and a final eight-bar development. Track 7 belongs to the Rat Emperor
# and is deliberately absent from every render target.
BOSSES = {
    6: Piece("Iron in the Drain", 60, 106, "horn", "cello", "brute",
        "6645 6243 2465 4163 6645 2433",
        "6--36-8- 7-6-3-.. 4--64-1- 2--5-7-- 6--36-8- 9--6-4-- 8-6-4-2- 3---.... "
        "2-4-69-- 8---6-4- 6--8-a-- 9-7-5--- 8-6-4-.. 5-3-1--- 3-56-8-- 7---3--- "
        "6--36-8- a-98-6-- 4--68-b- 9-7-5-.. 4--26-9- 8-6-4-2- 3--7-5-- 3---.3-5"),
    8: Piece("Ratchet Teeth", 59, 128, "pulse", "horn", "machine",
        "6263 4623 1425 3463 6263 4253",
        "6.6.3-68 9-6.4-2. 6.6.3-68 7--53-.. 4.4.1-46 8-6.3-1. 2.4.6-9- 7--53-.. "
        "5--8-a-- b-8-65-- 9--6-4-- 7-5-2-.. 3--5-7-- 8--6-4-- a-8-6-3- 7------- "
        "6.6.3-68 9-6.49-6 6.6.3-8a 7--53-.. 4.4.6-8- 9.9.6-4- 5-7-9-7- 3--5-7-."),
    9: Piece("Double Helix", 61, 112, "vibes", "pulse", "helix",
        "3624 3625 4163 2453 3624 6253",
        "7-3579 8-6386 9-6424 6---.. 7-3579 a-6386 9-6424 5---.. "
        "8--6-4 5--8-a 8--6-3 7----- 9--6-4 8--6-4 7-5257 3---.. "
        "7-3579 8-6a86 9-6424 6-8-b- a-8-6- 9-6-4- 5-7-9- 7---53"),
    10: Piece("Counterweight", 58, 121, "cello", "horn", "gantry",
        "2645 2143 4625 1463 2645 2463",
        "2--46-9- 8-6--3-- 4--6-8-- 7---52-- 2--46-9- a-8-5-3- 4-68-b-- 7---.... "
        "6-4-1-46 8--6-3-- 9-6-4-2- 5---7--- 8--5-3-- 4-6-8-b- a--86--- 3------- "
        "2--46-9- a-8--6-- b--8-6-- 7-9-5-.. 6-49--6- 8-64--1- 3-6-8-a- 7---35-7"),
    11: Piece("Escape Velocity", 62, 144, "ribbon", "horn", "flight",
        "6451 2645 3625 4135 6451 4255",
        "3-6-8-a- b--a8-6- 7-9-c--9 8--53--- 4-6-9-b- a--98-6- 4-6-8-b- 9---.... "
        "7---5-79 a---8-6- 9-642-46 7---5--- 6---4-68 a---c--- 7-5-3-57 9------- "
        "3-6-8-a- b--a8-6- 7-9-c--9 8-5-a--- b-8-6-48 9-64-2-- 5-7-9-c- 9--75-2-"),
}


def pitch(tonic, degree):
    octaves, step = divmod(degree - 1, 7)
    return tonic + 12 * octaves + MAJOR[step]


# Attack, tail (seconds), and harmonic balances. Hammered and plucked
# partials decay separately, bowed voices open up as the note blooms.
COLORS = {
    "felt": (.008, .83, (1, .43, .20, .092, .04, .027)),
    "keys": (.013, .67, (1, .20, .27, .02, .047)),
    "nylon": (.005, .42, (1, .58, .28, .1, .08, .08, .04)),
    "harp": (.009, .91, (1, .32, .11, .11, .032)),
    "wood": (.004, .39, (1, .02, .008, .23)),
    "drop": (.011, 1.14, (1, .08, .04, .03)),
    "vibes": (.014, 1.32, (1, .045, .024, .18)),
    "bass": (.033, .28, (1, .37, .11, .03)),
    "pulse": (.009, .12, (1, .35, .47, .17, .22, .07, .09, .03, .06)),
    "ribbon": (.022, .17, (1, .51, .36, .21, .14, .09, .06)),
    "horn": (.052, .23, (.84, .78, .50, .31, .15, .12, .067, .04)),
    "cello": (.042, .21, (1, .56, .42, .26, .26, .12, .08, .035)),
    "flute": (.073, .22, (1, .21, .09, .03)),
    "choir": (.115, .42, (1, .25, .25, .13, .02)),
    "mist": (.49, 1.43, (1, .23, .09, .07)),
}
STRUCK = {"felt", "keys", "harp", "nylon", "wood", "drop", "vibes"}


@lru_cache(maxsize=256)
def tone(kind, midi, hold):
    attack, tail, partials = COLORS[kind]
    freq = 440 * 2 ** ((midi - 69) / 12)
    t = np.arange(round((hold + tail) * RATE)) / RATE
    phase = TAU * freq * t
    attack = min(attack, hold * .48)
    amp = np.sin(np.minimum(t/attack, 1) * np.pi/2) ** 2
    amp *= np.cos(np.maximum(0, (t-hold)/tail) * np.pi/2) ** 2
    struck = kind in STRUCK
    if struck:
        rate = {"wood": 5, "drop": 2, "keys": 1.25, "vibes": .94, "felt": 1.55}.get(kind, 2.1)
        amp *= np.exp(-t * rate * (freq/350)**.22)
        if kind in ("keys", "drop"):
            phase += (.92 if kind == "drop" else .58) * np.exp(-6*t) * np.sin(phase * 2.006)
        if kind == "vibes":
            amp *= .9 + .1*np.cos(4.6*TAU*t)
    else:
        # Start just below pitch, let the vibrato develop on held notes.
        phase += TAU * freq * (.00065*np.exp(-27*t) + .00012*np.minimum(1, 2*t)
                              * np.sin(TAU*(4.7 + .083*(midi % 7))*t))
        amp *= .84 + .16*np.exp(-4*t)
    y = np.zeros_like(t)
    for n, level in enumerate(partials, 1):
        if n*freq >= RATE*.45:
            break
        if struck:
            # Slightly stretched tuning of the upper strings.
            ratio = n * (1 + .00014*(n*n - 1))
            y += level * np.sin(phase*ratio) * np.exp(-(n-1)*2.7*t)
        else:
            y += level*np.sin(phase*n + .13*n*n)
    if kind in ("mist", "choir", "ribbon", "felt", "cello", "horn"):
        spread = .00094 if kind == "felt" else .0038
        y = .68*y + .22*np.sin(phase*(1-spread)) + .21*np.sin(phase*(1+spread))
    if kind in ("pulse", "cello", "horn", "ribbon"):
        y = np.tanh(1.24*y)
    return (y*amp).astype(np.float32)


@lru_cache(maxsize=None)
def drum(kind):
    rng = np.random.default_rng(147)
    t = np.arange(RATE) / RATE
    noise = rng.normal(size=len(t))
    if kind in ("kick", "tom", "floor", "rim"):
        f, bend, decay = {"kick": (47, 3.8, 10), "floor": (79, 2, 8),
                           "tom": (127, 1.7, 10), "rim": (460, .7, 47)}[kind]
        p = TAU*(f*t - bend*np.exp(-38*t))
        y = (np.sin(p) + .36*np.sin(1.61*p) + .22*np.sin(2.07*p)) * np.exp(-t*decay)
        y += .21*noise*np.exp(-t*130)
    elif kind in ("snare", "brush"):
        body = .56*np.sin(TAU*t*187)*np.exp(-t*24)
        y = body + np.convolve(noise, [.39, .28, -.17, -.31, -.19], 'same')*np.exp(-t*13)
        if kind == "brush":
            y *= np.minimum(1, t*20)
    elif kind == "metal":
        y = sum(np.sin(TAU*t*f) for f in (651, 957, 2182, 2794))*.23*np.exp(-t*13)
    else:
        y = np.diff(noise, prepend=0)*.31*np.exp(-t*(48 if kind == "hat" else 5))
    return (y*np.minimum(1, t*650)*(1-t)).astype(np.float32)


class Mix:
    def __init__(self, piece, seed):
        self.beat = 60/piece.bpm
        self.rng = np.random.default_rng(seed)
        self.width = len(piece.melody.split()[0])/2
        samples = round(self.beat*self.width*len(piece.melody.split())*RATE)
        self.audio = np.zeros((samples, 2), dtype=np.float32)

    def add(self, at, signal, gain, pan):
        pos = round(at*self.beat*RATE) % len(self.audio)
        size = min(len(signal), len(self.audio)-pos)
        # All release tails carry over across the loop.
        for channel, side in enumerate((1-pan, 1+pan)):
            level = gain*np.sqrt(side)
            self.audio[pos:pos+size, channel] += signal[:size]*level
            if size < len(signal):
                self.audio[:len(signal)-size, channel] += signal[size:]*level

    def note(self, at, length, midi, gain, color, pan=0):
        sample = tone(color, midi, round(length*self.beat, 3))
        self.add(at + self.rng.uniform(-.011, .011), sample, gain*self.rng.uniform(.91, 1.04), pan)

    def hit(self, at, kind, gain, pan=0):
        self.add(at, drum(kind), gain*self.rng.uniform(.94, 1), pan)

    def room(self, boss):
        # Decorrelated reflections. Circular convolution preserves the same
        # acoustic space on either side of the seam, including long notes.
        t = np.arange(int(RATE * (1.1 if boss else 2.8)))/RATE
        dry = self.audio.mean(axis=1)
        source = np.fft.rfft(dry)
        for channel in range(2):
            ir = self.rng.standard_normal(len(t)) * np.exp(-6*t/t[-1])
            ir[:int(.028*RATE)] = 0
            ir = np.convolve(ir, [.15, .35, .35, .15], mode="same")
            ir *= (.10 if boss else .19)/np.linalg.norm(ir)
            wet = np.fft.irfft(source*np.fft.rfft(ir, n=len(dry)), n=len(dry))
            self.audio[:, channel] += wet + .069*np.roll(dry, int((.083+.057*channel)*RATE))


def accompaniment(mix, piece, bar, root, chord):
    down = bar*mix.width
    style = piece.texture
    # Individual gestures for the environments. Slots are eighth notes.
    patterns = {
        "pool": ("0..2.1..", "harp"), "waltz": ("0.12.1", "keys"),
        "lullaby": ("0.21.2.3", "felt"), "rail": ("0..1..2.", "nylon"),
        "clock": ("0.21.3.2", "wood"), "breeze": ("02.13.", "harp"),
        "swing": (".0..1..2", "keys"), "glass": ("0..3..1.", "vibes"),
        "orbit": ("0.2.31.." if mix.width == 4 else "0.213.", "drop"),
        "strum": ("0.2..12.", "nylon"), "cloud": ("0.1.2.3.", "harp"),
        "still": ("0....2..", "felt"),
    }
    pattern, color = patterns[style]
    if style == "glass" and mix.width == 3:
        pattern = "0.3..1"
    soft = style in ("cloud", "still", "orbit", "glass", "pool")
    lift = bar >= 8
    mix.note(down, mix.width*.86, root, .16 if soft else .19, "bass")
    if not soft and bar % 2 == 1:
        mix.note(down+mix.width-.98, .68, root+7, .085, "bass")
    for i, midi in enumerate(chord):
        mix.note(down + .025*i, mix.width*.87, midi, .059 if lift else .046, "mist", (i-1.5)*.47)
    for step, symbol in enumerate(pattern):
        if symbol == ".":
            continue
        at = down+step*.5 + (.093 if style in ("rail", "swing") and step % 2 else 0)
        n = int(symbol)
        mix.note(at, 1.55, chord[n], .107 if not step else .08, color, -.38+.2*n)
        if style in ("strum", "swing", "waltz") and n == 1:
            for j in (2, 3):
                mix.note(at+.035*j, 1.1, chord[j], .054, color, .26)
    if style in ("rail", "clock", "strum", "swing"):
        mix.hit(down, "kick", .106)
        mix.hit(down+2, "brush", .097)
        if style == "rail":
            for i in (0, 2):
                mix.hit(down+i+.52, "rim", .037, -.47)
                mix.hit(down+i+.72, "rim", .023, .47)
        elif style == "clock":
            for i in range(4):
                mix.hit(down+i+.5, "hat", .03 if i % 2 else .048, .33)
        elif lift:
            mix.hit(down+2.5, "kick", .066)
            mix.hit(down+3.58, "hat", .043, -.34)
    if style in ("waltz", "breeze", "lullaby") and lift:
        mix.hit(down, "floor", .075)
        mix.hit(down+mix.width-1, "brush", .085)
    if bar % 4 == 3:
        for i, n in enumerate((1, 2, 3)):
            mix.note(down+mix.width-1.5+i*.5, 1.8, chord[n]+12, .049, "drop", .54-.55*i)


def encounter(mix, piece, bar, root, chord):
    down = bar*mix.width
    style = piece.texture
    # Bass and percussion are paired to leave space for the attack cues.
    bass, kicks, backbeat = {
        "brute":   ("0..07.0.", (0, 1.5, 2.5), (2,)),
        "machine": ("0.700.7.", (0, .75, 2, 2.75), (1, 3)),
        "helix":   ("0.70.7", (0, 1, 2.5), (1.5,)),
        "gantry":  ("0..7..07", (0, 1.5, 3), (1, 2.5)),
        "flight":  ("007.0707", (0, 1.5, 2, 3.5), (1, 3)),
    }[style]
    thin = 8 <= bar < 12
    climax = bar >= 16
    if bar % 8 == 0:
        mix.hit(down, "wash", .18, .24)
    for step, note in enumerate(bass):
        if note == "." or (thin and step):
            continue
        midi = root+int(note)
        length = mix.width-.22 if thin else .62 if style == "brute" else .39
        mix.note(down+step/2, length, midi, .24, "bass")
        mix.note(down+step/2, length, midi+12, .087, "pulse" if style == "machine" else "cello", -.16)
    for i, midi in enumerate(chord[:3]):
        mix.note(down, mix.width-.12, midi, .087, "choir" if thin else "mist", (i-1)*.65)
    for beat in kicks[:1] if thin else kicks:
        mix.hit(down+beat, "kick", .47)
    for beat in backbeat:
        mix.hit(down+beat, "floor" if thin or style == "brute" else "snare", .29)
        if style == "machine":
            mix.hit(down+beat+.125, "metal", .135, .4)
    if style == "brute":
        for beat in (.75, 1.5, 3.25):
            mix.hit(down+beat, "tom", .22, -.34)
        mix.note(down, 1.32, chord[0], .15, "horn", .48)
    if style in ("gantry", "flight"):
        for beat in ((0, 1.5, 3) if style == "gantry" else (.5, 1.5, 2.5, 3.5)):
            for i, midi in enumerate(chord[1:3]):
                mix.note(down+beat, .26, midi, .118, "horn", (-1)**i*.53)
    if not thin:
        for i in range(int(mix.width)*2):
            mix.hit(down+i/2, "hat", .039 if i%2 == 0 else .073, -.3)
    if style == "helix" or climax:
        for i in range(int(mix.width)*2):
            n = (0, 2, 1, 3, 2, 1, 2, 3)[i]
            mix.note(down+i/2+.25, .35, chord[n]+12, .093 if style == "helix" else .066,
                     "drop" if style == "helix" else "nylon", (-1)**i*.52)
    if bar % 4 == 3:
        for i, drum_name in enumerate(("snare", "tom", "tom", "floor")):
            mix.hit(down+mix.width-1+i*.25, drum_name, .11+.04*i, .48-.32*i)


def render(index, piece):
    boss = index in BOSSES
    mix = Mix(piece, 3011+index)
    bars = piece.melody.split()
    harmony = piece.chords.replace(" ", "")
    assert len(harmony) == len(bars)
    for bar, (degree, phrase) in enumerate(zip(harmony, bars)):
        assert len(phrase) == 2*mix.width
        down = bar*mix.width
        root = pitch(piece.tonic, int(degree))-24
        if root < 32:
            root += 12
        # Open voicings with a ninth or seventh above the middle register.
        chord = [pitch(piece.tonic-12, int(degree)+n) for n in (0, 2, 4, 6 if bar%3 else 8)]
        if chord[0] < 48:
            chord[0] += 12
            chord.sort()
        if boss:
            encounter(mix, piece, bar, root, chord)
        else:
            accompaniment(mix, piece, bar, root, chord)
        for match in re.finditer("[1-9a-e]-*", phrase):
            midi = pitch(piece.tonic, int(match[0][0], 16))
            tick = match.start()
            duration = len(match[0])/2
            start = down+tick/2
            if piece.texture in ("swing", "rail") and tick%2:
                start += .089
            # Pass the phrase between the two players, then reunite them.
            answer = 8 <= bar < 16 if boss else 4 <= bar < 8 or 12 <= bar < 14
            color = piece.reply if answer else piece.solo
            gain = (.25 if boss else .195) * (1 if tick % 2 == 0 else .88)
            if color in STRUCK:
                gain *= 1.23
            mix.note(start, duration*.92, midi, gain, color, .14 if answer else -.1)
            if boss and bar >= 16 and duration >= 1:
                mix.note(start, duration*.8, midi-12, .142, "horn", .34)
            elif not boss and duration >= 1:
                mix.note(start+.75, duration, midi, .048, "keys", .58 if not answer else -.58)
                if 8 <= bar < 12:
                    mix.note(start+.04, duration*.86, midi-12, .064, piece.reply, -.46)
    mix.room(boss)
    return np.tanh(mix.audio)


def write(index, piece):
    assert index != 7
    audio = render(index, piece).astype("<f4").tobytes()
    cmd = ["ffmpeg", "-hide_banner", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-"]
    report = subprocess.run(cmd + ["-af", "ebur128=peak=true", "-f", "null", "-"],
                            input=audio, stderr=subprocess.PIPE, check=True)
    summary = report.stderr.decode().split("Summary:")[-1]
    loudness = float(re.search(r"I:\s+([-\d.]+) LUFS", summary)[1])
    peak = float(re.search(r"Peak:\s+([-\d.]+) dBFS", summary)[1])
    target = -21.4 if index in BOSSES else -24.5
    gain = min(target-loudness, -4-peak)
    subprocess.run(cmd + ["-loglevel", "error", "-af", f"volume={gain}dB", "-b:a", "112k",
                          "-metadata", "title="+piece.title, str(OUT/f"theme{index}.mp3")],
                   input=audio, check=True)
    print(index, piece.title, round(loudness+gain, 1), "LUFS", flush=True)


def render_all():
    for index, piece in (STAGES | BOSSES).items():
        write(index, piece)


if __name__ == "__main__":
    render_all()
