"""The lookout. Layers for the animated cover at 480 x 270."""

from functools import lru_cache
import math
import random

import pygame

from cathunter.constants import CAT_SKINS

INK = (14, 12, 36)
CREAM = (255, 245, 211)
AMBER = (255, 194, 87)
LETTERS = {
    "C": ("011110","111111","110011","110000","110011","111111","011110"),
    "A": ("001100","011110","110011","110011","111111","110011","110011"),
    "T": ("111111","111111","001100","001100","001100","001100","001100"),
    "H": ("110011","110011","110011","111111","110011","110011","110011"),
    "U": ("110011","110011","110011","110011","110011","111111","011110"),
    "N": ("110011","111011","111011","111111","110111","110111","110011"),
    "E": ("111111","111111","110000","111110","110000","111111","111111"),
    "R": ("111110","111111","110011","111110","111100","110110","110011"),
}


def blend(a, b, u):
    return tuple(round(x+(y-x)*u) for x, y in zip(a, b))


def star(s, x, y, r, color):
    pygame.draw.line(s, color, (x-r, y), (x+r, y))
    pygame.draw.line(s, color, (x, y-r-1), (x, y+r+1))
    if r > 2:
        pygame.draw.rect(s, color, (x-1, y-1, 3, 3))


@lru_cache(maxsize=1)
def wordmark():
    art = pygame.Surface((246, 119), pygame.SRCALPHA)
    for word, scale, top, light, dark in [
        ("CAT", 8, 4, (255,255,242), (255,223,156)),
        ("HUNTER", 5, 69, (255,219,104), (255,121,62)),
    ]:
        width = (len(word)*7-1)*scale
        face = pygame.Surface((width+12, 7*scale), pygame.SRCALPHA)
        for y in range(7*scale):
            color = blend(light, dark, y/(7*scale-1))
            if y == 0:
                color = CREAM
            for i, letter in enumerate(word):
                for j, bit in enumerate(LETTERS[letter][y//scale]):
                    if bit == "1":
                        x = (i*7+j)*scale + (7*scale-y)//5
                        pygame.draw.rect(face, color, (x,y,scale,1))
        x = (246-face.get_width())//2 + (4 if word == "CAT" else 0)
        mask = pygame.mask.from_surface(face)
        for shade, offsets in [
            (INK, ((-3,1),(3,1),(0,-3),(-4,8),(2,8),(0,10))),
            ((144,48,71), ((-1,6),(-1,4))),
            ((230,77,59), ((0,2),)),
        ]:
            layer = mask.to_surface(setcolor=shade, unsetcolor=None)
            for dx, dy in offsets:
                art.blit(layer, (x+dx, top+dy))
        art.blit(face, (x,top))
    star(art, 25, 39, 4, AMBER)
    star(art, 211, 24, 3, CREAM)
    return art


@lru_cache(maxsize=1)
def sky(act):
    s = pygame.Surface((480,270))
    horizon = [(239,122,147), (248,117,89), (226,89,184), (252,168,111), (100,115,229)][act]
    for y in range(270):
        c = blend((18,17,55), (77,65,147), min(1,y/90))
        if y > 90:
            c = blend(c, horizon, min(1,(y-90)/82))
        pygame.draw.line(s,c,(0,y),(479,y))
    rng = random.Random(301)
    for _ in range(145):
        x, y = rng.randrange(480), rng.randrange(147)
        s.set_at((x,y),rng.choice([(124,117,198), (213,198,255), CREAM]))
    center = (354,92)
    for radius, opacity in [(92,13),(84,20),(78,30),(74,54)]:
        glow = pygame.Surface((190,190),pygame.SRCALPHA)
        pygame.draw.circle(glow,(*CREAM,opacity),(95,95),radius)
        s.blit(glow,(259,-3))
    pygame.draw.circle(s,(255,219,182),center,71)
    pygame.draw.circle(s,CREAM,center,69)
    for x,y,r in [(321,55,10),(311,68,5),(385,40,6),(400,66,12),(389,77,4),(304,100,8)]:
        pygame.draw.circle(s,(255,232,194),(x,y),r)
    return s


@lru_cache(maxsize=3)
def skyline(depth):
    s = pygame.Surface((560,270),pygame.SRCALPHA)
    rng = random.Random(421+depth)
    wall = [(133,73,133),(69,47,111),(29,24,65)][depth]
    lights = [(250,157,152),(255,170,112),(116,154,232)]
    x = 0
    while x < s.get_width():
        w = rng.randrange(11,26)+depth*7
        roof = rng.randrange(126,178)+depth*33
        pygame.draw.rect(s,wall,(x,roof,w,270-roof))
        pygame.draw.rect(s,wall,(x+3,roof-5,w//2,5))
        if rng.random() < .6:
            pygame.draw.line(s,wall,(x+6,roof-20),(x+6,roof))
            pygame.draw.rect(s,(255,105,113),(x+5,roof-21,2,2))
        for i in range(x+3,x+w-2,5):
            for j in range(roof+4,240,6):
                if rng.random()<.36:
                    pygame.draw.rect(s,rng.choice(lights[:depth+1]),(i,j,2,3))
        x += w+rng.randrange(1,7)
    return s


@lru_cache(maxsize=1)
def shade():
    s = pygame.Surface((310,270),pygame.SRCALPHA)
    for x in range(310):
        alpha = round(237*min(1,(310-x)/122))
        pygame.draw.line(s,(*INK,alpha),(x,0),(x,269))
    return s


def draw_hero(canvas, t, skin, y_offset):
    # Work at two screen pixels per brush pixel. Anchor paws to the roof.
    s = pygame.Surface((100,100),pygame.SRCALPHA)
    fur = CAT_SKINS[skin]["fur"]
    blue = blend(CAT_SKINS[skin]["fur_shade"],(82,92,172),.34)
    bib = CAT_SKINS[skin]["bib"]
    eye = CAT_SKINS[skin]["eye"]
    rim = (255,162,116)
    poly = lambda col, pts: pygame.draw.polygon(s,col,pts)
    line = lambda col, pts: pygame.draw.lines(s,col,False,pts)
    breath = round(math.sin(t*2.7))
    curl = round(3*math.sin(t*1.9))
    tail = [(61,78),(73,75),(80,65),(82,53),(87+curl,46),(92+curl,45),(96+curl,49)]
    pygame.draw.lines(s,blue,False,tail,7)
    pygame.draw.lines(s,fur,False,[(x,y+1) for x,y in tail],6)
    # Haunch and extended front paws
    poly(fur,[(35,51),(54,49),(72,64),(74,77),(67,85),(36,85),(32,78)])
    poly(blue,[(51,53),(62,55),(71,62),(73,68),(67,63),(62,62),(57,64)])
    poly(blue,[(56,67),(53,73),(55,80),(51,83),(50,74)])
    poly(bib,[(51,81),(60,81),(62,85),(46,85),(47,83)])
    poly(fur,[(27,51),(48,53),(45,84),(35,84),(34,67),(30,83),(23,83)])
    poly(bib,[(25,51),(44,55),(39,64),(38,61),(35,69),(31,62),(31,67),(26,61)])
    for x in (19,33):
        poly(bib,[(x,85),(x+1,82),(x+4,80),(x+10,81),(x+11,85)])
        line(blue,[(x+4,83),(x+4,85)])
    # Two windswept ends of the red collar
    for i in range(2):
        points = [(48+j,49+i*3-round(j*(.53-i*.19))+round((2+j*.065)*math.sin(t*5-j*.15+i))) for j in range(46-i*12)]
        poly((227,36,65) if not i else (157,27,61),points+[(x,y+5) for x,y in reversed(points)])
        line((255,99,74),points)
    # Raised ears, brow, cheek tufts and whiskers
    def face(col, pts):
        poly(col,[(x,y+breath) for x,y in pts])
    face(fur,[(20,33),(18,15),(32,25),(42,25),(57,13),(54,34),(56,42),
              (59,46),(54,46),(56,50),(46,53),(27,53),(17,48),(15,43),(17,42)])
    face(blue,[(19,17),(29,26),(22,29)])
    face(blue,[(40,26),(57,13),(54,32),(51,26),(53,20),(45,27)])
    face((223,97,116),[(46,28),(53,20),(51,31)])
    face((242,131,124),[(21,21),(26,26),(22,28)])
    face(blue,[(47,32),(53,35),(57,44),(51,42),(52,46),(45,42),(49,42)])
    face(blue,[(25,31),(31,28),(41,29),(36,30),(33,33),(30,31)])
    for x,y in [(21,36),(34,35)]:
        if t%5.1 > 4.94:
            face(eye,[(x,y+3),(x+6,y+2),(x+1,y+4)])
        else:
            face(eye,[(x,y),(x+7,y-1),(x+6,y+5),(x+3,y+7),(x,y+5)])
            face(INK,[(x+2,y),(x+3,y),(x+3,y+5),(x+2,y+4)])
            pygame.draw.rect(s,(255,255,252),(x+4,y+breath,2,2))
    face(bib,[(27,42),(31,42),(36,45),(44,45),(38,50),(26,51),(18,46),(24,46)])
    face((245,111,111),[(26,43),(31,43),(28,45)])
    line(INK,[(26,48+breath),(29,47+breath),(31,48+breath)])
    for x,dx in [(22,-13),(40,13)]:
        for i in range(2):
            line(bib,[(x,45+i*2+breath),(x+dx,43+i*6+breath)])
    face((223,37,58),[(23,50),(38,52),(53,48),(51,54),(37,56),(24,54)])
    face(AMBER,[(30,53),(34,54),(34,57),(31,59),(29,56)])
    line(rim,[(18,17+breath),(20,32+breath),(16,41+breath)])
    canvas.blit(pygame.transform.scale_by(s,2),(270,30+y_offset))


def draw_lookout(canvas, t, act, skin):
    # Camera settles on the rooftop while the more distant lights drift slowly.
    rise = round(28*max(0,1-t/2.1)**3)
    canvas.blit(sky(act),(0,0))
    for x,y,phase in [(248,31,0),(282,63,2),(436,29,4),(460,83,1),(226,97,3)]:
        star(canvas,x,y,round(1.6+math.sin(phase+t*2)),CREAM)
    for i in range(9):
        x = int((i*127-t*(5+i%4))%610)-100
        y = 49+(i*43)%96
        color = (255,198,173) if y>100 else (166,142,209)
        for dx,dy,w in [(0,0,74),(23,-3,36),(60,4,30)]:
            pygame.draw.rect(canvas,color,(x+dx,y+dy,w,2))
    for layer in range(3):
        offset = round((1+math.sin(t*.16))*(layer+1)*12)
        canvas.blit(skyline(layer),(-offset,(layer+1)*rise//5))
    canvas.blit(shade(),(0,0))
    draw_hero(canvas,t,skin,rise)
    y = 202+rise
    pygame.draw.rect(canvas,INK,(285,y,195,80))
    for x in range(285,490,33):
        pygame.draw.rect(canvas,(70,52,102),(x,y,32,8))
        pygame.draw.rect(canvas,(235,126,122),(x,y,32,2))
        pygame.draw.rect(canvas,(40,31,74),(x+4,y+12,28,3))
    # A pair of mutants watches through a grate under the ledge.
    pygame.draw.rect(canvas,(44,36,79),(320,y+18,121,32))
    pygame.draw.rect(canvas,(7,6,21),(322,y+20,117,30))
    for x, phase in [(343,0),(401,3)]:
        if (t+phase)%6.9 < 6.7:
            look = round(2*math.sin(t*1.2+phase))
            for side in (-1,1):
                px = x+look+side*5
                pygame.draw.line(canvas,(250,60,101),(px,y+29),(px+side*3,y+28),2)
                canvas.set_at((px,y+29),CREAM)
    for x in range(326,438,29):
        pygame.draw.rect(canvas,(37,30,65),(x,y+20,4,26))
    for i in range(20):
        x = 235+int((i*71+t*14)%246)
        y = 244-int((i*109+t*(12+i%7))%172)
        if not (300<x<398 and 55<y<168):
            pygame.draw.rect(canvas,AMBER if i%3 else CREAM,(x,y,1+i%2,2))
    canvas.blit(wordmark(),(6,10+rise//3))


def option_rect(index, count):
    return pygame.Rect(22, (145 if count>2 else 158)+index*(24 if count>2 else 32), 214, 23 if count>2 else 27)

