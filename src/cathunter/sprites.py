"""Procedural pixel-art sprite rendering for CatHunter."""

from __future__ import annotations

import math
import pygame

from cathunter.constants import (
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
    ".......##########.......",
    ".......#Y#Y##Y#Y#.......",
    ".......#Y#Y##Y#Y#.......",
    ".......##y####y##.......",
    "........########........",
    ".........CCCCCC.........",
]

_CAT_HEAD_BLINK = [
    "........#......#........",
    "........##....##........",
    "........#P#..#P#........",
    "........#p#..#p#........",
    "........#p####p#........",
    ".......##########.......",
    ".......##########.......",
    ".......#yy####yy#.......",
    ".......##########.......",
    "........########........",
    ".........CCCCCC.........",
]

_CAT_BODY_IDLE = [
    "........................",
    "........###WW###........",
    ".......#####WW##........",
    "......######WW##........",
    ".....#######WW##........",
    ".....#######WW##........",
    "....########WW##........",
    ".###.#######WW##........",
    "###W########WW##........",
    ".##..#######W##W........",
]

_CAT_BODY_RUN_A = [
    "........................",
    ".........##WW###........",
    ".......#####WW###.......",
    ".....#######WW###.......",
    "..##########WW##........",
    "###.########WW##........",
    "....#######.WW##........",
    ".....#####..W###........",
    "....##...##..##.........",
    "...WW.....WW..WW........",
]

_CAT_BODY_RUN_B = [
    "........................",
    ".........##WW###........",
    "......######WW###.......",
    "...#########WW###.......",
    ".##.########WW##........",
    "....########WW##........",
    ".....######.WW##........",
    "......####..W###........",
    ".......##..##...........",
    "......WW....WW..........",
]

_CAT_BODY_AIR = [
    "........................",
    "........###WW###........",
    "......######WW##........",
    "....########WW##........",
    "..##########WW##........",
    ".##..#######WW##........",
    ".....######..W##........",
    "......####....WW........",
    ".....WW.................",
    "........................",
]

_CAT_BODY_LAND = [
    "........................",
    "........................",
    "........................",
    ".........CCCCCC.........",
    "......#######WW###......",
    "...##########WW####.....",
    ".##.#########WW####.....",
    "#...#########WW####.....",
    ".....#######..WW..WW....",
    ".....WW...WW............",
]

_CAT_BODY_DASH_A = [
    "........................",
    ".....#######WW###.......",
    "..##########WW####......",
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
    "....########WW####......",
    ".###########WW#####WW...",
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
    "....###########.........",
    "..###############.......",
    ".#################WW....",
    "##################WW....",
    ".################WW.....",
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
) -> None:
    """Draw the sleek black-and-white cat sprite onto `surface` at screen (x, y)."""
    if invuln_blink:
        return

    canvas = pygame.Surface((24, 24), pygame.SRCALPHA)
    collar_col = COL_CAT_COLLAR if has_dash else COL_CAT_COLLAR_EMPTY
    if stamina_low and int(anim_time * 16) % 2 == 0:
        collar_col = (255, 195, 110)

    if color_override:
        palette = {
            "#": color_override,
            "W": color_override,
            "P": color_override,
            "p": color_override,
            "Y": color_override,
            "y": color_override,
            "C": color_override,
        }
    else:
        palette = {
            "#": COL_CAT_BLACK,
            "W": COL_CAT_WHITE,
            "P": COL_CAT_PINK,
            "p": COL_CAT_PINK_LIGHT,
            "Y": COL_CAT_EYE,
            "y": COL_CAT_EYE_SHADE,
            "C": collar_col,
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
    elif state == "dash_down":
        _blit_pixel_rows(canvas, _CAT_BODY_DASH_DOWN, palette, ox=0, oy=2)
        _blit_pixel_rows(canvas, head_rows, palette, ox=0, oy=10)
        # Outstretched diving paws below head
        canvas.set_at((10, 21), palette["W"])
        canvas.set_at((11, 21), palette["W"])
        canvas.set_at((14, 21), palette["W"])
        canvas.set_at((15, 21), palette["W"])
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

    if body_rows is not None:
        _blit_pixel_rows(canvas, body_rows, palette, ox=0, oy=body_oy)
        _blit_pixel_rows(canvas, head_rows, palette, ox=head_ox, oy=head_oy)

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
    canvas = pygame.Surface((w + 10, h + 8), pygame.SRCALPHA)
    ox, oy = 5, 6

    fur = (255, 255, 255) if hurt_flash else COL_RAT_FUR
    dark = (255, 220, 220) if hurt_flash else COL_RAT_DARK
    mutant = (255, 255, 200) if hurt_flash else COL_RAT_MUTANT
    spine = (255, 255, 255) if hurt_flash else COL_RAT_SPINE
    eye = COL_RAT_EYE

    bob = int(round(math.sin(anim_time * 12.0)))
    tail_wave = int(round(math.sin(anim_time * 9.0) * 2))

    if kind == "rat_king":
        # Massive mutated Rat King boss (w=28, h=22)
        # Long segmented mutant tail
        pygame.draw.line(canvas, spine, (ox + 2, oy + h - 6), (0, oy + h - 10 + tail_wave), 3)
        # Hulking body
        pygame.draw.rect(canvas, dark, (ox + 2, oy + 4 + bob, w - 4, h - 6))
        pygame.draw.rect(canvas, fur, (ox + 4, oy + 6 + bob, w - 10, h - 10))
        # Glowing toxic pustules & jagged dorsal spikes
        for sx in range(ox + 4, ox + w - 8, 5):
            pygame.draw.polygon(
                canvas,
                spine,
                [(sx, oy + 4 + bob), (sx + 2, oy - 2 + bob), (sx + 4, oy + 4 + bob)],
            )
        pygame.draw.circle(canvas, mutant, (ox + 10, oy + 12 + bob), 3)
        pygame.draw.circle(canvas, mutant, (ox + 17, oy + 10 + bob), 2)
        # Snout & ragged ears
        pygame.draw.rect(canvas, fur, (ox + w - 8, oy + 8 + bob, 9, 8))
        pygame.draw.ellipse(canvas, spine, (ox + w - 12, oy + 2 + bob, 5, 6))
        # Crown of twisted bone/metal
        pygame.draw.polygon(
            canvas,
            COL_GOLD,
            [
                (ox + w - 11, oy + 4 + bob),
                (ox + w - 10, oy),
                (ox + w - 8, oy + 3 + bob),
                (ox + w - 6, oy),
                (ox + w - 5, oy + 4 + bob),
            ],
        )
        # Glowing angry eyes & fangs
        pygame.draw.rect(canvas, eye, (ox + w - 6, oy + 9 + bob, 3, 2))
        pygame.draw.rect(canvas, (240, 245, 255), (ox + w - 2, oy + 15 + bob, 2, 3))
        # Claws/feet
        pygame.draw.rect(canvas, dark, (ox + 4, oy + h - 3, 6, 3))
        pygame.draw.rect(canvas, dark, (ox + w - 10, oy + h - 3, 6, 3))
    elif kind == "rat_overlord":
        # Cosmic Rat Overlord (Level 15 Boss, w=30, h=24)
        pygame.draw.line(canvas, COL_RAT_PLASMA, (ox + 2, oy + h - 6), (0, oy + h - 11 + tail_wave), 3)
        pygame.draw.rect(canvas, (44, 34, 68), (ox + 2, oy + 4 + bob, w - 4, h - 6))
        pygame.draw.rect(canvas, (82, 68, 120), (ox + 4, oy + 6 + bob, w - 10, h - 10))
        for sx in range(ox + 3, ox + w - 9, 5):
            pygame.draw.polygon(
                canvas,
                COL_RAT_PLASMA,
                [(sx, oy + 4 + bob), (sx + 2, oy - 3 + bob), (sx + 4, oy + 4 + bob)],
            )
        # Cracked cosmic glass visor dome around head
        pygame.draw.circle(canvas, (125, 225, 255), (ox + w - 7, oy + 10 + bob), 7, 1)
        pygame.draw.rect(canvas, fur, (ox + w - 10, oy + 7 + bob, 9, 8))
        # Golden space crown
        pygame.draw.polygon(
            canvas,
            COL_GOLD,
            [
                (ox + w - 11, oy + 3 + bob),
                (ox + w - 10, oy - 1),
                (ox + w - 8, oy + 2 + bob),
                (ox + w - 6, oy - 1),
                (ox + w - 5, oy + 3 + bob),
            ],
        )
        pygame.draw.rect(canvas, COL_RAT_PLASMA, (ox + w - 7, oy + 9 + bob, 4, 2))
        pygame.draw.rect(canvas, (240, 245, 255), (ox + w - 3, oy + 14 + bob, 2, 3))
        pygame.draw.rect(canvas, (44, 34, 68), (ox + 4, oy + h - 3, 6, 3))
        pygame.draw.rect(canvas, (44, 34, 68), (ox + w - 10, oy + h - 3, 6, 3))
    elif kind == "astro_rat":
        # Cosmic Void-Suit Rat (w=16, h=14) - spiked plasma pack + straight plasma bolts!
        pygame.draw.line(canvas, COL_RAT_PLASMA, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 2)
        pygame.draw.rect(canvas, (190, 200, 225), (ox + 1, oy + 4 + bob, w - 3, h - 5))
        pygame.draw.rect(canvas, (90, 100, 130), (ox + 2, oy + 6 + bob, w - 5, h - 8))
        # Plasma dorsal spikes (cannot stomp!)
        for sx in (ox + 2, ox + 6):
            pygame.draw.polygon(
                canvas,
                COL_RAT_PLASMA,
                [(sx, oy + 4 + bob), (sx + 2, oy - 2 + bob), (sx + 4, oy + 4 + bob)],
            )
        # Bubble helmet
        pygame.draw.circle(canvas, (120, 225, 255), (ox + w - 5, oy + 6 + bob), 5, 1)
        pygame.draw.rect(canvas, fur, (ox + w - 7, oy + 4 + bob, 5, 5))
        pygame.draw.rect(canvas, COL_RAT_PLASMA, (ox + w - 5, oy + 5 + bob, 2, 2))
        pygame.draw.rect(canvas, (60, 68, 92), (ox + 3, oy + h - 2, 3, 2))
        pygame.draw.rect(canvas, (60, 68, 92), (ox + w - 6, oy + h - 2, 3, 2))
    elif kind == "storm_rat":
        # Storm-Cloud Puff Rat (w=16, h=13) - cloud fur + lightning bolts!
        pygame.draw.line(canvas, COL_RAT_STORM, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 2)
        cloud_col = (255, 255, 255) if hurt_flash else (120, 130, 156)
        puff_col = (255, 240, 180) if telegraph else (175, 188, 214)
        pygame.draw.circle(canvas, cloud_col, (ox + 5, oy + 7 + bob), 5)
        pygame.draw.circle(canvas, puff_col, (ox + 9, oy + 6 + bob), 5)
        pygame.draw.rect(canvas, COL_RAT_STORM, (ox + 5, oy + 1 + bob, 2, 3))
        pygame.draw.rect(canvas, COL_RAT_STORM, (ox + w - 4, oy + 5 + bob, 2, 2))
        pygame.draw.rect(canvas, dark, (ox + 3, oy + h - 2, 3, 2))
        pygame.draw.rect(canvas, dark, (ox + w - 6, oy + h - 2, 3, 2))
    elif kind == "blink":
        # Bio-Static Blink Rat (w=14, h=11) - cyan electric fur + dash lunge!
        elec = (255, 255, 255) if hurt_flash else COL_RAT_ELECTRIC
        pygame.draw.line(canvas, elec, (ox + 1, oy + h - 3), (0, oy + h - 6 + tail_wave), 2)
        pygame.draw.rect(canvas, (46, 72, 98), (ox + 1, oy + 2 + bob, w - 3, h - 3))
        pygame.draw.rect(canvas, elec, (ox + 3, oy + 1 + bob, 6, 2))
        if telegraph:
            pygame.draw.rect(canvas, (255, 255, 255), (ox, oy + bob, w, h), 1)
        pygame.draw.rect(canvas, (76, 118, 154), (ox + w - 4, oy + 3 + bob, 5, 4))
        pygame.draw.rect(canvas, COL_GOLD, (ox + w - 3, oy + 4 + bob, 2, 2))
        pygame.draw.rect(canvas, dark, (ox + 2, oy + h - 2, 3, 2))
        pygame.draw.rect(canvas, dark, (ox + w - 5, oy + h - 2, 3, 2))
    elif kind == "winged":
        # Mutant Bat-Rat (w=14, h=12) - flying/swooping winged mutant!
        wing_flap = int(round(math.sin(anim_time * 22.0) * 4))
        wing_col = (255, 255, 255) if hurt_flash else COL_RAT_WING
        pygame.draw.polygon(
            canvas,
            wing_col,
            [(ox + 5, oy + 5), (ox - 3, oy + 1 - wing_flap), (ox + 2, oy + 8)],
        )
        pygame.draw.polygon(
            canvas,
            wing_col,
            [(ox + 8, oy + 5), (ox + w + 2, oy + 1 - wing_flap), (ox + w - 2, oy + 8)],
        )
        pygame.draw.rect(canvas, fur, (ox + 3, oy + 3, w - 6, h - 4))
        pygame.draw.rect(canvas, dark, (ox + w - 5, oy + 1, 3, 3))
        pygame.draw.rect(canvas, COL_GOLD, (ox + w - 5, oy + 5, 2, 2))
    elif kind == "hulk":
        # Spiked Armored Charger Rat (w=18, h=14) - cannot be stomped!
        pygame.draw.line(canvas, spine, (ox + 1, oy + h - 4), (0, oy + h - 7 + tail_wave), 2)
        pygame.draw.rect(canvas, dark, (ox + 1, oy + 3 + bob, w - 2, h - 4))
        pygame.draw.rect(canvas, fur, (ox + 3, oy + 5 + bob, w - 6, h - 7))
        # Dorsal warning spikes (bright magenta)
        for sx in (ox + 2, ox + 7, ox + 12):
            pygame.draw.polygon(
                canvas,
                spine,
                [(sx, oy + 3 + bob), (sx + 2, oy - 3 + bob), (sx + 4, oy + 3 + bob)],
            )
        # Snout & glowing eyes
        pygame.draw.rect(canvas, fur, (ox + w - 5, oy + 6 + bob, 6, 5))
        pygame.draw.rect(canvas, eye, (ox + w - 4, oy + 7 + bob, 2, 2))
        pygame.draw.rect(canvas, dark, (ox + 3, oy + h - 2, 4, 2))
        pygame.draw.rect(canvas, dark, (ox + w - 7, oy + h - 2, 4, 2))
    elif kind == "spitter":
        # Acid Spitter Rat (w=14, h=12)
        pygame.draw.line(canvas, mutant, (ox + 1, oy + h - 4), (0, oy + h - 6 + tail_wave), 2)
        pygame.draw.rect(canvas, dark, (ox + 1, oy + 2 + bob, w - 2, h - 3))
        # Swollen glowing green acid sac on back
        sac_r = 4 if telegraph else 3
        pygame.draw.circle(canvas, mutant, (ox + 6, oy + 4 + bob), sac_r)
        pygame.draw.rect(canvas, fur, (ox + w - 5, oy + 4 + bob, 6, 5))
        pygame.draw.rect(canvas, mutant, (ox + w - 3, oy + 5 + bob, 2, 2))
        pygame.draw.rect(canvas, dark, (ox + 2, oy + h - 2, 3, 2))
        pygame.draw.rect(canvas, dark, (ox + w - 5, oy + h - 2, 3, 2))
    else:
        # Sewer Stalker Rat (w=14, h=10)
        pygame.draw.line(canvas, (185, 110, 145), (ox + 1, oy + h - 3), (0, oy + h - 5 + tail_wave), 1)
        pygame.draw.rect(canvas, fur, (ox + 1, oy + 2 + bob, w - 3, h - 3))
        pygame.draw.rect(canvas, dark, (ox + 3, oy + 1 + bob, 5, 2))
        # Mutant green patch
        pygame.draw.rect(canvas, mutant, (ox + 4, oy + 3 + bob, 3, 2))
        # Pointed snout + ear + red eye
        pygame.draw.rect(canvas, fur, (ox + w - 4, oy + 3 + bob, 5, 4))
        pygame.draw.rect(canvas, dark, (ox + w - 6, oy + 0 + bob, 3, 3))
        pygame.draw.rect(canvas, eye, (ox + w - 3, oy + 4 + bob, 2, 2))
        pygame.draw.rect(canvas, dark, (ox + 2, oy + h - 2, 3, 2))
        pygame.draw.rect(canvas, dark, (ox + w - 5, oy + h - 2, 3, 2))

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

    # Kibble mound inside the bowl
    if active:
        kibble_dark = (146, 86, 42)
        kibble_light = (206, 138, 66)
        salmon_bit = (255, 132, 148)
        pygame.draw.ellipse(surface, kibble_dark, (sx + 2, sy + 5, 12, 6))
        pygame.draw.rect(surface, kibble_light, (sx + 4, sy + 5, 3, 2))
        pygame.draw.rect(surface, kibble_light, (sx + 8, sy + 4, 3, 2))
        pygame.draw.rect(surface, salmon_bit, (sx + 6, sy + 6, 2, 2))
        pygame.draw.rect(surface, salmon_bit, (sx + 10, sy + 6, 2, 1))
        # Floating glowing heart/sparkle above full food bowl
        bob = int(round(math.sin(anim_time * 5.0) * 1.5))
        pygame.draw.rect(surface, (72, 235, 255), (sx + 7, sy - 2 + bob, 2, 2))
        surface.set_at((sx + 6, sy - 1 + bob), (220, 255, 255))
        surface.set_at((sx + 9, sy - 1 + bob), (220, 255, 255))
    else:
        # Subtle dry kibble crumbs waiting to be activated
        pygame.draw.ellipse(surface, (72, 54, 42), (sx + 3, sy + 7, 10, 3))

    # Bowl body (trapezoid ceramic dish sitting on the floor at sy + 15)
    bowl_col = (224, 72, 92) if active else (96, 104, 126)
    bowl_rim = (250, 148, 162) if active else (142, 152, 178)
    bowl_shade = (156, 40, 58) if active else (62, 68, 86)

    pygame.draw.polygon(
        surface,
        bowl_col,
        [(sx + 2, sy + 8), (sx + 14, sy + 8), (sx + 15, sy + 15), (sx + 1, sy + 15)],
    )
    pygame.draw.line(surface, bowl_rim, (sx + 2, sy + 8), (sx + 13, sy + 8), 1)
    pygame.draw.line(surface, bowl_shade, (sx + 1, sy + 15), (sx + 14, sy + 15), 1)
    # Tiny white fish/paw emblem on front of bowl
    emblem = (255, 245, 235) if active else (175, 182, 200)
    pygame.draw.rect(surface, emblem, (sx + 6, sy + 11, 4, 2))
    surface.set_at((sx + 5, sy + 11), emblem)
    surface.set_at((sx + 5, sy + 12), emblem)


def draw_cat_bed(surface: pygame.Surface, x: float, y: float) -> None:
    """Draw a cozy plush pixel-art cat bed (`x, y` is top-left of 28x11 bed)."""
    sx = int(round(x))
    sy = int(round(y))
    # Outer plush rim
    pygame.draw.ellipse(surface, (158, 46, 72), (sx, sy + 2, 28, 9))
    pygame.draw.ellipse(surface, (214, 72, 102), (sx + 1, sy + 1, 26, 8))
    # Soft inner cushion
    pygame.draw.ellipse(surface, (242, 224, 186), (sx + 4, sy + 3, 20, 5))
    pygame.draw.ellipse(surface, (255, 244, 218), (sx + 6, sy + 4, 16, 3))
    # Front dip & tiny paw stitching
    pygame.draw.rect(surface, (186, 56, 84), (sx + 9, sy + 7, 10, 3))
    pygame.draw.rect(surface, (248, 232, 212), (sx + 13, sy + 8, 2, 2))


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
        pygame.draw.circle(surface, (95, 105, 130), (sx, sy), 6, 1)
        return

    # Curly string below balloon
    sway = int(round(math.sin(anim_time * 5.0) * 1.5))
    pygame.draw.line(surface, (220, 225, 240), (sx, sy + 8), (sx + sway, sy + 14), 1)
    # Balloon knot
    pygame.draw.polygon(surface, (225, 68, 92), [(sx - 2, sy + 8), (sx + 2, sy + 8), (sx, sy + 6)])
    # Main colorful balloon oval + gold stripe + glossy highlight
    pygame.draw.ellipse(surface, (235, 68, 96), (sx - 7, sy - 8, 14, 15))
    pygame.draw.rect(surface, COL_GOLD, (sx - 6, sy - 2, 12, 3))
    pygame.draw.ellipse(surface, (255, 140, 160), (sx - 5, sy - 6, 4, 5))
    pygame.draw.rect(surface, (255, 248, 250), (sx - 4, sy - 5, 2, 2))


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
    pulse = int(round(math.sin(anim_time * 7.5) * 1.5))
    cooling = cooldown > 0.0

    ring_col = (140, 160, 190) if cooling else (72, 235, 255)
    core_col = (100, 115, 150) if cooling else (235, 76, 178)
    r = 7 if cooling else 8 + max(0, pulse)

    # Outer bumper spikes (8-point Celeste bumper silhouette)
    for k in range(8):
        ang = anim_time * 1.8 + k * (math.pi / 4.0)
        px = sx + int(round(math.cos(ang) * (r + 2)))
        py = sy + int(round(math.sin(ang) * (r + 2)))
        pygame.draw.circle(surface, ring_col, (px, py), 1)

    pygame.draw.circle(surface, ring_col, (sx, sy), r, 2)
    pygame.draw.circle(surface, core_col, (sx, sy), 5)
    if not cooling:
        pygame.draw.circle(surface, (245, 250, 255), (sx - 2, sy - 2), 2)
