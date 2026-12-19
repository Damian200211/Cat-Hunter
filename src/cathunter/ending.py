"""The last supper on the station's observation deck."""

from functools import lru_cache
import math
import random

import pygame

from cathunter.narration import TIMES
from cathunter.renderer import draw_text_pop
from cathunter.sprites import draw_mutated_rat, draw_tuxedo_cat
from cathunter.title import CREAM, AMBER, INK, blend, star


VOICE_AT = 6.2
LIGHT_AT = VOICE_AT + TIMES["home"][0] + .52  # "Which of those lights..."
DURATION = VOICE_AT + TIMES["home"][-1] + 1.2
CUES = ((1.15, "jump"), (1.95, "land_hard"), (2.42, "boss_warn"), (2.95, "break"),
        (3.46, "bite"), (3.88, "bite"), (4.23, "bite"), (4.71, "spit"), (5.05, "fish"))


def ease(t):
    u = max(0, min(1, t))
    return u*u*(3-2*u)


@lru_cache(maxsize=1)
def orbit():
    s = pygame.Surface((240, 135))
    rng = random.Random(109)
    for y in range(135):
        s.fill(blend((8, 9, 30), (77, 38, 99), min(1, y/90)), (0, y, 240, 1))
    for _ in range(185):
        s.set_at((rng.randrange(240), rng.randrange(96)), rng.choice([CREAM, (100, 107, 184), (177, 168, 253)]))
    for x in range(240):
        y = horizon(x)
        for dy, col in [(-5,(50,53,126)),(-3,(60,96,175)),(-1,(90,196,246)),
                        (0,(214,254,255)),(1,(58,151,213)),(4,(37,96,164)),
                        (9,(31,64,130)),(16,(25,45,100)),(29,(22,31,74))]:
            s.fill(col, (x, y+dy, 1, 90))
    # Coastal lights emerge from the night side, below the blue atmospheric rim.
    for _ in range(31):
        x = rng.randrange(240)
        y = horizon(x) + rng.randint(7, 39)
        for _ in range(14):
            x += rng.randint(-2, 2)
            y += rng.choice([-1, 0, 1])
            if 0 <= x < 240 and horizon(x)+4 < y < 130:
                s.set_at((x, y), rng.choice([AMBER, CREAM, (204, 122, 113)]))
    for i in range(28):
        x = rng.randrange(200)
        y = horizon(x) + rng.randint(2, 16)
        s.fill((104, 165, 213), (x, y, rng.randint(3, 14), 1))
    return s


def horizon(x):
    return 44 + round((x-169)**2/490)


def deck(s, floor):
    s.fill((13, 14, 37), (0, floor, 240, 55))
    for x in range(0, 240, 24):
        s.fill((56, 65, 109), (x, floor, 23, 5))
        s.fill((151, 201, 237), (x, floor, 23, 1))
        s.fill((78, 96, 144), (x+2, floor+2, 16, 1))
        s.fill((64, 214, 241), (x+7, floor+6, 9, 1))
        s.fill((35, 36, 69), (x+2, floor+10, 20, 6))
    for x in [6, 221]:
        s.fill((18, 18, 45), (x, 0, 13, floor))
        s.fill((41, 38, 78), (x+3, 0, 6, floor))
        for y in range(13, floor, 19):
            s.fill((65, 77, 127), (x-1, y, 15, 4))
            s.fill((225, 113, 143), (x+3, y+1, 3, 1))


def crown(s, t, floor):
    u = min(1, (t-2.95)/1.35)
    x = round(150 + 42*u)
    bounce = max(0, 1-abs(t-4.47)/.17)
    y = floor - 4 - round(21*(1-u) + 32*4*u*(1-u) + 5*bounce)
    jewel = pygame.Surface((13, 9), pygame.SRCALPHA)
    pygame.draw.polygon(jewel, AMBER, [(0,1),(4,4),(6,0),(8,4),(12,1),(10,8),(2,8)])
    jewel.fill((175, 78, 52), (2,7,9,2))
    jewel.fill((232, 61, 122), (5,4,3,3))
    jewel.set_at((5,4), CREAM)
    jewel = pygame.transform.rotate(jewel, round(720*u))
    s.blit(jewel, jewel.get_rect(center=(x,y)))
    if t > 5 and t%3 < .21:
        star(s, x+4, y-3, 1, CREAM)


def supper(s, t, skin, floor):
    # The Emperor's armour bursts apart, leaving a morsel and a very large crown.
    if t < 2.95:
        shake = round(math.sin(t*53)) if t > 2.4 else 0
        draw_mutated_rat(s, 146+shake, floor-24, 30, 24, "rat_overlord", -1, t,
                         telegraph=t > 2.4, state="hurt")
    else:
        crown(s, t, floor)
        u = t - 2.95
        if u < .8:
            for i in range(22):
                x = round(157+math.cos(i*3.8)*u*60)
                y = round(floor-12-(32+i*3)*u+104*u*u)
                if y < floor:
                    s.fill((247, 124, 242) if i%2 else CREAM, (x,y,2,2))
        if t < 4.3:
            # The two bites pull the rat headfirst into the mouth.
            gulp = ease((t-3.5)/.33) + ease((t-3.95)/.33)
            rat_x = 149 - round(10*gulp)
            s.set_clip((144, 0, 96, floor))
            draw_mutated_rat(s, rat_x, floor-10-round(5*min(1,gulp)), 14, 10, "stalker", -1, t)
            s.set_clip(None)
        if 4.10 < t < 4.8:
            length = round(13*(1-ease((t-4.18)/.62)))
            for k in range(length):
                s.set_at((144+k, floor-9+round(k*.25*math.sin(k*.5+t*16))), (246, 131, 163))

    x, y, state, tick = 135, floor, "idle", t
    if t < 1.15:
        x = 38 + round(48*t)
        state = "run"
    elif t < 1.95:
        p = (t-1.15)/.8
        x = 93 + round(42*p)
        y -= round(4*21*p*(1-p))
        state = "jump" if p < .48 else "fall"
    elif t < 2.15:
        state, tick = "land", t-1.95
    elif t < 3.46:
        state = "crouch"
    elif t < 4.59:
        state = "bite"
        tick = min(.16, (t-(3.46 if t<3.88 else 3.88 if t<4.23 else 4.23))*.48)
    elif t >= 5.25:
        state, tick = ("sit_trans", t-5.25) if t < 5.58 else ("sit", t-5.58)
    draw_tuxedo_cat(s, x-6, y-14, 1, True, state, tick, skin=skin, rim_light=True, hard_landing=True)
    if 4.82 < t < 5.16:
        s.fill((255, 133, 147), (x+2, floor-10, 2, 2))
    if 5.1 < t < 5.9:
        star(s, x+10, floor-22-round((t-5.1)*9), 1, AMBER)


def draw_ending(canvas, game, *, still=False):
    t = DURATION - .6 if still else game.ending_time
    scene = pygame.Surface((240, 135))
    scene.blit(orbit(), (0, 0))
    for i in range(7):
        star(scene, (31+i*63)%220, 13+(i*73)%27, int(math.sin(t*3+i)>.65), CREAM)
    if LIGHT_AT - 1.8 < t < LIGHT_AT:
        u = 1 - (LIGHT_AT-t)/1.8
        x, y = round(42+119*u), round(12+27*u)
        for i in range(15):
            color = blend(CREAM, (64, 53, 123), i/15)
            scene.set_at((x-i, y-round(i*.23)), color)
    if LIGHT_AT <= t < DURATION - .7:
        # A single warm light answers the last question.
        star(scene, 184, 60, round(1+math.sin(t*4)), AMBER)
    reveal = ease((t-5)/2.4)
    floor = 95 + round(13*reveal)
    deck(scene, floor)
    supper(scene, t, game.selected_skin, floor)
    # Push into the bite, then pull back to show the city lights far below.
    close = ease((t-1.6)/1.55) * (1-reveal)
    width = 240 - 112*close
    camera = pygame.Rect(round(88*close), round(44*close), round(width), round(width*9/16))
    pygame.transform.scale(scene.subsurface(camera), canvas.get_size(), canvas)
    canvas.fill(INK, (0,0,480,16))
    canvas.fill(INK, (0,232,480,38))
    if game.narrator.caption:
        draw_text_pop(canvas, game.narrator.caption, game.font_md, CREAM, 240, 243)
    elif t < 2:
        draw_text_pop(canvas, "SPACE / ENTER / TAP    SKIP", game.font_sm, (173,169,207), 240, 245)
    fade = 1 - min(ease(t/.55), ease((DURATION-t)/.6))
    if fade:
        cover = pygame.Surface(canvas.get_size())
        cover.fill(INK)
        cover.set_alpha(round(fade*255))
        canvas.blit(cover, (0,0))

