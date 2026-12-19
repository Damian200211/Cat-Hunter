"""Bake the web intro at build time so it can play before the game downloads."""

from base64 import b64encode
from io import BytesIO
from pathlib import Path
import random
import sys

import pygame

# The Pages build stages the game without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cathunter.entities import Collectible
from cathunter.sprites import _ANIM_SEQUENCES, draw_tuxedo_cat
from cathunter.title import AMBER, CREAM, INK, blend, star, wordmark


def png(surface):
    data = BytesIO()
    pygame.image.save(surface, data, "art.png")
    return "url(data:image/png;base64," + b64encode(data.getvalue()).decode() + ")"


def dusk():
    sky = pygame.Surface((480, 202))
    stops = [(0, INK), (76, (47, 36, 95)), (128, (115, 71, 148)),
             (167, (236, 121, 139)), (202, (255, 189, 121))]
    for (top, a), (bottom, b) in zip(stops, stops[1:]):
        for y in range(top, bottom):
            sky.fill(blend(a, b, (y-top)/(bottom-top)), (0, y, 480, 1))

    rng = random.Random(29)
    for _ in range(210):
        x, y = rng.randrange(480), rng.randrange(151)
        sky.set_at((x, y), rng.choice([(104, 92, 165), (172, 149, 207), CREAM]))
    for x, y, size in [(43, 82, 2), (120, 25, 1), (367, 86, 2), (462, 28, 1), (91, 112, 1)]:
        star(sky, x, y, size, CREAM)
    # Wind-swept cloud banks, with a narrow sunlit underside.
    for _ in range(26):
        x, y = rng.randint(-50, 470), rng.randint(98, 175)
        w = rng.randrange(23, 90)
        base = sky.get_at((0, y))[:3]
        for dx, dy, width in [(0, 0, w), (10, -2, w//2), (19, -4, w//4)]:
            sky.fill(blend(base, INK, .18), (x+dx, y+dy, width, 2))
        sky.fill(blend(base, AMBER, .35), (x-9, y+2, w+10, 1))
    return sky


def moon():
    s = pygame.Surface((66, 66), pygame.SRCALPHA)
    for radius, opacity in [(32, 10), (28, 17), (25, 23)]:
        pygame.draw.circle(s, (*CREAM, opacity), (33, 33), radius)
    disc = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(disc, (255, 216, 163), (33, 33), 22)
    pygame.draw.circle(disc, CREAM, (33, 32), 21)
    pygame.draw.circle(disc, (0, 0, 0, 0), (40, 25), 19)
    s.blit(disc, (0, 0))
    return s


def buildings(near):
    """Two tileable strips, scaled independently of the viewport width."""
    rng = random.Random(2 if near else 4)
    s = pygame.Surface((512, 84), pygame.SRCALPHA)
    wall, shade = ((48, 37, 83), (36, 29, 70)) if near else ((98, 59, 123), (81, 53, 115))
    lights = [(229, 137, 101), (200, 99, 125), (117, 104, 171)] if near else [(198, 108, 149)]
    x = 0
    while x < 512:
        w = rng.randint(19, 47) if near else rng.randint(11, 24)
        y = rng.randint(35, 75) if near else rng.randint(16, 62)
        s.fill(wall, (x, y, w, 84-y))
        s.fill(shade, (x+w*2//3, y, w//3+1, 84-y))
        s.fill(wall, (x+3, y-4, w//2, 4))
        if rng.random() < .4:
            s.fill(shade, (x+6, y-14, 1, 12))
            s.fill((255, 105, 120), (x+6, y-15, 1, 1))
        if near and rng.random() < .19:
            # Rooftop water tank on stilts
            for dx in (4, 15):
                s.fill(shade, (x+dx, y-11, 2, 11))
            s.fill(shade, (x+2, y-21, 16, 13))
            pygame.draw.polygon(s, shade, [(x, y-21), (x+10, y-26), (x+20, y-21)])
            s.fill(wall, (x+4, y-20, 2, 11))
        for wx in range(x+3, x+w-3, 5):
            for wy in range(y+4, 83, 6):
                if rng.random() < .37:
                    s.fill(rng.choice(lights), (wx, wy, 2, 3))
        x += w + rng.randrange(2, 6)
    return s


def parapet():
    s = pygame.Surface((96, 24))
    s.fill(INK)
    for x in range(0, 96, 32):
        s.fill((79, 51, 99), (x, 0, 31, 6))
        s.fill((255, 160, 114), (x, 0, 31, 2))
        s.fill((170, 84, 120), (x, 2, 31, 1))
        s.fill((41, 30, 68), (x, 8, 31, 6))
        s.fill((26, 21, 52), (x-16, 15, 31, 6))
    s.fill((26, 21, 52), (80, 15, 16, 6))
    return s


def intro_css():
    fps, frames = _ANIM_SEQUENCES["run"]
    count = len(frames)
    strip = pygame.Surface((32 * count, 24), pygame.SRCALPHA)
    for i in range(count):
        draw_tuxedo_cat(strip, 32*i+10, 10, 1, True, "run", (i+.5)/fps, rim_light=True)
    fish = pygame.Surface((24, 20), pygame.SRCALPHA)
    Collectible("loader", 12, 11, bob_phase=.8).draw(fish, 0, 0)
    layers = dict(sky=dusk(), moon=moon(), far=buildings(False), near=buildings(True),
                  roof=parapet(), logo=wordmark(), cat=strip, fish=fish)
    props = [f"--{key}: {png(image)};" for key, image in layers.items()]
    props.extend([f"--frames: {count};", f"--cycle: {count/fps:.3f}s;"])
    return "#cathunter-loader {" + "".join(props) + "}"
