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
        n = max(1, int(RATE / max(40, start)))
        y = np.convolve(z, np.ones(n) / np.sqrt(n), mode="same") * .42
    elif shape == "bell":
        y = np.sin(phase + 1.35 * np.exp(-10*t) * np.sin(phase * 2.01))
    elif shape == "reed":
        y = np.tanh(2.5 * np.sin(phase + .26 * np.sin(phase * 2)))
    elif shape == "saw":
        frac = (phase / TAU) % 1.0
        y = np.tanh(1.6 * (2.0 * frac - 1.0)) * .72
    elif shape == "square":
        y = np.tanh(3.2 * np.sin(phase)) * .62
    elif shape == "pad":
        y = .5 * (np.sin(phase*.997) + np.sin(phase*1.003)) + .14*np.sin(2*phase)
    elif shape == "eerie_pad":
        # Slow detuned beating drone for unsettling boss atmosphere
        y = (
            .40 * np.sin(phase * .989)
            + .40 * np.sin(phase * 1.011)
            + .22 * np.sin(phase * 1.498)
            + .16 * np.sin(phase * 2.005)
        )
    elif shape == "pluck":
        y = np.sin(phase + .6*np.sin(phase) + .11*np.sin(phase*3))
    elif shape == "lead":
        y = np.sin(phase + .09*np.sin(TAU*5*t)) + .24*np.sin(phase*2) + .12*np.sin(phase*3)
    elif shape == "glass":
        y = np.sin(phase) + .45 * np.sin(phase * 2.756) * np.exp(-14 * t) + .2 * np.sin(phase * 5.1) * np.exp(-22 * t)
    else:
        y = np.sin(phase)
    return y * np.minimum(t/max(1e-4, attack), 1) * (1-x)**decay


def effects():
    buf = np.zeros(RATE * 2)

    def add(at, length, hz, end=None, amp=.35, shape="sine", attack=.002, decay=1.6):
        i = round(at * RATE)
        data = voice(length, hz, end, shape, attack, decay)
        buf[i:i+len(data)] += amp * data

    def air(at, length, hz, amp, decay=1.6):
        add(at, length, hz, amp=amp, shape="air", attack=.001, decay=decay)

    def save(name):
        last = np.flatnonzero(buf)[-1] + 1
        data = (np.tanh(buf[:last]) * 27500).astype("<i2")
        with wave.open(str(OUT / (name + ".wav")), "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "NONE"))
            wav.writeframes(data.tobytes())
        buf.fill(0)

    def notes(name, sequence, spacing, ring, volume=.28, shape="bell", attack=.003, decay=1.5):
        for i, hz in enumerate(sequence):
            add(i*spacing, ring, hz, amp=volume, shape=shape, attack=attack, decay=decay)
        save(name)

    # 1. Soft dry paw tap vs muted landing thud vs heavy sub-boom impact
    air(0, .032, 6800, .09, 2.2)
    add(0, .042, 420, 140, .14, "pluck", .001, 2.4)
    save("step")

    air(0, .05, 2900, .20, 2.0)
    add(0, .082, 142, 58, .34, "sine", .002, 1.9)
    add(.018, .058, 195, 76, .20, "pluck", .002, 2.0)
    save("land")

    add(0, .24, 96, 34, .58, "sine", .001, 1.8)
    add(.01, .16, 190, 52, .38, "reed", .002, 2.0)
    air(.02, .20, 1400, .30, 1.8)
    save("land_hard")

    # 2. Bouncy floor jump vs sharp brick claw wall-kick
    air(0, .07, 4600, .16, 2.2)
    add(0, .16, 220, 540, .34, "pluck", .005, 1.5)
    add(.025, .14, 330, 680, .16, "sine", .008, 1.6)
    save("jump")

    air(0, .055, 7200, .28, 2.5)
    add(0, .075, 360, 880, .30, "square", .002, 2.0)
    add(.04, .11, 520, 1080, .22, "lead", .004, 1.8)
    save("walljump")

    # 3. Wind-slice dash vs jaw-snap bite vs meteor slam
    air(0, .22, 3200, .48, 1.7)
    add(0, .18, 780, 90, .28, "saw", .002, 1.9)
    add(.015, .21, 220, 42, .40, "sine", .003, 1.7)
    save("dash")

    air(0, .048, 9800, .45, 2.8)
    add(0, .062, 520, 110, .42, "saw", .001, 2.5)
    add(.046, .068, 740, 180, .38, "square", .001, 2.3)
    save("bite")

    add(0, .09, 620, 130, .24, "saw", .002, 1.6)
    add(.055, .24, 105, 32, .62, "sine", .001, 1.7)
    air(.055, .22, 1650, .42, 1.8)
    save("slam")

    # 4. Distinct rat hit vs dramatic KO defeat vs jarring player hurt
    add(0, .10, 160, 70, .42, "sine", .001, 2.0)
    add(.008, .085, 980, 1480, .30, "reed", .002, 1.8)
    air(0, .065, 5800, .30, 2.2)
    save("rat_hit")

    add(0, .17, 180, 48, .48, "sine", .001, 1.8)
    add(.018, .20, 1650, 260, .28, "saw", .002, 1.4)
    air(.01, .11, 6800, .42, 2.0)
    save("rat_defeat")

    add(0, .26, 310, 105, .44, "square", .001, 1.6)
    add(.012, .24, 620, 170, .34, "saw", .002, 1.5)
    add(.03, .19, 290, 92, .28, "reed", .003, 1.7)
    save("hurt")

    # 5. Bubbly acid spit
    add(0, .09, 260, 720, .30, "sine", .004, 1.5)
    add(.045, .14, 720, 190, .28, "reed", .004, 1.6)
    air(.01, .09, 2800, .22, 2.0)
    save("spit")

    # 6. Rubbery balloon boing vs crystalline cosmic orb spring
    add(0, .28, 180, 520, .36, "sine", .004, 1.4)
    add(.055, .22, 520, 340, .24, "sine", .006, 1.6)
    add(.11, .18, 340, 660, .18, "pluck", .006, 1.8)
    save("bounce")

    add(0, .24, 520, 1240, .30, "glass", .002, 1.4)
    add(.03, .22, 1040, 1560, .20, "bell", .004, 1.5)
    save("orb_bounce")

    # 7. Dry stone crumble rattle vs explosive shatter crash
    for i in range(6):
        t = .04 * i + rng.uniform(0, .012)
        add(t, .055, rng.uniform(160, 340), 75, .24, "square", .001, 2.4)
        air(t, .045, rng.uniform(1200, 3200), .18, 2.2)
    save("crumble")

    air(0, .26, 5500, .62, 1.6)
    add(0, .28, 140, 38, .60, "sine", .001, 1.7)
    for i in range(12):
        t = .02 + .28 * (i / 12) ** 1.3
        add(t, .06, rng.uniform(420, 1400), 180, .14, "glass", .001, 2.2)
    save("break")

    # 8. Eerie gravity warp swell, dual-tone railroad chime, dreadful boss horn
    add(0, .72, 98, 420, .28, "eerie_pad", .10, 1.1)
    add(0, .72, 148, 520, .18, "glass", .12, 1.2)
    save("gravity")

    for t, f in ((0.0, 587), (0.16, 440), (0.32, 587), (0.48, 440)):
        add(t, .22, f, amp=.22, shape="glass", attack=.002, decay=1.8)
        add(t, .18, f * 2.0, amp=.08, shape="bell", attack=.002, decay=2.0)
    save("train_warn")

    add(0, .58, 92, 82, .42, "saw", .04, .9)
    add(0, .56, 130, 118, .34, "reed", .05, .95)
    add(.03, .52, 136, 124, .28, "eerie_pad", .06, 1.0)
    save("boss_warn")

    # 9. Distinct mechanical switch, diamond crystal, fish treat, cozy checkpoint, heroic win, minor death, UI ticks
    add(0, .065, 240, 90, .42, "square", .001, 2.2)
    add(.06, .12, 880, 1320, .26, "pluck", .002, 1.8)
    save("switch")

    notes("crystal", [1046, 1319, 1568, 2093], .038, .28, .20, "glass", .002, 1.7)
    notes("fish", [523, 659, 784, 1046], .062, .30, .28, "pluck", .002, 1.6)
    for i, hz in enumerate([294, 370, 440, 587]):
        add(i * .065, .62, hz, amp=.19, shape="pad", attack=.03, decay=1.2)
        add(i * .065, .44, hz * 2.0, amp=.10, shape="bell", attack=.01, decay=1.6)
    save("checkpoint")
    notes("win", [294, 370, 440, 587, 659, 880, 1175], .092, .72, .24, "lead", .008, 1.3)
    notes("death", [330, 262, 220, 147], .10, .38, .30, "saw", .005, 1.4)
    add(0, .035, 820, 620, .22, "pluck", .001, 2.6)
    save("cursor")
    add(0, .065, 523, amp=.22, shape="square", attack=.002, decay=2.1)
    add(.055, .14, 784, amp=.26, shape="pluck", attack=.002, decay=1.7)
    save("confirm")


# MIDI root, colour tones. Each phrase spans two bars, in eighth-note units.
CHORDS = {
    "D": (38, 4, 7, 14), "Bm": (35, 3, 7, 10), "G": (31, 4, 7, 11),
    "A": (33, 4, 7, 14), "Em": (40, 3, 7, 10), "F#m": (42, 3, 7, 10),
    "C": (36, 4, 7, 11), "Am": (33, 3, 7, 10), "F": (29, 4, 7, 11),
    # Dark Phrygian / tritone boss harmonies
    "Dm": (38, 3, 7, 10), "Eb": (39, 4, 7, 11), "Gm": (31, 3, 7, 10),
    "Bb": (34, 4, 7, 11), "Edim": (40, 3, 6, 10), "A7": (33, 4, 7, 10),
    "Fm": (41, 3, 7, 10), "Gb": (42, 4, 7, 11), "Bbm": (34, 3, 7, 10),
    "C7": (36, 4, 7, 10), "Db": (37, 4, 7, 11), "Gdim": (31, 3, 6, 10),
    "C#m": (37, 3, 7, 10), "G#7": (32, 4, 7, 10), "D#dim": (39, 3, 6, 10),
    "Ab": (32, 4, 7, 11), "Cm": (36, 3, 7, 10), "D7": (38, 4, 7, 10),
    "Adim": (33, 3, 6, 10), "B7": (35, 4, 7, 10), "F#dim": (42, 3, 6, 10),
}
# The falling third / rising fifth from the opening returns in orbit.
SCORE = [
    (78, "Bm G D A Em G Bm A", [(0,78,3),(3,74,1),(4,81,5),(11,78,2),(13,76,3)]),
    (94, "Am F C G Am Em F G", [(1,72,2),(4,69,2),(7,64,3),(12,67,1),(14,69,2)]),
    (118, "Em C Am D Em G C D", [(0,64,2),(3,67,1),(6,71,2),(9,76,2),(12,74,2),(15,71,1)]),
    (128, "G A F#m Bm G A D D", [(0,71,3),(4,74,1),(5,78,2),(8,76,3),(12,73,1),(14,69,2)]),
    (142, "Bm A G F#m Em G A A", [(0,71,2),(2,74,2),(5,78,3),(8,81,2),(11,76,2),(14,73,2)]),
    (104, "D A Bm G Em Bm G A", [(0,78,3),(3,74,1),(4,81,4),(9,85,3),(12,83,2),(14,76,2)]),
    # Boss Theme (index 6): Sewer Brute — slow, deep, ominous Phrygian/tritone dread
    (86, "Dm Eb Gm A7 Bb Edim Dm A7", [(0,62,4),(5,63,3),(9,61,3),(13,58,4)]),
]

# Distinct tracks for each pre-final boss (index 7 is reserved for the uploaded Rat Emperor track).
BOSS_SCORE = {
    8: (98, "Fm Gb Bbm C7 Db Gdim Fm C7", [(0,65,3),(4,66,2),(8,64,3),(12,61,3)]),        # Mechanized Rat
    9: (108, "C#m D F#m G#7 A D#dim C#m G#7", [(0,61,2),(3,62,3),(7,64,2),(11,60,3)]),  # Experiment R-09
    10: (114, "Gm Ab Cm D7 Eb Adim Gm D7", [(0,67,2),(4,68,2),(8,66,3),(12,63,2)]),     # Gantry Defender
    11: (124, "Em F Am B7 C F#dim Em B7", [(0,64,2),(2,65,2),(6,67,2),(10,63,3),(14,64,2)]),  # Flight Commander
}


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
        is_boss = act in (6, 8, 9, 10, 11)
        root, third, fifth, colour = CHORDS[progression.split()[bar % 8]]
        down = bar*4
        chord = [root+12+i for i in (0, third, fifth, colour)]
        for i, pitch in enumerate(chord):
            pad_shape = "eerie_pad" if is_boss else "pad"
            note(down, 5.7, pitch, .085 if is_boss else .095, pad_shape, (i-1.5)*.47, .22 if is_boss else .25, .85)
        if act == 6:
            # Sewer Brute: deep, slow detuned sub-drone and brooding low chord swell
            note(down, 6.2, root - 12, .20, "sine", 0, .45, .65)
            note(down, 5.8, root, .16, "eerie_pad", -.08, .55, .75)
            for i, pitch in enumerate(chord):
                note(down, 6.0, pitch - 12, .062, "eerie_pad", (i-1.5)*.45, .65, .72)
            # Slow, weighty heartbeat thud in the distance (no frantic hats/snares)
            place(down, kick, .18)
            place(down + 0.75, kick, .105)
            if bar % 2 == 1:
                note(down + 2.5, 1.8, root + (1 if bar % 4 == 3 else 6), .11, "reed", .06, .18, 1.35)
            # Distant ominous bell toll every two bars
            if bar % 2 == 0:
                note(down, 4.2, root + (0 if bar % 4 == 0 else 6), .075, "bell", .32 if bar % 4 else -.32, .03, 1.1)
                note(down + 1.5, 3.6, root + 12, .032, "sine", -.32 if bar % 4 else .32, .08, 1.0)
            # Sparse, haunting low-register motif drifting across empty space
            if bar % 2 == 0:
                for i, (on, pitch, dur) in enumerate(phrase):
                    start = down + on/2
                    note(start, dur/2 + .85, pitch, .098, "reed", -.06, .09, .95)
                    note(start + .9, dur/2 + 1.2, pitch, .032, "sine", .52, .12, .85)
                    if i in (1, 3):
                        note(start + 1.35, dur/2 + 1.1, pitch - 1, .022, "glass", -.56, .08, 1.0)
            continue
        if act == 8:
            # Mechanized Rat: heavy industrial piston stomp & grinding square bass
            for b in (0, 2):
                note(down + b, 1.4, root, .20, "square", -.05, .01, 1.8)
                place(down + b, kick, .22)
            for b in (1, 3):
                place(down + b, snare, .135, .18 if b == 1 else -.18)
                note(down + b, .65, root + 6, .09, "bell", -.22 if b == 1 else .22, .004, 2.2)
            for tick in (1, 3, 5, 7):
                place(down + tick/2, hat, .032, .35 if tick % 4 == 1 else -.35)
            if bar % 2 == 0:
                for on, pitch, dur in phrase:
                    note(down + on/2, dur/2 + .4, pitch, .105, "reed", -.04, .03, 1.2)
            continue
        if act == 9:
            # Experiment R-09: eerie bio-lab pulsing glass monitor & unstable low swell
            note(down, 5.4, root - 12, .17, "sine", 0, .35, .75)
            for tick in range(0, 8, 2):
                p_ping = chord[(tick // 2) % 4] + (12 if bar % 2 else 0)
                note(down + tick/2, .7, p_ping, .062, "glass", -.44 if tick % 4 else .44, .005, 1.5)
            place(down, kick, .17)
            if bar % 2 == 1:
                place(down + 1.5, kick, .12)
                place(down + 3, hat, .035, .28)
            for on, pitch, dur in phrase:
                if bar % 2 == 0 or on in (0, 7):
                    start = down + on/2
                    note(start, dur/2 + .6, pitch + (1 if bar >= 8 else 0), .092, "reed", .08, .05, 1.0)
                    note(start + .5, dur/2 + .8, pitch + 12, .026, "glass", -.50, .02, 1.3)
            continue
        if act == 10:
            # Gantry Defender: robotic hangar lockdown & crisp mechanical pulse
            for tick in range(8):
                b_p = root + (12 if tick in (3, 7) else 0)
                note(down + tick/2, .45, b_p, .13 if tick % 2 == 0 else .09, "pluck", -.04, .006, 1.7)
            for b in (0, 1.5, 2, 3):
                place(down + b, kick, .19)
            for b in (1, 3):
                place(down + b, snare, .12)
            arp_g = [0, 2, 3, 1, 2, 0, 3, 2]
            for tick in range(0, 8, 2 if bar < 8 else 1):
                note(down + tick/2, .65, chord[arp_g[tick]] + 12, .048, "bell", -.38 if tick % 2 else .38, .006, 1.6)
            if bar % 2 == 0:
                for on, pitch, dur in phrase:
                    note(down + on/2, dur/2 + .35, pitch + 12, .088, "saw", .06, .018, 1.15)
            continue
        if act == 11:
            # Flight Commander: high-altitude launch countdown urgency
            for tick in range(8):
                note(down + tick/2, .48, root + (12 if tick in (2, 5, 7) else 0), .135, "saw" if tick % 2 == 0 else "pluck", -.05, .005, 1.6)
            for b in (0, 1, 2, 3):
                place(down + b, kick, .20)
            for b in (1, 3):
                place(down + b, snare, .13)
            for tick in range(8):
                place(down + tick/2, hat, .036 if tick % 2 else .018, .35 if tick % 2 else -.35)
            arp_f = [0, 1, 2, 3, 2, 3, 1, 2]
            for tick in range(8):
                note(down + tick/2, .72, chord[arp_f[tick]] + 12, .052, "glass", -.45 if tick % 2 else .45, .005, 1.45)
            for on, pitch, dur in phrase:
                note(down + on/2, dur/2 + .35, pitch + 12, .102, "lead", -.06, .014, 1.05)
            continue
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
    master = np.tanh(mix * (1.35 if act in (6, 8, 9, 10, 11) else 1.55))
    master *= (.088 if act == 0 else .078 if act in (6, 8, 9, 10, 11) else .069) / np.sqrt(np.mean(master**2))
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","f32le","-ar",str(RATE),"-ac","2",
                    "-i","-","-b:a","96k",str(OUT / f"theme{act}.mp3")],
                   input=master.astype("<f4").tobytes(), check=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    effects()
    for index, arrangement in enumerate(SCORE):
        music(index, *arrangement)
    for index, arrangement in BOSS_SCORE.items():
        music(index, *arrangement)
