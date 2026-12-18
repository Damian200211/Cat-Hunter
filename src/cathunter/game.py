"""Main game loop, camera, rendering, combat, and UI for CatHunter."""

from __future__ import annotations

import math
import random
import pygame

from cathunter.constants import (
    BIOME_STYLES,
    BOUNCE_SPEED_Y,
    COL_BG_BOTTOM,
    COL_BG_TOP,
    COL_CAT_WHITE,
    COL_DASH_EMPTY,
    COL_DASH_READY,
    COL_GOLD,
    COL_MOON,
    COL_PARALLAX_FAR,
    COL_PARALLAX_MID,
    COL_RAT_MUTANT,
    COL_RAT_PLASMA,
    COL_RAT_SPINE,
    COL_SPIKE,
    COL_SPIKE_TIP,
    COL_TILE_DARK,
    COL_TILE_LIGHT,
    COL_TILE_MID,
    COL_TOXIC_BRIGHT,
    COL_TOXIC_DARK,
    COL_UI_BG,
    COL_UI_TEXT,
    DASH_KILL_BOUNCE_Y,
    FPS,
    TILE_SIZE,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from cathunter.entities import (
    DashAfterimage,
    InputState,
    Particle,
    Player,
    Projectile,
)
from cathunter.levels import LevelData, NUM_LEVELS, load_level
from cathunter.sound import SoundManager
from cathunter.sprites import draw_cat_bed, draw_cat_food_bowl, draw_tuxedo_cat


class FloatingText:
    def __init__(self, x: float, y: float, text: str, color: tuple[int, int, int]) -> None:
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.life = 1.05

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.y -= 18.0 * dt
        return self.life > 0.0


class Game:
    """Core CatHunter game controller."""

    def __init__(self, headless: bool = False) -> None:
        self.headless = headless
        if not pygame.get_init():
            pygame.init()

        if headless:
            self.screen = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        else:
            pygame.display.set_caption("CatHunter - Tuxedo Cat vs Mutated Rats")
            self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.RESIZABLE)

        self.canvas = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))
        self.clock = pygame.time.Clock()
        self.sound = SoundManager(enabled=not headless)

        self.font_sm = pygame.font.SysFont("monospace", 9, bold=True)
        self.font_md = pygame.font.SysFont("monospace", 13, bold=True)
        self.font_lg = pygame.font.SysFont("monospace", 22, bold=True)

        self.state = "TITLE"  # TITLE | PLAYING | PAUSED | LEVEL_TRANSITION | VICTORY
        self.level_index = 0
        self.level: LevelData = load_level(0)
        self.player = Player(*self.level.player_spawn)

        self.particles: list[Particle] = []
        self.afterimages: list[DashAfterimage] = []
        self.projectiles: list[Projectile] = []
        self.floating_texts: list[FloatingText] = []
        self.activated_checkpoints: set[int] = set()
        self.collected_fish_ids: set[str] = set()

        # Stats
        self.run_time = 0.0
        self.deaths = 0
        self.rats_hunted = 0

        # Camera & juice
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.shake_mag = 0.0
        self.hitstop_timer = 0.0
        self.respawn_timer = 0.0
        self.banner_timer = 2.2
        self.global_time = 0.0

        # Level transition animation state
        self.transition_timer = 0.0
        self.transition_duration = 1.30
        self.transition_swapped = False
        self.next_level_index = 0
        self.transition_next_name = ""
        self.transition_next_biome = ""

        # Edge-trigger input tracking
        self._prev_jump = False
        self._prev_dash = False

        # Ambient background spores & starfield
        self.spores = [
            [random.uniform(0, VIRTUAL_WIDTH), random.uniform(0, VIRTUAL_HEIGHT), random.uniform(8, 22)]
            for _ in range(28)
        ]
        rng = random.Random(42)
        self.stars = [
            (rng.randint(0, VIRTUAL_WIDTH - 1), rng.randint(0, VIRTUAL_HEIGHT - 1), rng.uniform(1.5, 5.0))
            for _ in range(65)
        ]
        self.clouds = [
            (rng.uniform(0, VIRTUAL_WIDTH), rng.uniform(28, 210), rng.randint(24, 48), rng.uniform(6, 16))
            for _ in range(12)
        ]

        self._snap_camera()

    def start_new_game(self) -> None:
        self.level_index = 0
        self.run_time = 0.0
        self.deaths = 0
        self.rats_hunted = 0
        self.collected_fish_ids.clear()
        self._prev_jump = True
        self._prev_dash = True
        self.load_stage(0)
        self.state = "PLAYING"

    def load_stage(self, index: int) -> None:
        self.level_index = index
        self.level = load_level(index)
        for col in self.level.collectibles:
            if col.id in self.collected_fish_ids:
                col.collected = True
        self.player = Player(*self.level.player_spawn)
        self.activated_checkpoints.clear()
        self.particles.clear()
        self.afterimages.clear()
        self.projectiles.clear()
        self.floating_texts.clear()
        self.respawn_timer = 0.0
        self.hitstop_timer = 0.0
        self.banner_timer = 2.2
        self._snap_camera()

    def restart_current_stage(self) -> None:
        self.load_stage(self.level_index)
        self.deaths += 1

    def _snap_camera(self) -> None:
        tx = self.player.x + self.player.w / 2 - VIRTUAL_WIDTH / 2
        ty = self.player.y + self.player.h / 2 - VIRTUAL_HEIGHT / 2
        self.cam_x = max(0.0, min(max(0, self.level.width - VIRTUAL_WIDTH), tx))
        self.cam_y = max(0.0, min(max(0, self.level.height - VIRTUAL_HEIGHT), ty))

    def _gather_input(self) -> InputState:
        keys = pygame.key.get_pressed()
        move_x = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1

        move_y = 0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            move_y -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            move_y += 1

        jump_held = bool(keys[pygame.K_SPACE] or keys[pygame.K_z] or keys[pygame.K_c])
        dash_held = bool(keys[pygame.K_x] or keys[pygame.K_j] or keys[pygame.K_RETURN])
        grab_held = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT] or keys[pygame.K_k])

        jump_pressed = jump_held and not self._prev_jump
        dash_pressed = dash_held and not self._prev_dash
        self._prev_jump = jump_held
        self._prev_dash = dash_held

        return InputState(
            move_x=move_x,
            move_y=move_y,
            jump_held=jump_held,
            jump_pressed=jump_pressed,
            dash_pressed=dash_pressed,
            grab_held=grab_held,
        )

    def _active_solids(self) -> list[pygame.Rect]:
        solids = list(self.level.solid_rects)
        for cb in self.level.crumble_blocks:
            if cb.solid:
                solids.append(cb.rect)
        for mp in self.level.moving_platforms:
            solids.append(mp.rect)
        return solids

    def _spawn_burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 12) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(35, 130)
            self.particles.append(
                Particle(
                    x,
                    y,
                    math.cos(ang) * spd,
                    math.sin(ang) * spd - 25,
                    random.uniform(0.25, 0.50),
                    0.50,
                    color,
                    size=random.choice([2, 2, 3]),
                    gravity=220.0,
                )
            )

    def _damage_player(self, knock_dir: int = 0, hazard_reset: bool = False) -> None:
        if not self.player.take_damage(1, knock_dir=knock_dir):
            return
        self.sound.play("hurt")
        self.shake_mag = 5.5
        self.hitstop_timer = 0.06
        self._spawn_burst(
            self.player.x + self.player.w / 2,
            self.player.y + self.player.h / 2,
            (255, 95, 115),
            14,
        )
        if self.player.dead:
            self.deaths += 1
            self.respawn_timer = 0.45
            for col in self.level.collectibles:
                if col.following and not col.collected:
                    col.reset_to_home()
        elif hazard_reset:
            self.player.reset_at_spawn(full_heal=False)
            self._snap_camera()

    def _handle_rat_defeat(self, rat) -> None:
        self.rats_hunted += 1
        self.sound.play("rat_hit")
        self.hitstop_timer = 0.045
        self.shake_mag = max(self.shake_mag, 4.0)
        self._spawn_burst(rat.x + rat.w / 2, rat.y + rat.h / 2, COL_RAT_MUTANT, 14)
        self._spawn_burst(rat.x + rat.w / 2, rat.y + rat.h / 2, COL_RAT_SPINE, 6)
        if rat.kind == "rat_king":
            self.floating_texts.append(FloatingText(rat.x, rat.y - 8, "RAT KING SLAIN!", COL_GOLD))
            self.sound.play("win")
        elif rat.kind == "rat_overlord":
            self.floating_texts.append(FloatingText(rat.x - 10, rat.y - 10, "OVERLORD SLAIN!", COL_GOLD))
            self.sound.play("win")

    def _begin_level_transition(self, next_index: int) -> None:
        next_lvl = load_level(next_index)
        self.next_level_index = next_index
        self.transition_next_name = next_lvl.name
        self.transition_next_biome = BIOME_STYLES[next_lvl.biome]["label"]
        self.transition_timer = 0.0
        self.transition_swapped = False
        self.state = "LEVEL_TRANSITION"
        # Celebratory upward portal particles
        px = self.player.x + self.player.w / 2
        py = self.player.y + self.player.h / 2
        for _ in range(24):
            self.particles.append(
                Particle(
                    px + random.uniform(-8, 8),
                    py + random.uniform(-6, 6),
                    random.uniform(-55, 55),
                    random.uniform(-190, -70),
                    random.uniform(0.45, 0.85),
                    0.85,
                    random.choice([COL_DASH_READY, COL_GOLD, COL_CAT_WHITE]),
                    size=2,
                    gravity=-40.0,
                )
            )

    def _finish_level_transition(self) -> None:
        if not self.transition_swapped:
            self.load_stage(self.next_level_index)
            self.transition_swapped = True
        self._prev_jump = True
        self._prev_dash = True
        self.state = "PLAYING"

    def step(self, dt: float, inp: InputState) -> None:
        """Advance one simulation tick (used both by main loop and unit tests)."""
        self.global_time += dt
        for sp in self.spores:
            sp[1] -= sp[2] * dt
            if sp[1] < 0:
                sp[1] = VIRTUAL_HEIGHT
                sp[0] = random.uniform(0, VIRTUAL_WIDTH)

        if self.state == "LEVEL_TRANSITION":
            self.transition_timer += dt
            self.particles = [p for p in self.particles if p.update(dt)]
            self.afterimages = [a for a in self.afterimages if a.update(dt)]
            self.floating_texts = [t for t in self.floating_texts if t.update(dt)]
            if not self.transition_swapped and self.transition_timer >= self.transition_duration * 0.5:
                self.load_stage(self.next_level_index)
                self.transition_swapped = True
            if self.transition_timer >= self.transition_duration:
                self._finish_level_transition()
            return

        if self.state != "PLAYING":
            return

        self.run_time += dt
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)

        if self.shake_mag > 0.0:
            self.shake_mag = max(0.0, self.shake_mag - dt * 24.0)

        # Update particles & afterimages even during hitstop for snappy feel
        self.particles = [p for p in self.particles if p.update(dt)]
        self.afterimages = [a for a in self.afterimages if a.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            return

        if self.respawn_timer > 0.0:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0.0:
                self.player.reset_at_spawn(full_heal=True)
                self.projectiles.clear()
                self._snap_camera()
            return

        # Update moving platforms and carry cat if riding or clinging
        pr_before = self.player.rect
        for mp in self.level.moving_platforms:
            mp.update(dt)
            riding = pygame.Rect(pr_before.left, pr_before.bottom, pr_before.width, 2).colliderect(mp.rect)
            if riding and self.player.vy >= 0.0:
                self.player.x += mp.dx
                self.player.y += mp.dy

        # Update crumble blocks and trigger when stood on
        pr = self.player.rect
        foot_probe = pygame.Rect(pr.left + 1, pr.bottom, pr.width - 2, 2)
        side_probe = pygame.Rect(pr.left - 2, pr.top + 2, pr.width + 4, pr.height - 4)
        for cb in self.level.crumble_blocks:
            if cb.solid and (foot_probe.colliderect(cb.rect) or (self.player.climbing and side_probe.colliderect(cb.rect))):
                cb.trigger()
            cb.update(dt)

        solids = self._active_solids()
        events = self.player.update(dt, inp, solids, self.particles, self.afterimages)
        if events.get("jump"):
            self.sound.play("jump")
        if events.get("walljump"):
            self.sound.play("walljump")
        if events.get("dash"):
            self.sound.play("dash")
        if "hitstop" in events:
            self.hitstop_timer = float(events["hitstop"])
        if "shake" in events:
            self.shake_mag = max(self.shake_mag, float(events["shake"]))

        # Dash Crystals
        pr = self.player.rect
        for crys in self.level.crystals:
            crys.update(dt)
            if crys.active and pr.colliderect(crys.rect):
                crys.collect()
                self.player.refill_dash()
                self.sound.play("crystal")
                self._spawn_burst(crys.x, crys.y, COL_DASH_READY, 8)

        # Cat Food Bowl Checkpoints
        for i, cp in enumerate(self.level.checkpoints):
            if i not in self.activated_checkpoints and pr.colliderect(cp):
                self.activated_checkpoints.add(i)
                self.player.spawn_x = float(cp.x + 2)
                self.player.spawn_y = float(cp.bottom - self.player.h)
                self.sound.play("checkpoint")
                self._spawn_burst(cp.centerx, cp.y + 4, COL_GOLD, 8)
                self.floating_texts.append(FloatingText(cp.x - 18, cp.y - 10, "SNACK SAVED!", COL_GOLD))

        # Golden Fish Collectibles (follow until safe solid ground)
        on_crumble = any(foot_probe.colliderect(cb.rect) for cb in self.level.crumble_blocks)
        for idx, col in enumerate(self.level.collectibles):
            target_x = self.player.x + self.player.w / 2 - self.player.facing * (14 + idx * 10)
            target_y = self.player.y - 4
            col.update(dt, target_x, target_y)
            if not col.collected:
                if not col.following and pr.colliderect(col.rect):
                    col.following = True
                    self.sound.play("crystal")
                elif col.following and self.player.on_ground and not on_crumble:
                    col.collected = True
                    col.following = False
                    self.collected_fish_ids.add(col.id)
                    self.sound.play("fish")
                    self._spawn_burst(col.x, col.y, COL_GOLD, 14)
                    self.floating_texts.append(FloatingText(col.x - 16, col.y - 10, "+1 FISH TREAT!", COL_GOLD))

        # Rats & Projectiles
        for rat in self.level.rats:
            rat.update(dt, solids, pr, self.projectiles, on_spit=lambda: self.sound.play("spit"))
            if not rat.alive:
                continue
            rr = rat.rect
            if pr.colliderect(rr):
                stomping = self.player.vy > 10.0 and pr.bottom <= rr.top + 8
                if self.player.is_dashing:
                    killed = rat.take_damage(1)
                    self.player.bounce(DASH_KILL_BOUNCE_Y, refill=True)
                    if killed:
                        self._handle_rat_defeat(rat)
                    else:
                        self.sound.play("rat_hit")
                        self.hitstop_timer = 0.04
                        self.shake_mag = max(self.shake_mag, 3.5)
                        self._spawn_burst(rr.centerx, rr.centery, COL_RAT_SPINE, 8)
                elif stomping and not rat.spiked_top:
                    killed = rat.take_damage(1)
                    self.player.bounce(BOUNCE_SPEED_Y, refill=True)
                    if killed:
                        self._handle_rat_defeat(rat)
                else:
                    knock = -1 if pr.centerx < rr.centerx else 1
                    self._damage_player(knock_dir=knock, hazard_reset=False)

        # Update projectiles
        next_proj: list[Projectile] = []
        for proj in self.projectiles:
            if not proj.update(dt):
                continue
            prect = proj.rect
            if any(prect.colliderect(s) for s in solids):
                self._spawn_burst(proj.x, proj.y, COL_RAT_MUTANT, 4)
                continue
            if prect.colliderect(pr):
                if self.player.is_dashing:
                    # Dash slashes right through acid spit!
                    self._spawn_burst(proj.x, proj.y, COL_DASH_READY, 5)
                    continue
                knock = -1 if pr.centerx < proj.x else 1
                self._damage_player(knock_dir=knock, hazard_reset=False)
                continue
            next_proj.append(proj)
        self.projectiles = next_proj

        # Spikes & Toxic Acid
        for spk in self.level.spikes:
            if pr.colliderect(spk):
                self._damage_player(hazard_reset=True)
                break
        if not self.player.dead:
            for ac in self.level.acid_rects:
                if pr.colliderect(ac):
                    self._damage_player(hazard_reset=True)
                    break

        # Exit Portal
        boss_alive = self.level.requires_boss_clear and any(
            r.alive and r.kind in ("rat_king", "rat_overlord") for r in self.level.rats
        )
        if self.level.exit_rect and not boss_alive and pr.colliderect(self.level.exit_rect):
            self.sound.play("win")
            if self.level_index + 1 < NUM_LEVELS:
                self._begin_level_transition(self.level_index + 1)
            else:
                self.state = "VICTORY"

        # Smooth side-scrolling camera with directional lookahead
        look_x = self.player.facing * 36.0
        target_cx = self.player.x + self.player.w / 2 + look_x - VIRTUAL_WIDTH / 2
        target_cy = self.player.y + self.player.h / 2 - VIRTUAL_HEIGHT / 2
        max_cx = max(0.0, float(self.level.width - VIRTUAL_WIDTH))
        max_cy = max(0.0, float(self.level.height - VIRTUAL_HEIGHT))
        target_cx = max(0.0, min(max_cx, target_cx))
        target_cy = max(0.0, min(max_cy, target_cy))
        self.cam_x += (target_cx - self.cam_x) * min(1.0, dt * 7.5)
        self.cam_y += (target_cy - self.cam_y) * min(1.0, dt * 7.5)

    def _draw_background(self, cam_x: float, cam_y: float) -> None:
        biome = self.level.biome if self.state != "TITLE" else "city"
        alt = self.level.altitude if self.state != "TITLE" else 0.35
        style = BIOME_STYLES[biome]
        bg_top = style["bg_top"]
        bg_bot = style["bg_bottom"]

        # Blend sky top slightly darker on upper clouds (Levels 13-14) to preview space above!
        if biome == "clouds" and alt > 0.75:
            blend = (alt - 0.75) / 0.25
            bg_top = (
                int(bg_top[0] * (1 - 0.65 * blend)),
                int(bg_top[1] * (1 - 0.65 * blend)),
                int(bg_top[2] * (1 - 0.45 * blend)),
            )

        for band in range(6):
            t = band / 5.0
            r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
            g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
            b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
            bh = VIRTUAL_HEIGHT // 6 + 1
            pygame.draw.rect(self.canvas, (r, g, b), (0, band * (VIRTUAL_HEIGHT // 6), VIRTUAL_WIDTH, bh))

        # Stars appear in towers, upper clouds, and outer space
        if biome in ("tower", "space") or (biome == "clouds" and alt > 0.75):
            star_limit = VIRTUAL_HEIGHT if biome == "space" else int(VIRTUAL_HEIGHT * 0.45)
            for sx, sy, spd in self.stars:
                if sy < star_limit:
                    twinkle = math.sin(self.global_time * spd + sx)
                    if twinkle > -0.2:
                        px = int((sx - cam_x * 0.04) % VIRTUAL_WIDTH)
                        bright = 245 if twinkle > 0.6 else 165
                        self.canvas.set_at((px, sy), (bright, bright, 255))

        if biome == "sewer":
            # Far underground brick pillars + dripping green sewer pipes
            for i in range(-1, 10):
                px = int((i * 80 - cam_x * 0.2) % (VIRTUAL_WIDTH + 80)) - 40
                h = 85 + (i * 37) % 65
                pygame.draw.rect(self.canvas, style["parallax_far"], (px, VIRTUAL_HEIGHT - h, 46, h))
                pygame.draw.rect(self.canvas, (30, 56, 46), (px + 10, VIRTUAL_HEIGHT - h + 10, 6, 12))
            pipe_y = int(68 - cam_y * 0.35)
            pygame.draw.rect(self.canvas, style["parallax_mid"], (0, pipe_y, VIRTUAL_WIDTH, 8))
            pygame.draw.rect(self.canvas, (45, 95, 70), (0, pipe_y + 2, VIRTUAL_WIDTH, 2))
        elif biome in ("city", "tower"):
            # Moon rises slightly higher per level
            mx = int(390 - cam_x * 0.05)
            my = int(70 - alt * 38 - cam_y * 0.05)
            pygame.draw.circle(self.canvas, COL_MOON, (mx, my), 15)
            pygame.draw.circle(self.canvas, bg_top, (mx - 6, my - 3), 12)
            # Distant skyline / steel towers
            for i in range(-1, 12):
                px = int((i * 58 - cam_x * 0.18) % (VIRTUAL_WIDTH + 70)) - 35
                h = 65 + (i * 41) % 90
                w = 34 if biome == "city" else 22
                pygame.draw.rect(self.canvas, style["parallax_far"], (px, VIRTUAL_HEIGHT - h, w, h))
                if biome == "city":
                    for wy in range(VIRTUAL_HEIGHT - h + 8, VIRTUAL_HEIGHT - 16, 12):
                        if (i + wy) % 3 != 0:
                            pygame.draw.rect(self.canvas, (235, 200, 95), (px + 6, wy, 4, 5))
                            pygame.draw.rect(self.canvas, (110, 215, 245), (px + 18, wy, 4, 5))
                else:
                    pygame.draw.line(self.canvas, style["parallax_mid"], (px, VIRTUAL_HEIGHT - h), (px + w, VIRTUAL_HEIGHT), 1)
                    pygame.draw.line(self.canvas, style["parallax_mid"], (px + w, VIRTUAL_HEIGHT - h), (px, VIRTUAL_HEIGHT), 1)
        elif biome == "clouds":
            # Sun / bright horizon + layered drifting cloud banks
            sx = int(385 - cam_x * 0.04)
            sy = int(68 - (alt - 0.65) * 40)
            pygame.draw.circle(self.canvas, (255, 242, 185), (sx, sy), 18)
            for cx0, cy0, cw, spd in self.clouds:
                px = int((cx0 - cam_x * 0.15 - self.global_time * spd) % (VIRTUAL_WIDTH + 90)) - 45
                py = int(cy0 - cam_y * 0.12)
                pygame.draw.ellipse(self.canvas, style["parallax_far"], (px, py, cw, 16))
                pygame.draw.ellipse(self.canvas, style["parallax_mid"], (px + 6, py - 5, cw - 10, 14))
        elif biome == "space":
            # Ringed alien planet + Earth curvature far below
            px = int(370 - cam_x * 0.04)
            py = 56
            pygame.draw.circle(self.canvas, (145, 92, 195), (px, py), 16)
            pygame.draw.ellipse(self.canvas, (120, 225, 255), (px - 26, py - 4, 52, 9), 2)
            # Distant curved Earth horizon below
            pygame.draw.circle(self.canvas, (34, 96, 178), (VIRTUAL_WIDTH // 2, VIRTUAL_HEIGHT + 210), 255)
            pygame.draw.circle(self.canvas, (76, 175, 118), (VIRTUAL_WIDTH // 2 - 40, VIRTUAL_HEIGHT + 215), 240, 6)

        # Ambient floating spores / dust / starlight
        spore_col = style["spore"]
        for sx, sy, _ in self.spores:
            self.canvas.set_at((int(sx) % VIRTUAL_WIDTH, int(sy) % VIRTUAL_HEIGHT), spore_col)

    def _draw_level_tiles(self, cam_x: float, cam_y: float) -> None:
        style = BIOME_STYLES[self.level.biome]
        t_dark = style["tile_dark"]
        t_mid = style["tile_mid"]
        t_light = style["tile_light"]

        for gx, gy, ch in self.level.tiles:
            sx = int(round(gx * TILE_SIZE - cam_x))
            sy = int(round(gy * TILE_SIZE - cam_y))
            if sx < -TILE_SIZE or sx > VIRTUAL_WIDTH or sy < -TILE_SIZE or sy > VIRTUAL_HEIGHT:
                continue
            if ch == "#":
                pygame.draw.rect(self.canvas, t_dark, (sx, sy, TILE_SIZE, TILE_SIZE))
                pygame.draw.rect(self.canvas, t_mid, (sx + 1, sy + 1, TILE_SIZE - 2, TILE_SIZE - 3))
                pygame.draw.line(self.canvas, t_light, (sx + 1, sy + 1), (sx + TILE_SIZE - 2, sy + 1))
                pygame.draw.line(self.canvas, t_dark, (sx, sy + 8), (sx + TILE_SIZE, sy + 8))
                pygame.draw.line(self.canvas, t_dark, (sx + 8, sy), (sx + 8, sy + 8))
            elif ch == "^":
                tip_col = COL_RAT_PLASMA if self.level.biome == "space" else COL_SPIKE_TIP
                for offset in (1, 6, 11):
                    pygame.draw.polygon(
                        self.canvas,
                        COL_SPIKE,
                        [(sx + offset, sy + TILE_SIZE), (sx + offset + 2, sy + 7), (sx + offset + 4, sy + TILE_SIZE)],
                    )
                    self.canvas.set_at((sx + offset + 2, sy + 7), tip_col)
            elif ch == "~":
                wave = int(round(math.sin(self.global_time * 4.5 + gx * 0.9) * 1.5))
                if self.level.biome == "space":
                    pool_dark, pool_bright = (85, 22, 96), COL_RAT_PLASMA
                elif self.level.biome == "clouds":
                    pool_dark, pool_bright = (62, 112, 165), (255, 234, 110)
                else:
                    pool_dark, pool_bright = COL_TOXIC_DARK, COL_TOXIC_BRIGHT
                pygame.draw.rect(self.canvas, pool_dark, (sx, sy + 5, TILE_SIZE, TILE_SIZE - 5))
                pygame.draw.rect(self.canvas, pool_bright, (sx, sy + 5 + wave, TILE_SIZE, 2))

        # Hints in world space
        for hx, hy, text in self.level.hints:
            sx = int(round(hx - cam_x))
            sy = int(round(hy - cam_y))
            if -260 < sx < VIRTUAL_WIDTH + 40:
                surf = self.font_sm.render(text, True, (220, 235, 255))
                bg = pygame.Surface((surf.get_width() + 6, surf.get_height() + 4), pygame.SRCALPHA)
                bg.fill((10, 12, 22, 175))
                self.canvas.blit(bg, (sx - 3, sy - 2))
                self.canvas.blit(surf, (sx, sy))

        # Cat Food Bowl Checkpoints
        for i, cp in enumerate(self.level.checkpoints):
            sx = cp.x - cam_x
            sy = cp.y - cam_y
            active = i in self.activated_checkpoints
            draw_cat_food_bowl(self.canvas, sx, sy, active, self.global_time)

        # Exit Portal
        if self.level.exit_rect:
            ex = int(round(self.level.exit_rect.centerx - cam_x))
            ey = int(round(self.level.exit_rect.centery - cam_y))
            boss_locked = self.level.requires_boss_clear and any(
                r.alive and r.kind in ("rat_king", "rat_overlord") for r in self.level.rats
            )
            if boss_locked:
                pygame.draw.ellipse(self.canvas, (130, 45, 70), (ex - 7, ey - 10, 14, 20), 2)
                pygame.draw.line(self.canvas, (235, 75, 100), (ex - 5, ey - 6), (ex + 5, ey + 6), 2)
            else:
                pulse = int(math.sin(self.global_time * 6.0) * 2)
                pygame.draw.ellipse(self.canvas, (55, 225, 195), (ex - 7 - pulse // 2, ey - 10, 14 + pulse, 20))
                pygame.draw.ellipse(self.canvas, (220, 255, 250), (ex - 4, ey - 6, 8, 12))

    def _draw_hud(self) -> None:
        # Top bar translucent backdrop
        hud_bg = pygame.Surface((VIRTUAL_WIDTH, 20), pygame.SRCALPHA)
        hud_bg.fill((*COL_UI_BG, 185))
        self.canvas.blit(hud_bg, (0, 0))

        # Hearts (cat-ear hearts)
        for i in range(3):
            hx = 8 + i * 13
            hy = 6
            col = (245, 75, 105) if i < self.player.health else (58, 60, 78)
            pygame.draw.rect(self.canvas, col, (hx, hy + 2, 9, 6))
            pygame.draw.rect(self.canvas, col, (hx + 1, hy + 8, 7, 2))
            pygame.draw.rect(self.canvas, col, (hx + 3, hy + 10, 3, 1))
            pygame.draw.polygon(self.canvas, col, [(hx, hy + 2), (hx + 2, hy - 1), (hx + 4, hy + 2)])
            pygame.draw.polygon(self.canvas, col, [(hx + 5, hy + 2), (hx + 7, hy - 1), (hx + 9, hy + 2)])

        # Dash Indicator pill
        dash_col = COL_DASH_READY if self.player.has_dash else COL_DASH_EMPTY
        pygame.draw.rect(self.canvas, dash_col, (52, 6, 8, 8))
        dash_lbl = self.font_sm.render("DASH", True, dash_col)
        self.canvas.blit(dash_lbl, (63, 5))

        # Stage name
        stage_lbl = self.font_sm.render(self.level.name, True, (195, 210, 235))
        self.canvas.blit(stage_lbl, (104, 5))

        # Right-side stats: Fish, Rats, Time
        mins = int(self.run_time // 60)
        secs = self.run_time % 60
        stats_str = f"FISH:{len(self.collected_fish_ids)}/{NUM_LEVELS}  RATS:{self.rats_hunted}  {mins:02d}:{secs:04.1f}"
        stats_surf = self.font_sm.render(stats_str, True, COL_UI_TEXT)
        self.canvas.blit(stats_surf, (VIRTUAL_WIDTH - stats_surf.get_width() - 8, 5))

        # Stage intro banner
        if self.banner_timer > 0.0 and self.state == "PLAYING":
            alpha = min(230, int(255 * min(1.0, self.banner_timer * 1.4)))
            banner = pygame.Surface((310, 36), pygame.SRCALPHA)
            banner.fill((12, 14, 24, alpha))
            pygame.draw.rect(banner, (*COL_DASH_READY, alpha), (0, 0, 310, 36), 1)
            t1 = self.font_md.render(self.level.name, True, COL_UI_TEXT)
            t2 = self.font_sm.render(self.level.subtitle, True, (180, 215, 235))
            banner.blit(t1, ((310 - t1.get_width()) // 2, 4))
            banner.blit(t2, ((310 - t2.get_width()) // 2, 21))
            self.canvas.blit(banner, ((VIRTUAL_WIDTH - 310) // 2, 28))

    def _draw_level_transition(self) -> None:
        progress = min(1.0, self.transition_timer / max(0.01, self.transition_duration))
        # Vertical upward-climb wipe curtain
        if progress < 0.5:
            t = progress / 0.5
            # Smooth ease-in-out vertical curtain dropping down (camera rising!)
            ease = 0.5 - 0.5 * math.cos(math.pi * t)
            curtain_h = int(round(VIRTUAL_HEIGHT * ease))
            pygame.draw.rect(self.canvas, (10, 12, 24), (0, 0, VIRTUAL_WIDTH, curtain_h))
            pygame.draw.line(self.canvas, COL_DASH_READY, (0, curtain_h), (VIRTUAL_WIDTH, curtain_h), 2)
        else:
            t = (progress - 0.5) / 0.5
            ease = 0.5 - 0.5 * math.cos(math.pi * t)
            curtain_y = int(round(VIRTUAL_HEIGHT * ease))
            pygame.draw.rect(self.canvas, (10, 12, 24), (0, curtain_y, VIRTUAL_WIDTH, VIRTUAL_HEIGHT - curtain_y))
            pygame.draw.line(self.canvas, COL_DASH_READY, (0, curtain_y), (VIRTUAL_WIDTH, curtain_y), 2)

        # Centered climbing card while curtain is mostly closed (0.18 -> 0.85)
        if 0.14 <= progress <= 0.88:
            card = pygame.Surface((310, 68), pygame.SRCALPHA)
            card.fill((14, 18, 34, 235))
            pygame.draw.rect(card, COL_GOLD, (0, 0, 310, 68), 1)

            climb_lbl = self.font_sm.render(
                f"CLIMBING HIGHER...  STAGE {self.next_level_index + 1} / {NUM_LEVELS}",
                True,
                COL_DASH_READY,
            )
            biome_lbl = self.font_sm.render(self.transition_next_biome, True, COL_GOLD)
            name_lbl = self.font_md.render(self.transition_next_name, True, COL_UI_TEXT)
            card.blit(climb_lbl, ((310 - climb_lbl.get_width()) // 2, 8))
            card.blit(biome_lbl, ((310 - biome_lbl.get_width()) // 2, 24))
            card.blit(name_lbl, ((310 - name_lbl.get_width()) // 2, 41))
            self.canvas.blit(card, ((VIRTUAL_WIDTH - 310) // 2, (VIRTUAL_HEIGHT - 68) // 2))

    def _draw_text_pop(
        self,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        cx: int,
        y: int,
        shadow_offset: int = 2,
    ) -> None:
        """Render centered text with a crisp dark outline/drop shadow so it pops."""
        shadow = font.render(text, True, (6, 8, 16))
        main = font.render(text, True, color)
        x = cx - main.get_width() // 2
        for ox, oy in ((shadow_offset, shadow_offset), (-1, 0), (1, 0), (0, -1), (0, 1)):
            self.canvas.blit(shadow, (x + ox, y + oy))
        self.canvas.blit(main, (x, y))

    def _draw_title(self) -> None:
        self._draw_background(self.global_time * 18.0, 0.0)
        cx = VIRTUAL_WIDTH // 2

        # Popping main title & subtitle
        self._draw_text_pop("CAT HUNTER", self.font_lg, COL_GOLD, cx, 22, shadow_offset=2)
        self._draw_text_pop("The Journey to the Top", self.font_md, COL_DASH_READY, cx, 49, shadow_offset=2)

        # Cozy rooftop platform + plush cat bed showcase
        ledge_x, ledge_y, ledge_w = 136, 126, 208
        pygame.draw.rect(self.canvas, COL_TILE_DARK, (ledge_x, ledge_y, ledge_w, 12))
        pygame.draw.rect(self.canvas, COL_TILE_MID, (ledge_x + 1, ledge_y + 1, ledge_w - 2, 9))
        pygame.draw.line(self.canvas, COL_TILE_LIGHT, (ledge_x + 1, ledge_y + 1), (ledge_x + ledge_w - 2, ledge_y + 1))

        bed_x = 294
        bed_y = ledge_y - 9
        draw_cat_bed(self.canvas, bed_x, bed_y)

        # Seamless 14-second cat idle animation: stroll around -> curl up in cat bed -> wake & stroll
        cycle = self.global_time % 14.0
        cat_y = float(ledge_y - 14)
        if cycle < 2.0:
            t = cycle / 2.0
            cat_x = 302.0 + (214.0 - 302.0) * t
            cat_facing, cat_state = -1, "run"
        elif cycle < 3.0:
            cat_x, cat_facing, cat_state = 214.0, -1, "idle"
        elif cycle < 4.6:
            t = (cycle - 3.0) / 1.6
            cat_x = 214.0 + (154.0 - 214.0) * t
            cat_facing, cat_state = -1, "run"
        elif cycle < 5.4:
            cat_x, cat_facing, cat_state = 154.0, 1, "idle"
        elif cycle < 8.6:
            t = (cycle - 5.4) / 3.2
            cat_x = 154.0 + (302.0 - 154.0) * t
            cat_facing, cat_state = 1, "run"
        elif cycle < 13.0:
            cat_x, cat_y, cat_facing, cat_state = 302.0, float(ledge_y - 13), -1, "sleep"
        else:
            cat_x, cat_facing, cat_state = 302.0, -1, "idle"

        draw_tuxedo_cat(self.canvas, cat_x, cat_y, cat_facing, True, cat_state, self.global_time)

        # Floating sleepy 'z' particles while curled up in the cat bed
        if cat_state == "sleep":
            sleep_elapsed = cycle - 8.6
            for i in range(2):
                zt = (sleep_elapsed + i * 0.9) % 1.8
                zx = int(round(cat_x + 4 + math.sin(zt * 3.0) * 3))
                zy = int(round(cat_y - 4 - zt * 11.0))
                z_surf = self.font_sm.render("z" if i == 0 else "Z", True, COL_DASH_READY)
                self.canvas.blit(z_surf, (zx, zy))

        # High-contrast translucent controls card
        panel_w, panel_h = 348, 66
        panel_x = (VIRTUAL_WIDTH - panel_w) // 2
        panel_y = 146
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((8, 10, 22, 215))
        pygame.draw.rect(panel, COL_DASH_READY, (0, 0, panel_w, panel_h), 1)
        self.canvas.blit(panel, (panel_x, panel_y))

        controls = [
            ("MOVE: Arrow Keys / WASD     JUMP: Space / Z / C", COL_UI_TEXT),
            ("8-DIR DASH: X / J / Enter   CLIMB WALL: Shift / K", COL_UI_TEXT),
            ("RESTART STAGE: R            PAUSE: Esc / P", (195, 215, 240)),
            ("Tip: Cat food bowls save checkpoints! Dash spiked rats!", COL_GOLD),
        ]
        for idx, (line, col) in enumerate(controls):
            self._draw_text_pop(line, self.font_sm, col, cx, panel_y + 7 + idx * 14, shadow_offset=1)

        # Bright start prompt pill
        blink_on = int(self.global_time * 3) % 2 == 0
        pill_w, pill_h = 266, 22
        pill_x = (VIRTUAL_WIDTH - pill_w) // 2
        pill_y = 224
        pill_bg = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
        pill_bg.fill((14, 18, 36, 230))
        pygame.draw.rect(pill_bg, COL_GOLD if blink_on else COL_DASH_READY, (0, 0, pill_w, pill_h), 2)
        self.canvas.blit(pill_bg, (pill_x, pill_y))
        prompt_col = COL_GOLD if blink_on else COL_UI_TEXT
        self._draw_text_pop("PRESS SPACE OR ENTER TO START", self.font_md, prompt_col, cx, pill_y + 4, shadow_offset=1)

    def _draw_overlay(self, heading: str, lines: list[tuple[str, tuple[int, int, int]]]) -> None:
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 10, 18, 195))
        self.canvas.blit(dim, (0, 0))
        h_surf = self.font_lg.render(heading, True, COL_GOLD)
        self.canvas.blit(h_surf, ((VIRTUAL_WIDTH - h_surf.get_width()) // 2, 54))
        for i, (txt, col) in enumerate(lines):
            surf = self.font_md.render(txt, True, col)
            self.canvas.blit(surf, ((VIRTUAL_WIDTH - surf.get_width()) // 2, 96 + i * 20))

    def render(self) -> None:
        if self.state == "TITLE":
            self._draw_title()
        else:
            shake_x = random.uniform(-self.shake_mag, self.shake_mag) if self.shake_mag > 0.2 else 0.0
            shake_y = random.uniform(-self.shake_mag, self.shake_mag) if self.shake_mag > 0.2 else 0.0
            cx = self.cam_x + shake_x
            cy = self.cam_y + shake_y

            self._draw_background(cx, cy)
            self._draw_level_tiles(cx, cy)

            for cb in self.level.crumble_blocks:
                cb.draw(self.canvas, cx, cy)
            for mp in self.level.moving_platforms:
                mp.draw(self.canvas, cx, cy)
            for crys in self.level.crystals:
                crys.draw(self.canvas, cx, cy)
            for col in self.level.collectibles:
                col.draw(self.canvas, cx, cy)
            for rat in self.level.rats:
                rat.draw(self.canvas, cx, cy)
            for proj in self.projectiles:
                proj.draw(self.canvas, cx, cy)
            for aft in self.afterimages:
                aft.draw(self.canvas, cx, cy)
            self.player.draw(self.canvas, cx, cy)
            for part in self.particles:
                part.draw(self.canvas, cx, cy)

            for ft in self.floating_texts:
                surf = self.font_sm.render(ft.text, True, ft.color)
                self.canvas.blit(surf, (int(round(ft.x - cx)), int(round(ft.y - cy))))

            self._draw_hud()

            if self.state == "LEVEL_TRANSITION":
                self._draw_level_transition()
            elif self.state == "PAUSED":
                self._draw_overlay(
                    "PAUSED",
                    [
                        ("ESC / P : Resume", COL_UI_TEXT),
                        ("R       : Restart Stage", COL_UI_TEXT),
                        ("M       : Mute / Unmute SFX", COL_UI_TEXT),
                        ("Q       : Quit to Title", COL_CAT_WHITE),
                    ],
                )
            elif self.state == "VICTORY":
                mins = int(self.run_time // 60)
                secs = self.run_time % 60
                fish_n = len(self.collected_fish_ids)
                rank = "S" if fish_n == NUM_LEVELS and self.deaths <= 5 else ("A" if fish_n >= 10 else "B")
                self._draw_overlay(
                    "SPACE OVERLORD DEFEATED!",
                    [
                        (f"Clear Time : {mins:02d}:{secs:04.1f}", COL_UI_TEXT),
                        (f"Rats Hunted: {self.rats_hunted}", COL_RAT_MUTANT),
                        (f"Fish Treats: {fish_n} / {NUM_LEVELS}", COL_GOLD),
                        (f"Deaths     : {self.deaths}   |   Hunter Rank: {rank}", COL_DASH_READY),
                        ("Press SPACE or ENTER to Play Again", COL_UI_TEXT),
                    ],
                )

        if not self.headless:
            scaled = pygame.transform.scale(self.canvas, self.screen.get_size())
            self.screen.blit(scaled, (0, 0))
            pygame.display.flip()

    def run(self) -> None:
        running = True
        while running:
            dt = min(0.033, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if self.state == "TITLE":
                        if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_z):
                            self.start_new_game()
                        elif event.key == pygame.K_ESCAPE:
                            running = False
                    elif self.state == "PLAYING":
                        if event.key in (pygame.K_ESCAPE, pygame.K_p):
                            self.state = "PAUSED"
                        elif event.key == pygame.K_r:
                            self.restart_current_stage()
                        elif event.key == pygame.K_m:
                            self.sound.muted = not self.sound.muted
                    elif self.state == "PAUSED":
                        if event.key in (pygame.K_ESCAPE, pygame.K_p):
                            self.state = "PLAYING"
                        elif event.key == pygame.K_r:
                            self.state = "PLAYING"
                            self.restart_current_stage()
                        elif event.key == pygame.K_m:
                            self.sound.muted = not self.sound.muted
                        elif event.key == pygame.K_q:
                            self.state = "TITLE"
                    elif self.state == "LEVEL_TRANSITION":
                        if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self._finish_level_transition()
                    elif self.state == "VICTORY":
                        if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self.start_new_game()
                        elif event.key == pygame.K_ESCAPE:
                            running = False

            inp = self._gather_input() if self.state == "PLAYING" else InputState()
            self.step(dt, inp)
            self.render()

        pygame.quit()


def main() -> None:
    game = Game(headless=False)
    game.run()
