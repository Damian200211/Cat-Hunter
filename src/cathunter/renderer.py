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
    main = font.render(text, True, color)
    outline = font.render(text, True, outline_color)
    draw_x = x - main.get_width() // 2 if center else x
    offsets = {(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)}
    if shadow_offset > 0:
        offsets.add((shadow_offset, shadow_offset))
        offsets.add((shadow_offset, shadow_offset + 1))
    for ox, oy in offsets:
        canvas.blit(outline, (draw_x + ox, y + oy))
    canvas.blit(main, (draw_x, y))
    return main.get_width()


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


def _draw_sewer_bg(
    canvas: pygame.Surface,
    style: dict,
    bg_bot: tuple[int, int, int],
    cam_x: float,
    cam_y: float,
    spores: list[list[float]],
) -> None:
    for i in range(-1, 8):
        px = int((i * 88 - cam_x * 0.18) % (VIRTUAL_WIDTH + 88)) - 44
        pygame.draw.rect(canvas, style["parallax_far"], (px, 28, 56, VIRTUAL_HEIGHT - 28))
        pygame.draw.ellipse(canvas, bg_bot, (px + 10, 48, 36, 52))
        pygame.draw.rect(canvas, bg_bot, (px + 10, 74, 36, VIRTUAL_HEIGHT - 74))
        pygame.draw.rect(canvas, (30, 62, 48), (px + 2, 34, 6, 10))
    pipe_y = int(58 - cam_y * 0.30)
    pygame.draw.rect(canvas, style["parallax_mid"], (0, pipe_y, VIRTUAL_WIDTH, 10))
    pygame.draw.rect(canvas, (52, 118, 78), (0, pipe_y + 3, VIRTUAL_WIDTH, 2))
    for vx in range(32, VIRTUAL_WIDTH, 96):
        pygame.draw.rect(canvas, (62, 74, 86), (vx - int(cam_x * 0.3) % 96, pipe_y - 2, 6, 14))
    for sx, sy, _ in spores[:14]:
        dy = int((VIRTUAL_HEIGHT - sy) * 1.4) % VIRTUAL_HEIGHT
        pygame.draw.line(canvas, (82, 185, 118), (int(sx), dy), (int(sx), dy + 3), 1)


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

    if lvl_idx == 5:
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
                    pygame.draw.rect(canvas, (235, 200, 95), (px + 6, wy, 4, 5))
                    pygame.draw.rect(canvas, (110, 215, 245), (px + 18, wy, 4, 5))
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


def _draw_space_bg(
    canvas: pygame.Surface,
    style: dict,
    cam_x: float,
    global_time: float,
    spores: list[list[float]],
) -> None:
    neb = pygame.Surface((VIRTUAL_WIDTH, 90), pygame.SRCALPHA)
    neb.fill((72, 34, 118, 38))
    canvas.blit(neb, (0, 38))
    st = global_time % 4.5
    if st < 0.6:
        ssx = int(420 - st * 320)
        ssy = int(28 + st * 95)
        pygame.draw.line(canvas, (220, 245, 255), (ssx, ssy), (ssx + 14, ssy - 5), 1)
    px = int(370 - cam_x * 0.04)
    py = 56
    pygame.draw.circle(canvas, (145, 92, 195), (px, py), 16)
    pygame.draw.ellipse(canvas, (120, 225, 255), (px - 26, py - 4, 52, 9), 2)
    pygame.draw.circle(canvas, (95, 215, 255), (VIRTUAL_WIDTH // 2, VIRTUAL_HEIGHT + 210), 258, 3)
    pygame.draw.circle(canvas, (34, 96, 178), (VIRTUAL_WIDTH // 2, VIRTUAL_HEIGHT + 210), 255)
    pygame.draw.circle(canvas, (76, 175, 118), (VIRTUAL_WIDTH // 2 - 40, VIRTUAL_HEIGHT + 215), 240, 8)
    for sx_p, sy_p, _ in spores:
        canvas.set_at((int(sx_p) % VIRTUAL_WIDTH, int(sy_p) % VIRTUAL_HEIGHT), style["spore"])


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

    if biome == "clouds" and alt > 0.75:
        blend = (alt - 0.75) / 0.25
        bg_top = (
            int(bg_top[0] * (1 - 0.70 * blend)),
            int(bg_top[1] * (1 - 0.70 * blend)),
            int(bg_top[2] * (1 - 0.45 * blend)),
        )

    for band in range(8):
        t = band / 7.0
        r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
        g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
        b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
        bh = VIRTUAL_HEIGHT // 8 + 2
        pygame.draw.rect(canvas, (r, g, b), (0, band * (VIRTUAL_HEIGHT // 8), VIRTUAL_WIDTH, bh))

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

    if biome == "sewer":
        _draw_sewer_bg(canvas, style, bg_bot, cam_x, cam_y, spores)
    elif biome == "industrial":
        _draw_industrial_bg(canvas, style, cam_x, global_time, spores)
    elif biome == "aerospace":
        _draw_aerospace_bg(canvas, style, cam_x, global_time, spores)
    elif biome in ("city", "tower"):
        _draw_city_tower_bg(canvas, biome, style, bg_top, alt, lvl_idx, cam_x, cam_y, global_time, spores)
    elif biome == "clouds":
        _draw_clouds_bg(canvas, style, alt, cam_x, cam_y, global_time, clouds, spores)
    elif biome == "space":
        _draw_space_bg(canvas, style, cam_x, global_time, spores)


def _draw_industrial_bg(
    canvas: pygame.Surface,
    style: dict,
    cam_x: float,
    global_time: float,
    spores: list[list[float]],
) -> None:
    """Draw steel girders, rotating factory fans, and toxic vents for Act II."""
    for i in range(-1, 8):
        gx = int((i * 88 - cam_x * 0.16) % (VIRTUAL_WIDTH + 88)) - 44
        pygame.draw.rect(canvas, style["parallax_far"], (gx, 32, 48, VIRTUAL_HEIGHT - 32))
        pygame.draw.rect(canvas, (228, 128, 48), (gx + 4, 42, 40, 2))
        fx, fy = gx + 24, 96
        pygame.draw.circle(canvas, style["parallax_mid"], (fx, fy), 16, 2)
        for blade in range(4):
            ang = global_time * 3.0 + blade * (math.pi / 2.0)
            bx = fx + int(round(math.cos(ang) * 13))
            by = fy + int(round(math.sin(ang) * 13))
            pygame.draw.line(canvas, (82, 74, 88), (fx, fy), (bx, by), 2)
    for sx_p, sy_p, _ in spores[:12]:
        dy = int((sy_p + global_time * 26.0) % VIRTUAL_HEIGHT)
        pygame.draw.circle(canvas, style["spore"], (int(sx_p) % VIRTUAL_WIDTH, VIRTUAL_HEIGHT - dy), 1)


def _draw_aerospace_bg(
    canvas: pygame.Surface,
    style: dict,
    cam_x: float,
    global_time: float,
    spores: list[list[float]],
) -> None:
    """Draw white/red launch gantry & rocket silhouette for Act IV."""
    for i in range(-1, 7):
        gx = int((i * 96 - cam_x * 0.14) % (VIRTUAL_WIDTH + 96)) - 48
        pygame.draw.rect(canvas, style["parallax_far"], (gx, 24, 34, VIRTUAL_HEIGHT - 24))
        for ry in range(36, VIRTUAL_HEIGHT - 20, 24):
            pygame.draw.line(canvas, style["parallax_mid"], (gx, ry), (gx + 34, ry + 18), 1)
            pygame.draw.line(canvas, style["parallax_mid"], (gx + 34, ry), (gx, ry + 18), 1)
        if i % 2 == 0:
            rx = gx + 48
            pygame.draw.rect(canvas, (226, 232, 242), (rx, 76, 18, 128))
            pygame.draw.polygon(canvas, (218, 58, 72), [(rx, 76), (rx + 9, 54), (rx + 18, 76)])
            pygame.draw.rect(canvas, (218, 58, 72), (rx, 118, 18, 8))
            if int(global_time * 4.0) % 2 == 0:
                pygame.draw.circle(canvas, (255, 196, 92), (rx + 9, 206), 6)
    for sx_p, sy_p, spd in spores[:10]:
        sy = int((sy_p - global_time * spd * 3.0) % VIRTUAL_HEIGHT)
        pygame.draw.line(canvas, style["spore"], (int(sx_p) % VIRTUAL_WIDTH, sy), (int(sx_p) % VIRTUAL_WIDTH, sy + 5), 1)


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

    for gx, gy, ch in level.tiles:
        sx = int(round(gx * TILE_SIZE - cam_x))
        sy = int(round(gy * TILE_SIZE - cam_y))
        if sx < -TILE_SIZE or sx > VIRTUAL_WIDTH or sy < -TILE_SIZE or sy > VIRTUAL_HEIGHT:
            continue
        if ch == "#":
            _draw_solid_tile(canvas, biome, style, gx, sx, sy, (gx, gy - 1) not in solid_coords)
        elif ch == "-":
            t_light, t_mid, t_dark = style["tile_light"], style["tile_mid"], style["tile_dark"]
            pygame.draw.rect(canvas, t_dark, (sx, sy, TILE_SIZE, 5))
            pygame.draw.rect(canvas, t_light, (sx, sy, TILE_SIZE, 2))
            pygame.draw.line(canvas, t_mid, (sx + 2, sy + 3), (sx + TILE_SIZE - 3, sy + 3), 1)
        elif ch == "^":
            tip_col = _SPIKE_TIPS.get(biome, COL_SPIKE_TIP)
            pygame.draw.rect(canvas, (26, 26, 40), (sx, sy + TILE_SIZE - 2, TILE_SIZE, 2))
            for offset in (1, 6, 11):
                pts = [(sx + offset, sy + TILE_SIZE), (sx + offset + 2, sy + 7), (sx + offset + 4, sy + TILE_SIZE)]
                pygame.draw.polygon(canvas, COL_SPIKE, pts)
                pygame.draw.polygon(canvas, (26, 28, 42), pts, 1)
                pygame.draw.line(canvas, tip_col, (sx + offset + 2, sy + 7), (sx + offset + 2, sy + 9), 1)
        elif ch == "~":
            wave = int(round(math.sin(global_time * 4.5 + gx * 0.9) * 1.5))
            pool_dark, pool_bright = _POOL_COLORS.get(biome, (COL_TOXIC_DARK, COL_TOXIC_BRIGHT))
            pygame.draw.rect(canvas, pool_dark, (sx, sy + 5, TILE_SIZE, TILE_SIZE - 5))
            pygame.draw.rect(canvas, pool_bright, (sx, sy + 5 + wave, TILE_SIZE, 2))
            bubble_x = (int(global_time * 10) + gx * 5) % (TILE_SIZE - 4) + 2
            canvas.set_at((sx + bubble_x, sy + 4 + wave), (235, 255, 240))

    for hx, hy, text in level.hints:
        sx = int(round(hx - cam_x))
        sy = int(round(hy - cam_y))
        if -380 < sx < VIRTUAL_WIDTH + 40:
            tw, th = font_sm.size(text)
            box_rect = pygame.Rect(sx - 5, sy - 3, tw + 10, th + 6)
            if hide_hint_rect is not None and box_rect.colliderect(hide_hint_rect):
                continue
            bg = pygame.Surface((box_rect.w, box_rect.h), pygame.SRCALPHA)
            bg.fill((8, 11, 22, 220))
            pygame.draw.rect(bg, (85, 175, 220, 210), (0, 0, box_rect.w, box_rect.h), 1)
            canvas.blit(bg, (box_rect.x, box_rect.y))
            draw_text_outlined(canvas, text, font_sm, (245, 250, 255), sx, sy, shadow_offset=1)

    for i, cp in enumerate(level.checkpoints):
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
    if game.touch.should_show(game.settings.touch_mode) and game.font_sm.size(stage_label)[0] > 104:
        stage_label = stage_label.split(":")[0].strip()
        while len(stage_label) > 4 and game.font_sm.size(stage_label)[0] > 104:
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
        banner.fill((8, 11, 24, alpha))
        pygame.draw.rect(banner, (*COL_DASH_READY, alpha), (0, 0, 336, 48), 2)
        draw_text_pop(banner, game.level.elevation_label, game.font_sm, COL_GOLD, 168, 3, shadow_offset=1)
        draw_text_pop(banner, game.level.name, game.font_md, (255, 255, 255), 168, 15, shadow_offset=2)
        draw_text_pop(banner, game.level.subtitle, game.font_sm, (205, 232, 255), 168, 33, shadow_offset=1)
        canvas.blit(banner, ((VIRTUAL_WIDTH - 336) // 2, 25))

    boss = next((r for r in game.level.rats if r.alive and r.kind in ("rat_king", "rat_overlord")), None)
    if boss is not None and game.state == "PLAYING":
        bw = 220
        bx = (VIRTUAL_WIDTH - bw) // 2
        by = VIRTUAL_HEIGHT - 25
        bar_bg = pygame.Surface((bw + 16, 23), pygame.SRCALPHA)
        bar_bg.fill((8, 10, 20, 215))
        pygame.draw.rect(bar_bg, COL_RAT_SPINE, (0, 0, bw + 16, 23), 1)
        canvas.blit(bar_bg, (bx - 8, by - 4))
        b_title = "COSMIC RAT OVERLORD" if boss.kind == "rat_overlord" else "MUTANT RAT KING"
        draw_text_pop(canvas, b_title, game.font_sm, COL_GOLD, bx + bw // 2, by - 3, shadow_offset=1)
        pygame.draw.rect(canvas, (36, 24, 46), (bx, by + 10, bw, 5))
        fill = max(2, int(round(bw * (boss.hp / boss.max_hp))))
        bcol = COL_RAT_PLASMA if boss.kind == "rat_overlord" else COL_RAT_SPINE
        pygame.draw.rect(canvas, bcol, (bx, by + 10, fill, 5))


def draw_level_transition(canvas: pygame.Surface, game, total_levels: int) -> None:
    """Draw the skyward ascent transition curtain, letterbox bars, and stage card."""
    progress = min(1.0, game.transition_timer / max(0.01, game.transition_duration))
    if progress < 0.5:
        ease = 0.5 - 0.5 * math.cos(math.pi * (progress / 0.5))
        curtain_h = int(round(VIRTUAL_HEIGHT * ease))
        pygame.draw.rect(canvas, (8, 10, 22), (0, 0, VIRTUAL_WIDTH, curtain_h))
        pygame.draw.line(canvas, COL_DASH_READY, (0, curtain_h), (VIRTUAL_WIDTH, curtain_h), 2)
    else:
        ease = 0.5 - 0.5 * math.cos(math.pi * ((progress - 0.5) / 0.5))
        curtain_y = int(round(VIRTUAL_HEIGHT * ease))
        pygame.draw.rect(canvas, (8, 10, 22), (0, curtain_y, VIRTUAL_WIDTH, VIRTUAL_HEIGHT - curtain_y))
        pygame.draw.line(canvas, COL_DASH_READY, (0, curtain_y), (VIRTUAL_WIDTH, curtain_y), 2)

    if 0.12 <= progress <= 0.90:
        pygame.draw.rect(canvas, (4, 5, 12), (0, 0, VIRTUAL_WIDTH, 20))
        pygame.draw.rect(canvas, (4, 5, 12), (0, VIRTUAL_HEIGHT - 20, VIRTUAL_WIDTH, 20))

        for i in range(12):
            lx = 32 + i * 38
            ly = int((i * 47 + progress * 480) % VIRTUAL_HEIGHT)
            pygame.draw.line(canvas, (55, 110, 165), (lx, ly), (lx, ly + 14), 1)

        draw_tuxedo_cat(canvas, 62, 148 - int(progress * 32), 1, True, "jump", game.global_time)

        card = pygame.Surface((324, 80), pygame.SRCALPHA)
        card.fill((10, 14, 30, 240))
        pygame.draw.rect(card, COL_GOLD, (0, 0, 324, 80), 2)
        draw_text_pop(
            card,
            f"ASCENDING...  STAGE {game.next_level_index + 1} / {total_levels}",
            game.font_sm,
            COL_DASH_READY,
            162,
            7,
            shadow_offset=1,
        )
        draw_text_pop(
            card,
            f"{game.transition_prev_elev}  ->  {game.transition_next_elev}",
            game.font_sm,
            COL_GOLD,
            162,
            22,
            shadow_offset=1,
        )
        draw_text_pop(card, game.transition_next_biome, game.font_sm, (195, 232, 255), 162, 37, shadow_offset=1)
        draw_text_pop(card, game.transition_next_name, game.font_md, (255, 255, 255), 162, 53, shadow_offset=2)
        canvas.blit(card, ((VIRTUAL_WIDTH - 324) // 2 + 12, (VIRTUAL_HEIGHT - 80) // 2))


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
