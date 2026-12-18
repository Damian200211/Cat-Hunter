"""Procedural pixel-art sprite rendering for CatHunter."""

from __future__ import annotations

import math
import pygame

from cathunter.constants import (
    CAT_SKINS,
    COL_CAT_BLACK,
    COL_CAT_COLLAR,
    COL_CAT_COLLAR_EMPTY,
    COL_CAT_DARK_GRAY,
    COL_CAT_EYE,
    COL_CAT_EYE_SHADE,
    COL_CAT_PINK,
    COL_CAT_PINK_LIGHT,
    COL_CAT_WHITE,
    COL_DASH_READY,
    COL_GOLD,
    COL_RAT_DARK,
    COL_RAT_ELECTRIC,
    COL_RAT_EYE,
    COL_RAT_FUR,
    COL_RAT_MUTANT,
    COL_RAT_PLASMA,
    COL_RAT_SPINE,
    COL_RAT_STORM,
    COL_RAT_WING,
)


def _blit_pixel_rows(
    canvas: pygame.Surface,
    rows: list[str],
    palette: dict[str, tuple[int, int, int]],
    ox: int = 0,
    oy: int = 0,
) -> None:
    """Blit an ASCII pixel-art grid onto `canvas`."""
    w, h = canvas.get_size()
    for ry, row in enumerate(rows):
        py = ry + oy
        if not (0 <= py < h):
            continue
        for rx, ch in enumerate(row):
            if ch == ".":
                continue
            col = palette.get(ch)
            if col is None:
                continue
            px = rx + ox
            if 0 <= px < w:
                canvas.set_at((px, py), col)


# Upright sleek cat silhouette (24x22) inspired by reference:
# tall pink-lined ears, half-lidded golden eyes with slit pupils, sloped back,
# curved low tail, and subtle tuxedo white bib & paws.
_CAT_HEAD_OPEN = [
    "........#......#........",
    "........##....##........",
    "........#P#..#P#........",
    "........#p#..#p#........",
    "........#p####p#........",
    ".......#G######G#.......",
    ".......#e#e##e#e#.......",
    ".......#Y#Y##Y#Y#.......",
    ".......##y####y##.......",
    "........########........",
    ".........CCgCCC.........",
]

_CAT_HEAD_BLINK = [
    "........#......#........",
    "........##....##........",
    "........#P#..#P#........",
    "........#p#..#p#........",
    "........#p####p#........",
    ".......#G######G#.......",
    ".......##########.......",
    ".......#yy####yy#.......",
    ".......##########.......",
    "........########........",
    ".........CCgCCC.........",
]

_CAT_BODY_IDLE = [
    "........................",
    "........###wW###........",
    ".......#####wW##........",
    "......##G###wW##........",
    ".....##G####wW##........",
    ".....#######WW##........",
    "....###G####WW##........",
    ".#G#.#######WW##........",
    "G##W########WW##........",
    ".##..#######W##W........",
]

_CAT_BODY_RUN_A = [
    "........................",
    ".........##wW###........",
    ".......####GwW###.......",
    ".....###G###wW###.......",
    "..####G#####WW##........",
    "#G#.########WW##........",
    "....#######.WW##........",
    ".....#####..W###........",
    "....##...##..##.........",
    "...WW.....WW..WW........",
]

_CAT_BODY_RUN_B = [
    "........................",
    ".........##wW###........",
    "......####G#wW###.......",
    "...#####G###wW###.......",
    ".G#.########WW##........",
    "....########WW##........",
    ".....######.WW##........",
    "......####..W###........",
    ".......##..##...........",
    "......WW....WW..........",
]

_CAT_BODY_AIR = [
    "........................",
    "........###wW###........",
    "......####G#wW##........",
    "....###G####WW##........",
    "..##########WW##........",
    ".G#..#######WW##........",
    ".....######..W##........",
    "......####....WW........",
    ".....WW.................",
    "........................",
]

_CAT_BODY_LAND = [
    "........................",
    "........................",
    "........................",
    ".........CCgCCC.........",
    "......#####G#wW###......",
    "...#####G####wW####.....",
    ".#G.#########WW####.....",
    "#...#########WW####.....",
    ".....#######..WW..WW....",
    ".....WW...WW............",
]

_CAT_BODY_DASH_A = [
    "........................",
    ".....####G##wW###.......",
    "..#####G####wW####......",
    "#W##########WW#####WW...",
    "....########WW###.......",
    "......####....WW........",
    "........................",
    "........................",
    "........................",
    "........................",
]

_CAT_BODY_DASH_B = [
    "........................",
    "....####G###wW####......",
    ".#####G#####wW#####WW...",
    "##W#########WW####......",
    "...#########WW###.......",
    ".....#####....WW........",
    "........................",
    "........................",
    "........................",
    "........................",
]

_CAT_BODY_DASH_UP = [
    "........................",
    ".........##WW##WW.......",
    "........###WW###........",
    "........###WW###........",
    ".......####WW###........",
    ".......#####W##.........",
    "........######..........",
    ".........####...........",
    ".........###............",
    "..........#W............",
]

_CAT_BODY_DASH_DOWN = [
    "...........#W...........",
    "...........##...........",
    "..........###...........",
    ".........#####..........",
    "........######..........",
    "........####WW#.........",
    "........####WW##........",
    ".........###WW##........",
    ".........##WW##.........",
    "..........WW..WW........",
]

_CAT_BODY_CLIMB_A = [
    "........................",
    ".........##WW###WW......",
    ".......#####WW####......",
    "......######WW###.......",
    ".....#######WW##........",
    "....########WW##........",
    "..##########WW##WW......",
    ".##..#######WW###.......",
    ".....######.WW#.........",
    "......WW................",
]

_CAT_BODY_CLIMB_B = [
    "........................",
    ".........##WW####.......",
    ".......#####WW###WW.....",
    "......######WW###.......",
    ".....#######WW##WW......",
    "....########WW##........",
    "..##########WW###.......",
    ".##..#######WW##........",
    ".....######.WW#.........",
    ".......WW...............",
]

_CAT_BODY_SLEEP = [
    "........................",
    "........................",
    "........................",
    "........................",
    "........................",
    "....####G###G...........",
    "..###G######G####.......",
    ".#G###############WW....",
    "##################WW....",
    ".################wW.....",
]


def draw_tuxedo_cat(
    surface: pygame.Surface,
    x: float,
    y: float,
    facing: int,
    has_dash: bool,
    state: str,
    anim_time: float,
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    stamina_low: bool = False,
    invuln_blink: bool = False,
    color_override: tuple[int, int, int] | None = None,
    skin: str = "tuxedo",
) -> None:
    """Draw the expressive stray cat sprite onto `surface` at screen (x, y)."""
    if invuln_blink:
        return

    canvas_w = 32 if state == "bite" else 24
    sprite_ox = 4 if state == "bite" else 0
    canvas = pygame.Surface((canvas_w, 24), pygame.SRCALPHA)
    collar_col = COL_CAT_COLLAR if has_dash else COL_CAT_COLLAR_EMPTY
    if stamina_low and int(anim_time * 16) % 2 == 0:
        collar_col = (255, 195, 110)

    skin_pal = CAT_SKINS.get(skin, CAT_SKINS["tuxedo"])
    if color_override:
        palette = {
            "#": color_override,
            "G": color_override,
            "W": color_override,
            "w": color_override,
            "P": color_override,
            "p": color_override,
            "Y": color_override,
            "y": color_override,
            "e": color_override,
            "C": color_override,
            "g": color_override,
        }
    else:
        palette = {
            "#": skin_pal["fur"],
            "G": skin_pal["fur_shade"],
            "W": skin_pal["bib"],
            "w": skin_pal["bib_shade"],
            "P": COL_CAT_PINK,
            "p": COL_CAT_PINK_LIGHT,
            "Y": skin_pal["eye"],
            "y": skin_pal["eye_shade"],
            "e": (255, 250, 200),
            "C": collar_col,
            "g": COL_GOLD if has_dash else (188, 160, 90),
        }

    blinking = state == "sleep" or (state == "idle" and (anim_time % 4.2) > 4.05)
    head_rows = _CAT_HEAD_BLINK if blinking else _CAT_HEAD_OPEN

    head_ox, head_oy = 0, 2
    body_oy = 12
    tilt_deg = 0.0
    if state == "sleep":
        breath = 1 if math.sin(anim_time * 2.6) > 0.35 else 0
        body_rows = _CAT_BODY_SLEEP
        head_ox = 2
        head_oy = 9 + breath
        body_oy = 12
    elif state == "land":
        body_rows = _CAT_BODY_LAND
        head_ox = 1
        head_oy = 5
        body_oy = 12
    elif state == "run":
        stride = int(anim_time * 14.0) % 2
        body_rows = _CAT_BODY_RUN_A if stride == 0 else _CAT_BODY_RUN_B
        head_ox = 1
        head_oy = 2 + (1 if stride == 1 else 0)
    elif state in ("jump", "fall"):
        body_rows = _CAT_BODY_AIR
        head_oy = 1 if state == "jump" else 2
    elif state in ("dash", "dash_diag_up", "dash_diag_down"):
        dash_frame = int(anim_time * 28.0) % 2
        body_rows = _CAT_BODY_DASH_A if dash_frame == 0 else _CAT_BODY_DASH_B
        head_ox = 3 if dash_frame == 0 else 2
        head_oy = 4
        body_oy = 14
        if state == "dash_diag_up":
            tilt_deg = 24.0
        elif state == "dash_diag_down":
            tilt_deg = -24.0
    elif state == "dash_up":
        body_rows = _CAT_BODY_DASH_UP
        head_ox = 0
        head_oy = 0
        body_oy = 10
    elif state in ("dash_down", "slam"):
        _blit_pixel_rows(canvas, _CAT_BODY_DASH_DOWN, palette, ox=0, oy=2)
        _blit_pixel_rows(canvas, head_rows, palette, ox=0, oy=10)
        # Outstretched diving paws below head
        canvas.set_at((10, 21), palette["W"])
        canvas.set_at((11, 21), palette["W"])
        canvas.set_at((14, 21), palette["W"])
        canvas.set_at((15, 21), palette["W"])
        if state == "slam" and not color_override:
            pygame.draw.line(canvas, COL_GOLD, (9, 22), (16, 22), 1)
            canvas.set_at((10, 23), palette["P"])
            canvas.set_at((15, 23), palette["P"])
        body_rows = None
    elif state in ("climb", "climb_move"):
        if state == "climb_move":
            climb_step = int(anim_time * 14.0) % 2
            body_rows = _CAT_BODY_CLIMB_A if climb_step == 0 else _CAT_BODY_CLIMB_B
            head_ox = 1
            head_oy = 2 + climb_step
        else:
            body_rows = _CAT_BODY_CLIMB_A
            head_ox = 1
            head_oy = 2 + (1 if math.sin(anim_time * 4.5) > 0.6 else 0)
    else:
        body_rows = _CAT_BODY_IDLE

    if state == "bite":
        chomp = int(anim_time * 24.0) % 2
        body_rows = _CAT_BODY_RUN_A
        head_ox = sprite_ox + (3 if chomp == 0 else 4)
        head_oy = 3
        body_oy = 12
        _blit_pixel_rows(canvas, body_rows, palette, ox=sprite_ox, oy=body_oy)
        _blit_pixel_rows(canvas, head_rows, palette, ox=head_ox, oy=head_oy)
        if not color_override:
            fang_col = palette["W"]
            bite_pink = palette["P"]
            jaw_x = head_ox + 15
            if chomp == 0:
                # Wide lunging jaws with upper & lower fangs
                pygame.draw.rect(canvas, bite_pink, (jaw_x, head_oy + 6, 4, 4))
                pygame.draw.line(canvas, fang_col, (jaw_x + 1, head_oy + 5), (jaw_x + 2, head_oy + 6), 1)
                canvas.set_at((jaw_x + 3, head_oy + 6), fang_col)
                pygame.draw.line(canvas, fang_col, (jaw_x + 1, head_oy + 10), (jaw_x + 2, head_oy + 9), 1)
                canvas.set_at((jaw_x + 3, head_oy + 9), fang_col)
                # Forward bite slash gleam
                pygame.draw.line(canvas, (255, 236, 190), (jaw_x + 5, head_oy + 4), (jaw_x + 6, head_oy + 11), 1)
            else:
                # Clamped snap chomp + bright crescent bite arc
                pygame.draw.rect(canvas, fang_col, (jaw_x + 1, head_oy + 7, 3, 2))
                canvas.set_at((jaw_x + 2, head_oy + 6), bite_pink)
                canvas.set_at((jaw_x + 2, head_oy + 9), bite_pink)
                for ay in range(-4, 5):
                    ax = jaw_x + 6 - abs(ay) // 2
                    if 0 <= head_oy + 8 + ay < 24 and ax < canvas_w:
                        canvas.set_at((ax, head_oy + 8 + ay), fang_col)
                        if ax - 1 >= 0 and abs(ay) <= 2:
                            canvas.set_at((ax - 1, head_oy + 8 + ay), bite_pink)
        body_rows = None

    if body_rows is not None:
        _blit_pixel_rows(canvas, body_rows, palette, ox=sprite_ox + 0, oy=body_oy)
        _blit_pixel_rows(canvas, head_rows, palette, ox=sprite_ox + head_ox, oy=head_oy)

    # Subtle tail-tip motion in idle, plus energy streak pixels in dash
    if state == "idle" and not color_override:
        wag = int(round(math.sin(anim_time * 4.5)))
        if wag > 0:
            canvas.set_at((0, 19), COL_CAT_BLACK)
            canvas.set_at((1, 18), COL_CAT_BLACK)
    elif state.startswith("dash") and not color_override:
        streak_x = 0 if int(anim_time * 28.0) % 2 == 0 else 2
        canvas.set_at((streak_x, 15), COL_DASH_READY)
        canvas.set_at((streak_x + 1, 17), COL_DASH_READY)

    if tilt_deg != 0.0:
        canvas = pygame.transform.rotate(canvas, tilt_deg)

    if facing < 0:
        canvas = pygame.transform.flip(canvas, True, False)

    # Anchor body center (x_local=12) to hitbox center (x + 6) and feet (y_local=22) to hitbox bottom (y + 14)
    cw, ch = canvas.get_size()
    if abs(squash_x - 1.0) > 0.02 or abs(squash_y - 1.0) > 0.02:
        new_w = max(8, int(round(cw * squash_x)))
        new_h = max(8, int(round(ch * squash_y)))
        canvas = pygame.transform.scale(canvas, (new_w, new_h))
        draw_x = int(round(x + 6 - new_w * 0.5))
        draw_y = int(round(y + 14 - new_h * (22.0 / 24.0)))
    else:
        draw_x = int(round(x + 6 - cw * 0.5))
        draw_y = int(round(y + 14 - ch * (22.0 / 24.0)))

    surface.blit(canvas, (draw_x, draw_y))


def _draw_outlined_rect(
    surface: pygame.Surface,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    rect: tuple[int, int, int, int],
) -> None:
    """Draw a crisp 1px dark-outlined pixel-art rectangle."""
    pygame.draw.rect(surface, fill, rect)
    pygame.draw.rect(surface, outline, rect, 1)


def _draw_crown(
    surface: pygame.Surface,
    x: int,
    y: int,
    outline: tuple[int, int, int],
    gem_col: tuple[int, int, int],
) -> None:
    """Draw a 3-point golden pixel-art boss crown with central jewel."""
    pts = [(x, y + 4), (x + 1, y), (x + 3, y + 3), (x + 5, y), (x + 6, y + 4)]
    pygame.draw.polygon(surface, COL_GOLD, pts)
    pygame.draw.polygon(surface, outline, pts, 1)
    pygame.draw.line(surface, (255, 246, 170), (x + 1, y + 3), (x + 5, y + 3), 1)
    surface.set_at((x + 3, y + 3), gem_col)


def _draw_dorsal_spikes(
    surface: pygame.Surface,
    xs: tuple[int, ...],
    base_y: int,
    height: int,
    color: tuple[int, int, int],
    tip_color: tuple[int, int, int],
    outline: tuple[int, int, int],
) -> None:
    """Draw shaded outlined dorsal warning spikes."""
    for sx in xs:
        pts = [(sx, base_y), (sx + 2, base_y - height), (sx + 4, base_y)]
        pygame.draw.polygon(surface, color, pts)
        pygame.draw.polygon(surface, outline, pts, 1)
        surface.set_at((sx + 2, base_y - height + 1), tip_color)


def draw_mutated_rat(
    surface: pygame.Surface,
    x: float,
    y: float,
    w: int,
    h: int,
    kind: str,
    facing: int,
    anim_time: float,
    hurt_flash: bool = False,
    telegraph: bool = False,
) -> None:
    """Draw one of the mutated rat enemy types or the Rat King boss."""
    canvas = pygame.Surface((w + 12, h + 10), pygame.SRCALPHA)
    ox, oy = 6, 7

    outline = (62, 38, 76) if hurt_flash else (20, 16, 28)
    fur = (255, 248, 252) if hurt_flash else COL_RAT_FUR
    fur_hi = (255, 255, 255) if hurt_flash else (136, 124, 156)
    dark = (228, 178, 210) if hurt_flash else COL_RAT_DARK
    mutant = (255, 255, 190) if hurt_flash else COL_RAT_MUTANT
    mutant_hi = (255, 255, 240) if hurt_flash else (216, 255, 172)
    spine = (255, 178, 224) if hurt_flash else COL_RAT_SPINE
    spine_hi = (255, 240, 250) if hurt_flash else (255, 165, 214)
    eye = COL_RAT_EYE

    bob = int(round(math.sin(anim_time * 12.0)))
    stride = 1 if int(anim_time * 11.0) % 2 == 0 else -1
    tail_wave = int(round(math.sin(anim_time * 9.0) * 2))

    if kind == "rat_king":
        # Massive mutated Rat King boss (w=28, h=22)
        pygame.draw.line(canvas, outline, (ox + 2, oy + h - 6), (1, oy + h - 10 + tail_wave), 4)
        pygame.draw.line(canvas, spine, (ox + 2, oy + h - 6), (1, oy + h - 10 + tail_wave), 2)
        canvas.set_at((1, oy + h - 10 + tail_wave), mutant)
        _draw_outlined_rect(canvas, dark, outline, (ox + 4 + stride, oy + h - 4, 6, 4))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 10 - stride, oy + h - 4, 6, 4))
        # Hulking rounded haunch & arched shoulder silhouette
        _draw_outlined_rect(canvas, dark, outline, (ox + 1, oy + 5 + bob, w - 4, h - 7))
        pygame.draw.rect(canvas, dark, (ox + 4, oy + 3 + bob, w - 11, 3))
        pygame.draw.line(canvas, outline, (ox + 4, oy + 3 + bob), (ox + w - 8, oy + 3 + bob), 1)
        pygame.draw.rect(canvas, fur, (ox + 3, oy + 5 + bob, w - 9, h - 10))
        pygame.draw.line(canvas, fur_hi, (ox + 5, oy + 5 + bob), (ox + w - 9, oy + 5 + bob), 1)
        _draw_dorsal_spikes(canvas, (ox + 4, ox + 9, ox + 14), oy + 4 + bob, 4, spine, spine_hi, outline)
        # Glowing toxic pustules with highlight
        pygame.draw.circle(canvas, outline, (ox + 9, oy + 12 + bob), 4)
        pygame.draw.circle(canvas, mutant, (ox + 9, oy + 12 + bob), 3)
        canvas.set_at((ox + 8, oy + 11 + bob), mutant_hi)
        pygame.draw.circle(canvas, outline, (ox + 16, oy + 10 + bob), 3)
        pygame.draw.circle(canvas, mutant, (ox + 16, oy + 10 + bob), 2)
        # Snout, notched mutant ear & crown
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 9, oy + 7 + bob, 10, 9))
        pygame.draw.ellipse(canvas, outline, (ox + w - 12, oy + 2 + bob, 5, 6))
        pygame.draw.ellipse(canvas, spine, (ox + w - 11, oy + 3 + bob, 3, 4))
        _draw_crown(canvas, ox + w - 8, oy + 2 + bob, outline, COL_RAT_EYE)
        # Glowing angry eye, nose, and twin fangs
        pygame.draw.rect(canvas, eye, (ox + w - 6, oy + 9 + bob, 3, 2))
        canvas.set_at((ox + w - 4, oy + 9 + bob), (255, 220, 220))
        canvas.set_at((ox + w, oy + 10 + bob), COL_RAT_SPINE)
        pygame.draw.rect(canvas, (245, 248, 255), (ox + w - 3, oy + 14 + bob, 2, 3))
        pygame.draw.rect(canvas, (245, 248, 255), (ox + w - 6, oy + 14 + bob, 1, 2))
    elif kind == "rat_overlord":
        # Cosmic Rat Overlord (Level 15 Boss, w=30, h=24)
        armor_dark = (224, 210, 245) if hurt_flash else (48, 38, 78)
        armor_mid = (255, 248, 255) if hurt_flash else (88, 72, 128)
        armor_top = (255, 255, 255) if hurt_flash else (148, 128, 204)
        armor_leg = (210, 190, 232) if hurt_flash else (44, 34, 68)
        pygame.draw.line(canvas, outline, (ox + 2, oy + h - 6), (1, oy + h - 11 + tail_wave), 4)
        pygame.draw.line(canvas, spine if hurt_flash else COL_RAT_PLASMA, (ox + 2, oy + h - 6), (1, oy + h - 11 + tail_wave), 2)
        _draw_outlined_rect(canvas, armor_leg, outline, (ox + 4 + stride, oy + h - 4, 6, 4))
        _draw_outlined_rect(canvas, armor_leg, outline, (ox + w - 10 - stride, oy + h - 4, 6, 4))
        _draw_outlined_rect(canvas, armor_dark, outline, (ox + 1, oy + 5 + bob, w - 4, h - 7))
        pygame.draw.rect(canvas, armor_mid, (ox + 4, oy + 3 + bob, w - 12, 3))
        pygame.draw.line(canvas, outline, (ox + 4, oy + 3 + bob), (ox + w - 9, oy + 3 + bob), 1)
        pygame.draw.rect(canvas, armor_mid, (ox + 3, oy + 5 + bob, w - 9, h - 10))
        pygame.draw.line(canvas, armor_top, (ox + 5, oy + 5 + bob), (ox + w - 11, oy + 5 + bob), 1)
        # Glowing plasma core vents on flank
        for vx in (ox + 7, ox + 12):
            pygame.draw.rect(canvas, COL_RAT_PLASMA, (vx, oy + 10 + bob, 3, 5))
            pygame.draw.rect(canvas, (255, 210, 250), (vx + 1, oy + 11 + bob, 1, 3))
        _draw_dorsal_spikes(canvas, (ox + 4, ox + 9, ox + 14), oy + 4 + bob, 5, COL_RAT_PLASMA, (255, 215, 250), outline)
        # Cosmic snout & clean glass dome visor
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 10, oy + 7 + bob, 9, 8))
        pygame.draw.circle(canvas, (125, 225, 255), (ox + w - 6, oy + 9 + bob), 6, 1)
        pygame.draw.arc(canvas, (235, 250, 255), (ox + w - 11, oy + 4 + bob, 9, 9), 1.4, 2.7, 1)
        _draw_crown(canvas, ox + w - 9, oy + 1 + bob, outline, COL_RAT_ELECTRIC)
        pygame.draw.rect(canvas, COL_RAT_PLASMA, (ox + w - 7, oy + 9 + bob, 4, 2))
        canvas.set_at((ox + w - 4, oy + 9 + bob), (255, 240, 255))
        pygame.draw.rect(canvas, (245, 248, 255), (ox + w - 3, oy + 14 + bob, 2, 3))
    elif kind == "astro_rat":
        # Cosmic Void-Suit Rat (w=16, h=14) - spiked plasma pack + plasma bolts!
        suit_boot = (208, 202, 232) if hurt_flash else (62, 70, 96)
        suit_mid = (255, 250, 255) if hurt_flash else (194, 206, 232)
        suit_shade = (224, 218, 245) if hurt_flash else (98, 110, 144)
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 3)
        pygame.draw.line(canvas, spine if hurt_flash else COL_RAT_PLASMA, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 1)
        _draw_outlined_rect(canvas, suit_boot, outline, (ox + 3 + stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, suit_boot, outline, (ox + w - 6 - stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, suit_mid, outline, (ox + 1, oy + 4 + bob, w - 3, h - 5))
        pygame.draw.rect(canvas, suit_shade, (ox + 2, oy + 7 + bob, w - 5, h - 9))
        pygame.draw.rect(canvas, (255, 255, 255) if hurt_flash else (242, 248, 255), (ox + 3, oy + 5 + bob, w - 7, 2))
        _draw_dorsal_spikes(canvas, (ox + 2, ox + 6), oy + 4 + bob, 5, COL_RAT_PLASMA, (255, 210, 248), outline)
        # Bubble helmet with glare highlight
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 8, oy + 4 + bob, 6, 5))
        pygame.draw.circle(canvas, (120, 225, 255), (ox + w - 5, oy + 6 + bob), 5, 1)
        canvas.set_at((ox + w - 7, oy + 3 + bob), (245, 252, 255))
        pygame.draw.rect(canvas, COL_RAT_PLASMA, (ox + w - 5, oy + 5 + bob, 2, 2))
    elif kind == "storm_rat":
        # Storm-Cloud Puff Rat (w=16, h=13) - cloud fur + lightning bolts!
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 4), (0, oy + h - 8 + tail_wave), 3)
        pygame.draw.line(canvas, COL_RAT_STORM, (ox + 1, oy + h - 4), (0, oy + h - 8 + tail_wave), 1)
        cloud_col = (232, 224, 248) if hurt_flash else (112, 124, 154)
        puff_col = (255, 244, 188) if telegraph else (178, 192, 220)
        puff_hi = (255, 252, 225) if telegraph else (222, 232, 250)
        _draw_outlined_rect(canvas, dark, outline, (ox + 3, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 6, oy + h - 3, 3, 3))
        pygame.draw.circle(canvas, outline, (ox + 5, oy + 7 + bob), 6)
        pygame.draw.circle(canvas, outline, (ox + 10, oy + 6 + bob), 6)
        pygame.draw.circle(canvas, cloud_col, (ox + 5, oy + 7 + bob), 5)
        pygame.draw.circle(canvas, puff_col, (ox + 10, oy + 6 + bob), 5)
        pygame.draw.circle(canvas, puff_hi, (ox + 9, oy + 4 + bob), 2)
        # Zigzag electric horn & glowing storm eye
        pygame.draw.polygon(canvas, outline, [(ox + 5, oy + 3 + bob), (ox + 7, oy - 2 + bob), (ox + 9, oy + 3 + bob)])
        pygame.draw.rect(canvas, COL_RAT_STORM, (ox + 6, oy + bob, 2, 3))
        pygame.draw.rect(canvas, COL_RAT_STORM, (ox + w - 4, oy + 5 + bob, 3, 2))
        canvas.set_at((ox + w - 2, oy + 5 + bob), (255, 255, 230))
    elif kind == "blink":
        # Bio-Static Blink Rat (w=14, h=11) - cyan electric fur + dash lunge!
        elec = (255, 255, 255) if (hurt_flash or telegraph) else COL_RAT_ELECTRIC
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 3), (0, oy + h - 6 + tail_wave), 3)
        pygame.draw.line(canvas, elec, (ox + 1, oy + h - 3), (0, oy + h - 6 + tail_wave), 1)
        _draw_outlined_rect(canvas, dark, outline, (ox + 2 + stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 5 - stride // 2, oy + h - 3, 3, 3))
        body_col = (224, 244, 255) if hurt_flash else ((66, 114, 156) if telegraph else (44, 72, 102))
        coat_col = (255, 255, 255) if hurt_flash else ((112, 194, 238) if telegraph else (76, 122, 162))
        _draw_outlined_rect(canvas, body_col, outline, (ox + 1, oy + 2 + bob, w - 3, h - 3))
        pygame.draw.rect(canvas, coat_col, (ox + 2, oy + 3 + bob, w - 5, 3))
        pygame.draw.rect(canvas, elec, (ox + 3, oy + 1 + bob, 6, 2))
        _draw_outlined_rect(canvas, coat_col, outline, (ox + w - 5, oy + 3 + bob, 6, 5))
        pygame.draw.rect(canvas, COL_GOLD, (ox + w - 3, oy + 4 + bob, 2, 2))
        canvas.set_at((ox + w - 2, oy + 4 + bob), (255, 252, 210))
        if telegraph:
            # Detailed crackling lightning arcs instead of a white rectangle box
            spark_flip = 1 if int(anim_time * 24.0) % 2 == 0 else -1
            pygame.draw.line(canvas, (255, 255, 255), (ox + 2, oy + bob), (ox + 4, oy - 2 + bob), 1)
            pygame.draw.line(canvas, COL_RAT_ELECTRIC, (ox + 4, oy - 2 + bob), (ox + 6, oy + bob), 1)
            pygame.draw.line(canvas, (255, 255, 255), (ox + 8, oy + bob), (ox + 10, oy - 2 + bob), 1)
            canvas.set_at((ox + w + 1, oy + 5 + bob + spark_flip), (255, 255, 255))
            canvas.set_at((ox + w + 2, oy + 4 + bob), COL_RAT_ELECTRIC)
    elif kind == "winged":
        # Mutant Bat-Rat (w=14, h=12) - flying/swooping winged mutant!
        wing_flap = int(round(math.sin(anim_time * 22.0) * 4))
        wing_col = (255, 255, 255) if hurt_flash else COL_RAT_WING
        wing_rib = (240, 210, 250) if hurt_flash else (112, 54, 134)
        l_wing = [(ox + 5, oy + 5), (ox - 4, oy + 1 - wing_flap), (ox + 2, oy + 8)]
        r_wing = [(ox + 8, oy + 5), (ox + w + 3, oy + 1 - wing_flap), (ox + w - 2, oy + 8)]
        pygame.draw.polygon(canvas, wing_col, l_wing)
        pygame.draw.polygon(canvas, outline, l_wing, 1)
        pygame.draw.line(canvas, wing_rib, (ox + 4, oy + 5), (ox - 1, oy + 3 - wing_flap // 2), 1)
        pygame.draw.polygon(canvas, wing_col, r_wing)
        pygame.draw.polygon(canvas, outline, r_wing, 1)
        pygame.draw.line(canvas, wing_rib, (ox + 9, oy + 5), (ox + w, oy + 3 - wing_flap // 2), 1)
        _draw_outlined_rect(canvas, fur, outline, (ox + 3, oy + 3, w - 6, h - 4))
        pygame.draw.line(canvas, fur_hi, (ox + 4, oy + 4), (ox + w - 5, oy + 4), 1)
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 6, oy, 4, 4))
        canvas.set_at((ox + w - 4, oy + 1), COL_RAT_SPINE)
        pygame.draw.rect(canvas, COL_GOLD, (ox + w - 5, oy + 5, 2, 2))
        canvas.set_at((ox + w - 4, oy + 5), (255, 252, 210))
    elif kind == "hulk":
        # Spiked Armored Charger Rat (w=18, h=14) - cannot be stomped!
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 3)
        pygame.draw.line(canvas, spine, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 1)
        _draw_outlined_rect(canvas, dark, outline, (ox + 3 + stride // 2, oy + h - 3, 4, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 7 - stride // 2, oy + h - 3, 4, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + 1, oy + 3 + bob, w - 2, h - 4))
        pygame.draw.rect(canvas, fur, (ox + 3, oy + 5 + bob, w - 6, h - 7))
        pygame.draw.line(canvas, fur_hi, (ox + 4, oy + 5 + bob), (ox + w - 5, oy + 5 + bob), 1)
        _draw_dorsal_spikes(canvas, (ox + 2, ox + 7, ox + 12), oy + 3 + bob, 6, spine, spine_hi, outline)
        # Snout, glaring eye & jutting tusk
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 6, oy + 5 + bob, 7, 6))
        pygame.draw.rect(canvas, eye, (ox + w - 4, oy + 6 + bob, 3, 2))
        canvas.set_at((ox + w - 3, oy + 6 + bob), (255, 220, 220))
        pygame.draw.rect(canvas, (245, 248, 255), (ox + w - 1, oy + 8 + bob, 1, 2))
    elif kind == "spitter":
        # Acid Spitter Rat (w=14, h=12)
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 4), (0, oy + h - 6 + tail_wave), 3)
        pygame.draw.line(canvas, mutant, (ox + 1, oy + h - 4), (0, oy + h - 6 + tail_wave), 1)
        _draw_outlined_rect(canvas, dark, outline, (ox + 2 + stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 5 - stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + 1, oy + 2 + bob, w - 2, h - 3))
        # Swollen glowing green acid sac on back with outline + highlight bubble
        sac_r = 4 if telegraph else 3
        pygame.draw.circle(canvas, outline, (ox + 6, oy + 4 + bob), sac_r + 1)
        pygame.draw.circle(canvas, mutant, (ox + 6, oy + 4 + bob), sac_r)
        canvas.set_at((ox + 5, oy + 3 + bob), mutant_hi)
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 6, oy + 4 + bob, 7, 5))
        pygame.draw.rect(canvas, mutant, (ox + w - 3, oy + 5 + bob, 2, 2))
        canvas.set_at((ox + w, oy + 7 + bob), mutant_hi)
    elif kind == "aquatic":
        # Flooded Tunnel Fin-Rat (w=14, h=11)
        fin_col = (255, 255, 220) if hurt_flash else (52, 215, 198)
        scale_col = (232, 245, 255) if hurt_flash else (68, 126, 134)
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 4), (0, oy + h - 6 + tail_wave), 3)
        pygame.draw.line(canvas, fin_col, (ox + 1, oy + h - 4), (0, oy + h - 6 + tail_wave), 1)
        pygame.draw.polygon(canvas, fin_col, [(ox + 4, oy + 2 + bob), (ox + 7, oy - 3 + bob), (ox + 9, oy + 2 + bob)])
        pygame.draw.polygon(canvas, outline, [(ox + 4, oy + 2 + bob), (ox + 7, oy - 3 + bob), (ox + 9, oy + 2 + bob)], 1)
        _draw_outlined_rect(canvas, scale_col, outline, (ox + 1, oy + 2 + bob, w - 3, h - 4))
        pygame.draw.rect(canvas, fin_col, (ox + 3, oy + 5 + bob, w - 6, 2))
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 5, oy + 3 + bob, 6, 5))
        pygame.draw.rect(canvas, COL_GOLD, (ox + w - 3, oy + 4 + bob, 2, 2))
    elif kind == "drone_rat":
        # Industrial / Rocket Armored Security Drone-Rat (w=16, h=13)
        steel = (242, 246, 255) if hurt_flash else (122, 132, 152)
        steel_dk = (205, 212, 232) if hurt_flash else (72, 78, 96)
        visor = (255, 225, 175) if telegraph else (255, 92, 62)
        pygame.draw.line(canvas, outline, (ox + 6, oy + 2 + bob), (ox + 6, oy - 3 + bob), 2)
        canvas.set_at((ox + 6, oy - 3 + bob), visor)
        _draw_outlined_rect(canvas, steel_dk, outline, (ox + 2, oy + h - 3, w - 5, 3))
        _draw_outlined_rect(canvas, steel, outline, (ox + 1, oy + 2 + bob, w - 3, h - 4))
        _draw_dorsal_spikes(canvas, (ox + 2, ox + 8), oy + 2 + bob, 4, visor, (255, 248, 220), outline)
        _draw_outlined_rect(canvas, steel_dk, outline, (ox + w - 6, oy + 4 + bob, 7, 6))
        pygame.draw.rect(canvas, visor, (ox + w - 4, oy + 5 + bob, 4, 2))
    elif kind == "wall_crawler":
        # Wall-Climbing Spider Rat (w=12, h=12)
        crawl_col = (245, 225, 255) if hurt_flash else (96, 78, 124)
        for ly in (oy + 2, oy + 6, oy + 10):
            pygame.draw.line(canvas, outline, (ox, ly), (ox - 3, ly - 1 + stride), 2)
            pygame.draw.line(canvas, outline, (ox + w, ly), (ox + w + 3, ly + 1 - stride), 2)
        _draw_outlined_rect(canvas, crawl_col, outline, (ox + 1, oy + 1, w - 2, h - 2))
        pygame.draw.rect(canvas, mutant, (ox + 3, oy + 3, w - 6, 3))
        pygame.draw.rect(canvas, COL_RAT_EYE, (ox + w - 5, oy + 6, 2, 2))
        pygame.draw.rect(canvas, COL_RAT_EYE, (ox + w - 8, oy + 6, 2, 2))
    elif kind == "zero_g":
        # Zero-Gravity Cosmic Mutant Rat (w=15, h=13)
        orb_col = (255, 240, 255) if hurt_flash else COL_RAT_PLASMA
        body_z = (232, 220, 255) if hurt_flash else (106, 76, 168)
        pygame.draw.circle(canvas, outline, (ox + w // 2, oy + h // 2 + bob), 8, 1)
        pygame.draw.circle(canvas, COL_RAT_ELECTRIC, (ox + w // 2, oy + h // 2 + bob), 7, 1)
        _draw_outlined_rect(canvas, body_z, outline, (ox + 2, oy + 3 + bob, w - 4, h - 5))
        pygame.draw.rect(canvas, orb_col, (ox + 4, oy + 4 + bob, 4, 2))
        pygame.draw.rect(canvas, (255, 250, 210), (ox + w - 5, oy + 5 + bob, 3, 2))
    else:
        # Sewer Stalker Rat (w=14, h=10)
        pygame.draw.line(canvas, outline, (ox + 1, oy + h - 3), (0, oy + h - 5 + tail_wave), 3)
        pygame.draw.line(canvas, (195, 118, 152), (ox + 1, oy + h - 3), (0, oy + h - 5 + tail_wave), 1)
        _draw_outlined_rect(canvas, dark, outline, (ox + 2 + stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 5 - stride // 2, oy + h - 3, 3, 3))
        _draw_outlined_rect(canvas, fur, outline, (ox + 1, oy + 2 + bob, w - 3, h - 3))
        pygame.draw.line(canvas, fur_hi, (ox + 3, oy + 3 + bob), (ox + w - 4, oy + 3 + bob), 1)
        pygame.draw.rect(canvas, dark, (ox + 3, oy + 1 + bob, 5, 2))
        # Mutant green patch + highlight
        pygame.draw.rect(canvas, mutant, (ox + 4, oy + 4 + bob, 3, 2))
        canvas.set_at((ox + 5, oy + 4 + bob), mutant_hi)
        # Pointed snout + notched ear + red eye + pink nose
        _draw_outlined_rect(canvas, fur, outline, (ox + w - 5, oy + 3 + bob, 6, 4))
        _draw_outlined_rect(canvas, dark, outline, (ox + w - 6, oy + bob, 3, 3))
        canvas.set_at((ox + w - 5, oy + 1 + bob), (225, 125, 155))
        pygame.draw.rect(canvas, eye, (ox + w - 3, oy + 4 + bob, 2, 2))
        canvas.set_at((ox + w, oy + 4 + bob), (235, 120, 145))

    if facing < 0:
        canvas = pygame.transform.flip(canvas, True, False)

    surface.blit(canvas, (int(round(x - ox)), int(round(y - oy))))


def draw_cat_food_bowl(
    surface: pygame.Surface,
    x: float,
    y: float,
    active: bool,
    anim_time: float,
) -> None:
    """Draw a pixel-art cat food bowl checkpoint (`x, y` is tile top-left of 16x16 cell)."""
    sx = int(round(x))
    sy = int(round(y))

    # Subtle ground shadow under dish
    pygame.draw.line(surface, (18, 22, 34), (sx + 1, sy + 15), (sx + 14, sy + 15), 1)

    # Kibble mound inside the bowl with chunky shaded nuggets
    if active:
        kibble_dark = (128, 72, 34)
        kibble_mid = (176, 108, 48)
        kibble_light = (224, 156, 78)
        salmon_bit = (255, 134, 152)
        pygame.draw.ellipse(surface, kibble_dark, (sx + 2, sy + 4, 12, 7))
        pygame.draw.rect(surface, kibble_mid, (sx + 3, sy + 5, 10, 4))
        for kx, ky in ((sx + 3, sy + 5), (sx + 6, sy + 4), (sx + 9, sy + 5), (sx + 11, sy + 6)):
            pygame.draw.rect(surface, kibble_light, (kx, ky, 2, 2))
        pygame.draw.rect(surface, salmon_bit, (sx + 5, sy + 6, 2, 2))
        pygame.draw.rect(surface, salmon_bit, (sx + 9, sy + 6, 2, 1))
        # Floating 4-point pixel sparkle above active bowl
        bob = int(round(math.sin(anim_time * 5.0) * 1.5))
        pygame.draw.rect(surface, (72, 235, 255), (sx + 7, sy - 3 + bob, 2, 4))
        pygame.draw.rect(surface, (72, 235, 255), (sx + 6, sy - 2 + bob, 4, 2))
        pygame.draw.rect(surface, (235, 255, 255), (sx + 7, sy - 2 + bob, 2, 2))
    else:
        pygame.draw.ellipse(surface, (62, 48, 38), (sx + 3, sy + 6, 10, 4))
        surface.set_at((sx + 5, sy + 7), (102, 78, 56))
        surface.set_at((sx + 9, sy + 7), (102, 78, 56))

    # Trapezoid ceramic dish with dark pixel outline, highlight rim, and specular sheen
    bowl_outline = (26, 22, 36)
    bowl_col = (224, 62, 86) if active else (92, 100, 122)
    bowl_rim = (255, 166, 178) if active else (146, 156, 182)
    bowl_shade = (146, 32, 50) if active else (58, 64, 82)
    bowl_shine = (248, 118, 136) if active else (122, 132, 158)

    pts = [(sx + 2, sy + 8), (sx + 14, sy + 8), (sx + 15, sy + 15), (sx + 1, sy + 15)]
    pygame.draw.polygon(surface, bowl_col, pts)
    pygame.draw.polygon(surface, bowl_outline, pts, 1)
    pygame.draw.line(surface, bowl_rim, (sx + 2, sy + 8), (sx + 13, sy + 8), 1)
    pygame.draw.line(surface, bowl_shine, (sx + 3, sy + 9), (sx + 3, sy + 13), 1)
    pygame.draw.line(surface, bowl_shade, (sx + 2, sy + 14), (sx + 14, sy + 14), 1)
    # Crisp little fish emblem on the front
    emblem = (255, 248, 240) if active else (172, 180, 200)
    pygame.draw.rect(surface, emblem, (sx + 7, sy + 11, 4, 2))
    surface.set_at((sx + 5, sy + 11), emblem)
    surface.set_at((sx + 5, sy + 12), emblem)
    surface.set_at((sx + 6, sy + 11), emblem)


def draw_cat_bed(surface: pygame.Surface, x: float, y: float) -> None:
    """Draw a cozy plush pixel-art cat bed (`x, y` is top-left of 28x11 bed)."""
    sx = int(round(x))
    sy = int(round(y))
    # Dark outer rim + plush bolster + quilted folds
    pygame.draw.ellipse(surface, (96, 26, 44), (sx - 1, sy + 1, 30, 10))
    pygame.draw.ellipse(surface, (164, 44, 72), (sx, sy + 2, 28, 8))
    pygame.draw.ellipse(surface, (224, 76, 108), (sx + 1, sy + 1, 26, 7))
    # Rim stitch highlights
    for qx in (sx + 4, sx + 9, sx + 18, sx + 23):
        surface.set_at((qx, sy + 2), (248, 138, 160))
    # Soft cream inner cushion with warm rim shadow
    pygame.draw.ellipse(surface, (206, 180, 142), (sx + 4, sy + 3, 20, 5))
    pygame.draw.ellipse(surface, (244, 226, 188), (sx + 5, sy + 3, 18, 4))
    pygame.draw.ellipse(surface, (255, 248, 226), (sx + 7, sy + 4, 14, 2))
    # Front dip & tiny golden paw/heart emblem
    pygame.draw.rect(surface, (182, 52, 82), (sx + 9, sy + 7, 10, 3))
    pygame.draw.line(surface, (244, 118, 142), (sx + 10, sy + 7), (sx + 17, sy + 7), 1)
    pygame.draw.rect(surface, (255, 236, 182), (sx + 13, sy + 8, 2, 2))


def draw_bounce_balloon(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    active: bool,
    anim_time: float,
) -> None:
    """Draw a bobbing striped jump-pad balloon."""
    sx = int(round(cx))
    sy = int(round(cy + math.sin(anim_time * 3.8) * 2.5))
    if not active:
        pygame.draw.circle(surface, (78, 88, 114), (sx, sy), 6, 1)
        surface.set_at((sx - 2, sy - 2), (125, 138, 168))
        return

    # Curly two-tone twine string below balloon
    sway = int(round(math.sin(anim_time * 5.0) * 1.5))
    pygame.draw.line(surface, (150, 162, 188), (sx, sy + 8), (sx + sway, sy + 14), 1)
    surface.set_at((sx + sway // 2, sy + 11), (235, 242, 255))
    # Balloon knot + outline
    pygame.draw.polygon(surface, (152, 32, 52), [(sx - 2, sy + 9), (sx + 2, sy + 9), (sx, sy + 6)])
    # Main colorful balloon oval with dark outline, right shade, gold band & glossy reflection
    pygame.draw.ellipse(surface, (124, 24, 44), (sx - 8, sy - 9, 16, 17))
    pygame.draw.ellipse(surface, (236, 64, 94), (sx - 7, sy - 8, 14, 15))
    pygame.draw.ellipse(surface, (186, 38, 66), (sx + 1, sy - 6, 5, 11))
    pygame.draw.rect(surface, (255, 204, 54), (sx - 7, sy - 2, 14, 3))
    pygame.draw.rect(surface, (255, 242, 135), (sx - 5, sy - 2, 5, 2))
    pygame.draw.ellipse(surface, (255, 148, 168), (sx - 5, sy - 6, 4, 5))
    pygame.draw.rect(surface, (255, 250, 252), (sx - 4, sy - 6, 2, 2))


def draw_celeste_orb(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    cooldown: float,
    anim_time: float,
) -> None:
    """Draw a Celeste-style glowing bounce orb / bumper."""
    sx = int(round(cx))
    sy = int(round(cy + math.sin(anim_time * 4.2) * 1.8))
    pulse = int(round(math.sin(anim_time * 7.5) * 1.2))
    cooling = cooldown > 0.0

    outline_col = (24, 28, 46)
    ring_col = (128, 148, 182) if cooling else (72, 235, 255)
    core_outer = (78, 92, 126) if cooling else (206, 48, 152)
    core_col = (108, 124, 160) if cooling else (248, 102, 198)
    r = 7 if cooling else 8 + max(0, pulse)

    # Outer rotating bumper teeth with crisp dark outline
    for k in range(8):
        ang = anim_time * 1.8 + k * (math.pi / 4.0)
        px = sx + int(round(math.cos(ang) * (r + 2)))
        py = sy + int(round(math.sin(ang) * (r + 2)))
        pygame.draw.circle(surface, outline_col, (px, py), 2)
        pygame.draw.circle(surface, ring_col, (px, py), 1)

    pygame.draw.circle(surface, outline_col, (sx, sy), r + 1, 2)
    pygame.draw.circle(surface, ring_col, (sx, sy), r, 2)
    pygame.draw.circle(surface, core_outer, (sx, sy), 5)
    pygame.draw.circle(surface, core_col, (sx, sy), 4)
    if not cooling:
        pygame.draw.line(surface, (255, 245, 255), (sx - 2, sy), (sx + 2, sy), 1)
        pygame.draw.line(surface, (255, 245, 255), (sx, sy - 2), (sx, sy + 2), 1)
        pygame.draw.circle(surface, (255, 255, 255), (sx - 2, sy - 2), 1)
