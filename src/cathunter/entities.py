"""Entities, Celeste-inspired player movement, mutated rats, and interactive objects."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
import pygame

from cathunter.constants import (
    AIR_ACCEL,
    AIR_DECEL,
    BITE_BOUNCE_Y,
    BITE_COOLDOWN,
    BITE_DURATION,
    BOUNCE_SPEED_Y,
    CLIMB_DOWN_SPEED,
    CLIMB_HOLD_COST,
    CLIMB_JUMP_COST,
    CLIMB_UP_COST,
    CLIMB_UP_SPEED,
    COL_CAT_WHITE,
    COL_DASH_READY,
    COL_GOLD,
    COL_RAT_EYE,
    COL_RAT_MUTANT,
    COL_RAT_PLASMA,
    COL_RAT_SPINE,
    COL_RAT_STORM,
    COYOTE_TIME,
    CRYSTAL_RESPAWN_TIME,
    DASH_BUFFER_TIME,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_END_SPEED,
    DASH_FREEZE_TIME,
    DASH_SPEED,
    FALL_GRAVITY_MULTIPLIER,
    FAST_FALL_SPEED,
    GRAVITY,
    GROUND_ACCEL,
    GROUND_DECEL,
    HALF_GRAVITY_APEX_THRESHOLD,
    HARD_LAND_SPEED,
    INVULN_TIME,
    JUMP_BUFFER_TIME,
    LAND_DURATION,
    JUMP_CUT_MULTIPLIER,
    JUMP_SPEED,
    MAX_FALL_SPEED,
    MAX_HEALTH,
    MAX_RUN_SPEED,
    MAX_STAMINA,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SLAM_BOUNCE_Y,
    SLAM_SPEED_Y,
    SOFT_LAND_DURATION,
    SUPER_JUMP_SPEED_X,
    SUPER_JUMP_SPEED_Y,
    TILE_SIZE,
    WALL_JUMP_LOCK_TIME,
    WALL_JUMP_SPEED_X,
    WALL_JUMP_SPEED_Y,
    WALL_SLIDE_SPEED,
)
from cathunter.sprites import (
    draw_bounce_balloon,
    draw_celeste_orb,
    draw_mutated_rat,
    draw_tuxedo_cat,
)


def _approach(val: float, target: float, max_delta: float) -> float:
    if val < target:
        return min(target, val + max_delta)
    if val > target:
        return max(target, val - max_delta)
    return target


@dataclass
class InputState:
    move_x: int = 0
    move_y: int = 0
    jump_held: bool = False
    jump_pressed: bool = False
    dash_pressed: bool = False
    grab_held: bool = False
    attack_pressed: bool = False


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    size: int = 2
    gravity: float = 180.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        return self.life > 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if self.life <= 0.0:
            return
        alpha = max(0.0, min(1.0, self.life / self.max_life))
        sz = max(1, int(round(self.size * (0.4 + 0.6 * alpha))))
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        pygame.draw.rect(surface, self.color, (sx, sy, sz, sz))


@dataclass
class DashAfterimage:
    x: float
    y: float
    facing: int
    state: str
    anim_time: float
    life: float = 0.16
    max_life: float = 0.16

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if self.life <= 0.0:
            return
        alpha = int(170 * (self.life / self.max_life))
        ghost = pygame.Surface((34, 34), pygame.SRCALPHA)
        draw_tuxedo_cat(
            ghost,
            11,
            11,
            self.facing,
            False,
            self.state,
            self.anim_time,
            color_override=COL_DASH_READY,
        )
        ghost.set_alpha(alpha)
        surface.blit(ghost, (int(round(self.x - cam_x - 11)), int(round(self.y - cam_y - 11))))


@dataclass
class DashCrystal:
    x: float
    y: float
    respawn_timer: float = 0.0
    bob_phase: float = 0.0

    @property
    def active(self) -> bool:
        return self.respawn_timer <= 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - 8, int(self.y) - 8, 16, 16)

    def collect(self) -> None:
        self.respawn_timer = CRYSTAL_RESPAWN_TIME

    def update(self, dt: float) -> None:
        self.bob_phase += dt * 4.0
        if self.respawn_timer > 0.0:
            self.respawn_timer = max(0.0, self.respawn_timer - dt)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y + math.sin(self.bob_phase) * 2.0))
        if not self.active:
            pygame.draw.polygon(
                surface,
                (65, 85, 100),
                [(sx, sy - 5), (sx + 4, sy), (sx, sy + 5), (sx - 4, sy)],
                1,
            )
            return
        pts = [(sx, sy - 6), (sx + 4, sy), (sx, sy + 6), (sx - 4, sy)]
        pygame.draw.polygon(surface, (20, 48, 52), [(sx, sy - 7), (sx + 6, sy), (sx, sy + 7), (sx - 6, sy)])
        pygame.draw.polygon(surface, (42, 215, 175), [(sx, sy - 5), (sx + 4, sy), (sx, sy + 5), (sx - 4, sy)])
        pygame.draw.polygon(surface, (165, 255, 236), [(sx, sy - 3), (sx + 2, sy), (sx, sy + 3), (sx - 2, sy)])
        surface.set_at((sx - 1, sy - 2), (245, 255, 255))
        surface.set_at((sx, sy - 1), (245, 255, 255))


@dataclass
class WindZone:
    """Directional air current (Ventilation Tower & Launch Tower)."""

    x: float
    y: float
    w: int
    h: int
    force_x: float = 0.0
    force_y: float = -1320.0
    anim_time: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt: float) -> None:
        self.anim_time += dt

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        tint = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        tint.fill((120, 215, 255, 24))
        surface.blit(tint, (sx, sy))
        upward = abs(self.force_y) >= abs(self.force_x)
        if upward:
            for lane in range(4, self.w - 2, 10):
                offset = int((self.anim_time * 95.0 + lane * 7) % max(12, self.h))
                ly = sy + self.h - offset
                pygame.draw.line(surface, (185, 240, 255), (sx + lane, ly), (sx + lane, max(sy, ly - 10)), 1)
        else:
            step = 1 if self.force_x >= 0 else -1
            for lane in range(4, self.h - 2, 9):
                offset = int((self.anim_time * 95.0 + lane * 7) % max(12, self.w))
                lx = sx + (offset if step > 0 else self.w - offset)
                pygame.draw.line(surface, (185, 240, 255), (lx, sy + lane), (lx + step * 10, sy + lane), 1)


@dataclass
class ConveyorBelt:
    """Moving factory/subway conveyor tread carrying grounded entities."""

    x: float
    y: float
    w: int
    h: int = 8
    speed_x: float = 48.0
    anim_time: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt: float) -> None:
        self.anim_time += dt

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        pygame.draw.rect(surface, (46, 50, 62), (sx, sy, self.w, self.h))
        pygame.draw.rect(surface, (232, 146, 58), (sx + 1, sy + 1, self.w - 2, 3))
        pygame.draw.rect(surface, (24, 26, 36), (sx, sy, self.w, self.h), 1)
        shift = int((self.anim_time * self.speed_x) % 8)
        for tx in range(sx + (shift % 8), sx + self.w - 2, 8):
            pygame.draw.line(surface, (255, 232, 150), (tx, sy + 2), (tx + 2, sy + 2), 1)


@dataclass
class LaserBarrier:
    """Telegraphed periodic security laser beam (safe -> telegraph -> active)."""

    x: float
    y: float
    w: int
    h: int
    cycle: float = 2.4
    phase: float = 0.0
    timer: float = 0.0

    def __post_init__(self) -> None:
        self.timer = self.phase % max(0.5, self.cycle)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    @property
    def state(self) -> str:
        t = self.timer % self.cycle
        if t < self.cycle * 0.42:
            return "safe"
        if t < self.cycle * 0.62:
            return "telegraph"
        return "active"

    def update(self, dt: float) -> None:
        self.timer = (self.timer + dt) % self.cycle

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        pygame.draw.rect(surface, (70, 78, 98), (sx, sy, self.w, 3))
        pygame.draw.rect(surface, (70, 78, 98), (sx, sy + self.h - 3, self.w, 3))
        st = self.state
        if st == "telegraph":
            if int(self.timer * 18.0) % 2 == 0:
                pygame.draw.line(surface, (255, 206, 86), (sx + self.w // 2, sy + 3), (sx + self.w // 2, sy + self.h - 3), 1)
        elif st == "active":
            pygame.draw.rect(surface, (255, 58, 92), (sx + max(0, self.w // 2 - 2), sy + 3, min(4, self.w), self.h - 6))
            pygame.draw.line(surface, (255, 240, 248), (sx + self.w // 2, sy + 3), (sx + self.w // 2, sy + self.h - 3), 1)


@dataclass
class BounceOrb:
    """Jump-pad Balloon (`balloon`) or Celeste-style Bounce Orb (`orb`)."""

    x: float
    y: float
    kind: str = "balloon"  # "balloon" | "orb"
    respawn_timer: float = 0.0
    anim_time: float = 0.0

    @property
    def active(self) -> bool:
        return self.respawn_timer <= 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(round(self.x)) - 9, int(round(self.y)) - 9, 18, 18)

    def trigger(self) -> None:
        self.respawn_timer = 1.6 if self.kind == "balloon" else 0.35

    def update(self, dt: float) -> None:
        self.anim_time += dt
        if self.respawn_timer > 0.0:
            self.respawn_timer = max(0.0, self.respawn_timer - dt)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = self.x - cam_x
        sy = self.y - cam_y
        if self.kind == "balloon":
            draw_bounce_balloon(surface, sx, sy, self.active, self.anim_time)
        else:
            draw_celeste_orb(surface, sx, sy, self.respawn_timer, self.anim_time)


@dataclass
class Collectible:
    """Golden Fish Treat (Celeste-strawberry style: follows player until landing safely)."""

    id: str
    home_x: float
    home_y: float
    x: float = 0.0
    y: float = 0.0
    following: bool = False
    collected: bool = False
    bob_phase: float = 0.0

    def __post_init__(self) -> None:
        self.x = self.home_x
        self.y = self.home_y

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - 8, int(self.y) - 7, 16, 14)

    def reset_to_home(self) -> None:
        self.following = False
        self.x = self.home_x
        self.y = self.home_y

    def update(self, dt: float, target_x: float, target_y: float) -> None:
        self.bob_phase += dt * 4.5
        if self.collected:
            return
        if self.following:
            self.x += (target_x - self.x) * min(1.0, dt * 8.0)
            self.y += (target_y - self.y) * min(1.0, dt * 8.0)
        else:
            self.x = self.home_x
            self.y = self.home_y + math.sin(self.bob_phase) * 2.5

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if self.collected:
            return
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        # Crisp dark-outlined golden fish treat with dorsal fin & scale gleam
        outline = (42, 24, 14)
        if not self.following:
            for i in range(2):
                phase = self.bob_phase + i * math.pi
                px = sx + round(10*math.cos(phase))
                py = sy - 6 + round(3*math.sin(phase))
                pygame.draw.line(surface, COL_GOLD, (px-1,py), (px+1,py))
                pygame.draw.line(surface, (255,250,206), (px,py-1), (px,py+1))
        tail_pts = [(sx - 4, sy), (sx - 8, sy - 3), (sx - 8, sy + 3)]
        pygame.draw.polygon(surface, (235, 138, 32), tail_pts)
        pygame.draw.polygon(surface, outline, tail_pts, 1)
        pygame.draw.polygon(surface, (235, 152, 42), [(sx - 1, sy - 3), (sx + 1, sy - 5), (sx + 2, sy - 2)])
        pygame.draw.ellipse(surface, outline, (sx - 6, sy - 4, 11, 8))
        pygame.draw.ellipse(surface, (235, 152, 40), (sx - 5, sy - 3, 9, 6))
        pygame.draw.ellipse(surface, COL_GOLD, (sx - 4, sy - 3, 8, 5))
        pygame.draw.rect(surface, (255, 250, 215), (sx - 2, sy - 2, 4, 1))
        surface.set_at((sx + 2, sy - 1), (24, 16, 12))
        surface.set_at((sx + 3, sy - 1), (255, 245, 210))


@dataclass
class CrumbleBlock:
    x: float
    y: float
    w: int = TILE_SIZE
    h: int = TILE_SIZE
    state: str = "solid"  # solid -> shaking -> broken
    timer: float = 0.0

    @property
    def solid(self) -> bool:
        return self.state != "broken"

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def trigger(self) -> None:
        if self.state == "solid":
            self.state = "shaking"
            self.timer = 0.55

    def update(self, dt: float) -> None:
        if self.state == "shaking":
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "broken"
                self.timer = 2.6
        elif self.state == "broken":
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "solid"
                self.timer = 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float, biome: str = "sewer") -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        if self.state == "broken":
            pygame.draw.rect(surface, (85, 95, 120), (sx + 1, sy + 1, self.w - 2, self.h - 2), 1)
            return
        shake_x = random.randint(-1, 1) if self.state == "shaking" else 0
        shaking = self.state == "shaking"
        if biome == "clouds":
            col = (255, 225, 165) if shaking else (216, 232, 250)
            hi = (255, 246, 218) if shaking else (240, 248, 255)
            border = (128, 158, 202)
            crack = (102, 130, 176)
        elif biome == "space":
            col = (225, 115, 210) if shaking else (98, 92, 142)
            hi = (248, 168, 236) if shaking else (138, 132, 188)
            border = (165, 175, 225)
            crack = (44, 40, 76)
        else:
            col = (225, 130, 95) if shaking else (186, 128, 86)
            hi = (248, 178, 140) if shaking else (218, 162, 114)
            border = (98, 62, 38)
            crack = (72, 44, 28)
        pygame.draw.rect(surface, col, (sx + shake_x, sy, self.w, self.h))
        pygame.draw.line(surface, hi, (sx + shake_x + 1, sy + 1), (sx + shake_x + self.w - 2, sy + 1), 1)
        pygame.draw.rect(surface, border, (sx + shake_x, sy, self.w, self.h), 1)
        pygame.draw.line(surface, crack, (sx + shake_x + 3, sy + 3), (sx + shake_x + self.w // 2, sy + self.h // 2))
        pygame.draw.line(surface, crack, (sx + shake_x + self.w // 2, sy + self.h // 2), (sx + shake_x + self.w - 4, sy + self.h - 4))
        pygame.draw.line(surface, crack, (sx + shake_x + self.w - 4, sy + 3), (sx + shake_x + self.w // 2 + 1, sy + self.h // 2))


@dataclass
class MovingPlatform:
    x: float
    y: float
    w: int
    h: int
    end_x: float
    end_y: float
    speed: float = 42.0
    progress: float = 0.0
    direction: int = 1
    dx: float = 0.0
    dy: float = 0.0
    style: str = "default"  # default | crate | train | robot | debris | hive
    anim_time: float = 0.0

    def __post_init__(self) -> None:
        self.start_x = self.x
        self.start_y = self.y

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(round(self.x)), int(round(self.y)), self.w, self.h)

    @property
    def hurt_rect(self) -> pygame.Rect:
        """Slightly shrunken enemy hurtbox for fair player contact forgiveness."""
        r = self.rect
        return r.inflate(-2 if r.width > 6 else 0, -2 if r.height > 6 else 0)

    def update(self, dt: float) -> None:
        self.anim_time += dt
        dist = math.hypot(self.end_x - self.start_x, self.end_y - self.start_y)
        if dist < 1e-3:
            self.dx = 0.0
            self.dy = 0.0
            return
        prev_x, prev_y = self.x, self.y
        step = (self.speed / dist) * dt * self.direction
        self.progress += step
        if self.progress >= 1.0:
            self.progress = 1.0
            self.direction = -1
        elif self.progress <= 0.0:
            self.progress = 0.0
            self.direction = 1
        # Smooth ease at ends
        t = 0.5 - 0.5 * math.cos(math.pi * self.progress)
        self.x = self.start_x + (self.end_x - self.start_x) * t
        self.y = self.start_y + (self.end_y - self.start_y) * t
        self.dx = self.x - prev_x
        self.dy = self.y - prev_y

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        if self.style == "crate":
            pygame.draw.rect(surface, (112, 74, 42), (sx, sy, self.w, self.h))
            pygame.draw.rect(surface, (158, 108, 62), (sx + 1, sy + 1, self.w - 2, self.h - 2))
            pygame.draw.rect(surface, (46, 28, 16), (sx, sy, self.w, self.h), 1)
            pygame.draw.line(surface, (192, 138, 86), (sx + 2, sy + 1), (sx + self.w - 3, sy + 1), 1)
            for bx in range(sx + 6, sx + self.w - 3, 10):
                pygame.draw.line(surface, (92, 58, 30), (bx, sy + 1), (bx, sy + self.h - 2), 1)
        elif self.style == "train":
            pygame.draw.rect(surface, (46, 56, 76), (sx, sy, self.w, self.h))
            pygame.draw.rect(surface, (214, 152, 48), (sx + 1, sy + 2, self.w - 2, 3))
            pygame.draw.rect(surface, (22, 26, 38), (sx, sy, self.w, self.h), 1)
            for wx in range(sx + 4, sx + self.w - 6, 9):
                pygame.draw.rect(surface, (175, 228, 255), (wx, sy + 5, 5, max(2, self.h - 6)))
            hl_x = (sx + self.w - 2) if self.direction >= 0 else sx
            pygame.draw.rect(surface, (255, 244, 145), (hl_x, sy + 3, 2, 3))
        elif self.style == "hive":
            pulse = int(round(math.sin(self.anim_time * 4.5) * 1.0))
            pygame.draw.ellipse(surface, (68, 32, 92), (sx, sy - pulse, self.w, self.h + pulse))
            pygame.draw.ellipse(surface, (132, 62, 168), (sx + 2, sy + 1, self.w - 4, max(4, self.h - 2)))
            pygame.draw.line(surface, (232, 138, 255), (sx + 4, sy + 1), (sx + self.w - 5, sy + 1), 1)
        elif self.style == "debris":
            pygame.draw.rect(surface, (74, 82, 112), (sx, sy, self.w, self.h))
            pygame.draw.line(surface, (148, 224, 255), (sx + 1, sy + 1), (sx + self.w - 2, sy + 1), 1)
            pygame.draw.rect(surface, (26, 30, 48), (sx, sy, self.w, self.h), 1)
        else:
            pygame.draw.rect(surface, (68, 92, 124), (sx, sy, self.w, self.h))
            pygame.draw.rect(surface, (150, 206, 240), (sx + 1, sy + 1, self.w - 2, 2))
            pygame.draw.rect(surface, (28, 36, 52), (sx, sy, self.w, self.h), 1)
            for rx in range(sx + 3, sx + self.w - 3, 8):
                surface.set_at((rx, sy + self.h - 3), (170, 215, 245))
            pygame.draw.rect(surface, COL_DASH_READY, (sx + self.w // 2 - 2, sy + 4, 4, 2))


@dataclass
class BreakableWall:
    """Cracked barrier shattered by Bite, Dash, Slam, or flying KnockProp."""

    x: float
    y: float
    w: int = TILE_SIZE
    h: int = TILE_SIZE
    broken: bool = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float, biome: str = "sewer") -> None:
        if self.broken:
            return
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        base = (82, 74, 92) if biome == "sewer" else ((94, 88, 114) if biome != "space" else (86, 68, 124))
        seam = (138, 255, 160) if biome == "sewer" else (255, 198, 110)
        pygame.draw.rect(surface, base, (sx, sy, self.w, self.h))
        pygame.draw.rect(surface, (28, 26, 38), (sx, sy, self.w, self.h), 1)
        pygame.draw.line(surface, seam, (sx + 3, sy + 2), (sx + 8, sy + 8), 1)
        pygame.draw.line(surface, seam, (sx + 8, sy + 8), (sx + 12, sy + 13), 1)
        pygame.draw.line(surface, seam, (sx + 11, sy + 3), (sx + 7, sy + 9), 1)


@dataclass
class KnockProp:
    """Playful knockable prop (cans, crates, mutagen barrels, rooftop pots) that can bonk rats."""

    x: float
    y: float
    kind: str = "can"  # can | barrel | pot | crate
    vx: float = 0.0
    vy: float = 0.0
    hit_cooldown: float = 0.0
    rot: float = 0.0

    def __post_init__(self) -> None:
        self.w = 7 if self.kind in ("can", "pot") else 11
        self.h = 7 if self.kind in ("can", "pot") else 10
        self.y = float(self.y - self.h)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(round(self.x)), int(round(self.y)), self.w, self.h)

    @property
    def can_damage_rat(self) -> bool:
        return math.hypot(self.vx, self.vy) > 55.0

    def bump(self, push_dir: int, strength: float = 1.0) -> None:
        if self.hit_cooldown > 0.0:
            return
        self.vx = (1 if push_dir >= 0 else -1) * 145.0 * strength
        self.vy = -105.0 * strength
        self.hit_cooldown = 0.22

    def update(self, dt: float, solids: list[pygame.Rect]) -> None:
        if self.hit_cooldown > 0.0:
            self.hit_cooldown = max(0.0, self.hit_cooldown - dt)
        self.vy = min(220.0, self.vy + 540.0 * dt)
        self.vx *= max(0.0, 1.0 - 2.4 * dt)
        if abs(self.vx) < 4.0:
            self.vx = 0.0

        self.x += self.vx * dt
        r = self.rect
        for s in solids:
            if r.colliderect(s):
                if self.vx > 0:
                    self.x = s.left - self.w
                elif self.vx < 0:
                    self.x = s.right
                self.vx = -self.vx * 0.45
                r = self.rect

        self.y += self.vy * dt
        r = self.rect
        for s in solids:
            if r.colliderect(s):
                if self.vy > 0:
                    self.y = s.top - self.h
                    self.vy = -self.vy * 0.3 if abs(self.vy) > 50 else 0.0
                elif self.vy < 0:
                    self.y = s.bottom
                    self.vy = 0.0
                r = self.rect

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        if self.kind == "can":
            pygame.draw.rect(surface, (165, 178, 198), (sx, sy, self.w, self.h))
            pygame.draw.rect(surface, (215, 76, 86), (sx, sy + 2, self.w, 3))
            pygame.draw.rect(surface, (28, 32, 46), (sx, sy, self.w, self.h), 1)
        elif self.kind == "pot":
            pygame.draw.rect(surface, (194, 102, 58), (sx + 1, sy + 2, self.w - 2, self.h - 2))
            pygame.draw.rect(surface, (76, 192, 96), (sx + 2, sy, self.w - 4, 3))
            pygame.draw.rect(surface, (42, 24, 16), (sx + 1, sy + 2, self.w - 2, self.h - 2), 1)
        elif self.kind == "barrel":
            pygame.draw.rect(surface, (52, 86, 62), (sx, sy, self.w, self.h))
            pygame.draw.rect(surface, COL_RAT_MUTANT, (sx + 1, sy + 3, self.w - 2, 3))
            pygame.draw.rect(surface, (22, 34, 24), (sx, sy, self.w, self.h), 1)
        else:
            pygame.draw.rect(surface, (152, 104, 60), (sx, sy, self.w, self.h))
            pygame.draw.line(surface, (96, 62, 34), (sx + 1, sy + 1), (sx + self.w - 2, sy + self.h - 2), 1)
            pygame.draw.rect(surface, (42, 26, 14), (sx, sy, self.w, self.h), 1)


@dataclass
class SwitchGate:
    """Interactive valve, factory lever, or lab terminal that opens gates or deploys bridges."""

    x: float
    y: float
    kind: str = "valve"  # valve | lever | console
    gate_rects: tuple[pygame.Rect, ...] = ()
    bridge_rects: tuple[pygame.Rect, ...] = ()
    label: str = "GATE OPEN!"
    activated: bool = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), 14, 14)

    def active_gate_solids(self) -> list[pygame.Rect]:
        if self.activated:
            return list(self.bridge_rects)
        return list(self.gate_rects)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        col = (95, 245, 145) if self.activated else (255, 142, 68)
        if self.kind == "valve":
            pygame.draw.circle(surface, (30, 34, 48), (sx + 7, sy + 7), 6)
            pygame.draw.circle(surface, col, (sx + 7, sy + 7), 5, 2)
            pygame.draw.line(surface, col, (sx + 2, sy + 7), (sx + 12, sy + 7), 1)
            pygame.draw.line(surface, col, (sx + 7, sy + 2), (sx + 7, sy + 12), 1)
        else:
            pygame.draw.rect(surface, (42, 48, 66), (sx + 2, sy + 9, 10, 5))
            tip_x = sx + (11 if self.activated else 3)
            pygame.draw.line(surface, col, (sx + 7, sy + 10), (tip_x, sy + 2), 2)
            pygame.draw.circle(surface, (245, 250, 255), (tip_x, sy + 2), 2)

        # Render retracting gates (before activation) or deployed bridges (after activation)
        if not self.activated:
            for g in self.gate_rects:
                gx, gy = int(round(g.x - cam_x)), int(round(g.y - cam_y))
                pygame.draw.rect(surface, (142, 56, 76), (gx, gy, g.w, g.h))
                pygame.draw.rect(surface, (245, 108, 128), (gx + 2, gy + 2, max(2, g.w - 4), max(2, g.h - 4)), 1)
        else:
            for b in self.bridge_rects:
                bx, by = int(round(b.x - cam_x)), int(round(b.y - cam_y))
                pygame.draw.rect(surface, (66, 178, 152), (bx, by, b.w, b.h))
                pygame.draw.line(surface, (185, 255, 232), (bx + 1, by + 1), (bx + b.w - 2, by + 1), 1)
                pygame.draw.rect(surface, (26, 56, 52), (bx, by, b.w, b.h), 1)


@dataclass
class TideWater:
    """Cyclic rising/falling water or triggered flood-escape surge."""

    x: float
    w: int
    y_low: float
    y_high: float
    bottom_y: float
    period: float = 4.6
    phase: float = 0.0
    is_escape: bool = False
    trigger_x: float = 0.0
    rise_speed: float = 22.0
    start_delay: float = 0.0
    current_y: float = 0.0
    triggered: bool = False
    elapsed: float = 0.0

    def __post_init__(self) -> None:
        self.current_y = self.y_low

    def reset(self) -> None:
        """Give every attempt the same low-water start and warning window."""
        self.current_y = self.y_low
        self.triggered = False
        self.elapsed = 0.0

    def reset_escape(self) -> None:
        if self.is_escape:
            self.reset()

    def update(self, dt: float, global_time: float, player_x: float) -> None:
        if self.is_escape:
            if not self.triggered and player_x >= self.trigger_x:
                self.triggered = True
            if self.triggered:
                previous_rise_time = max(0.0, self.elapsed - self.start_delay)
                self.elapsed += dt
                rise_time = max(0.0, self.elapsed - self.start_delay) - previous_rise_time
                self.current_y = max(self.y_high, self.current_y - self.rise_speed * rise_time)
        else:
            # Menu time and time spent dead must not change the next attempt's tide.
            self.elapsed += dt
            t = (self.elapsed + self.phase) / max(1.0, self.period)
            frac = 0.5 - 0.5 * math.cos(2.0 * math.pi * t)
            self.current_y = self.y_low - (self.y_low - self.y_high) * frac

    @property
    def hazard_rect(self) -> pygame.Rect:
        h = max(0, int(round(self.bottom_y - (self.current_y + 4))))
        return pygame.Rect(int(self.x + 2), int(round(self.current_y + 4)), max(0, self.w - 4), h)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float, global_time: float) -> None:
        sx = int(round(self.x - cam_x))
        sy_top = int(round(self.current_y - cam_y))
        sy_bot = int(round(self.bottom_y - cam_y))
        water_h = max(0, sy_bot - sy_top)
        # Depth gauge markers along left wall so player reads high/low water limits clearly
        gy_hi = int(round(self.y_high - cam_y))
        gy_lo = int(round(self.y_low - cam_y))
        pygame.draw.line(surface, (145, 225, 240), (sx, gy_hi), (sx, gy_lo), 1)
        for tick_y in (gy_hi, (gy_hi + gy_lo) // 2, gy_lo):
            pygame.draw.line(surface, (215, 250, 255), (sx, tick_y), (sx + 5, tick_y), 1)
        # A fixed high-water mark makes safe ledges readable before the surge.
        for mark_x in range(sx + 8, sx + self.w - 4, 16):
            pygame.draw.line(surface, (255, 206, 86), (mark_x, gy_hi), (mark_x + 6, gy_hi), 1)
        if water_h <= 0:
            return
        body = pygame.Surface((self.w, water_h), pygame.SRCALPHA)
        body.fill((34, 152, 134, 165))
        surface.blit(body, (sx, sy_top))
        wave = int(round(math.sin(global_time * 5.0) * 1.5))
        pygame.draw.rect(surface, (132, 248, 212), (sx, sy_top + wave, self.w, 2))


@dataclass
class GravityField:
    """Marked zero-g / low-gravity energy zone modifying aerial physics smoothly."""

    x: float
    y: float
    w: int
    h: int
    gravity_scale: float = 0.52
    anim_time: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt: float) -> None:
        self.anim_time += dt

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        tint = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        tint.fill((142, 84, 245, 36))
        surface.blit(tint, (sx, sy))
        pygame.draw.rect(surface, (186, 130, 255), (sx, sy, self.w, self.h), 1)
        for lane in range(8, self.w - 6, 18):
            oy = int((self.anim_time * 28.0 + lane) % max(14, self.h - 6))
            cy = sy + self.h - 4 - oy
            pygame.draw.line(surface, (215, 195, 255), (sx + lane - 2, cy + 2), (sx + lane, cy), 1)
            pygame.draw.line(surface, (215, 195, 255), (sx + lane, cy), (sx + lane + 2, cy + 2), 1)


@dataclass
class AmbientProp:
    """Environmental storytelling prop (boxes, fleeing rats, train signals, containment pods, Earth windows)."""

    x: float
    y: float
    kind: str
    trigger_x: float = 0.0
    triggered: bool = False
    offset_x: float = 0.0
    anim_time: float = 0.0

    def update(self, dt: float, player_x: float) -> None:
        self.anim_time += dt
        if self.kind == "fleeing_rat":
            if not self.triggered and player_x >= self.trigger_x:
                self.triggered = True
            if self.triggered and self.offset_x < 120.0:
                self.offset_x += 92.0 * dt

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x + self.offset_x - cam_x))
        sy = int(round(self.y - cam_y))
        if self.kind == "cardboard_box":
            pygame.draw.rect(surface, (148, 102, 58), (sx, sy - 11, 18, 11))
            pygame.draw.polygon(surface, (186, 134, 80), [(sx, sy - 11), (sx - 4, sy - 14), (sx + 6, sy - 14), (sx + 8, sy - 11)])
            pygame.draw.rect(surface, (52, 32, 18), (sx, sy - 11, 18, 11), 1)
        elif self.kind == "fleeing_rat":
            if self.offset_x >= 115.0:
                return
            bob = int(abs(math.sin(self.anim_time * 16.0)) * 2) if self.triggered else 0
            pygame.draw.ellipse(surface, (82, 80, 98), (sx, sy - 7 - bob, 11, 6))
            pygame.draw.rect(surface, COL_RAT_MUTANT, (sx + 3, sy - 10 - bob, 4, 4))
            pygame.draw.circle(surface, COL_RAT_EYE, (sx + 9, sy - 5 - bob), 1)
        elif self.kind == "sewer_grate_boss":
            pygame.draw.rect(surface, (18, 22, 26), (sx, sy - 26, 28, 26))
            pygame.draw.circle(surface, (42, 32, 46), (sx + 14, sy - 13), 9)
            pulse = 1 if int(self.anim_time * 3.0) % 2 == 0 else 0
            pygame.draw.rect(surface, (255, 65, 85), (sx + 10, sy - 16 + pulse, 3, 2))
            pygame.draw.rect(surface, (255, 65, 85), (sx + 16, sy - 16 + pulse, 3, 2))
            for bx in range(sx + 3, sx + 26, 5):
                pygame.draw.line(surface, (74, 86, 98), (bx, sy - 26), (bx, sy - 1), 1)
            pygame.draw.rect(surface, (44, 52, 62), (sx, sy - 26, 28, 26), 1)
        elif self.kind == "train_signal":
            pygame.draw.rect(surface, (36, 40, 52), (sx + 3, sy - 22, 3, 22))
            pygame.draw.rect(surface, (28, 32, 44), (sx, sy - 26, 9, 8))
            blink = int(self.anim_time * 5.0) % 2 == 0
            pygame.draw.circle(surface, (255, 76, 76) if blink else (96, 36, 42), (sx + 4, sy - 22), 2)
        elif self.kind == "containment_pod":
            pygame.draw.rect(surface, (44, 54, 74), (sx, sy - 26, 14, 26))
            pygame.draw.rect(surface, (42, 165, 132), (sx + 2, sy - 23, 10, 20))
            pygame.draw.ellipse(surface, (95, 225, 155), (sx + 4, sy - 16 + int(math.sin(self.anim_time * 3.0)), 6, 8))
            pygame.draw.rect(surface, (150, 225, 255), (sx + 2, sy - 23, 2, 18))
            pygame.draw.rect(surface, (24, 28, 40), (sx, sy - 26, 14, 26), 1)
        elif self.kind == "earth_window":
            pygame.draw.rect(surface, (52, 62, 86), (sx - 2, sy - 26, 36, 26))
            pygame.draw.rect(surface, (8, 12, 28), (sx, sy - 24, 32, 22))
            pygame.draw.circle(surface, (52, 132, 232), (sx + 16, sy - 11), 9)
            pygame.draw.circle(surface, (76, 188, 112), (sx + 14, sy - 13), 4)
            pygame.draw.circle(surface, (235, 245, 255), (sx + 19, sy - 14), 2)
            pygame.draw.rect(surface, (120, 140, 178), (sx - 2, sy - 26, 36, 26), 1)
        elif self.kind == "subway_bench":
            pygame.draw.rect(surface, (92, 68, 52), (sx, sy - 7, 22, 3))
            pygame.draw.rect(surface, (62, 70, 88), (sx + 2, sy - 4, 2, 4))
            pygame.draw.rect(surface, (62, 70, 88), (sx + 18, sy - 4, 2, 4))
        elif self.kind == "ticket_kiosk":
            pygame.draw.rect(surface, (64, 88, 122), (sx, sy - 20, 14, 20))
            pygame.draw.rect(surface, (130, 225, 245), (sx + 3, sy - 17, 8, 6))
            pygame.draw.rect(surface, (28, 34, 48), (sx, sy - 20, 14, 20), 1)
        elif self.kind == "neon_sign":
            col = (255, 86, 196) if int(self.anim_time * 3.5) % 4 != 0 else (112, 245, 255)
            pygame.draw.rect(surface, (22, 16, 38), (sx, sy - 14, 26, 12))
            pygame.draw.rect(surface, col, (sx, sy - 14, 26, 12), 1)
            pygame.draw.line(surface, col, (sx + 4, sy - 8), (sx + 21, sy - 8), 2)


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    radius: int = 3
    gravity: float = 280.0
    life: float = 3.0
    color: tuple[int, int, int] = COL_RAT_MUTANT

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - self.radius, int(self.y) - self.radius, self.radius * 2, self.radius * 2)

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        return self.life > 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(round(self.x - cam_x))
        sy = int(round(self.y - cam_y))
        pygame.draw.circle(surface, (20, 16, 30), (sx, sy), self.radius + 1)
        pygame.draw.circle(surface, self.color, (sx, sy), self.radius)
        pygame.draw.circle(surface, (248, 252, 255), (sx - 1, sy - 1), max(1, self.radius // 2))


# (width, height, hp, speed, spiked_top)
RAT_SPECS: dict[str, tuple[int, int, int, float, bool]] = {
    "stalker": (14, 10, 1, 44.0, False),
    "aquatic": (14, 11, 1, 48.0, False),
    "spitter": (14, 12, 1, 24.0, False),
    "hulk": (18, 14, 1, 46.0, True),
    "wall_crawler": (12, 12, 1, 44.0, False),
    "winged": (14, 12, 1, 58.0, False),
    "blink": (14, 11, 1, 42.0, False),
    "drone_rat": (16, 13, 1, 44.0, True),
    "storm_rat": (16, 13, 1, 26.0, False),
    "astro_rat": (16, 14, 1, 40.0, True),
    "zero_g": (15, 13, 1, 38.0, False),
    "rat_king": (28, 22, 7, 56.0, True),
    "rat_overlord": (30, 24, 10, 66.0, True),
}


class MutatedRat:
    """Mutated rat enemy with elevation-tiered variants and abilities."""

    def __init__(self, x: float, y: float, kind: str = "stalker", facing: int = -1) -> None:
        self.kind = kind
        self.w, self.h, self.hp, self.speed, self._spiked_top = RAT_SPECS.get(
            kind, RAT_SPECS["stalker"]
        )

        self.max_hp = self.hp
        self.x = float(x)
        self.y = float(y - self.h)
        self.home_y = self.y
        self.vx = 0.0
        self.vy = 0.0
        self.facing = facing
        self.on_ground = False
        self.alive = True
        self.anim_time = random.uniform(0.0, 3.0)
        self.hurt_flash = 0.0
        self.action_timer = random.uniform(0.8, 1.8)
        self.telegraph_timer = 0.0
        self.dash_burst_timer = 0.0
        self.attack_anim_timer = 0.0
        self.death_anim_timer = 0.0
        self.invuln_timer = 0.0
        self.patrol_min_x: float | None = None
        self.patrol_max_x: float | None = None
        self.arena_start: float | None = None
        self.boss_stage = 0
        self.engaged = False

    def set_patrol_bounds(self, min_x: float, max_x: float) -> None:
        """Assign a predetermined horizontal route `[min_x, max_x]` for this rat."""
        self.patrol_min_x = min_x
        self.patrol_max_x = max(min_x, max_x)
        self.x = max(self.patrol_min_x, min(self.patrol_max_x, self.x))

    def _target_in_patrol_zone(self, px: float, dy: float, margin: float = 12.0, max_dy: float = 36.0) -> bool:
        if abs(dy) >= max_dy:
            return False
        if self.patrol_min_x is not None and self.patrol_max_x is not None:
            return (self.patrol_min_x - margin) <= px <= (self.patrol_max_x + self.w + margin)
        return True

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(round(self.x)), int(round(self.y)), self.w, self.h)

    @property
    def hurt_rect(self) -> pygame.Rect:
        """Slightly shrunken enemy hurtbox for fair player contact forgiveness."""
        r = self.rect
        return r.inflate(-2 if r.width > 6 else 0, -2 if r.height > 6 else 0)

    @property
    def spiked_top(self) -> bool:
        return self._spiked_top

    def take_damage(self, amount: int = 1) -> bool:
        if not self.alive or self.invuln_timer > 0.0:
            return False
        self.hp -= amount
        self.hurt_flash = 0.14
        self.invuln_timer = 0.22
        if self.hp <= 0:
            self.alive = False
            self.death_anim_timer = 0.42
            return True
        return False

    def _tick_ranged_fire(self, dt: float, in_range: bool, cooldown: float) -> bool:
        """Advance telegraph and cooldown timers; returns True on the frame the rat fires."""
        if not in_range:
            self.telegraph_timer = 0.0
            return False
        self.action_timer -= dt
        if self.action_timer <= 0.35 and self.telegraph_timer <= 0.0:
            self.telegraph_timer = 0.35
        if self.action_timer <= 0.0:
            self.action_timer = cooldown
            self.telegraph_timer = 0.0
            self.attack_anim_timer = 0.22
            return True
        return False

    @property
    def boss_phase(self) -> int:
        if self.kind != "rat_overlord":
            return 1 if self.hp > 4 else 2
        if self.hp >= 8:
            return 1
        if self.hp >= 4:
            return 2
        return 3

    def _update_boss_ai(
        self,
        dt: float,
        cx: float,
        cy: float,
        dx: float,
        dy: float,
        projectiles: list[Projectile],
        on_spit: callable | None,
    ) -> None:
        if self.invuln_timer > 0.0:
            self.vx = 0.0
            return
        is_overlord = self.kind == "rat_overlord"
        phase = self.boss_phase
        enraged = is_overlord and phase >= 2
        self.action_timer -= dt
        # Telegraph the next attack before its hitbox or projectiles appear.
        self.telegraph_timer = self.action_timer if 0 < self.action_timer <= 0.30 else 0.0
        if is_overlord and phase >= 2:
            # Phase 2: Gravity Collapse hover; Phase 3: Final Vertical Pursuit ascent
            rise = -68.0 if phase == 3 else -36.0
            target_y = self.home_y + rise + math.sin(self.anim_time * (3.5 if phase == 3 else 3.0)) * 14.0
            self.vy = (target_y - self.y) * 3.4
        if self.action_timer <= 0.0:
            self.facing = 1 if dx >= 0 else -1
            roll = random.random()
            if roll < 0.45:
                if is_overlord and phase == 3:
                    spreads: tuple[float, ...] = (-2.0, -1.0, 0.0, 1.0, 2.0)
                elif enraged:
                    spreads = (-1.5, -0.5, 0.5, 1.5)
                else:
                    spreads = (-1.0, 0.0, 1.0)
                for spread in spreads:
                    if is_overlord:
                        ang = math.atan2(dy, dx) + spread * 0.24
                        spd = 185.0 if phase == 3 else (172.0 if phase == 2 else 155.0)
                        projectiles.append(
                            Projectile(
                                cx + self.facing * 10,
                                cy - 4,
                                math.cos(ang) * spd,
                                math.sin(ang) * spd,
                                radius=3,
                                gravity=0.0,
                                life=2.6,
                                color=COL_RAT_PLASMA,
                            )
                        )
                    else:
                        projectiles.append(
                            Projectile(
                                cx + self.facing * 10,
                                cy - 6,
                                self.facing * 120.0 + spread * 40.0,
                                -165.0 - abs(spread) * 20.0,
                            )
                        )
                if on_spit:
                    on_spit()
                self.action_timer = 0.88 if phase == 3 else ((1.10 if enraged else 1.22) if is_overlord else 1.45)
            elif is_overlord and roll < 0.75:
                self.vx = self.facing * (225.0 if phase == 3 else (195.0 if phase == 2 else 175.0))
                self.vy = -85.0 if (self.on_ground and phase == 1) else self.vy
                self.action_timer = 0.80 if phase == 3 else 0.95
            else:
                if self.on_ground or (is_overlord and phase >= 2):
                    self.vy = (-230.0 if phase == 3 else -205.0) if (is_overlord and phase == 1) else (-195.0 if not is_overlord else self.vy)
                    self.vx = self.facing * ((172.0 if phase == 3 else 142.0) if is_overlord else 132.0)
                    if not is_overlord and phase >= 2:
                        # Phase 2 Sewer Brute slam loosens falling ceiling debris
                        for d_off in (-36, 0, 36):
                            projectiles.append(
                                Projectile(
                                    cx + d_off,
                                    max(18.0, cy - 88.0),
                                    0.0,
                                    28.0,
                                    radius=3,
                                    gravity=240.0,
                                    life=1.8,
                                    color=(162, 146, 128),
                                )
                            )
                self.action_timer = 0.95 if phase == 3 else (1.15 if is_overlord else 1.30)
        elif self.on_ground or (is_overlord and phase >= 2):
            self.vx = self.facing * (self.speed * 1.25 if phase == 3 else self.speed)

    def _pursue(self, dx: float, speed: float, dt: float) -> None:
        """Face the cat but stop within two pixels of the nearest reachable target."""
        if abs(dx) <= 2.0:
            self.vx = 0.0
            return
        self.facing = 1 if dx > 0 else -1
        distance = abs(dx)
        edge = self.patrol_max_x if dx > 0 else self.patrol_min_x
        if edge is not None:
            distance = min(distance, (edge - self.x) * self.facing)
        # Leave a subpixel margin so the free-patrol edge turn doesn't fight pursuit.
        self.vx = self.facing * min(speed, max(0.0, distance - 0.25) / max(dt, 1e-6))

    def _update_ai(
        self,
        dt: float,
        player_rect: pygame.Rect,
        projectiles: list[Projectile],
        on_spit: callable | None,
    ) -> None:
        px, py = player_rect.centerx, player_rect.centery
        cx, cy = self.x + self.w / 2, self.y + self.h / 2
        dx, dy = px - cx, py - cy
        dist_x = abs(dx)

        if self.kind == "spitter":
            self.vx = 0.0
            in_range = dist_x < 210 and abs(dy) < 110
            if in_range:
                self.facing = 1 if dx >= 0 else -1
            if self._tick_ranged_fire(dt, in_range, 2.05):
                proj_vx = max(-145.0, min(145.0, dx * 1.15))
                proj_vy = -125.0 - max(0.0, -dy * 0.6)
                projectiles.append(Projectile(cx + self.facing * 6, cy - 2, proj_vx, proj_vy))
                if on_spit:
                    on_spit()
        elif self.kind == "winged":
            if dist_x < 120 and abs(dy) < 85 and self._target_in_patrol_zone(px, dy, margin=24.0, max_dy=85.0):
                self._pursue(dx, self.speed * 0.675, dt)
                target_vy = max(-32.5, min(32.5, dy * 0.8))
                self.vy += (target_vy - self.vy) * min(1.0, dt * 2.25)
            else:
                self.vx = self.facing * self.speed
                target_y = self.home_y + math.sin(self.anim_time * 3.5) * 14.0
                self.vy = (target_y - self.y) * 3.2
        elif self.kind == "blink":
            if self.dash_burst_timer > 0.0:
                self.dash_burst_timer -= dt
                self.vx = self.facing * 92.5
                self.telegraph_timer = 0.0
            elif self.telegraph_timer > 0.0:
                self.telegraph_timer -= dt
                self.vx = 0.0
                if self.telegraph_timer <= 0.0:
                    self.dash_burst_timer = 0.24
            else:
                self.vx = self.facing * self.speed
                self.action_timer -= dt
                if (
                    self.action_timer <= 0.0
                    and dist_x < 150
                    and self._target_in_patrol_zone(px, dy, margin=8.0, max_dy=42.0)
                ):
                    self.facing = 1 if dx >= 0 else -1
                    self.telegraph_timer = 0.35
                    self.action_timer = 1.85
        elif self.kind == "storm_rat":
            self.vx = self.facing * self.speed
            if self._tick_ranged_fire(dt, dist_x < 220 and abs(dy) < 120, 2.15):
                for sdir in (-1, 1):
                    projectiles.append(
                        Projectile(
                            cx + sdir * 6,
                            cy - 2,
                            sdir * 135.0,
                            -45.0,
                            radius=3,
                            gravity=90.0,
                            life=2.2,
                            color=COL_RAT_STORM,
                        )
                    )
                if on_spit:
                    on_spit()
        elif self.kind == "wall_crawler":
            # Climbs vertically along its anchor column and swoops horizontally on approach
            self.vx = 0.0
            if self.vy == 0.0:
                self.vy = self.speed * 0.75
            if self.y <= self.home_y - 26.0:
                self.vy = abs(self.speed * 0.75)
            elif self.y >= self.home_y + 18.0:
                self.vy = -abs(self.speed * 0.75)
            self.facing = 1 if dx >= 0 else -1
        elif self.kind == "zero_g":
            self.vx = self.facing * self.speed
            target_y = self.home_y + math.sin(self.anim_time * 2.4) * 18.0
            self.vy = (target_y - self.y) * 2.8
            if self._tick_ranged_fire(dt, dist_x < 220 and abs(dy) < 130, 2.1):
                mag = max(1.0, math.hypot(dx, dy))
                projectiles.append(
                    Projectile(
                        cx + self.facing * 6,
                        cy,
                        (dx / mag) * 140.0,
                        (dy / mag) * 140.0,
                        radius=3,
                        gravity=0.0,
                        life=2.4,
                        color=COL_RAT_PLASMA,
                    )
                )
                if on_spit:
                    on_spit()
        elif self.kind == "drone_rat":
            self.vx = self.facing * self.speed
            in_range = dist_x < 210 and abs(dy) < 110
            if in_range:
                self._pursue(dx, self.speed, dt)
            if self._tick_ranged_fire(dt, in_range, 1.95):
                projectiles.append(
                    Projectile(
                        cx + self.facing * 7,
                        cy - 1,
                        self.facing * 165.0,
                        0.0,
                        radius=3,
                        gravity=0.0,
                        life=2.0,
                        color=(255, 118, 62),
                    )
                )
                if on_spit:
                    on_spit()
        elif self.kind == "astro_rat":
            self.vx = self.facing * self.speed
            in_range = dist_x < 230 and abs(dy) < 120
            if in_range:
                self._pursue(dx, self.speed, dt)
            if self._tick_ranged_fire(dt, in_range, 1.85):
                mag = max(1.0, math.hypot(dx, dy))
                spd = 155.0
                projectiles.append(
                    Projectile(
                        cx + self.facing * 7,
                        cy - 1,
                        (dx / mag) * spd,
                        (dy / mag) * spd,
                        radius=3,
                        gravity=0.0,
                        life=2.4,
                        color=COL_RAT_PLASMA,
                    )
                )
                if on_spit:
                    on_spit()
        elif self.kind in ("rat_king", "rat_overlord"):
            self._update_boss_ai(dt, cx, cy, dx, dy, projectiles, on_spit)
        else:
            chase_speed = self.speed * (0.875 if self.kind == "hulk" else 0.725)
            if dist_x < 130 and self._target_in_patrol_zone(px, dy, margin=4.0, max_dy=36.0):
                self._pursue(dx, chase_speed, dt)
            else:
                self.vx = self.facing * self.speed

    def _move_and_collide(self, dt: float, solids: list[pygame.Rect]) -> None:
        if self.kind not in ("winged", "wall_crawler", "zero_g") and not (
            self.kind == "rat_overlord" and self.boss_phase >= 2
        ):
            self.vy = min(MAX_FALL_SPEED, self.vy + GRAVITY * dt)

        # Pre-move edge check for standalone rats without predetermined route bounds
        if (
            self.patrol_min_x is None
            and self.on_ground
            and self.kind not in ("rat_king", "rat_overlord", "winged", "wall_crawler", "zero_g")
            and self.vx != 0.0
        ):
            next_x = self.x + self.vx * dt
            probe_x = int(next_x + (self.w + 2 if self.vx > 0 else -3))
            probe_y = int(self.y + self.h + 3)
            if not any(pygame.Rect(probe_x, probe_y, 2, 4).colliderect(s) for s in solids):
                self.facing *= -1
                self.vx = 0.0
                self.dash_burst_timer = 0.0

        self.x += self.vx * dt
        if self.patrol_min_x is not None and self.patrol_max_x is not None:
            if self.x <= self.patrol_min_x:
                self.x = self.patrol_min_x
                if self.vx < 0:
                    self.facing = 1
                    self.vx = 0.0
                    self.dash_burst_timer = 0.0
            elif self.x >= self.patrol_max_x:
                self.x = self.patrol_max_x
                if self.vx > 0:
                    self.facing = -1
                    self.vx = 0.0
                    self.dash_burst_timer = 0.0

        r = self.rect
        hit_wall = False
        for s in solids:
            if r.colliderect(s):
                self.x = (s.left - self.w) if self.vx > 0 else s.right
                hit_wall = True
                r = self.rect
        if hit_wall:
            self.facing *= -1
            self.vx = 0.0
            self.dash_burst_timer = 0.0

        self.y += self.vy * dt
        if self.kind == "winged":
            self.y = max(self.home_y - 28.0, min(self.home_y + 28.0, self.y))
        self.on_ground = False
        r = self.rect
        for s in solids:
            if r.colliderect(s):
                if self.vy > 0:
                    self.y = s.top - self.h
                    self.vy = 0.0
                    self.on_ground = True
                elif self.vy < 0:
                    self.y = s.bottom
                    self.vy = 0.0
                r = self.rect

        if self.patrol_min_x is None and self.on_ground and self.kind not in ("rat_king", "rat_overlord", "winged"):
            probe_x = int(self.x + (self.w + 2 if self.facing > 0 else -3))
            probe_y = int(self.y + self.h + 3)
            if not any(pygame.Rect(probe_x, probe_y, 2, 4).colliderect(s) for s in solids):
                self.facing *= -1
                self.dash_burst_timer = 0.0

    def update(
        self,
        dt: float,
        solids: list[pygame.Rect],
        player_rect: pygame.Rect,
        projectiles: list[Projectile],
        on_spit: callable | None = None,
    ) -> None:
        if not self.alive:
            if self.death_anim_timer > 0.0:
                self.death_anim_timer = max(0.0, self.death_anim_timer - dt)
            return
        self.anim_time += dt
        if self.hurt_flash > 0.0:
            self.hurt_flash = max(0.0, self.hurt_flash - dt)
        if self.attack_anim_timer > 0.0:
            self.attack_anim_timer = max(0.0, self.attack_anim_timer - dt)
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        if self.arena_start is not None and not self.engaged:
            if player_rect.centerx < self.arena_start:
                return
            self.engaged = True
            self.action_timer = 1.15
        self._update_ai(dt, player_rect, projectiles, on_spit)
        self._move_and_collide(dt, solids)

    def _current_anim_state(self) -> tuple[str, float]:
        if not self.alive:
            return "death", max(0.0, 0.42 - self.death_anim_timer)
        if self.hurt_flash > 0.0:
            return "hurt", self.hurt_flash
        if self.telegraph_timer > 0.0 or self.dash_burst_timer > 0.0 or self.attack_anim_timer > 0.0:
            return "attack", (self.telegraph_timer or self.dash_burst_timer or self.attack_anim_timer)
        aerial = self.kind in ("winged", "wall_crawler", "zero_g")
        moving = (abs(self.vx) >= 4.0 or abs(self.vy) >= 4.0) if aerial else (abs(self.vx) >= 4.0)
        return ("walk", 0.0) if moving else ("idle", 0.0)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if not self.alive and self.death_anim_timer <= 0.0:
            return
        state, state_time = self._current_anim_state()
        draw_mutated_rat(
            surface,
            self.x - cam_x,
            self.y - cam_y,
            self.w,
            self.h,
            self.kind,
            self.facing,
            self.anim_time,
            hurt_flash=self.hurt_flash > 0.0,
            telegraph=self.telegraph_timer > 0.0,
            state=state,
            state_time=state_time,
            boss_stage=self.boss_stage,
        )
        # Health pips for multi-HP rats (Hulk / Rat King)
        if self.alive and self.max_hp > 1:
            bar_w = self.w
            sx = int(round(self.x - cam_x))
            sy = int(round(self.y - cam_y - 7))
            pygame.draw.rect(surface, (20, 18, 30), (sx, sy, bar_w, 3))
            fill_w = max(1, int(round(bar_w * (self.hp / self.max_hp))))
            col = COL_RAT_SPINE if self.kind in ("rat_king", "rat_overlord", "astro_rat") else COL_RAT_MUTANT
            pygame.draw.rect(surface, col, (sx, sy, fill_w, 3))


class Player:
    """Black-and-white tuxedo cat with Celeste-style movement, dash, and wall mechanics."""

    def __init__(self, x: float, y: float) -> None:
        self.spawn_x = float(x)
        self.spawn_y = float(y)
        self.w = PLAYER_WIDTH
        self.h = PLAYER_HEIGHT
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1

        self.on_ground = False
        self.was_on_ground = False
        self.wall_dir = 0  # -1 left wall, 1 right wall, 0 none
        self.climbing = False

        # Celeste timers & resources
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.bounce_launch_protect = False
        self.dash_buffer_timer = 0.0
        self.wall_jump_lock_timer = 0.0
        self.has_dash = True
        self.dash_timer = 0.0
        self.dash_grace_timer = 0.0
        self.dash_cooldown_timer = 0.0
        self.dash_dir = (1.0, 0.0)
        self.bite_connected = False
        self.bite_timer = 0.0
        self.bite_cooldown_timer = 0.0
        self.slam_timer = 0.0
        self.stamina = MAX_STAMINA
        self.max_stamina = MAX_STAMINA
        self.max_health = MAX_HEALTH
        self.skin = "tuxedo"

        # Combat & visual polish
        self.health = MAX_HEALTH
        self.invuln_timer = 0.0
        self.combat_invuln_timer = 0.0
        self.dead = False
        self.anim_time = 0.0
        self.squash_x = 1.0
        self.squash_y = 1.0
        self.land_timer = 0.0
        self.hard_landing = False
        self.idle_time = 0.0
        self.crouching = False
        self.afterimage_timer = 0.0
        self.wall_dust_timer = 0.0
        self.step_fx_timer = 0.0
        self.drop_through_timer = 0.0
        self.bounce_launch_protect = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(round(self.x)), int(round(self.y)), self.w, self.h)

    @property
    def hurt_rect(self) -> pygame.Rect:
        """Slightly shrunken enemy hurtbox for fair player contact forgiveness."""
        r = self.rect
        return r.inflate(-2 if r.width > 6 else 0, -2 if r.height > 6 else 0)

    @property
    def is_dashing(self) -> bool:
        return self.dash_timer > 0.0

    @property
    def can_dash_attack(self) -> bool:
        """True while actively dashing or within brief end-of-dash grace frames."""
        return self.dash_timer > 0.0 or self.dash_grace_timer > 0.0

    @property
    def is_biting(self) -> bool:
        return self.bite_timer > 0.0

    @property
    def is_slamming(self) -> bool:
        return self.slam_timer > 0.0

    @property
    def bite_rect(self) -> pygame.Rect:
        """Forward jaw chomp hitbox extending in front of the cat's snout."""
        bx = int(round(self.x + 2)) if self.facing >= 0 else int(round(self.x - 14))
        return pygame.Rect(bx, int(round(self.y - 2)), self.w + 12, self.h + 4)

    def grant_combat_invuln(self, duration: float = 0.35) -> None:
        """Grant silent enemy/projectile i-frames after a clean dash strike."""
        self.combat_invuln_timer = max(self.combat_invuln_timer, duration)

    def reset_at_spawn(self, full_heal: bool = False) -> None:
        self.x = self.spawn_x
        self.y = self.spawn_y
        self.vx = 0.0
        self.vy = 0.0
        self.has_dash = True
        self.dash_timer = 0.0
        self.dash_grace_timer = 0.0
        self.bite_connected = False
        self.bite_timer = 0.0
        self.bite_cooldown_timer = 0.0
        self.slam_timer = 0.0
        self.combat_invuln_timer = 0.0
        self.stamina = self.max_stamina
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.bounce_launch_protect = False
        self.dash_buffer_timer = 0.0
        self.wall_jump_lock_timer = 0.0
        self.climbing = False
        self.dead = False
        self.squash_x = 1.0
        self.squash_y = 1.0
        self.land_timer = 0.0
        self.hard_landing = False
        self.idle_time = 0.0
        self.crouching = False
        self.step_fx_timer = 0.0
        self.drop_through_timer = 0.0
        if full_heal:
            self.health = self.max_health
            self.invuln_timer = 0.0
        else:
            self.invuln_timer = 0.5

    def refill_dash(self) -> bool:
        changed = (not self.has_dash) or (self.stamina < self.max_stamina)
        self.has_dash = True
        self.stamina = self.max_stamina
        return changed

    def _detect_wall(self, solids: list[pygame.Rect]) -> int:
        r = self.rect
        right_probe = pygame.Rect(r.right, r.top + 2, 2, r.height - 4)
        if any(right_probe.colliderect(s) for s in solids):
            return 1
        left_probe = pygame.Rect(r.left - 2, r.top + 2, 2, r.height - 4)
        if any(left_probe.colliderect(s) for s in solids):
            return -1
        return 0

    def _check_on_ground(
        self,
        solids: list[pygame.Rect],
        one_ways: list[pygame.Rect] | None = None,
    ) -> bool:
        r = self.rect
        probe = pygame.Rect(r.left + 1, r.bottom, r.width - 2, 1)
        if any(probe.colliderect(s) for s in solids):
            return True
        if one_ways and self.vy >= 0.0 and self.drop_through_timer <= 0.0:
            return any(probe.colliderect(ow) and r.bottom <= ow.top + 3 for ow in one_ways)
        return False

    def _spawn_dust(self, particles: list[Particle], count: int, color: tuple[int, int, int] = COL_CAT_WHITE) -> None:
        cx = self.x + self.w / 2
        by = self.y + self.h
        for _ in range(count):
            particles.append(
                Particle(
                    cx + random.uniform(-4, 4),
                    by - random.uniform(0, 3),
                    random.uniform(-35, 35),
                    random.uniform(-45, -10),
                    random.uniform(0.18, 0.32),
                    0.32,
                    color,
                    size=2,
                    gravity=90.0,
                )
            )

    def _start_bite(
        self,
        inp: InputState,
        particles: list[Particle],
        events: dict[str, bool | float],
    ) -> None:
        if inp.move_x != 0 and not self.climbing:
            self.facing = inp.move_x
        self.bite_connected = False
        self.bite_timer = BITE_DURATION
        self.bite_cooldown_timer = BITE_COOLDOWN
        if not self.climbing and not self.is_dashing:
            pounce_spd = 135.0 if inp.move_x != 0 else 95.0
            if abs(self.vx) < pounce_spd:
                self.vx = self.facing * pounce_spd
        self.squash_x = self.squash_y = 1.0
        events["bite"] = True
        mouth_x = self.x + (self.w + 3 if self.facing >= 0 else -3)
        mouth_y = self.y + self.h * 0.45
        # Thin trails follow the sweep without obscuring the jaw.
        for side in (-1, 1):
            particles.append(Particle(
                mouth_x, mouth_y + 4 * side, self.facing * 78, side * 24,
                0.11, 0.11, COL_CAT_WHITE, size=1, gravity=0.0,
            ))

    def _start_slam(
        self,
        particles: list[Particle],
        events: dict[str, bool | float],
    ) -> None:
        self.slam_timer = 0.45
        self.bite_cooldown_timer = BITE_COOLDOWN
        self.dash_timer = 0.0
        self.dash_grace_timer = 0.0
        self.climbing = False
        self.vy = SLAM_SPEED_Y
        self.vx *= 0.45
        self.squash_x = 0.72
        self.squash_y = 1.38
        events["slam"] = True
        for _ in range(5):
            particles.append(
                Particle(
                    self.x + self.w / 2 + random.uniform(-4, 4),
                    self.y + self.h,
                    random.uniform(-40, 40),
                    random.uniform(-55, -15),
                    random.uniform(0.14, 0.24),
                    0.24,
                    random.choice([COL_GOLD, COL_CAT_WHITE]),
                    size=2,
                    gravity=40.0,
                )
            )

    def _start_dash(
        self,
        inp: InputState,
        particles: list[Particle],
        events: dict[str, bool | float],
    ) -> None:
        dx = float(inp.move_x)
        dy = float(inp.move_y)
        if dx == 0.0 and dy == 0.0:
            dx = float(self.facing)
        elif dx != 0.0 and dy != 0.0:
            inv = 1.0 / math.sqrt(2.0)
            dx *= inv
            dy *= inv

        if dx > 0.1:
            self.facing = 1
        elif dx < -0.1:
            self.facing = -1

        self.has_dash = False
        self.dash_timer = DASH_DURATION
        self.dash_grace_timer = 0.0
        self.dash_cooldown_timer = DASH_COOLDOWN
        self.dash_dir = (dx, dy)
        self.vx = dx * DASH_SPEED
        self.vy = dy * DASH_SPEED
        self.climbing = False
        self.land_timer = 0.0
        self.hard_landing = False
        self.squash_x = 1.38 if abs(dx) > abs(dy) else 0.72
        self.squash_y = 0.72 if abs(dx) > abs(dy) else 1.38
        events["dash"] = True
        events["hitstop"] = DASH_FREEZE_TIME
        events["shake"] = 3.0

        for _ in range(10):
            particles.append(
                Particle(
                    self.x + self.w / 2,
                    self.y + self.h / 2,
                    -dx * random.uniform(25, 95) + random.uniform(-30, 30),
                    -dy * random.uniform(25, 95) + random.uniform(-30, 30),
                    random.uniform(0.20, 0.38),
                    0.38,
                    COL_DASH_READY,
                    size=2,
                    gravity=40.0,
                )
            )

    def _perform_jump(self, particles: list[Particle], events: dict[str, bool | float]) -> None:
        self.vy = JUMP_SPEED
        self.on_ground = False
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.bounce_launch_protect = False
        self.land_timer = 0.0
        self.hard_landing = False
        self.squash_x = 0.72
        self.squash_y = 1.34
        events["jump"] = True
        self._spawn_dust(particles, 5)

    def _perform_wall_jump(
        self,
        wall_dir: int,
        inp: InputState,
        particles: list[Particle],
        events: dict[str, bool | float],
    ) -> None:
        # Celeste climb-jump if holding grab and pushing toward wall or neutral with stamina
        if inp.grab_held and self.stamina >= CLIMB_JUMP_COST and inp.move_x != -wall_dir:
            self.vy = WALL_JUMP_SPEED_Y
            self.vx = -wall_dir * 45.0
            self.stamina = max(0.0, self.stamina - CLIMB_JUMP_COST)
            self.wall_jump_lock_timer = 0.08
        else:
            self.vx = -wall_dir * WALL_JUMP_SPEED_X
            self.vy = WALL_JUMP_SPEED_Y
            self.facing = -wall_dir
            self.wall_jump_lock_timer = WALL_JUMP_LOCK_TIME
        self.jump_buffer_timer = 0.0
        self.climbing = False
        self.bounce_launch_protect = False
        self.squash_x = 0.72
        self.squash_y = 1.32
        events["walljump"] = True
        for _ in range(5):
            particles.append(
                Particle(
                    self.x + (self.w if wall_dir > 0 else 0),
                    self.y + self.h * 0.6,
                    -wall_dir * random.uniform(25, 65),
                    random.uniform(-45, 10),
                    random.uniform(0.18, 0.30),
                    0.30,
                    COL_CAT_WHITE,
                    size=2,
                    gravity=80.0,
                )
            )

    def update(
        self,
        dt: float,
        inp: InputState,
        solids: list[pygame.Rect],
        particles: list[Particle],
        afterimages: list[DashAfterimage],
        one_ways: list[pygame.Rect] | None = None,
        gravity_scale: float = 1.0,
        wind_force: tuple[float, float] = (0.0, 0.0),
        conveyor_vx: float = 0.0,
        max_stamina_mult: float = 1.0,
    ) -> dict[str, bool | float]:
        """Advance player physics by `dt` seconds and return event triggers."""
        events: dict[str, bool | float] = {}
        if self.dead:
            return events

        self.max_stamina = MAX_STAMINA * max(1.0, max_stamina_mult)
        self.anim_time += dt
        if self.land_timer > 0.0:
            self.land_timer = max(0.0, self.land_timer - dt)
        if self.drop_through_timer > 0.0:
            self.drop_through_timer = max(0.0, self.drop_through_timer - dt)
        self.squash_x = _approach(self.squash_x, 1.0, dt * 5.0)
        self.squash_y = _approach(self.squash_y, 1.0, dt * 5.0)

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.combat_invuln_timer > 0.0:
            self.combat_invuln_timer = max(0.0, self.combat_invuln_timer - dt)
        if self.dash_grace_timer > 0.0:
            self.dash_grace_timer = max(0.0, self.dash_grace_timer - dt)
        if self.dash_cooldown_timer > 0.0:
            self.dash_cooldown_timer = max(0.0, self.dash_cooldown_timer - dt)
        if self.bite_timer > 0.0:
            self.bite_timer = max(0.0, self.bite_timer - dt)
        if self.bite_cooldown_timer > 0.0:
            self.bite_cooldown_timer = max(0.0, self.bite_cooldown_timer - dt)
        if self.slam_timer > 0.0:
            self.slam_timer = max(0.0, self.slam_timer - dt)
        if self.wall_jump_lock_timer > 0.0:
            self.wall_jump_lock_timer = max(0.0, self.wall_jump_lock_timer - dt)

        self.was_on_ground = self.on_ground
        solid_ground = self._check_on_ground(solids)
        self.on_ground = solid_ground or self._check_on_ground(solids, one_ways)
        if self.on_ground:
            self.slam_timer = 0.0
            self.coyote_timer = COYOTE_TIME
            self.stamina = self.max_stamina
            if not self.is_dashing:
                self.has_dash = True
        elif self.coyote_timer > 0.0:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        if inp.attack_pressed and self.bite_cooldown_timer <= 0.0:
            if not self.on_ground and not self.climbing and inp.move_y > 0:
                self._start_slam(particles, events)
            else:
                self._start_bite(inp, particles, events)

        # Input buffering
        if inp.jump_pressed:
            self.jump_buffer_timer = JUMP_BUFFER_TIME
        elif self.jump_buffer_timer > 0.0:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)

        if inp.dash_pressed:
            self.dash_buffer_timer = DASH_BUFFER_TIME
        elif self.dash_buffer_timer > 0.0:
            self.dash_buffer_timer = max(0.0, self.dash_buffer_timer - dt)

        if self.on_ground and not solid_ground and inp.move_y > 0 and inp.jump_pressed:
            self.drop_through_timer = 0.16
            self.jump_buffer_timer = 0.0
            self.coyote_timer = 0.0
            self.on_ground = False
            self.y += 2.0
        self.wall_dir = self._detect_wall(solids)

        # Check dash initiation
        if self.dash_buffer_timer > 0.0 and self.has_dash and self.dash_cooldown_timer <= 0.0:
            self.dash_buffer_timer = 0.0
            self._start_dash(inp, particles, events)

        if self.is_dashing:
            # Celeste Super / Wavedash: jumping during a horizontal/downward dash on ground!
            if self.jump_buffer_timer > 0.0 and (self.on_ground or self.coyote_timer > 0.0):
                dash_dx, dash_dy = self.dash_dir
                if abs(dash_dx) > 0.2 and dash_dy >= 0.0:
                    wavedash_refill = dash_dy > 0.2
                    self.dash_timer = 0.0
                    self.vx = (1 if dash_dx > 0 else -1) * SUPER_JUMP_SPEED_X
                    self.vy = SUPER_JUMP_SPEED_Y
                    self.on_ground = False
                    self.coyote_timer = 0.0
                    self.jump_buffer_timer = 0.0
                    if wavedash_refill:
                        self.has_dash = True
                    self.squash_x = 0.68
                    self.squash_y = 1.38
                    events["jump"] = True
                    self._spawn_dust(particles, 7, COL_DASH_READY)

        if self.is_dashing:
            self.dash_timer -= dt
            self.afterimage_timer -= dt
            if self.afterimage_timer <= 0.0:
                self.afterimage_timer = 0.032
                afterimages.append(
                    DashAfterimage(self.x, self.y, self.facing, self._current_anim_state(), self.anim_time)
                )
            if self.dash_timer <= 0.0:
                self.dash_timer = 0.0
                self.dash_grace_timer = 0.05
                # End-of-dash momentum cap (Celeste preserves clean horizontal momentum, trims upward burst)
                if self.dash_dir[1] < 0.0:
                    self.vy = max(self.vy, -DASH_END_SPEED * 0.75)
                if abs(self.vx) > DASH_END_SPEED:
                    self.vx = math.copysign(DASH_END_SPEED, self.vx)
        else:
            # Normal / Climb / Air movement
            if inp.move_x != 0 and self.wall_jump_lock_timer <= 0.0 and not self.climbing:
                self.facing = inp.move_x

            # Wall grab & climb (allow latching when falling/slow rise, keep latching while climbing)
            can_grab = self.wall_dir != 0 and inp.grab_held and self.stamina > 0.0 and not self.on_ground
            if can_grab and (self.climbing or self.vy >= -40.0):
                self.climbing = True
                self.facing = self.wall_dir
                self.vx = 0.0
                if inp.move_y < 0:
                    self.vy = CLIMB_UP_SPEED
                    self.stamina = max(0.0, self.stamina - CLIMB_UP_COST * dt)
                elif inp.move_y > 0:
                    self.vy = CLIMB_DOWN_SPEED
                else:
                    self.vy = 0.0
                    self.stamina = max(0.0, self.stamina - CLIMB_HOLD_COST * dt)
                if self.stamina <= 0.0:
                    self.climbing = False
            else:
                self.climbing = False

            if not self.climbing:
                if self.wall_jump_lock_timer <= 0.0:
                    target_vx = inp.move_x * MAX_RUN_SPEED
                    if self.on_ground:
                        rate = GROUND_ACCEL if inp.move_x != 0 else GROUND_DECEL
                        self.vx = _approach(self.vx, target_vx, rate * dt)
                        if abs(self.vx) > 55.0 and inp.move_x != 0:
                            self.step_fx_timer -= dt
                            if self.step_fx_timer <= 0.0:
                                self.step_fx_timer = 0.17
                                events["footstep"] = True
                                particles.append(
                                    Particle(
                                        self.x + self.w / 2 - self.facing * 3,
                                        self.y + self.h - 1,
                                        -self.facing * random.uniform(14, 34),
                                        random.uniform(-22, -6),
                                        random.uniform(0.14, 0.22),
                                        0.22,
                                        COL_CAT_WHITE,
                                        size=1,
                                        gravity=55.0,
                                    )
                                )
                        else:
                            self.step_fx_timer = min(self.step_fx_timer, 0.04)
                    else:
                        # Keep overspeed from superjump/wavedash if moving same direction
                        if abs(self.vx) > MAX_RUN_SPEED and math.copysign(1, self.vx) == inp.move_x:
                            self.vx = _approach(self.vx, target_vx, AIR_DECEL * 0.35 * dt)
                        else:
                            rate = AIR_ACCEL if inp.move_x != 0 else AIR_DECEL
                            self.vx = _approach(self.vx, target_vx, rate * dt)

                # Asymmetric gravity with Celeste apex hang time, low-gravity scaling & fast-fall
                if not self.on_ground:
                    base_g = GRAVITY * max(0.45, gravity_scale)
                    grav = base_g * FALL_GRAVITY_MULTIPLIER if self.vy > HALF_GRAVITY_APEX_THRESHOLD else base_g
                    if abs(self.vy) < HALF_GRAVITY_APEX_THRESHOLD and inp.jump_held:
                        grav = base_g * 0.5
                    max_fall = (FAST_FALL_SPEED if inp.move_y > 0 else MAX_FALL_SPEED) * max(0.68, gravity_scale)
                    if self.is_slamming:
                        max_fall = SLAM_SPEED_Y
                    # Wall slide when pressing into wall and falling
                    if self.wall_dir != 0 and inp.move_x == self.wall_dir and self.vy > 0.0:
                        max_fall = WALL_SLIDE_SPEED
                        self.wall_dust_timer -= dt
                        if self.wall_dust_timer <= 0.0:
                            self.wall_dust_timer = 0.08
                            particles.append(
                                Particle(
                                    self.x + (self.w if self.wall_dir > 0 else 0),
                                    self.y + 4,
                                    -self.wall_dir * random.uniform(8, 22),
                                    random.uniform(-10, 10),
                                    0.22,
                                    0.22,
                                    COL_CAT_WHITE,
                                    size=1,
                                    gravity=30.0,
                                )
                            )
                    self.vy = min(max_fall, self.vy + grav * dt)

            # Jumps (ground / coyote / wall)
            if self.jump_buffer_timer > 0.0:
                if self.coyote_timer > 0.0:
                    self._perform_jump(particles, events)
                elif self.wall_dir != 0:
                    self._perform_wall_jump(self.wall_dir, inp, particles, events)
                else:
                    # Generous 3px wall-jump forgiveness probe (Celeste-style!)
                    r = self.rect
                    if any(pygame.Rect(r.right, r.top + 1, 3, r.height - 2).colliderect(s) for s in solids):
                        self._perform_wall_jump(1, inp, particles, events)
                    elif any(pygame.Rect(r.left - 3, r.top + 1, 3, r.height - 2).colliderect(s) for s in solids):
                        self._perform_wall_jump(-1, inp, particles, events)

            # Variable jump height cut (do not dampen balloon/orb/stomp launches)
            if self.vy >= -25.0 or self.on_ground or self.climbing:
                self.bounce_launch_protect = False
            if not inp.jump_held and self.vy < -25.0 and not self.climbing and not self.bounce_launch_protect:
                self.vy *= max(0.35, 1.0 - (1.0 - JUMP_CUT_MULTIPLIER) * min(1.0, dt * 16.0))

        if wind_force[0] != 0.0 or wind_force[1] != 0.0:
            self.vx = max(-220.0, min(220.0, self.vx + wind_force[0] * dt))
            self.vy = max(-240.0, min(MAX_FALL_SPEED, self.vy + wind_force[1] * dt))

        # Axis-separated movement + Celeste corner correction
        pre_land_vy = self.vy
        self._move_x((self.vx + (conveyor_vx if self.on_ground else 0.0)) * dt, solids)
        self._move_y(self.vy * dt, solids, one_ways)

        # Trigger landing animation, audio, & dust on the exact touchdown frame
        if self.on_ground and not self.was_on_ground and pre_land_vy > 0:
            self.coyote_timer = COYOTE_TIME
            self.stamina = self.max_stamina
            if not self.is_dashing:
                self.has_dash = True
            self.hard_landing = pre_land_vy > HARD_LAND_SPEED
            self.squash_x = self.squash_y = 1.0
            self.land_timer = LAND_DURATION if self.hard_landing else SOFT_LAND_DURATION
            events["land"] = max(1.0, pre_land_vy)
            for side in (-1, 1):
                for i in range(4 if self.hard_landing else 2):
                    particles.append(Particle(
                        self.x + self.w / 2 + side * 6, self.y + self.h - 1,
                        side * (28 + i * 15), -14 - i * 8, .14 + i * .03, .24,
                        COL_CAT_WHITE, size=1 + (i % 2), gravity=140.0,
                    ))

        self.crouching = bool(
            self.on_ground
            and inp.move_y > 0
            and not self.is_dashing
            and not self.is_biting
            and not self.climbing
        )
        if (
            self.on_ground
            and abs(self.vx) <= 12.0
            and not self.is_dashing
            and not self.is_biting
            and not self.climbing
            and self.land_timer <= 0.0
            and not self.crouching
        ):
            self.idle_time += dt
        else:
            self.idle_time = 0.0

        return events

    def _move_x(self, amount: float, solids: list[pygame.Rect]) -> None:
        self.x += amount
        r = self.rect
        for s in solids:
            if r.colliderect(s):
                # Toe/ledge corner nudge: step smoothly onto ledge if clipping only bottom 1-3px while falling/running
                if not self.climbing and self.vy >= -20.0:
                    for nudge in (-1, -2, -3):
                        test_r = r.move(0, nudge)
                        if not any(test_r.colliderect(sol) for sol in solids):
                            self.y += nudge
                            return
                # Vertical corner nudge when dashing horizontally near platform edge
                if self.is_dashing:
                    for nudge in (1, -1, 2, -2, 3, -3, 4, -4):
                        test_r = r.move(0, nudge)
                        if not any(test_r.colliderect(sol) for sol in solids):
                            self.y += nudge
                            return
                if amount > 0:
                    self.x = s.left - self.w
                elif amount < 0:
                    self.x = s.right
                self.vx = 0.0
                r = self.rect

    def _move_y(
        self,
        amount: float,
        solids: list[pygame.Rect],
        one_ways: list[pygame.Rect] | None = None,
    ) -> None:
        prev_bottom = self.rect.bottom
        self.y += amount
        r = self.rect
        for s in solids:
            if r.colliderect(s):
                # Horizontal corner correction when jumping up and barely clipping a ceiling corner
                if amount < 0:
                    for nudge in (1, -1, 2, -2, 3, -3, 4, -4):
                        test_r = r.move(nudge, 0)
                        if not any(test_r.colliderect(sol) for sol in solids):
                            self.x += nudge
                            return
                    self.y = s.bottom
                    self.vy = 0.0
                elif amount > 0:
                    self.y = s.top - self.h
                    self.vy = 0.0
                    self.on_ground = True
                r = self.rect
        if one_ways and amount >= 0.0 and self.drop_through_timer <= 0.0:
            for ow in one_ways:
                if prev_bottom <= ow.top + 3 and r.colliderect(ow):
                    self.y = ow.top - self.h
                    self.vy = 0.0
                    self.on_ground = True
                    r = self.rect
        if self.y < 2.0:
            self.y = 2.0
            if self.vy < 0.0:
                self.vy = 0.0

    def _current_anim_state(self) -> str:
        if self.is_dashing:
            dx, dy = self.dash_dir
            if abs(dx) < 0.25 and dy < -0.5:
                return "dash_up"
            if abs(dx) < 0.25 and dy > 0.5:
                return "dash_down"
            if dy < -0.25:
                return "dash_diag_up"
            if dy > 0.25:
                return "dash_diag_down"
            return "dash"
        if self.is_slamming:
            return "slam"
        if self.is_biting:
            return "bite"
        if self.climbing:
            return "climb_move" if abs(self.vy) > 5.0 else "climb"
        if self.wall_dir != 0 and not self.on_ground and self.vy > 0:
            return "wall_slide"
        if not self.on_ground:
            if abs(self.vy) <= HALF_GRAVITY_APEX_THRESHOLD:
                return "jump_apex"
            return "jump" if self.vy < 0 else "fall"
        # Blend back into locomotion promptly when the player keeps running.
        if self.land_timer > (0.07 if abs(self.vx) > 12 else 0.0):
            return "land"
        if self.crouching:
            return "prowl" if abs(self.vx) > 12.0 else "crouch"
        if abs(self.vx) > 86.0:
            return "run"
        if abs(self.vx) > 12.0:
            return "walk"
        if self.idle_time >= 1.45:
            return "sit"
        if self.idle_time >= 1.10:
            return "sit_trans"
        return "idle"

    def bounce(self, speed_y: float = BOUNCE_SPEED_Y, refill: bool = True) -> None:
        self.vy = speed_y
        self.dash_timer = 0.0
        self.dash_grace_timer = 0.0
        self.slam_timer = 0.0
        self.coyote_timer = 0.0
        self.bounce_launch_protect = True
        self.squash_x = 0.72
        self.squash_y = 1.35
        if refill:
            self.has_dash = True
            self.stamina = self.max_stamina

    def take_damage(self, amount: int = 1, knock_dir: int = 0) -> bool:
        if self.invuln_timer > 0.0 or self.dead:
            return False
        self.health -= amount
        self.invuln_timer = INVULN_TIME
        self.dash_timer = 0.0
        self.dash_grace_timer = 0.0
        self.slam_timer = 0.0
        self.climbing = False
        self.vy = -145.0
        if knock_dir != 0:
            self.vx = knock_dir * 130.0
        if self.health <= 0:
            self.health = 0
            self.dead = True
        return True

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if self.dead:
            return
        blink = self.invuln_timer > 0.0 and int(self.invuln_timer * 18) % 2 == 0
        state = self._current_anim_state()
        anim_t = self.anim_time
        if state == "sit_trans":
            anim_t = max(0.0, self.idle_time - 1.10)
        elif state == "land":
            duration = LAND_DURATION if self.hard_landing else SOFT_LAND_DURATION
            anim_t = LAND_DURATION * (1.0 - self.land_timer / duration)
        elif state == "bite":
            anim_t = BITE_DURATION - self.bite_timer
            if self.bite_connected:
                # Freeze on the extended jaw for point-blank hits, never on the windup.
                anim_t = max(anim_t, BITE_DURATION * .25)
        draw_tuxedo_cat(
            surface,
            self.x - cam_x,
            self.y - cam_y,
            self.facing,
            self.has_dash,
            state,
            anim_t,
            squash_x=self.squash_x,
            squash_y=self.squash_y,
            stamina_low=self.stamina < self.max_stamina * 0.3,
            invuln_blink=blink,
            skin=self.skin,
            rim_light=True,
            hard_landing=self.hard_landing,
        )
        # Small Celeste-style stamina indicator bar when climbing or stamina < max
        if self.stamina < self.max_stamina - 1.0:
            bx = int(round(self.x - cam_x))
            by = int(round(self.y - cam_y - 9))
            pct = max(0.0, self.stamina / self.max_stamina)
            pygame.draw.rect(surface, (20, 22, 34), (bx, by, 12, 2))
            col = (255, 80, 90) if pct < 0.28 else (110, 240, 140)
            pygame.draw.rect(surface, col, (bx, by, max(1, int(round(12 * pct))), 2))
