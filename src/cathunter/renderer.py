"""World, biome, HUD, and transition rendering helpers for CatHunter."""

from __future__ import annotations

import math
import pygame

from cathunter.constants import (
    BIOME_STYLES,
    COL_DASH_EMPTY,
    COL_DASH_READY,
    COL_GOLD,
    COL_MOON,
    COL_RAT_ELECTRIC,
    COL_RAT_PLASMA,
    COL_RAT_SPINE,
    COL_SPIKE,
    COL_SPIKE_TIP,
    COL_TOXIC_BRIGHT,
    COL_TOXIC_DARK,
    COL_UI_BG,
    COL_UI_TEXT,
    TILE_SIZE,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
)
from cathunter.sprites import draw_cat_food_bowl, draw_tuxedo_cat


_TEXT_CACHE: dict[tuple, pygame.Surface] = {}
_SKY_CACHE: dict[tuple, pygame.Surface] = {}
_SEWER_BRICK_CACHE: pygame.Surface | None = None
_SPACE_HORIZON_CACHE: dict[tuple[int, int], pygame.Surface] = {}
_LEVEL_TILE_CACHE: dict[tuple, pygame.Surface] = {}


def draw_text_outlined(
    canvas: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    x: int,
    y: int,
    shadow_offset: int = 1,
    center: bool = False,
    outline_color: tuple[int, int, int] = (6, 8, 16),
) -> int:
    """Render crisp outlined text with drop shadow. Returns rendered width."""
    key = (id(font), text, color, outline_color, shadow_offset)
    cached = _TEXT_CACHE.get(key)
    if cached is None:
        main = font.render(text, True, color)
        outline = font.render(text, True, outline_color)
        mw, mh = main.get_size()
        pad_r = max(1, shadow_offset)
        pad_b = max(1, shadow_offset + 1)
        surf = pygame.Surface((mw + 1 + pad_r, mh + 1 + pad_b), pygame.SRCALPHA)
        offsets = {(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)}
        if shadow_offset > 0:
            offsets.add((shadow_offset, shadow_offset))
            offsets.add((shadow_offset, shadow_offset + 1))
        for ox, oy in offsets:
            surf.blit(outline, (1 + ox, 1 + oy))
        surf.blit(main, (1, 1))
        if len(_TEXT_CACHE) >= 256:
            _TEXT_CACHE.clear()
        _TEXT_CACHE[key] = (surf, mw)
        cached = (surf, mw)
    surf, mw = cached
    draw_x = x - mw // 2 if center else x
    canvas.blit(surf, (draw_x - 1, y - 1))
    return mw


def draw_text_pop(
    canvas: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    cx: int,
    y: int,
    shadow_offset: int = 2,
) -> None:
    """Render centered text with a dark outline and drop shadow."""
    draw_text_outlined(canvas, text, font, color, cx, y, shadow_offset=shadow_offset, center=True)


def _draw_sewer_bg(canvas, style, stage, cam_x, cam_y, spores):
    global _SEWER_BRICK_CACHE
    if _SEWER_BRICK_CACHE is None:
        brick = (24, 43, 42)
        bricks = pygame.Surface((VIRTUAL_WIDTH + 64, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        for row in range(2, 24):
            off = (row % 2) * 16
            for x in range(-32, VIRTUAL_WIDTH + 32, 32):
                pygame.draw.rect(bricks, brick, (x + off + 32, row * 12, 31, 11), 1)
        _SEWER_BRICK_CACHE = bricks
    canvas.blit(_SEWER_BRICK_CACHE, (-32 - int(cam_x * 0.09) % 32, 0))
    glow = [(60, 103, 79), (40, 103, 115), (105, 65, 54)][stage]
    for x in range(42 - int(cam_x*.19)%122, 540, 122):
        y = 102 - round(cam_y*.2)
        for radius, color in ((45,(14,26,30)), (42,(37,54,51)), (36,(10,24,29)), (31,(16,34,36))):
            pygame.draw.circle(canvas,color,(x,y),radius)
            pygame.draw.rect(canvas,color,(x-radius,y,radius*2,195))
        for i in range(9):
            a = math.pi*i/8
            pygame.draw.line(canvas, (16,30,32), (x+round(36*math.cos(a)),y-round(36*math.sin(a))),
                             (x+round(43*math.cos(a)),y-round(43*math.sin(a))),2)
        for dx in range(-24, 25, 8):
            pygame.draw.rect(canvas, (11,25,28), (x+dx,y-17,3,195))
        for dx in (-45, 36):
            pygame.draw.rect(canvas,(50,65,58),(x+dx-2,y,14,4))
        for r in (14,10,6):
            pygame.draw.circle(canvas, tuple(c*(18-r)//12 for c in glow), (x,y-8),r)
        pygame.draw.rect(canvas,(144,176,130) if stage!=2 else (214,110,76),(x-2,y-11,4,6))
        if stage==2:
            for dx in (-12,-6):
                pygame.draw.rect(canvas,(189,62,71),(x+dx,y+54,2,2))
    py = 44-round(cam_y*.30)
    for offset, color, width in ((0,(9,18,24),12),(1,(33,58,54),8),(2,glow,2)):
        pygame.draw.rect(canvas,color,(0,py+offset,480,width))
    for x in range(32 - int(cam_x*.3)%94, 490, 94):
        pygame.draw.rect(canvas,(13,24,29),(x-1,py-3,10,18))
        pygame.draw.rect(canvas,(62,79,72),(x,py-2,7,15))
        pygame.draw.rect(canvas,(90,105,87),(x+1,py,4,2))
        for j in range(4):
            pygame.draw.rect(canvas,(41,75,56),(x+11+j*4,py+9,3,4+(x%3+j*7)%14))
    for sx, sy, _ in spores[:14]:
        dy = int((VIRTUAL_HEIGHT - sy) * 1.4) % VIRTUAL_HEIGHT
        pygame.draw.line(canvas,glow,(int(sx),dy),(int(sx),dy+4))


def _draw_lab(canvas, stage, cam_x, time):
    """Containment cylinders in front of the skyline, with broken seals in the meltdown."""
    tint = (39, 107, 106) if stage==7 else (132, 48, 80)
    for x in range(24-int(cam_x*.32)%142,530,142):
        pygame.draw.rect(canvas,(15,17,39),(x-19,0,38,270))
        pygame.draw.rect(canvas,(37,35,65),(x-16,0,32,250))
        for y in (57,170):
            pygame.draw.rect(canvas,(10,18,36),(x-20,y,40,78),border_radius=7)
            pygame.draw.rect(canvas,tuple(c//2 for c in tint),(x-16,y+6,32,65),border_radius=6)
            pygame.draw.rect(canvas,tint,(x-13,y+10,2,53))
            for i in range(6):
                by=y+62-int((time*12+i*13+x)%48)
                pygame.draw.circle(canvas,tint,(x-7+i*3,by),i%2+1,1)
            by=y+36+round(3*math.sin(time*2+x))
            pygame.draw.ellipse(canvas,(17,22,41),(x-9,by-6,16,11))
            pygame.draw.circle(canvas,(17,22,41),(x+5,by-5),4)
            pygame.draw.lines(canvas,(17,22,41),False,[(x-6,by),(x-9,by+8),(x+2,by+12)],2)
            if stage==8:
                pygame.draw.lines(canvas,tint,False,[(x+9,y+6),(x-5,y+23),(x+5,y+28),(x-9,y+47)])
            for dy in (3,68):
                pygame.draw.rect(canvas,(46,49,78),(x-17,y+dy,34,6))
                pygame.draw.rect(canvas,tint,(x-5,y+dy+2,10,2))


def _draw_city_tower_bg(
    canvas: pygame.Surface,
    biome: str,
    style: dict,
    bg_top: tuple[int, int, int],
    alt: float,
    lvl_idx: int,
    cam_x: float,
    cam_y: float,
    global_time: float,
    spores: list[list[float]],
) -> None:
    mx = int(390 - cam_x * 0.05)
    my = int(76 - alt * 44 - cam_y * 0.05)
    pygame.draw.circle(canvas, COL_MOON, (mx, my), 15)
    pygame.draw.circle(canvas, bg_top, (mx - 6, my - 3), 12)

    if lvl_idx == 6:
        cx_clk = int(260 - cam_x * 0.10)
        pygame.draw.rect(canvas, (28, 28, 56), (cx_clk - 26, 56, 52, VIRTUAL_HEIGHT - 56))
        pygame.draw.polygon(canvas, (28, 28, 56), [(cx_clk - 30, 56), (cx_clk, 20), (cx_clk + 30, 56)])
        pygame.draw.circle(canvas, (245, 224, 150), (cx_clk, 88), 16)
        pygame.draw.circle(canvas, (35, 32, 60), (cx_clk, 88), 14, 2)
        pygame.draw.line(canvas, (35, 32, 60), (cx_clk, 88), (cx_clk, 77), 2)
        pygame.draw.line(canvas, (35, 32, 60), (cx_clk, 88), (cx_clk + 8, 92), 2)

    for i in range(-1, 12):
        px = int((i * 58 - cam_x * 0.18) % (VIRTUAL_WIDTH + 70)) - 35
        h = 65 + (i * 41) % 90
        w = 34 if biome == "city" else 22
        pygame.draw.rect(canvas, style["parallax_far"], (px, VIRTUAL_HEIGHT - h, w, h))
        if biome == "city":
            if i % 3 == 0:
                pygame.draw.rect(canvas, (245, 85, 145), (px + 4, VIRTUAL_HEIGHT - h - 3, w - 8, 2))
            for wy in range(VIRTUAL_HEIGHT - h + 8, VIRTUAL_HEIGHT - 16, 12):
                if (i + wy) % 3 != 0:
                    pygame.draw.rect(canvas, (143, 113, 87), (px + 6, wy, 4, 5))
                    pygame.draw.rect(canvas, (68, 113, 161), (px + 18, wy, 4, 5))
        else:
            pygame.draw.line(canvas, style["parallax_mid"], (px, VIRTUAL_HEIGHT - h), (px + w, VIRTUAL_HEIGHT), 1)
            pygame.draw.line(canvas, style["parallax_mid"], (px + w, VIRTUAL_HEIGHT - h), (px, VIRTUAL_HEIGHT), 1)
            if int(global_time * 2.4 + i) % 2 == 0:
                pygame.draw.circle(canvas, (255, 70, 90), (px + w // 2, VIRTUAL_HEIGHT - h - 2), 2)

    if biome == "city":
        for sx, sy, spd in spores[:18]:
            rx = int((sx - global_time * 24) % VIRTUAL_WIDTH)
            ry = int((VIRTUAL_HEIGHT - sy + global_time * spd * 3.5) % VIRTUAL_HEIGHT)
            pygame.draw.line(canvas, (115, 155, 210), (rx, ry), (rx - 2, ry + 5), 1)
    else:
        for sx, sy, spd in spores[:12]:
            wx = int((sx - global_time * (spd * 5.0)) % VIRTUAL_WIDTH)
            pygame.draw.line(canvas, (175, 155, 225), (wx, int(sy)), (wx + 12, int(sy)), 1)


def _draw_clouds_bg(
    canvas: pygame.Surface,
    style: dict,
    alt: float,
    cam_x: float,
    cam_y: float,
    global_time: float,
    clouds: list[tuple[float, float, int, float]],
    spores: list[list[float]],
) -> None:
    sx = int(385 - cam_x * 0.04)
    sy = int(72 - (alt - 0.65) * 44)
    pygame.draw.circle(canvas, (255, 245, 195), (sx, sy), 18)
    pygame.draw.circle(canvas, (255, 250, 225), (sx, sy), 12)
    for i in range(-1, 8):
        mx0 = int((i * 85 - cam_x * 0.08) % (VIRTUAL_WIDTH + 90)) - 45
        mh = 26 + (i * 19) % 20
        pygame.draw.polygon(
            canvas,
            (118, 156, 208),
            [(mx0, 224), (mx0 + 44, 224 - mh), (mx0 + 88, 224)],
        )
    for cx0, cy0, cw, spd in clouds:
        px = int((cx0 - cam_x * 0.15 - global_time * spd) % (VIRTUAL_WIDTH + 90)) - 45
        py = int(cy0 - cam_y * 0.12)
        pygame.draw.ellipse(canvas, style["parallax_far"], (px, py, cw, 16))
        pygame.draw.ellipse(canvas, style["parallax_mid"], (px + 6, py - 5, cw - 10, 14))
    for sx_p, sy_p, spd in spores[:10]:
        wx = int((sx_p - global_time * spd * 4.5) % VIRTUAL_WIDTH)
        pygame.draw.line(canvas, (245, 250, 255), (wx, int(sy_p)), (wx + 10, int(sy_p)), 1)


def _draw_space_bg(canvas, stage, cam_x, global_time, spores):
    # Sparse two-tone star clusters, a banded planet and a backlit atmospheric rim.
    for i in range(58):
        x = int(i*173 - cam_x*.07) % 500
        y = 58 + (i*23)%67 - x//9
        pygame.draw.ellipse(canvas, (38,25,66) if i%2 else (29,24,56), (x-28,y,38+i%27,4+i%9))
    for i in range(65):
        x, y = int(i*127-cam_x*.05)%480, (i*79)%210
        if i%8==0:
            pygame.draw.line(canvas,(92,107,171),(x-2,y),(x+2,y))
            pygame.draw.line(canvas,(92,107,171),(x,y-2),(x,y+2))
        canvas.set_at((x,y),(181,208,240))
    px, py = int(383-cam_x*.055), 69
    pygame.draw.circle(canvas,(72,49,115),(px,py),26)
    pygame.draw.circle(canvas,(122,76,165),(px-3,py-2),23)
    for dy, width in ((-14,15),(-8,20),(2,19),(9,17)):
        pygame.draw.line(canvas,(153,98,177),(px-width,py+dy),(px+width-4,py+dy),2)
    pygame.draw.circle(canvas,(61,43,100),(px+8,py+3),18)
    pygame.draw.arc(canvas,(133,191,224),(px-43,py-6,86,14),math.pi*.87,math.pi*2.13,2)
    for sx, sy, _ in spores:
        canvas.set_at((int(sx)%480,int(sy)%270),(147,120,189))
    # The planet recedes under the station as the climb continues (cached per stage).
    horizon = {11:117,12:157,13:186,14:208}[stage]
    hkey = (stage, horizon)
    hsurf = _SPACE_HORIZON_CACHE.get(hkey)
    if hsurf is None:
        hsurf = pygame.Surface((480, 270), pygame.SRCALPHA)
        for x in range(0, 480, 3):
            y = horizon + int((x - 240) ** 2 / 840)
            if y >= 270:
                continue
            for dy, col in ((0,(27,62,117)),(3,(72,146,197)),(5,(138,205,219)),(7,(37,96,160)),(17,(29,67,134)),(36,(22,46,96))):
                pygame.draw.rect(hsurf, col, (x, y + dy, 3, 140))
        _SPACE_HORIZON_CACHE[hkey] = hsurf
    canvas.blit(hsurf, (0, 0))
    if stage in (13,14):
        for x in range(32-int(cam_x*.22)%114,540,114):
            if stage==13:
                for j in range(4):
                    cx,cy=x+j*16,130+10*(j%2)
                    pts=[(cx+round(11*math.cos(i*math.pi/3)),cy+round(11*math.sin(i*math.pi/3))) for i in range(6)]
                    pygame.draw.polygon(canvas,(73,37,86),pts,2)
                    pygame.draw.circle(canvas,(99,45,103),(cx,cy),3)
            else:
                pygame.draw.polygon(canvas,(30,21,58),[(x-26,270),(x-14,113),(x,61),(x+14,113),(x+26,270)])
                pygame.draw.lines(canvas,(83,49,111),False,[(x-9,202),(x,92),(x+9,202)],2)
                pygame.draw.polygon(canvas,(141,75,127),[(x-5,78),(x,67),(x+5,78),(x,88)])


def draw_biome_background(
    canvas: pygame.Surface,
    biome: str,
    alt: float,
    lvl_idx: int,
    cam_x: float,
    cam_y: float,
    global_time: float,
    stars: list[tuple[int, int, float]],
    clouds: list[tuple[float, float, int, float]],
    spores: list[list[float]],
) -> None:
    """Draw the gradient sky, starfield, and parallax backdrop for `biome`."""
    style = BIOME_STYLES[biome]
    bg_top = style["bg_top"]
    bg_bot = style["bg_bottom"]

    if lvl_idx == 11:
        bg_top, bg_bot = (15, 18, 57), (69, 91, 149)
    if biome == "clouds" and alt > 0.75:
        blend = (alt - 0.75) / 0.25
        bg_top = (
            int(bg_top[0] * (1 - 0.70 * blend)),
            int(bg_top[1] * (1 - 0.70 * blend)),
            int(bg_top[2] * (1 - 0.45 * blend)),
        )

    sky_key = (bg_top, bg_bot)
    sky_surf = _SKY_CACHE.get(sky_key)
    if sky_surf is None:
        sky_surf = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))
        bh = VIRTUAL_HEIGHT // 30
        for band in range(30):
            t = band / 29.0
            r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
            g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
            b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
            pygame.draw.rect(sky_surf, (r, g, b), (0, band * bh, VIRTUAL_WIDTH, bh))
        if len(_SKY_CACHE) >= 32:
            _SKY_CACHE.clear()
        _SKY_CACHE[sky_key] = sky_surf
    canvas.blit(sky_surf, (0, 0))

    if biome == "clouds" and lvl_idx in (11, 12) and (global_time % 5.5) > 5.36:
        flash = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        flash.fill((220, 235, 255, 45))
        canvas.blit(flash, (0, 0))

    if biome in ("tower", "space") or (biome == "clouds" and alt > 0.75):
        star_limit = VIRTUAL_HEIGHT if biome == "space" else int(VIRTUAL_HEIGHT * 0.50)
        for idx_s, (sx, sy, spd) in enumerate(stars):
            if sy < star_limit:
                twinkle = math.sin(global_time * spd + sx)
                if twinkle > -0.2:
                    px = int((sx - cam_x * 0.04) % VIRTUAL_WIDTH)
                    bright = 250 if twinkle > 0.6 else 165
                    col = (bright, bright, 255) if idx_s % 5 != 0 else (255, 225, 190)
                    canvas.set_at((px, sy), col)

    if lvl_idx == 11:
        _draw_space_bg(canvas, lvl_idx, cam_x, global_time, spores)
    elif biome == "sewer":
        _draw_sewer_bg(canvas, style, lvl_idx, cam_x, cam_y, spores)
    elif biome == "industrial":
        _draw_industrial_bg(canvas, lvl_idx, cam_x, global_time, spores)
    elif biome == "aerospace":
        _draw_aerospace_bg(canvas, style, cam_x, global_time, spores)
    elif biome in ("city", "tower"):
        _draw_city_tower_bg(canvas, biome, style, bg_top, alt, lvl_idx, cam_x, cam_y, global_time, spores)
        if lvl_idx in (7, 8):
            _draw_lab(canvas, lvl_idx, cam_x, global_time)
    elif biome == "clouds":
        _draw_clouds_bg(canvas, style, alt, cam_x, cam_y, global_time, clouds, spores)
    elif biome == "space":
        _draw_space_bg(canvas, lvl_idx, cam_x, global_time, spores)


def _draw_industrial_bg(canvas, stage, cam_x, time, spores):
    """Subway cars, refinery stacks and turbine ducts share a steel frame."""
    steel = (43, 39, 51)
    for y in (53, 154):
        pygame.draw.rect(canvas, (28, 25, 35), (0, y, 480, 11))
        pygame.draw.rect(canvas, (72, 56, 58), (0, y+2, 480, 2))
    if stage == 3:
        for x in range(-int(cam_x*.14+time*30)%136-136, 480, 136):
            pygame.draw.rect(canvas, (53, 55, 71), (x, 100, 132, 66), border_radius=6)
            pygame.draw.rect(canvas, (142, 87, 52), (x, 141, 132, 3))
            for dx in range(8, 126, 20):
                pygame.draw.rect(canvas, (24, 30, 45), (x+dx, 110, 16, 24), border_radius=3)
                pygame.draw.rect(canvas, (71, 101, 120), (x+dx+2, 113, 12, 16))
                pygame.draw.line(canvas, (113, 127, 132), (x+dx+3, 121), (x+dx+10, 114))
    for x in range(24-round(cam_x*.24)%110, 535, 110):
        pygame.draw.rect(canvas, (21, 21, 34), (x-15, 0, 30, 270))
        pygame.draw.rect(canvas, steel, (x-11, 0, 22, 270))
        for y in range(28, 270, 32):
            pygame.draw.lines(canvas, (69, 59, 65), False, [(x-10,y),(x+10,y+16),(x-10,y+32)], 2)
        if stage == 3:
            pygame.draw.rect(canvas, (127, 88, 57), (x-18, 62, 36, 4))
            pygame.draw.rect(canvas, (205, 151, 87), (x-11, 66, 22, 2))
        elif stage == 4:
            for dx in (-32, 20):
                pygame.draw.rect(canvas, (55, 51, 60), (x+dx, 16, 14, 260))
                pygame.draw.rect(canvas, (87, 73, 62), (x+dx+2, 16, 3, 260))
                for y in (50, 115, 180):
                    pygame.draw.rect(canvas, (38, 36, 49), (x+dx-2, y, 18, 6))
                    pygame.draw.rect(canvas, (126, 92, 57), (x+dx-1, y, 16, 1))
        else:
            for y in (83, 189):
                pygame.draw.circle(canvas, (20, 22, 33), (x,y), 38)
                pygame.draw.circle(canvas, (83, 70, 71), (x,y), 34, 2)
                for i in range(6):
                    a = time*1.4 + i*math.pi/3
                    points = [(x+round(math.cos(a+b)*r),y+round(math.sin(a+b)*r))
                              for r,b in ((5,0),(29,.2),(28,.69),(6,.32))]
                    pygame.draw.polygon(canvas, (53, 52, 69), points)
                pygame.draw.circle(canvas, (129, 78, 51), (x,y), 6)
    for x, y, _ in spores[:12]:
        pygame.draw.circle(canvas, (165, 112, 64), (round(x), int(y-time*6)%270), 1)


def _draw_aerospace_bg(canvas, style, cam_x, global_time, spores):
    """One large launch vehicle behind the gantries."""
    x = 344-round(cam_x*.17)
    for dx in (-23, 23, 0):
        w = 19 if dx else 34
        y = 118 if dx else 68
        left = x+dx-w//2
        pygame.draw.polygon(canvas, (151, 68, 86), [(left,y),(x+dx,y-32),(left+w-1,y)])
        pygame.draw.rect(canvas,(101, 115, 145),(left,y,w,226-y))
        pygame.draw.rect(canvas,(137, 149, 168),(left+3,y,w//3,226-y))
        for band in (y+3, y+34, 195, 215):
            pygame.draw.rect(canvas,(139, 64, 84),(left,band,w,5))
    pygame.draw.circle(canvas,(37, 59, 82),(x,88),8)
    pygame.draw.circle(canvas,(106, 159, 181),(x,88),5)
    for gx in range(60-round(cam_x*.29)%144, 506, 144):
        for dx in (-16,16):
            pygame.draw.rect(canvas,style["parallax_far"],(gx+dx, 42, 4, 228))
        for y in range(42,270,32):
            pygame.draw.line(canvas,style["parallax_mid"],(gx-15,y),(gx+16,y+32),2)
            pygame.draw.line(canvas,style["parallax_mid"],(gx+16,y),(gx-15,y+32),2)
            pygame.draw.rect(canvas,(37,42,67),(gx-20,y,42,4))
        if int(global_time*2)%2:
            pygame.draw.rect(canvas,(216, 93, 91),(gx-2,38,5,4))


_SPIKE_TIPS = {
    "space": COL_RAT_PLASMA,
    "clouds": COL_GOLD,
    "tower": COL_DASH_READY,
    "industrial": (255, 168, 58),
    "aerospace": (255, 92, 92),
}

_POOL_COLORS = {
    "space": ((85, 22, 96), COL_RAT_PLASMA),
    "clouds": ((72, 104, 158), COL_GOLD),
    "tower": ((28, 72, 108), COL_DASH_READY),
    "industrial": ((44, 118, 44), (156, 255, 86)),
    "aerospace": ((140, 42, 28), (255, 196, 82)),
    "city": ((30, 34, 62), (245, 110, 155)),
    "sewer": (COL_TOXIC_DARK, COL_TOXIC_BRIGHT),
}


def _draw_solid_tile(
    canvas: pygame.Surface,
    biome: str,
    style: dict,
    gx: int,
    sx: int,
    sy: int,
    top_open: bool,
) -> None:
    t_dark, t_mid, t_light = style["tile_dark"], style["tile_mid"], style["tile_light"]
    if biome == "clouds":
        pygame.draw.rect(canvas, t_dark, (sx, sy + 2, TILE_SIZE, TILE_SIZE - 2))
        pygame.draw.rect(canvas, t_mid, (sx + 1, sy + 1, TILE_SIZE - 2, TILE_SIZE - 4))
        pygame.draw.line(canvas, (152, 178, 224), (sx, sy + TILE_SIZE - 1), (sx + TILE_SIZE - 1, sy + TILE_SIZE - 1), 1)
        if top_open:
            pygame.draw.circle(canvas, t_light, (sx + 4, sy + 3), 5)
            pygame.draw.circle(canvas, t_light, (sx + 11, sy + 2), 5)
            pygame.draw.rect(canvas, t_light, (sx, sy + 2, TILE_SIZE, 5))
            pygame.draw.line(canvas, (255, 255, 255), (sx + 2, sy + 1), (sx + 6, sy + 1), 1)
            pygame.draw.line(canvas, (255, 255, 255), (sx + 9, sy), (sx + 13, sy), 1)
    elif biome in ("tower", "industrial", "aerospace"):
        pygame.draw.rect(canvas, t_dark, (sx, sy, TILE_SIZE, TILE_SIZE))
        inner = (132, 140, 156) if biome == "aerospace" else (64, 68, 90)
        pygame.draw.rect(canvas, inner, (sx + 1, sy + 2, TILE_SIZE - 2, TILE_SIZE - 4))
        pygame.draw.line(canvas, t_mid, (sx + 1, sy + 2), (sx + TILE_SIZE - 2, sy + TILE_SIZE - 3), 1)
        pygame.draw.line(canvas, t_mid, (sx + TILE_SIZE - 2, sy + 2), (sx + 1, sy + TILE_SIZE - 3), 1)
        for rx, ry in ((sx + 2, sy + 3), (sx + TILE_SIZE - 3, sy + 3), (sx + 2, sy + TILE_SIZE - 4), (sx + TILE_SIZE - 3, sy + TILE_SIZE - 4)):
            canvas.set_at((rx, ry), t_light)
        if top_open:
            pygame.draw.rect(canvas, t_light, (sx, sy, TILE_SIZE, 3))
            if biome == "aerospace":
                pygame.draw.line(canvas, (224, 58, 72), (sx + 2, sy + 2), (sx + TILE_SIZE - 3, sy + 2), 1)
            else:
                pygame.draw.line(canvas, (255, 224, 150) if biome == "industrial" else (225, 232, 252), (sx + 1, sy), (sx + TILE_SIZE - 2, sy), 1)
    elif biome == "space":
        pygame.draw.rect(canvas, t_dark, (sx, sy, TILE_SIZE, TILE_SIZE))
        pygame.draw.rect(canvas, t_mid, (sx + 1, sy + 1, TILE_SIZE - 2, TILE_SIZE - 2))
        pygame.draw.rect(canvas, (56, 62, 92), (sx + 3, sy + 4, TILE_SIZE - 6, TILE_SIZE - 8))
        canvas.set_at((sx + 2, sy + 2), t_light)
        canvas.set_at((sx + TILE_SIZE - 3, sy + 2), t_light)
        canvas.set_at((sx + 4, sy + 5), COL_RAT_ELECTRIC if gx % 2 == 0 else t_light)
        if top_open:
            pygame.draw.line(canvas, COL_DASH_READY, (sx, sy + 1), (sx + TILE_SIZE - 1, sy + 1), 2)
            pygame.draw.line(canvas, (215, 252, 255), (sx + 2, sy), (sx + TILE_SIZE - 3, sy), 1)
    else:
        pygame.draw.rect(canvas, t_dark, (sx, sy, TILE_SIZE, TILE_SIZE))
        pygame.draw.rect(canvas, t_mid, (sx + 1, sy + 1, TILE_SIZE - 2, TILE_SIZE - 3))
        pygame.draw.line(canvas, t_dark, (sx, sy + 8), (sx + TILE_SIZE, sy + 8))
        pygame.draw.line(canvas, t_dark, (sx + 8, sy), (sx + 8, sy + 8))
        pygame.draw.line(canvas, t_dark, (sx + 3, sy + 8), (sx + 3, sy + TILE_SIZE - 1))
        pygame.draw.line(canvas, t_light, (sx + 1, sy + 2), (sx + 6, sy + 2), 1)
        pygame.draw.line(canvas, t_light, (sx + 9, sy + 2), (sx + TILE_SIZE - 2, sy + 2), 1)
        if top_open:
            cap_col = (68, 178, 108) if biome == "sewer" else t_light
            pygame.draw.rect(canvas, cap_col, (sx, sy, TILE_SIZE, 3))
            if biome == "sewer":
                pygame.draw.line(canvas, (124, 224, 152), (sx + 1, sy), (sx + TILE_SIZE - 2, sy), 1)
                if gx % 2 == 0:
                    pygame.draw.rect(canvas, (68, 178, 108), (sx + 4, sy + 3, 2, 2))
                    canvas.set_at((sx + 11, sy + 3), (44, 134, 78))


def draw_level_tiles(
    canvas: pygame.Surface,
    level,
    solid_coords: set[tuple[int, int]],
    activated_checkpoints: set[int],
    font_sm: pygame.font.Font,
    cam_x: float,
    cam_y: float,
    global_time: float,
    hide_hint_rect: pygame.Rect | None = None,
) -> None:
    """Render biome tiles, hazards, hints, cat food bowls, and the exit portal."""
    biome = level.biome
    style = BIOME_STYLES[biome]

    # Cache static tiles (#, -, ^) & moving-platform track dots per stage to eliminate hundreds of draw calls/frame
    cache_key = (level.index, biome, level.width, level.height, len(level.tiles), len(level.moving_platforms))
    static_layer = _LEVEL_TILE_CACHE.get(cache_key)
    if static_layer is None:
        static_layer = pygame.Surface((level.width, level.height), pygame.SRCALPHA)
        for mover in level.moving_platforms:
            mx = round(mover.start_x + mover.w / 2)
            my = round(mover.start_y + mover.h / 2)
            dx, dy = mover.end_x - mover.start_x, mover.end_y - mover.start_y
            steps = max(1, round(math.hypot(dx, dy) / 8))
            for i in range(steps + 1):
                point = (mx + round(dx * i / steps), my + round(dy * i / steps))
                pygame.draw.circle(static_layer, (110, 151, 169), point, 2 if i in (0, steps) else 1)
        for gx, gy, ch in level.tiles:
            if ch == "~":
                continue
            tx, ty = gx * TILE_SIZE, gy * TILE_SIZE
            if ch == "#":
                _draw_solid_tile(static_layer, biome, style, gx, tx, ty, (gx, gy - 1) not in solid_coords)
            elif ch == "-":
                t_light, t_mid, t_dark = style["tile_light"], style["tile_mid"], style["tile_dark"]
                pygame.draw.rect(static_layer, t_dark, (tx, ty, TILE_SIZE, 5))
                pygame.draw.rect(static_layer, (180, 225, 210) if biome == "sewer" else t_light, (tx, ty, TILE_SIZE, 2))
                pygame.draw.rect(static_layer, t_mid, (tx + 3, ty + 4, 2, 3))
                pygame.draw.rect(static_layer, t_mid, (tx + 11, ty + 4, 2, 3))
                pygame.draw.line(static_layer, t_mid, (tx + 2, ty + 3), (tx + TILE_SIZE - 3, ty + 3), 1)
            elif ch == "^":
                tip_col = _SPIKE_TIPS.get(biome, COL_SPIKE_TIP)
                pygame.draw.rect(static_layer, (26, 26, 40), (tx, ty + TILE_SIZE - 2, TILE_SIZE, 2))
                for offset in (1, 6, 11):
                    pts = [(tx + offset, ty + TILE_SIZE), (tx + offset + 2, ty + 7), (tx + offset + 4, ty + TILE_SIZE)]
                    pygame.draw.polygon(static_layer, COL_SPIKE, pts)
                    pygame.draw.polygon(static_layer, (26, 28, 42), pts, 1)
                    pygame.draw.line(static_layer, tip_col, (tx + offset + 2, ty + 7), (tx + offset + 2, ty + 9), 1)
        if len(_LEVEL_TILE_CACHE) >= 16:
            _LEVEL_TILE_CACHE.clear()
        _LEVEL_TILE_CACHE[cache_key] = static_layer

    src_x = int(round(cam_x))
    src_y = int(round(cam_y))
    canvas.blit(static_layer, (0, 0), area=(src_x, src_y, VIRTUAL_WIDTH, VIRTUAL_HEIGHT))

    pool_dark, pool_bright = _POOL_COLORS.get(biome, (COL_TOXIC_DARK, COL_TOXIC_BRIGHT))
    for gx, gy, ch in level.tiles:
        if ch != "~":
            continue
        sx = int(round(gx * TILE_SIZE - cam_x))
        sy = int(round(gy * TILE_SIZE - cam_y))
        if sx < -TILE_SIZE or sx > VIRTUAL_WIDTH or sy < -TILE_SIZE or sy > VIRTUAL_HEIGHT:
            continue
        wave = int(round(math.sin(global_time * 4.5 + gx * 0.9) * 1.5))
        pygame.draw.rect(canvas, pool_dark, (sx, sy + 5, TILE_SIZE, TILE_SIZE - 5))
        pygame.draw.rect(canvas, pool_bright, (sx, sy + 5 + wave, TILE_SIZE, 2))
        bubble_x = (int(global_time * 10) + gx * 5) % (TILE_SIZE - 4) + 2
        canvas.set_at((sx + bubble_x, sy + 4 + wave), (235, 255, 240))

    # When the next instruction enters view, retire the previous one.
    for hx, hy, text in reversed(level.hints):
        sx = int(round(hx - cam_x))
        sy = max(25, int(round(hy - cam_y)))
        if -140 < sx < VIRTUAL_WIDTH - 40:
            # Keep hints readable when the camera pans down to the floor.
            sx = max(10, sx)
            tw, th = font_sm.size(text)
            if sx + tw > VIRTUAL_WIDTH - 6:
                continue
            box_rect = pygame.Rect(sx - 5, sy - 3, tw + 10, th + 6)
            if hide_hint_rect is not None and box_rect.colliderect(hide_hint_rect):
                continue
            bg = pygame.Surface((box_rect.w, box_rect.h), pygame.SRCALPHA)
            bg.fill((8, 11, 22, 220))
            pygame.draw.rect(bg, (85, 175, 220, 210), (0, 0, box_rect.w, box_rect.h), 1)
            canvas.blit(bg, (box_rect.x, box_rect.y))
            draw_text_outlined(canvas, text, font_sm, (245, 250, 255), sx, sy, shadow_offset=1)
            break

    for i, cp in enumerate(level.checkpoints):
        if i not in activated_checkpoints:
            x, y = round(cp.centerx-cam_x), round(cp.y-cam_y+math.sin(global_time*4)*2)
            pygame.draw.lines(canvas, COL_GOLD, False, [(x-3,y),(x,y+3),(x+3,y)], 2)
        draw_cat_food_bowl(canvas, cp.x - cam_x, cp.y - cam_y, i in activated_checkpoints, global_time)

    if level.exit_rect:
        ex = int(round(level.exit_rect.centerx - cam_x))
        ey = int(round(level.exit_rect.centery - cam_y))
        boss_locked = level.requires_boss_clear and any(
            r.alive and r.kind in ("rat_king", "rat_overlord") for r in level.rats
        )
        if boss_locked:
            pygame.draw.ellipse(canvas, (30, 14, 24), (ex - 9, ey - 12, 18, 24))
            pygame.draw.ellipse(canvas, (150, 48, 76), (ex - 8, ey - 11, 16, 22), 2)
            pygame.draw.line(canvas, (245, 82, 108), (ex - 6, ey - 7), (ex + 6, ey + 7), 2)
            pygame.draw.line(canvas, (245, 82, 108), (ex + 6, ey - 7), (ex - 6, ey + 7), 2)
            pygame.draw.rect(canvas, COL_GOLD, (ex - 3, ey - 2, 6, 5))
            pygame.draw.rect(canvas, (28, 16, 24), (ex - 1, ey, 2, 2))
        else:
            pulse = int(math.sin(global_time * 6.0) * 2)
            pygame.draw.ellipse(canvas, (18, 32, 48), (ex - 9 - pulse // 2, ey - 12, 18 + pulse, 24))
            pygame.draw.ellipse(canvas, (55, 225, 195), (ex - 8 - pulse // 2, ey - 11, 16 + pulse, 22))
            pygame.draw.ellipse(canvas, (132, 190, 255), (ex - 6, ey - 8, 12, 16))
            pygame.draw.ellipse(canvas, (230, 255, 252), (ex - 4, ey - 5, 8, 10))
            for i in range(2):
                y = ey-16-i*6-round(global_time*9)%5
                pygame.draw.lines(canvas, (143,248,245), False, [(ex-3,y),(ex,y-3),(ex+3,y)], 2)
            for k in range(4):
                ang = global_time * 3.2 + k * (math.pi / 2.0)
                ox_p = ex + int(round(math.cos(ang) * 9))
                oy_p = ey + int(round(math.sin(ang) * 11))
                canvas.set_at((ox_p, oy_p), (235, 255, 255))


def draw_title_ledge(canvas: pygame.Surface, biome: str, ledge_x: int, ledge_y: int, ledge_w: int) -> None:
    """Draw the title-screen platform styled to match `biome`."""
    style = BIOME_STYLES[biome]
    t_dark, t_mid, t_light = style["tile_dark"], style["tile_mid"], style["tile_light"]
    if biome == "clouds":
        pygame.draw.rect(canvas, t_dark, (ledge_x, ledge_y + 2, ledge_w, 8))
        pygame.draw.rect(canvas, t_mid, (ledge_x, ledge_y + 1, ledge_w, 6))
        for cx_c in range(ledge_x + 4, ledge_x + ledge_w - 4, 10):
            pygame.draw.circle(canvas, t_light, (cx_c, ledge_y + 2), 4)
        pygame.draw.rect(canvas, t_light, (ledge_x, ledge_y + 1, ledge_w, 4))
    elif biome in ("tower", "industrial", "aerospace"):
        pygame.draw.rect(canvas, t_dark, (ledge_x, ledge_y, ledge_w, 10))
        pygame.draw.rect(canvas, (132, 140, 156) if biome == "aerospace" else (64, 68, 90), (ledge_x + 1, ledge_y + 2, ledge_w - 2, 6))
        for bx in range(ledge_x, ledge_x + ledge_w - 10, 12):
            pygame.draw.line(canvas, t_mid, (bx, ledge_y + 2), (bx + 10, ledge_y + 8), 1)
            pygame.draw.line(canvas, t_mid, (bx + 10, ledge_y + 2), (bx, ledge_y + 8), 1)
        pygame.draw.rect(canvas, t_light, (ledge_x, ledge_y, ledge_w, 2))
    elif biome == "space":
        pygame.draw.rect(canvas, t_dark, (ledge_x, ledge_y, ledge_w, 10))
        pygame.draw.rect(canvas, t_mid, (ledge_x + 1, ledge_y + 1, ledge_w - 2, 8))
        pygame.draw.line(canvas, COL_DASH_READY, (ledge_x + 1, ledge_y + 1), (ledge_x + ledge_w - 2, ledge_y + 1), 2)
    else:
        pygame.draw.rect(canvas, t_dark, (ledge_x, ledge_y, ledge_w, 10))
        pygame.draw.rect(canvas, t_mid, (ledge_x + 1, ledge_y + 1, ledge_w - 2, 8))
        cap_col = (68, 178, 108) if biome == "sewer" else t_light
        pygame.draw.rect(canvas, cap_col, (ledge_x, ledge_y, ledge_w, 2))


def draw_hud(
    canvas: pygame.Surface,
    game,
    total_levels: int,
) -> None:
    """Draw the top HUD bar, stage intro banner, and active boss health bar."""
    hud_bg = pygame.Surface((VIRTUAL_WIDTH, 20), pygame.SRCALPHA)
    hud_bg.fill((*COL_UI_BG, 185))
    canvas.blit(hud_bg, (0, 0))

    for i in range(game.player.max_health):
        hx, hy = 8 + i * 13, 6
        col = (245, 75, 105) if i < game.player.health else (58, 60, 78)
        pygame.draw.rect(canvas, col, (hx, hy + 2, 9, 6))
        pygame.draw.rect(canvas, col, (hx + 1, hy + 8, 7, 2))
        pygame.draw.rect(canvas, col, (hx + 3, hy + 10, 3, 1))
        pygame.draw.polygon(canvas, col, [(hx, hy + 2), (hx + 2, hy - 1), (hx + 4, hy + 2)])
        pygame.draw.polygon(canvas, col, [(hx + 5, hy + 2), (hx + 7, hy - 1), (hx + 9, hy + 2)])

    dash_x = 12 + game.player.max_health * 13
    dash_col = COL_DASH_READY if game.player.has_dash else COL_DASH_EMPTY
    pygame.draw.rect(canvas, dash_col, (dash_x, 6, 8, 8))
    draw_text_outlined(canvas, "DASH", game.font_sm, dash_col, dash_x + 11, 4, shadow_offset=1)

    stage_label = game.level.name
    stage_x = max(102, dash_x + 48)
    label_width = 208 - stage_x if game.touch.should_show(game.settings.touch_mode) else 300 - stage_x
    if game.font_sm.size(stage_label)[0] > label_width:
        stage_label = stage_label.split(":")[0].strip()
        while len(stage_label) > 4 and game.font_sm.size(stage_label)[0] > label_width:
            stage_label = stage_label[:-4].rstrip() + "..."
    draw_text_outlined(canvas, stage_label, game.font_sm, (235, 245, 255), stage_x, 4, shadow_offset=1)

    mins = int(game.run_time // 60)
    secs = game.run_time % 60
    stats_str = f"FISH:{len(game.collected_fish_ids)}/{total_levels} RATS:{game.rats_hunted} {mins:02d}:{secs:04.1f}"
    stats_w = game.font_sm.size(stats_str)[0]
    draw_text_outlined(canvas, stats_str, game.font_sm, (250, 252, 255), VIRTUAL_WIDTH - stats_w - 8, 4, shadow_offset=1)

    if game.banner_timer > 0.0 and game.state == "PLAYING":
        alpha = min(235, int(255 * min(1.0, game.banner_timer * 1.4)))
        banner = pygame.Surface((336, 48), pygame.SRCALPHA)
        banner.fill((8, 11, 24, 235))
        banner.set_alpha(alpha)
        pygame.draw.rect(banner, (*COL_DASH_READY, alpha), (0, 0, 336, 48), 2)
        draw_text_pop(banner, game.level.elevation_label, game.font_sm, COL_GOLD, 168, 3, shadow_offset=1)
        draw_text_pop(banner, game.level.name, game.font_md, (255, 255, 255), 168, 15, shadow_offset=2)
        draw_text_pop(banner, game.level.subtitle, game.font_sm, (205, 232, 255), 168, 33, shadow_offset=1)
        canvas.blit(banner, ((VIRTUAL_WIDTH - 336) // 2, 25))

    boss = next((r for r in game.level.rats if r.alive and r.kind in ("rat_king", "rat_overlord")), None)
    if boss is not None and boss.engaged and game.state == "PLAYING":
        bw = 220
        bx = (VIRTUAL_WIDTH - bw) // 2
        by = 26
        bar_bg = pygame.Surface((bw + 16, 23), pygame.SRCALPHA)
        bar_bg.fill((8, 10, 20, 215))
        pygame.draw.rect(bar_bg, COL_RAT_SPINE, (0, 0, bw + 16, 23), 1)
        canvas.blit(bar_bg, (bx - 8, by - 4))
        b_title = game.level.boss_name.upper()
        draw_text_pop(canvas, b_title, game.font_sm, COL_GOLD, bx + bw // 2, by - 3, shadow_offset=1)
        pygame.draw.rect(canvas, (36, 24, 46), (bx, by + 10, bw, 5))
        fill = max(2, int(round(bw * (boss.hp / boss.max_hp))))
        bcol = COL_RAT_PLASMA if boss.kind == "rat_overlord" else COL_RAT_SPINE
        pygame.draw.rect(canvas, bcol, (bx, by + 10, fill, 5))


def _ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _ascent_wall(canvas, biome, x, y, side):
    """A broken section of the shaft, lit on the edge facing the cat."""
    style = BIOME_STYLES[biome]
    for row in range(6):
        for column in range(1 + (row < 5) + (row < 3)):
            tx = x + column * 16 if side == 1 else x - (column + 1) * 16
            _draw_solid_tile(canvas, biome, style, row + column, tx, y + row * 16, row == 0)
    pygame.draw.line(canvas, (157, 242, 250), (x, y), (x, y + 94))
    for i in range(3):
        px, py = x + 7 * side, y + 30 + i * 8
        pygame.draw.lines(canvas, (242, 215, 126), False, [(px-3, py+3), (px, py), (px+3, py+3)], 2)


def draw_level_transition(canvas: pygame.Surface, game, total_levels: int) -> None:
    """Track three wall kicks between the outgoing room and the next spawn."""
    p = min(1.0, game.transition_timer / game.transition_duration)
    w, h = canvas.get_size()
    room = canvas.copy()
    dest = game.transition_target
    # The background moves more slowly than the shaft. It persists across load_stage.
    draw_biome_background(canvas, dest.biome, dest.altitude, dest.index, 60 + 110*p,
                          100 - 200*p, game.global_time, game.stars, game.clouds, game.spores)
    shade = pygame.Surface((w, h), pygame.SRCALPHA)
    shade.fill((6, 10, 27, 100))
    for i in range(16):
        pygame.draw.rect(shade, (5, 8, 25, 110 + i*6), (200+i*18, 0, 18, h))
    canvas.blit(shade, (0, 0))
    light = BIOME_STYLES[dest.biome]["spore"]
    for i in range(52):
        x, y = (i*137) % w, int((i*61 + p*(400+90*(i%5))) % h)
        pygame.draw.line(canvas, light if i%4 else COL_GOLD, (x, y), (x, y + 1 + i%5))
    start_x, start_y = game.transition_origin
    end_x = game.player.rect.centerx - game.cam_x
    end_y = game.player.rect.bottom - game.cam_y
    # Coordinates are the cat's feet. Every impact has a short compression pose.
    beats = [(0, start_x, start_y), (0.20, 181, 163), (0.47, 59, 150),
             (0.74, 181, 136), (1, end_x, end_y)]
    for beat, side in ((1, 1), (2, -1), (3, 1)):
        t, x, y = beats[beat]
        wall_y = round(y - 58 + (p-t)*970)
        if -96 < wall_y < h:
            _ascent_wall(canvas, game.transition_source if beat == 1 else dest.biome,
                         x + side*17, wall_y, side)
        if 0 <= p-t < 0.09:
            f = (p-t)/0.09
            for j in range(10):
                px = x + side*(17 - int(f*(12 + 5*j)))
                py = round(y - 12 + f*(j*11 - 40) + 42*f*f)
                pygame.draw.rect(canvas, COL_GOLD if j%2 else COL_DASH_READY, (px, py, 3, 2))
    # The rooms scroll in the same direction, hiding the stage swap at mid-shot.
    offset = h*_ease(p/.19) if p < .5 else -h*_ease((1-p)/.21)
    if abs(offset) < h:
        room.set_alpha(round(255 * (1 - _ease(abs(offset)/h))))
        canvas.blit(room, (0, round(offset)))
    k = sum(p >= t for t, _, _ in beats[1:-1])
    t0, x0, y0 = beats[k]
    t1, x1, y1 = beats[k+1]
    u = (p - t0)/(t1 - t0)
    zoom = _ease(min(p/.18, (1-p)/.19))
    # Clear the first wall from the open side before planting the paws.
    x = round(x0 + (x1-x0)*u - (95*math.sin(math.pi*u) if k == 0 else 0))
    y = round(y0 + (y1-y0)*u - 4*u*(1-u)*(43 if k in (1, 2) else 78))
    facing = 1 if x1 > x0 else -1
    if k == 0 and u > .7:
        facing = 1
    pose = "jump" if u < .40 else "jump_apex" if u < .58 else "fall"
    if k and u < .09:
        pose, facing = "climb", -facing
    if p > .98:
        pose, facing = "land", 1
    sprite = pygame.Surface((32, 26), pygame.SRCALPHA)
    draw_tuxedo_cat(sprite, 10, 9, facing, True, pose, game.global_time,
                    squash_y=.85 if pose == "climb" else 1, skin=game.selected_skin)
    scale = 1 + 1.5*zoom
    sprite = pygame.transform.scale_by(sprite, scale)
    left, top = x - sprite.get_width()//2, y - round(23*scale)
    if k and .08 < u < .52:
        for j in range(3):
            tx = x - facing*(22 + j*5)
            ty = y - 16 + j*6
            pygame.draw.line(canvas, COL_DASH_READY if j == 1 else light, (tx, ty),
                             (tx-facing*(16-j*4), ty+8-j*2))
    if zoom > .2:
        rim = pygame.mask.from_surface(sprite).to_surface(setcolor=(108, 215, 243), unsetcolor=None)
        canvas.blit(rim, (left-facing, top-1))
    canvas.blit(sprite, (left, top))
    bars = round(20*zoom)
    pygame.draw.rect(canvas, (5, 7, 15), (0, 0, w, bars))
    pygame.draw.rect(canvas, (5, 7, 15), (0, h-bars, w, bars))

    fade = _ease(min((p-.16)/.10, (.84-p)/.10))
    if fade:
        title = pygame.Surface((246, 108), pygame.SRCALPHA)
        name = dest.name.split(". ", 1)[1]
        font = game.font_lg if game.font_lg.size(name)[0] <= 236 else game.font_md
        draw_text_pop(title, dest.elevation_label, game.font_sm, COL_GOLD, 123, 4)
        draw_text_pop(title, name, font, COL_UI_TEXT, 123, 25)
        for i in range(total_levels):
            x = 26 + i*13 + (i//3)*3
            c = COL_GOLD if i == dest.index else COL_DASH_READY if i < dest.index else (75, 89, 120)
            pygame.draw.rect(title, c, (x, 63, 9, 3))
            if i == dest.index:
                pygame.draw.polygon(title, c, [(x+1, 59), (x+4, 56), (x+7, 59)])
        draw_text_pop(title, f"STAGE {dest.index+1:02} / {total_levels}    {game.rats_hunted} RATS HUNTED",
                      game.font_sm, (185, 211, 239), 123, 80)
        title.set_alpha(round(255*fade))
        canvas.blit(title, (228, 86+round(10*(1-fade))))


def overlay_button_rect(index: int) -> pygame.Rect:
    """Return the virtual-screen hit rect for Pause menu option `index`."""
    return pygame.Rect(100, 86 + index * 26, 280, 21)


def draw_overlay(
    canvas: pygame.Surface,
    font_lg: pygame.font.Font,
    font_md: pygame.font.Font,
    heading: str,
    lines: list[tuple[str, tuple[int, int, int]]],
    selected_idx: int | None = None,
    button_mode: bool = False,
) -> None:
    """Draw a dimmed modal overlay for Pause and Victory screens."""
    dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
    dim.fill((8, 10, 18, 210))
    canvas.blit(dim, (0, 0))
    cx = VIRTUAL_WIDTH // 2
    draw_text_pop(canvas, heading, font_lg, COL_GOLD, cx, 46 if button_mode else 52, shadow_offset=2)
    for i, (txt, col) in enumerate(lines):
        if button_mode:
            rect = overlay_button_rect(i)
            selected = i == selected_idx
            btn = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            btn.fill((22, 34, 66, 235) if selected else (12, 16, 32, 215))
            pygame.draw.rect(btn, COL_GOLD if selected else (75, 110, 155), (0, 0, rect.w, rect.h), 2 if selected else 1)
            canvas.blit(btn, (rect.x, rect.y))
            label = f"> {txt} <" if selected else txt
            draw_text_pop(canvas, label, font_md, COL_GOLD if selected else col, cx, rect.y + 3, shadow_offset=1)
        else:
            draw_text_pop(canvas, txt, font_md, col, cx, 96 + i * 20, shadow_offset=1)
