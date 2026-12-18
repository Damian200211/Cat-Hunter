"""Render the original Cat Hunter score and foley. Requires NumPy and FFmpeg only at authoring time."""
from pathlib import Path
import subprocess
import wave

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "src/cathunter/assets/audio"
RATE = 32000
TAU = np.pi * 2
rng = np.random.default_rng(813)


def voice(length, start, end=None, shape="sine", attack=.003, decay=1.6):
    t = np.arange(round(length * RATE)) / RATE
    x = t / length
    phase = TAU * t * (start + .5 * ((end if end is not None else start) - start) * x)
    if shape == "air":
        # Moving average of white noise, with a resonant band of grit
        z = rng.standard_normal(len(t))
        n = max(1, int(RATE / start))
        y = np.convolve(z, np.ones(n) / np.sqrt(n), mode="same") * .42
    elif shape == "bell":
        y = np.sin(phase + 1.35 * np.exp(-10*t) * np.sin(phase * 2.01))
    elif shape == "reed":
        y = np.tanh(2.5 * np.sin(phase + .26 * np.sin(phase * 2)))
    elif shape == "pad":
        y = .5 * (np.sin(phase*.997) + np.sin(phase*1.003)) + .14*np.sin(2*phase)
    elif shape == "pluck":
        y = np.sin(phase + .6*np.sin(phase) + .11*np.sin(phase*3))
    elif shape == "lead":
        y = np.sin(phase + .09*np.sin(TAU*5*t)) + .24*np.sin(phase*2) + .12*np.sin(phase*3)
    else:
        y = np.sin(phase)
    return y * np.minimum(t/attack, 1) * (1-x)**decay


def effects():
    buf = np.zeros(RATE * 2)

    def add(at, length, hz, end=None, amp=.35, shape="sine", attack=.002, decay=1.6):
        i = round(at * RATE)
        data = voice(length, hz, end, shape, attack, decay)
        buf[i:i+len(data)] += amp * data

    def air(at, length, hz, amp):
        add(at, length, hz, amp=amp, shape="air", attack=.001)

    def save(name):
        last = np.flatnonzero(buf)[-1] + 1
        data = (np.tanh(buf[:last]) * 27500).astype("<i2")
        with wave.open(str(OUT / (name + ".wav")), "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "NONE"))
            wav.writeframes(data.tobytes())
        buf.fill(0)

    def notes(name, sequence, spacing, ring, volume=.28):
        for i, hz in enumerate(sequence):
            add(i*spacing, ring, hz, amp=volume, shape="bell")
            add(i*spacing+.028, ring, hz*2.002, amp=volume*.23)
        save(name)

    # Two feet, soft pads and a tiny claw tick. Larger drops get a sub and grit.
    for name, strength in (("step", .12), ("land", .28), ("land_hard", .46)):
        for t in (0, .026):
            air(t, .047, 5400, strength*.8)
            add(t, .089, 190, 76, strength, "pluck")
        if name == "land_hard":
            add(0, .23, 108, 38, .52)
            air(.05, .22, 2300, .21)
        save(name)

    for name, hz in (("jump", 293), ("walljump", 392)):
        air(0, .085, 3900, .19)
        add(0, .065, 154, 86, .24)
        add(.009, .18, hz*.68, hz*2, .27, "pluck", .01)
        add(.058, .16, hz*1.25, hz*2.5, .10)
        save(name)
    air(0, .24, 4400, .46)
    add(0, .17, 740, 80, .22, "reed")
    add(.018, .23, 230, 45, .39)
    save("dash")
    air(0, .075, 3800, .29)
    add(0, .08, 240, 480, .22, "pluck")
    for t in (.056, .072):
        air(t, .07, 11600, .55)
        add(t, .102, 390, 72, .45, "pluck")
    save("bite")
    air(0, .11, 6500, .47)
    add(0, .19, 180, 54, .48)
    add(.021, .062, 850, 1420, .24, "reed")
    add(.073, .135, 1280, 290, .23, "reed")
    save("rat_defeat")
    add(0, .32, 260, 55, .39, "reed")
    add(.013, .095, 450, 670, .33, "lead")
    add(.092, .26, 652, 190, .32, "lead")
    save("hurt")
    air(0, .094, 3800, .25)
    add(0, .112, 150, 640, .31, "bell")
    add(.043, .16, 540, 178, .23)
    save("spit")
    for name, base in (("orb_bounce", 390), ("bounce", 215)):
        add(0, .24, base, base*3.6, .32, "pluck")
        add(.036, .24, base*.8, base*2, .16, "bell")
        save(name)
    for name, count in (("crumble", 7), ("break", 15)):
        if name == "break":
            air(0, .23, 7000, .6)
            add(0, .27, 162, 48, .56)
        for i in range(count):
            t = .28*(i/count)**1.6
            air(t, .08, rng.uniform(800, 7100), .27)
            add(t, .065, rng.uniform(180, 550), 90, .16, "pluck")
        save(name)
    for hz in (110, 165, 221):
        add(0, .74, hz, hz*4, .17, "pad", .13)
    save("gravity")
    for hz in (311, 392, 466):
        add(0, .58, hz, hz*.97, .105, "reed", .04, .7)
    save("train_warn")
    for t in (0, .16):
        add(t, .27, 128, 73, .35, "reed")
        add(t, .23, 195, 110, .26, "reed")
    save("boss_warn")
    notes("switch", [392, 784], .045, .13)
    notes("crystal", [740, 1109, 1480], .042, .32, .21)
    notes("fish", [587, 740, 880, 1319], .065, .39)
    notes("checkpoint", [294, 440, 587, 740], .074, .56)
    notes("win", [294, 440, 587, 740, 659, 880, 1175], .098, .74)
    air(0, .25, 2500, .42)
    add(0, .21, 370, 48, .44, "pluck")
    save("slam")
    air(0, .095, 5800, .36)
    add(0, .115, 215, 62, .48)
    add(.01, .066, 780, 990, .21, "reed")
    save("rat_hit")
    notes("death", [440, 370, 294, 147], .085, .38, .32)
    notes("cursor", [660], 0, .085, .18)
    notes("confirm", [440, 660, 880], .058, .26, .23)


# MIDI root, colour tones. Each phrase spans two bars, in eighth-note units.
CHORDS = {
    "D": (38, 4, 7, 14), "Bm": (35, 3, 7, 10), "G": (31, 4, 7, 11),
    "A": (33, 4, 7, 14), "Em": (40, 3, 7, 10), "F#m": (42, 3, 7, 10),
    "C": (36, 4, 7, 11), "Am": (33, 3, 7, 10), "F": (29, 4, 7, 11),
}
# The falling third / rising fifth from the opening returns in orbit.
SCORE = [
    (78, "Bm G D A Em G Bm A", [(0,78,3),(3,74,1),(4,81,5),(11,78,2),(13,76,3)]),
    (94, "Am F C G Am Em F G", [(1,72,2),(4,69,2),(7,64,3),(12,67,1),(14,69,2)]),
    (118, "Em C Am D Em G C D", [(0,64,2),(3,67,1),(6,71,2),(9,76,2),(12,74,2),(15,71,1)]),
    (128, "G A F#m Bm G A D D", [(0,71,3),(4,74,1),(5,78,2),(8,76,3),(12,73,1),(14,69,2)]),
    (142, "Bm A G F#m Em G A A", [(0,71,2),(2,74,2),(5,78,3),(8,81,2),(11,76,2),(14,73,2)]),
    (104, "D A Bm G Em Bm G A", [(0,78,3),(3,74,1),(4,81,4),(9,85,3),(12,83,2),(14,76,2)]),
]


def music(act, bpm, progression, phrase):
    beat = 60 / bpm
    mix = np.zeros((round(beat*64*RATE), 2))

    def place(start, data, level, pan=0):
        stereo = data[:, None] * level * np.sqrt([1-pan, 1+pan])
        pos = round(start*beat*RATE) % len(mix)
        # Wrap delays and reverb tails into the downbeat.
        n = min(len(data), len(mix)-pos)
        mix[pos:pos+n] += stereo[:n]
        mix[:len(data)-n] += stereo[n:]

    def note(start, duration, midi, level, timbre, pan=0, attack=.008, decay=1.4):
        hz = 440*2**((midi-69)/12)
        place(start, voice(duration*beat, hz, shape=timbre, attack=attack, decay=decay), level, pan)

    kick = voice(.31, 115, 17, decay=2.7)
    kick[:round(.065*RATE)] += .55*voice(.065, 199, 55)
    snare = voice(.22, 8400, shape="air")
    snare[:round(.12*RATE)] += .34*voice(.12, 195, 144)
    hat = np.diff(voice(.11, 24000, shape="air"))
    for bar in range(16):
        root, third, fifth, colour = CHORDS[progression.split()[bar % 8]]
        down = bar*4
        chord = [root+12+i for i in (0, third, fifth, colour)]
        for i, pitch in enumerate(chord):
            note(down, 5.7, pitch, .095, "pad", (i-1.5)*.47, .25, .85)
        for b in ([0] if act == 0 else [0, 1.5, 2.75] if act in (2,4) else [0, 2.5]):
            note(down+b, 3.8 if act == 0 else 1.48, root+(12 if b == 1.5 else 0), .21, "pluck")
        if act or bar >= 8:
            for b in ([0, 2] if act in (0,1,5) else [0, 1.5, 2.5] if act==2 else [0,1,2,3]):
                place(down+b, kick, .21)
            for b in ([2] if act in (0,1,5) else [1,3]):
                place(down+b, snare, .145)
            for tick in range(1,8,1 if act in (2,3,4) else 2):
                place(down+tick/2, hat, .043 if tick%2 else .018, .32)
        arp = ([0,2,1,3,2,1,3,2] if act in (0,1,3) else [0,1,2,1,3,2,1,2])
        for tick in range(0,8,2 if act in (0,1,5) and bar < 8 else 1):
            pitch = chord[arp[tick]]+12
            pan = -.38 if tick%3 else .42
            note(down+tick/2, .91, pitch, .062, "bell" if act in (0,1,5) else "pluck", pan)
            note(down+tick/2+.75, 1, pitch, .022, "sine", -pan)
        if bar%2 == 0 and bar not in (6,):
            for i, (on, pitch, dur) in enumerate(phrase):
                if bar%4:
                    pitch = [chord[2]+12, chord[1]+12, chord[3]+12, chord[2]+12, chord[1]+12, chord[0]+12][i]
                if bar >= 8 and i in (1,3):
                    pitch += 12
                kind = ("bell","pluck","reed","lead","lead","bell")[act]
                start = down+on/2
                note(start, dur/2+.35, pitch, .123, kind, -.08, .018, .95)
                for delay, level, pan in ((.75,.039,.58),(1.5,.018,-.64)):
                    note(start+delay, dur/2+.48, pitch, level, "sine", pan)
    master = np.tanh(mix*1.55)
    master *= (.069 if act else .088) / np.sqrt(np.mean(master**2))
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","f32le","-ar",str(RATE),"-ac","2",
                    "-i","-","-b:a","96k",str(OUT / f"theme{act}.mp3")],
                   input=master.astype("<f4").tobytes(), check=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    effects()
    for index, arrangement in enumerate(SCORE):
        music(index, *arrangement)
