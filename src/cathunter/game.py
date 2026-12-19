"""Main game controller, state machine, simulation loop, and menus for CatHunter."""

from __future__ import annotations

import asyncio
import math
from pathlib import Path
import random
import sys
import pygame

from cathunter.constants import (
    BITE_BOUNCE_Y,
    BOUNCE_SPEED_Y,
    CAT_SKINS,
    COL_CAT_PINK,
    COL_CAT_WHITE,
    COL_DASH_READY,
    COL_GOLD,
    COL_RAT_MUTANT,
    COL_RAT_PLASMA,
    COL_RAT_SPINE,
    COL_UI_TEXT,
    FPS,
    HARD_LAND_SPEED,
    MAX_HEALTH,
    SLAM_BOUNCE_Y,
    TILE_SIZE,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from cathunter import ending
from cathunter.narration import Narrator
from cathunter.entities import (
    DashAfterimage,
    InputState,
    Particle,
    Player,
    Projectile,
)
from cathunter.levels import LevelData, NUM_LEVELS, load_level
from cathunter.renderer import (
    draw_biome_background,
    draw_hud,
    draw_level_tiles,
    draw_level_transition,
    draw_overlay,
    draw_text_outlined,
    draw_text_pop,
    overlay_button_rect,
)
from cathunter.savegame import SaveData, SaveManager
from cathunter.settings import ACTION_LABELS, SettingsManager
from cathunter.sound import BOSS_THEME, BOSS_THEMES, FINAL_BOSS_THEME, SoundManager, TITLE_THEME
from cathunter.title import AMBER, CREAM, INK, draw_lookout, option_rect
from cathunter.touch import RECT_PAUSE, RECT_RESTART, TouchController


class FloatingText:
    """Short-lived world-space status popup (checkpoints, fish treats, boss kills)."""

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

    def __init__(
        self,
        headless: bool = False,
        settings_path: Path | None = None,
        save_path: Path | None = None,
    ) -> None:
        self.headless = headless
        if not pygame.get_init():
            pygame.init()

        if headless:
            self.screen = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        else:
            pygame.display.set_caption("CatHunter - Tuxedo Cat vs Mutated Rats")
            flags = 0 if sys.platform == "emscripten" else pygame.RESIZABLE
            self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), flags)

        self.canvas = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))
        self.clock = pygame.time.Clock()
        self.settings = SettingsManager(path=settings_path)
        self.save_manager = SaveManager(path=save_path)
        self.saved_run: SaveData | None = self.save_manager.load()
        self.sound = SoundManager(enabled=not headless, muted=self.settings.muted)
        self.narrator = Narrator()
        self.ending_time = 0.0
        self.caption_y = 46
        self._in_gravity_field = False
        self.touch = TouchController()

        self.font_sm = self._make_font(10)
        self.font_md = self._make_font(14)
        self.font_lg = self._make_font(22)

        self.state = "TITLE"  # TITLE | SETTINGS | STAGE_SELECT | PLAYING | PAUSED | LEVEL_TRANSITION | ENDING | VICTORY
        self.title_menu_index = 0
        self.confirm_delete_save = False
        self.pause_menu_index = 0
        self.stage_select_index = self.saved_run.level_index if self.saved_run else 0
        self.stage_select_return = "TITLE"
        self.settings_index = 0
        self.settings_listening = False
        self.settings_return_state = "TITLE"
        self.level_index = 0
        self.unlocked_level = self.saved_run.unlocked_level if self.saved_run else 0
        self.cleared_levels: set[int] = set(self.saved_run.cleared_levels) if self.saved_run else set()
        self.best_times: dict[str, float] = dict(self.saved_run.best_times) if self.saved_run else {}
        self.selected_skin = self.saved_run.selected_skin if self.saved_run else "tuxedo"
        self.stage_timer = 0.0
        self.level: LevelData = load_level(0)
        self._preview_level: LevelData = load_level(self.saved_run.level_index if self.saved_run else 0)
        self.solid_tile_coords: set[tuple[int, int]] = {(gx, gy) for gx, gy, ch in self.level.tiles if ch == "#"}
        self.player = Player(*self.level.player_spawn)
        self.player.skin = self.selected_skin

        self.particles: list[Particle] = []
        self.afterimages: list[DashAfterimage] = []
        self.projectiles: list[Projectile] = []
        self.floating_texts: list[FloatingText] = []
        self.activated_checkpoints: set[int] = set()
        self.collected_fish_ids: set[str] = set()

        self.run_time = 0.0
        self.deaths = 0
        self.rats_hunted = 0

        self.cam_x = 0.0
        self.cam_y = 0.0
        self.shake_mag = 0.0
        self.hitstop_timer = 0.0
        self.respawn_timer = 0.0
        self.banner_timer = 2.4
        self.global_time = 0.0
        self.title_time = 0.0

        self.transition_timer = 0.0
        self.transition_duration = 2.65
        self.transition_swapped = False
        self.next_level_index = 0
        self.transition_target = self.level
        self.transition_source = self.level.biome
        self.transition_origin = (0, 0)

        self._prev_jump = False
        self._prev_dash = False
        self._prev_attack = False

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

    @staticmethod
    def _make_font(size: int) -> pygame.font.Font:
        """Load the bundled monospace TTF so desktop and browser text render identically."""
        bundled = Path(__file__).resolve().parent / "assets" / "LiberationMono-Bold.ttf"
        if bundled.is_file():
            try:
                return pygame.font.Font(str(bundled), size)
            except Exception:
                pass
        if sys.platform == "emscripten":
            scaled = max(12, round(size * 1.4))
            try:
                return pygame.font.Font(None, scaled)
            except Exception:
                return pygame.font.SysFont(None, scaled)
        return pygame.font.SysFont("monospace", size, bold=True)

    def _refresh_preview_level(self) -> None:
        idx = self.saved_run.level_index if self.saved_run is not None else 0
        self._preview_level = load_level(idx)

    def _skin_unlocked(self, skin_id: str) -> bool:
        if skin_id == "tuxedo":
            return True
        if skin_id == "tabby":
            return 2 in self.cleared_levels or self.unlocked_level >= 3
        if skin_id == "neon":
            return 8 in self.cleared_levels or self.unlocked_level >= 9
        if skin_id == "cosmic":
            return 14 in self.cleared_levels or len(self.collected_fish_ids) >= 10
        return False

    def _cycle_skin(self) -> None:
        order = [k for k in CAT_SKINS if self._skin_unlocked(k)]
        if not order:
            order = ["tuxedo"]
        cur = order.index(self.selected_skin) if self.selected_skin in order else 0
        self.selected_skin = order[(cur + 1) % len(order)]
        self.player.skin = self.selected_skin
        self._write_save()

    def _write_save(self, level_index: int | None = None) -> None:
        idx = self.level_index if level_index is None else level_index
        self.unlocked_level = max(self.unlocked_level, idx)
        data = SaveData(
            level_index=idx,
            collected_fish_ids=sorted(self.collected_fish_ids),
            run_time=self.run_time,
            deaths=self.deaths,
            rats_hunted=self.rats_hunted,
            unlocked_level=self.unlocked_level,
            cleared_levels=sorted(self.cleared_levels),
            best_times=dict(self.best_times),
            selected_skin=self.selected_skin,
        )
        self.save_manager.save(data)
        self.saved_run = data
        self._refresh_preview_level()

    def _delete_save(self) -> None:
        self.save_manager.delete()
        self.saved_run = None
        self.unlocked_level = 0
        self.cleared_levels.clear()
        self.best_times.clear()
        self.selected_skin = "tuxedo"
        self.player.skin = "tuxedo"
        self.confirm_delete_save = False
        self.title_menu_index = 0
        self._refresh_preview_level()

    def _title_menu_options(self) -> list[tuple[str, str]]:
        if self.saved_run is not None:
            del_label = "CONFIRM DELETE?" if self.confirm_delete_save else "DELETE SAVE"
            return [
                ("continue", f"CONTINUE (STAGE {self.saved_run.level_index + 1}/{NUM_LEVELS})"),
                ("new_game", "NEW GAME"),
                ("settings", "SETTINGS"),
                ("delete_save", del_label),
            ]
        return [
            ("new_game", "START GAME"),
            ("settings", "SETTINGS"),
        ]

    def start_new_game(self) -> None:
        self.narrator.stop(self.sound)
        self.narrator = Narrator()
        self.level_index = 0
        self.run_time = 0.0
        self.deaths = 0
        self.rats_hunted = 0
        self.collected_fish_ids.clear()
        self.confirm_delete_save = False
        self._prev_jump = True
        self._prev_dash = True
        self._prev_attack = True
        self.load_stage(0)
        self.state = "PLAYING"
        self._write_save(0)

    def continue_saved_game(self) -> None:
        if self.saved_run is None:
            self.start_new_game()
            return
        self.level_index = self.saved_run.level_index
        self.run_time = self.saved_run.run_time
        self.deaths = self.saved_run.deaths
        self.rats_hunted = self.saved_run.rats_hunted
        self.collected_fish_ids = set(self.saved_run.collected_fish_ids)
        self.confirm_delete_save = False
        self._prev_jump = True
        self._prev_dash = True
        self._prev_attack = True
        self.load_stage(self.level_index)
        self.state = "PLAYING"

    def load_stage(self, index: int) -> None:
        self.narrator.stop(self.sound)
        self.narrator.enter_stage(index)
        self.level_index = index
        self.level = load_level(index)
        self.solid_tile_coords = {(gx, gy) for gx, gy, ch in self.level.tiles if ch == "#"}
        for col in self.level.collectibles:
            # Coordinates in old saves change when a fish moves. There is one per stage.
            if any(key.startswith(f"fish_{index}_") for key in self.collected_fish_ids):
                col.collected = True
        self.player = Player(*self.level.player_spawn)
        self.player.skin = self.selected_skin
        self.player.max_health = 5 if self.settings.assist_mode else MAX_HEALTH
        self.player.health = self.player.max_health
        self.stage_timer = 0.0
        self.activated_checkpoints.clear()
        self.particles.clear()
        self.afterimages.clear()
        self.projectiles.clear()
        self.floating_texts.clear()
        self.respawn_timer = 0.0
        self.hitstop_timer = 0.0
        self._in_gravity_field = False
        self.banner_timer = 2.4
        self.sound.set_stage(index)
        self._snap_camera()
        if index > 0:
            self.cam_y = max(0.0, self.cam_y - 18.0)
        if self.state in ("PLAYING", "LEVEL_TRANSITION"):
            self._write_save(index)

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
        kbd_x = int(self.settings.is_pressed(keys, "move_right")) - int(self.settings.is_pressed(keys, "move_left"))
        kbd_y = int(self.settings.is_pressed(keys, "aim_down")) - int(self.settings.is_pressed(keys, "aim_up"))
        move_x = max(-1, min(1, kbd_x + self.touch.move_x))
        move_y = max(-1, min(1, kbd_y + self.touch.move_y))
        jump_held = self.settings.is_pressed(keys, "jump") or self.touch.jump_held
        dash_held = self.settings.is_pressed(keys, "dash") or self.touch.dash_held
        grab_held = self.settings.is_pressed(keys, "grab") or self.touch.grab_held
        attack_held = self.settings.is_pressed(keys, "attack") or self.touch.attack_held

        jump_pressed = jump_held and not self._prev_jump
        dash_pressed = dash_held and not self._prev_dash
        attack_pressed = attack_held and not self._prev_attack
        self._prev_jump = jump_held
        self._prev_dash = dash_held
        self._prev_attack = attack_held

        return InputState(
            move_x=move_x,
            move_y=move_y,
            jump_held=jump_held,
            jump_pressed=jump_pressed,
            dash_pressed=dash_pressed,
            grab_held=grab_held,
            attack_pressed=attack_pressed,
        )

    def _active_solids(self) -> list[pygame.Rect]:
        solids = list(self.level.solid_rects)
        solids.extend(bw.rect for bw in self.level.breakables if not bw.broken)
        for sw in self.level.switches:
            solids.extend(sw.active_gate_solids())
        solids.extend(cb.rect for cb in self.level.crumble_blocks if cb.solid)
        solids.extend(mp.rect for mp in self.level.moving_platforms)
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
        self.sound.play("death" if self.player.dead else "hurt")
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
            self._record_setback()
        elif hazard_reset:
            self._return_to_checkpoint(full_heal=False)

    def _record_setback(self) -> None:
        lost_fish = False
        for fish in self.level.collectibles:
            if fish.following:
                lost_fish = True
                fish.reset_to_home()
        self.narrator.setback(lost_fish=lost_fish)

    def _return_to_checkpoint(self, full_heal: bool) -> None:
        # A fatal fall already released the fish before the respawn delay.
        if not self.player.dead:
            self._record_setback()
        self.player.reset_at_spawn(full_heal=full_heal)
        for rat in self.level.rats:
            if rat.arena_start is not None and rat.alive:
                rat.engaged = False
                rat.telegraph_timer = 0.0
                rat.vx = rat.vy = 0.0
                rat.y = rat.home_y
        self.sound.set_stage(self.level_index)
        self.projectiles.clear()
        self._snap_camera()

    def _handle_rat_defeat(self, rat) -> None:
        self.rats_hunted += 1
        self.sound.play("rat_defeat")
        self.hitstop_timer = 0.045
        self.shake_mag = max(self.shake_mag, 4.0)
        self._spawn_burst(rat.x + rat.w / 2, rat.y + rat.h / 2, COL_RAT_MUTANT, 14)
        self._spawn_burst(rat.x + rat.w / 2, rat.y + rat.h / 2, COL_RAT_SPINE, 6)
        if rat.kind == "rat_king":
            self.floating_texts.append(FloatingText(rat.x, rat.y - 8, f"{self.level.boss_name.upper()} DEFEATED!", COL_GOLD))
            self.sound.play("win")
        elif rat.kind == "rat_overlord":
            self.floating_texts.append(FloatingText(rat.x - 10, rat.y - 10, "FOLLOW HIM TO THE HATCH!", COL_GOLD))
        if rat.kind in ("rat_king", "rat_overlord") and not any(
            r.alive and r.kind in ("rat_king", "rat_overlord") for r in self.level.rats
        ):
            self.sound.set_stage(self.level_index)

    def _finish_ending(self) -> None:
        self.narrator.stop(self.sound)
        self.touch.clear()
        self.state = "VICTORY"
        self.sound.play("win")

    def _step_ending(self, dt: float) -> None:
        before = self.ending_time
        self.ending_time += dt
        for at, cue in ending.CUES:
            if before < at <= self.ending_time:
                self.sound.play(cue)
        if before < ending.VOICE_AT <= self.ending_time:
            self.narrator.say("home", self.sound)
        self.narrator.update(dt, self.sound)
        if self.ending_time >= ending.DURATION:
            self._finish_ending()

    def _begin_level_transition(self, next_index: int) -> None:
        self.narrator.stop(self.sound)
        next_lvl = load_level(next_index)
        self.next_level_index = next_index
        self.transition_target = next_lvl
        self.transition_source = self.level.biome
        self.transition_origin = (self.player.rect.centerx - self.cam_x, self.player.rect.bottom - self.cam_y)
        self.shake_mag = 0.0
        self.transition_timer = 0.0
        self.transition_swapped = False
        self.state = "LEVEL_TRANSITION"
        self._write_save(next_index)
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
        if self.transition_timer >= self.transition_duration:
            self.banner_timer = 0.0
        self._prev_jump = True
        self._prev_dash = True
        self._prev_attack = True
        self.state = "PLAYING"

    def _step_transition(self, dt: float) -> None:
        previous = self.transition_timer
        self.transition_timer += dt
        for beat, sound in ((.20, "walljump"), (.47, "walljump"), (.74, "crystal"), (.99, "land")):
            if previous < beat * self.transition_duration <= self.transition_timer:
                self.sound.play(sound)
        self.particles = [p for p in self.particles if p.update(dt)]
        self.afterimages = [a for a in self.afterimages if a.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]
        if not self.transition_swapped and self.transition_timer >= self.transition_duration * 0.5:
            self.load_stage(self.next_level_index)
            self.transition_swapped = True
        if self.transition_timer >= self.transition_duration:
            self._finish_level_transition()

    def _update_world_objects(self, dt: float, foot_probe: pygame.Rect) -> None:
        pr = self.player.rect
        for crys in self.level.crystals:
            crys.update(dt)
            if crys.active and pr.colliderect(crys.rect):
                crys.collect()
                self.player.refill_dash()
                self.sound.play("crystal")
                self._spawn_burst(crys.x, crys.y, COL_DASH_READY, 8)

        for orb in self.level.bounce_orbs:
            orb.update(dt)
            if orb.active and pr.colliderect(orb.rect):
                orb.trigger()
                launch_vy = -335.0 if orb.kind == "balloon" else -268.0
                self.player.bounce(launch_vy, refill=True)
                self.hitstop_timer = 0.025
                self.shake_mag = max(self.shake_mag, 2.4)
                if orb.kind == "balloon":
                    self.sound.play("bounce")
                    self._spawn_burst(orb.x, orb.y, COL_GOLD, 10)
                    self._spawn_burst(orb.x, orb.y, (235, 68, 96), 6)
                else:
                    self.sound.play("orb_bounce")
                    self._spawn_burst(orb.x, orb.y, COL_DASH_READY, 10)
                    self._spawn_burst(orb.x, orb.y, COL_RAT_PLASMA, 6)

        for i, cp in enumerate(self.level.checkpoints):
            if i not in self.activated_checkpoints and pr.colliderect(cp):
                self.activated_checkpoints.add(i)
                self.player.spawn_x = float(cp.x + 2)
                self.player.spawn_y = float(cp.bottom - self.player.h)
                self.sound.play("checkpoint")
                self.narrator.checkpoint()
                self._spawn_burst(cp.centerx, cp.y + 4, COL_GOLD, 8)
                self.floating_texts.append(FloatingText(cp.x - 18, cp.y - 10, "SNACK SAVED!", COL_GOLD))

        for sw in self.level.switches:
            if not sw.activated and (pr.colliderect(sw.rect) or (self.player.is_biting and self.player.bite_rect.colliderect(sw.rect))):
                sw.activated = True
                self.sound.play("switch")
                self.shake_mag = max(self.shake_mag, 2.5)
                self._spawn_burst(sw.x + 7, sw.y + 7, (110, 245, 160), 12)
                self.floating_texts.append(FloatingText(sw.x - 16, sw.y - 12, sw.label, (130, 255, 175)))

        for kp in self.level.knock_props:
            if pr.colliderect(kp.rect) or (self.player.is_biting and self.player.bite_rect.colliderect(kp.rect)):
                push_dir = self.player.facing if abs(self.player.vx) < 10 else (1 if self.player.vx >= 0 else -1)
                kp.bump(push_dir, 1.15 if self.player.is_biting else 0.9)
                self.sound.play("step")

        for bw in self.level.breakables:
            if not bw.broken and (
                (self.player.is_biting and self.player.bite_rect.colliderect(bw.rect))
                or ((self.player.is_dashing or self.player.is_slamming) and pr.inflate(6, 4).colliderect(bw.rect))
            ):
                bw.broken = True
                self.sound.play("break")
                self.shake_mag = max(self.shake_mag, 3.0)
                self._spawn_burst(bw.x + 8, bw.y + 8, (186, 170, 152), 12)

        on_crumble = any(foot_probe.colliderect(cb.rect) for cb in self.level.crumble_blocks)
        for idx, col in enumerate(self.level.collectibles):
            target_x = self.player.x + self.player.w / 2 - self.player.facing * (14 + idx * 10)
            target_y = self.player.y - 4
            col.update(dt, target_x, target_y)
            if not col.collected:
                if not col.following and self.player.is_biting and self.player.bite_rect.colliderect(col.rect):
                    col.following = True
                    self.sound.play("crystal")
                elif col.following and self.player.on_ground and not on_crumble:
                    col.collected = True
                    col.following = False
                    self.collected_fish_ids.add(col.id)
                    self.sound.play("fish")
                    self.narrator.react("evidence")
                    self._spawn_burst(col.x, col.y, COL_GOLD, 14)
                    self.floating_texts.append(FloatingText(col.x - 16, col.y - 10, "+1 FISH TREAT!", COL_GOLD))
                    self._write_save()

    def _emperor_boss(self):
        return next((r for r in self.level.rats if r.alive and r.kind == "rat_overlord"), None)

    def _active_one_ways(self) -> list[pygame.Rect]:
        ways = list(self.level.one_way_rects)
        boss = self._emperor_boss()
        if boss is not None and boss.boss_phase >= 2:
            ways.extend(
                [
                    pygame.Rect(61 * 16, 9 * 16, 48, 5),
                    pygame.Rect(68 * 16, 8 * 16, 48, 5),
                    pygame.Rect(75 * 16, 9 * 16, 48, 5),
                ]
            )
        return ways

    def _update_combat_and_hazards(self, dt: float, solids: list[pygame.Rect]) -> None:
        pr = self.player.rect
        bite_active = self.player.is_biting
        slam_active = self.player.is_slamming
        bite_box = self.player.bite_rect
        bite_rebounded = False
        for rat in self.level.rats:
            was_tele = rat.telegraph_timer > 0.0
            rat.update(dt, solids, pr, self.projectiles, on_spit=lambda: self.sound.play("spit"))
            if not was_tele and rat.telegraph_timer > 0.0 and rat.kind in ("rat_king", "rat_overlord"):
                self.sound.play("boss_warn")
            if rat.alive and rat.engaged and rat.kind in ("rat_king", "rat_overlord"):
                self.narrator.stop(self.sound)
                target_theme = (
                    FINAL_BOSS_THEME
                    if rat.kind == "rat_overlord"
                    else BOSS_THEMES.get(self.level.boss_name, BOSS_THEME)
                )
                if self.sound.current_act != target_theme:
                    self.sound.set_act(target_theme)
            if not rat.alive:
                continue
            rr = rat.rect
            for kp in self.level.knock_props:
                if kp.can_damage_rat and kp.rect.colliderect(rr):
                    kp.vx *= -0.35
                    kp.vy = -80.0
                    if rat.take_damage(1):
                        self._handle_rat_defeat(rat)
                    else:
                        self.sound.play("rat_hit")
                        self._spawn_burst(rr.centerx, rr.centery, COL_RAT_SPINE, 8)
                    break
            if not rat.alive:
                continue
            if (bite_active and bite_box.colliderect(rr)) or (slam_active and pr.colliderect(rr)):
                self.player.grant_combat_invuln(0.45)
                if rat.invuln_timer > 0.0:
                    continue
                self.player.bite_connected = bite_active
                killed = rat.take_damage(1)
                if slam_active and not bite_rebounded:
                    bite_rebounded = True
                    self.player.bounce(SLAM_BOUNCE_Y, refill=True)
                elif not bite_rebounded and not killed:
                    bite_rebounded = True
                    rebound = -1 if pr.centerx < rr.centerx else 1
                    self.player.vx = rebound * 145.0
                    self.player.vy = min(self.player.vy, BITE_BOUNCE_Y)
                if killed:
                    self._handle_rat_defeat(rat)
                else:
                    self.sound.play("rat_hit")
                    self.hitstop_timer = 0.04
                    self.shake_mag = max(self.shake_mag, 3.5)
                    self._spawn_burst(rr.centerx, rr.centery, COL_RAT_SPINE, 8)
            elif pr.colliderect(rr):
                stomping = self.player.vy > 10.0 and pr.bottom <= rr.top + 8
                if stomping and not rat.spiked_top:
                    killed = rat.take_damage(1)
                    self.player.bounce(BOUNCE_SPEED_Y, refill=True)
                    if killed:
                        self._handle_rat_defeat(rat)
                elif not bite_active and self.player.combat_invuln_timer <= 0.0 and pr.colliderect(rat.hurt_rect):
                    knock = -1 if pr.centerx < rr.centerx else 1
                    self._damage_player(knock_dir=knock, hazard_reset=False)

        next_proj: list[Projectile] = []
        for proj in self.projectiles:
            if not proj.update(dt):
                continue
            prect = proj.rect
            if any(prect.colliderect(s) for s in solids):
                self._spawn_burst(proj.x, proj.y, COL_RAT_MUTANT, 4)
                continue
            if bite_active and bite_box.colliderect(prect):
                self._spawn_burst(proj.x, proj.y, COL_CAT_PINK, 6)
                continue
            if prect.colliderect(pr):
                if self.player.is_dashing:
                    self._spawn_burst(proj.x, proj.y, COL_DASH_READY, 5)
                    continue
                if self.player.combat_invuln_timer > 0.0:
                    next_proj.append(proj)
                    continue
                knock = -1 if pr.centerx < proj.x else 1
                self._damage_player(knock_dir=knock, hazard_reset=False)
                continue
            next_proj.append(proj)
        self.projectiles = next_proj

        for ls in self.level.lasers:
            if ls.state == "active" and pr.colliderect(ls.rect):
                self._damage_player(hazard_reset=True)
                return

        for hazard in (*self.level.spikes, *self.level.acid_rects):
            if pr.colliderect(hazard):
                self._damage_player(hazard_reset=True)
                break

    def _update_camera(self, dt: float, climb_aim_y: int = 0) -> None:
        look_x = self.player.facing * 26.0 + max(-22.0, min(22.0, self.player.vx * 0.16))
        climb_look_y = climb_aim_y * 28.0 if self.player.climbing else 0.0
        target_cx = self.player.x + self.player.w / 2 + look_x - VIRTUAL_WIDTH / 2
        ideal_cy = self.player.y + self.player.h / 2 + climb_look_y - VIRTUAL_HEIGHT / 2
        max_cx = max(0.0, float(self.level.width - VIRTUAL_WIDTH))
        max_cy = max(0.0, float(self.level.height - VIRTUAL_HEIGHT))
        target_cx = max(0.0, min(max_cx, target_cx))
        ideal_cy = max(0.0, min(max_cy, ideal_cy))
        self.cam_x += (target_cx - self.cam_x) * min(1.0, dt * 7.5)

        dy = ideal_cy - self.cam_y
        deadzone_y = 24.0
        if self.player.on_ground or self.player.climbing:
            self.cam_y += dy * min(1.0, dt * 5.5)
        elif abs(dy) > deadzone_y:
            edge_dy = dy - math.copysign(deadzone_y, dy)
            self.cam_y += edge_dy * min(1.0, dt * 3.8)
        self.cam_y = max(0.0, min(max_cy, self.cam_y))

    def step(self, dt: float, inp: InputState) -> None:
        """Advance one simulation tick (used both by main loop and unit tests)."""
        self.global_time += dt
        if self.state == "TITLE":
            self.title_time += dt
        for sp in self.spores:
            sp[1] -= sp[2] * dt
            if sp[1] < 0:
                sp[1] = VIRTUAL_HEIGHT
                sp[0] = random.uniform(0, VIRTUAL_WIDTH)

        if self.state == "ENDING":
            self._step_ending(dt)
            return
        if self.state == "LEVEL_TRANSITION":
            self._step_transition(dt)
            return
        if self.state != "PLAYING":
            return

        # Leave room for combat tells and let the voice enter on a quiet landing.
        quiet = (self.banner_timer <= 0 and self.player.on_ground and not self.player.dead
                 and not self.projectiles and not self.player.is_biting and not self.player.is_dashing
                 and not any(r.alive and (r.engaged and r.kind in ("rat_king", "rat_overlord")
                                          or abs(r.x - self.player.x) < 105) for r in self.level.rats))
        if self.level.exit_rect and self.level.exit_rect.left - self.player.x < 230:
            quiet = False
        self.narrator.update(dt, self.sound, can_start=quiet, idle_time=self.player.idle_time)
        if self.narrator.key:
            # Keep the caption still through a jump or an elevator reversal.
            player_y = self.player.rect.centery - self.cam_y
            if self.narrator.elapsed == 0:
                self.caption_y = 46 if player_y > 130 else 222
            elif abs(player_y - self.caption_y) < 28:
                self.caption_y = 222 if self.caption_y == 46 else 46
        self.touch.update(dt)
        self.run_time += dt
        self.stage_timer += dt
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.shake_mag > 0.0:
            self.shake_mag = max(0.0, self.shake_mag - dt * 24.0)

        self.particles = [p for p in self.particles if p.update(dt)]
        self.afterimages = [a for a in self.afterimages if a.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            return

        if self.respawn_timer > 0.0:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0.0:
                self._return_to_checkpoint(full_heal=True)
            return

        pr_before = self.player.rect
        if self.player.on_ground:
            self.narrator.ground_y = pr_before.bottom
        for mp in self.level.moving_platforms:
            old = mp.rect
            direction = mp.direction
            mp.update(dt)
            if mp.style == "train" and direction != mp.direction and abs(mp.rect.centerx - pr_before.centerx) < 175:
                self.sound.play("train_warn")
            # Establish support on the old deck. A descending lift can travel
            # farther than the foot probe in one tick. Snap to its collision
            # surface so subpixel easing never causes a false airborne frame.
            above = pr_before.right > old.left and pr_before.left < old.right
            if above and self.player.vy >= 0 and pr_before.bottom == old.top:
                if mp.start_y != mp.end_y:
                    self.narrator.react("lift")
                self.player.x += mp.dx
                self.player.y = mp.rect.top - self.player.h
            elif above and mp.rect.top < pr_before.bottom < old.top:
                # A rising deck met the paws between ticks.
                self.player.y = mp.rect.top - self.player.h

        for wz in self.level.winds:
            wz.update(dt)
        for cv in self.level.conveyors:
            cv.update(dt)
        for ls in self.level.lasers:
            ls.update(dt)

        pr = self.player.rect
        foot_probe = pygame.Rect(pr.left + 1, pr.bottom, pr.width - 2, 2)
        side_probe = pygame.Rect(pr.left - 2, pr.top + 2, pr.width + 4, pr.height - 4)
        for cb in self.level.crumble_blocks:
            if cb.solid and (foot_probe.colliderect(cb.rect) or (self.player.climbing and side_probe.colliderect(cb.rect))):
                was_solid = cb.state == "solid"
                cb.trigger()
                if was_solid:
                    self.sound.play("crumble")
            cb.update(dt)

        for ap in self.level.ambient_props:
            ap.update(dt, self.player.x)
        for kp in self.level.knock_props:
            kp.update(dt, self._active_solids())
        for gf in self.level.gravity_fields:
            gf.update(dt)

        wx, wy = 0.0, 0.0
        for wz in self.level.winds:
            if pr.colliderect(wz.rect):
                wx += wz.force_x
                wy += wz.force_y
        conv_vx = 0.0
        for cv in self.level.conveyors:
            if foot_probe.colliderect(cv.rect):
                conv_vx += cv.speed_x

        boss = self._emperor_boss()
        grav_scale = min(self.level.gravity_scale, 0.65) if (boss is not None and boss.boss_phase >= 2) else self.level.gravity_scale
        in_gf = False
        for gf in self.level.gravity_fields:
            if pr.colliderect(gf.rect):
                grav_scale = gf.gravity_scale
                in_gf = True
                break
        if in_gf and not self._in_gravity_field:
            self.sound.play("gravity")
        self._in_gravity_field = in_gf
        solids = self._active_solids()
        solids.extend(cv.rect for cv in self.level.conveyors)
        one_ways = self._active_one_ways()
        events = self.player.update(
            dt,
            inp,
            solids,
            self.particles,
            self.afterimages,
            one_ways=one_ways,
            gravity_scale=grav_scale,
            wind_force=(wx, wy),
            conveyor_vx=conv_vx,
            max_stamina_mult=1.5 if self.settings.assist_mode else 1.0,
        )
        for ev_name in ("jump", "walljump", "dash", "bite", "slam"):
            if events.get(ev_name):
                self.sound.play(ev_name)
        if events.get("footstep"):
            self.sound.play("step")
        if events.get("land"):
            # Compare with the takeoff surface, not the apex of an ordinary jump.
            ground_y = self.narrator.ground_y
            if ground_y is not None and self.player.rect.bottom - ground_y >= 4 * TILE_SIZE:
                self.narrator.react("view")
            hard_landing = float(events["land"]) > HARD_LAND_SPEED
            self.sound.play("land_hard" if hard_landing else "land")
            if hard_landing:
                self.shake_mag = max(self.shake_mag, 1.8)
        if "hitstop" in events:
            self.hitstop_timer = float(events["hitstop"])
        if "shake" in events:
            self.shake_mag = max(self.shake_mag, float(events["shake"]))

        self._update_world_objects(dt, foot_probe)
        self._update_combat_and_hazards(dt, solids)

        boss_alive = self.level.requires_boss_clear and any(
            r.alive and r.kind in ("rat_king", "rat_overlord") for r in self.level.rats
        )
        if self.level.exit_rect and not boss_alive and self.player.rect.colliderect(self.level.exit_rect):
            self.cleared_levels.add(self.level_index)
            key = str(self.level_index)
            prev_best = self.best_times.get(key)
            if prev_best is None or self.stage_timer < prev_best:
                self.best_times[key] = self.stage_timer
            self.unlocked_level = max(self.unlocked_level, min(NUM_LEVELS - 1, self.level_index + 1))
            if self.level_index + 1 < NUM_LEVELS:
                self.sound.play("win")
                self._begin_level_transition(self.level_index + 1)
            else:
                self._write_save(self.level_index)
                self.narrator.stop(self.sound)
                self.sound.set_act(TITLE_THEME)
                self.ending_time = 0.0
                self.touch.clear()
                self.state = "ENDING"

        self._update_camera(dt, climb_aim_y=inp.move_y)

    def _draw_background(self, cam_x: float, cam_y: float) -> None:
        in_menu = self.state in ("TITLE", "SETTINGS", "STAGE_SELECT")
        biome = self._preview_level.biome if in_menu else self.level.biome
        alt = self._preview_level.altitude if in_menu else self.level.altitude
        lvl_idx = self._preview_level.index if in_menu else self.level_index
        draw_biome_background(
            self.canvas,
            biome,
            alt,
            lvl_idx,
            cam_x,
            cam_y,
            self.global_time,
            self.stars,
            self.clouds,
            self.spores,
        )

    def _draw_title(self) -> None:
        draw_lookout(self.canvas, self.title_time, self._preview_level.index // 3, self.selected_skin)
        if self.saved_run:
            label = f"{self._preview_level.name.upper()}   {len(self.saved_run.collected_fish_ids)}/{NUM_LEVELS} FISH"
        else:
            label = "T H E  J O U R N E Y  T O  T H E  T O P"
        draw_text_pop(self.canvas, label, self.font_sm, CREAM, 129, 130, shadow_offset=1)
        options = self._title_menu_options()
        for idx, (opt_id, label) in enumerate(options):
            box = option_rect(idx, len(options))
            selected = idx == self.title_menu_index
            warning = opt_id == "delete_save" and self.confirm_delete_save
            if selected:
                fill = (255, 99, 115) if warning else AMBER
                pygame.draw.rect(self.canvas, (147, 49, 72), box.move(0, 2), border_radius=3)
                pygame.draw.rect(self.canvas, fill, box, border_radius=3)
                pygame.draw.line(self.canvas, CREAM, (box.left+4, box.top), (box.right-5, box.top))
                x, y = box.left+14+round(math.sin(self.global_time*6)), box.centery
                pygame.draw.polygon(self.canvas, INK, [(x-2,y-5),(x+4,y),(x-2,y+5)])
            text = self.font_md.render(label, False, INK if selected else CREAM)
            self.canvas.blit(text, text.get_rect(center=box.center))
        pygame.draw.rect(self.canvas, INK, (0,246,VIRTUAL_WIDTH,24))
        hints = "UP/DOWN  Select    ENTER  Confirm    TAB  Stages"
        if self.touch.should_show(self.settings.touch_mode):
            hints = "Tap an option to select it"
        elif self.title_time % 15 >= 6:
            groups = (
                (("Left", "move_left"), ("Right", "move_right"), ("Jump", "jump")),
                (("Bite", "attack"), ("Dash", "dash"), ("Climb", "grab"), ("Restart", "restart")),
            )
            actions = groups[int(self.title_time % 15 >= 10.5)]
            bindings = "    ".join(f"{name} {self.settings.format_binding(key)}" for name, key in actions)
            if self.font_sm.size(bindings)[0] < VIRTUAL_WIDTH - 10:
                hints = bindings
        draw_text_pop(self.canvas, hints, self.font_sm, (193,191,231), 240, 252, shadow_offset=1)

    @staticmethod
    def _settings_layout() -> tuple[int, int, int, int, int, int]:
        panel_w, panel_h, panel_y = 372, 262, 4
        panel_x = (VIRTUAL_WIDTH - panel_w) // 2
        return panel_x, panel_y, panel_w, panel_h, panel_y + 20, 13

    def _settings_back_rect(self) -> pygame.Rect:
        panel_x, panel_y, panel_w, _, _, _ = self._settings_layout()
        return pygame.Rect(panel_x + panel_w - 58, panel_y + 3, 52, 15)

    @staticmethod
    def _stage_select_back_rect() -> pygame.Rect:
        return pygame.Rect(388, 16, 54, 18)

    def _draw_settings(self) -> None:
        self._draw_background(self.global_time * 10.0, 0.0)
        cx = VIRTUAL_WIDTH // 2

        panel_x, panel_y, panel_w, panel_h, start_y, row_h = self._settings_layout()
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((8, 10, 22, 230))
        pygame.draw.rect(panel, COL_DASH_READY, (0, 0, panel_w, panel_h), 2)
        self.canvas.blit(panel, (panel_x, panel_y))

        draw_text_pop(self.canvas, "SETTINGS & ACCESSIBILITY", self.font_md, COL_GOLD, cx - 18, panel_y + 4, shadow_offset=1)
        back_rect = self._settings_back_rect()
        pygame.draw.rect(self.canvas, (52, 26, 40), back_rect)
        pygame.draw.rect(self.canvas, (255, 118, 132), back_rect, 1)
        draw_text_outlined(self.canvas, "< BACK", self.font_sm, (255, 240, 244), back_rect.x + 7, back_rect.y + 3, shadow_offset=1)

        skin_name = CAT_SKINS.get(self.selected_skin, CAT_SKINS["tuxedo"])["name"]
        rows: list[tuple[str, str]] = [(label, self.settings.format_binding(action)) for action, label in ACTION_LABELS]
        rows.extend(
            [
                ("Sound Effects", "OFF" if self.settings.muted else "ON"),
                ("Touch Controls", self.settings.touch_mode.upper()),
                ("Reset to Defaults", ""),
                ("Cat Skin", skin_name),
                ("Screen Shake", self.settings.screen_shake.upper()),
                ("Assist Mode (5 HP)", "ON" if self.settings.assist_mode else "OFF"),
                ("Back", ""),
            ]
        )

        for idx, (label, val) in enumerate(rows):
            ry = start_y + idx * row_h
            selected = idx == self.settings_index
            is_back = idx == len(rows) - 1
            if selected or is_back:
                hl = pygame.Surface((panel_w - 20, row_h - 1), pygame.SRCALPHA)
                hl.fill((36, 56, 94, 210) if selected else (52, 26, 40, 195))
                pygame.draw.rect(hl, COL_GOLD if selected else (255, 118, 132), (0, 0, panel_w - 20, row_h - 1), 1)
                self.canvas.blit(hl, (panel_x + 10, ry))

            draw_text_outlined(
                self.canvas,
                ("> " if selected else "  ") + ("<-- Back to Menu" if is_back else label),
                self.font_sm,
                COL_GOLD if selected else ((255, 215, 224) if is_back else COL_UI_TEXT),
                panel_x + 16,
                ry + 2,
                shadow_offset=1,
            )

            if val:
                is_listening = selected and self.settings_listening and idx < len(ACTION_LABELS)
                badge_text = "PRESS ANY KEY..." if is_listening else f"[ {val} ]"
                badge_col = COL_GOLD if is_listening else (COL_DASH_READY if selected else (210, 228, 250))
                badge_w = self.font_sm.size(badge_text)[0]
                draw_text_outlined(
                    self.canvas,
                    badge_text,
                    self.font_sm,
                    badge_col,
                    panel_x + panel_w - badge_w - 18,
                    ry + 2,
                    shadow_offset=1,
                )

        draw_text_pop(self.canvas, "ENTER/TAP: Change   ESC: Cancel / Back", self.font_sm, (215, 232, 255), cx, panel_y + panel_h - 15, shadow_offset=1)

    def _draw_stage_select(self) -> None:
        self._draw_background(self.global_time * 10.0, 0.0)
        cx = VIRTUAL_WIDTH // 2
        panel = pygame.Surface((420, 244), pygame.SRCALPHA)
        panel.fill((8, 10, 22, 232))
        pygame.draw.rect(panel, COL_DASH_READY, (0, 0, 420, 244), 2)
        self.canvas.blit(panel, (30, 12))
        draw_text_pop(self.canvas, "STAGE SELECT (ACTS I - V)", self.font_md, COL_GOLD, cx - 18, 18, shadow_offset=1)
        ss_back = self._stage_select_back_rect()
        pygame.draw.rect(self.canvas, (52, 26, 40), ss_back)
        pygame.draw.rect(self.canvas, (255, 118, 132), ss_back, 1)
        draw_text_outlined(self.canvas, "< BACK", self.font_sm, (255, 240, 244), ss_back.x + 8, ss_back.y + 4, shadow_offset=1)
        for i in range(NUM_LEVELS):
            col_i, row_i = i // 5, i % 5
            bx = 44 + col_i * 134
            by = 46 + row_i * 34
            unlocked = i <= self.unlocked_level
            selected = i == self.stage_select_index
            box = pygame.Surface((126, 28), pygame.SRCALPHA)
            box.fill((28, 44, 82, 235) if selected else (14, 18, 36, 210))
            border = COL_GOLD if selected else (COL_DASH_READY if unlocked else (70, 74, 96))
            pygame.draw.rect(box, border, (0, 0, 126, 28), 2 if selected else 1)
            self.canvas.blit(box, (bx, by))
            tag = f"{i + 1}. {'CLEARED' if i in self.cleared_levels else ('OPEN' if unlocked else 'LOCKED')}"
            draw_text_outlined(self.canvas, tag, self.font_sm, COL_GOLD if selected else (COL_UI_TEXT if unlocked else (120, 128, 148)), bx + 6, by + 4, shadow_offset=1)
            best = self.best_times.get(str(i))
            sub = f"BEST {best:.1f}s" if best else load_level(i).name.split(".", 1)[-1].strip()[:15]
            draw_text_outlined(self.canvas, sub, self.font_sm, (175, 220, 250) if unlocked else (95, 102, 120), bx + 6, by + 15, shadow_offset=1)
        draw_text_pop(self.canvas, "ARROWS/TAP: Pick Stage   ENTER: Play   ESC: Back", self.font_sm, (215, 232, 255), cx, 232, shadow_offset=1)

    def render(self) -> None:
        if self.state == "TITLE":
            self._draw_title()
        elif self.state == "SETTINGS":
            self._draw_settings()
        elif self.state == "STAGE_SELECT":
            self._draw_stage_select()
        elif self.state == "ENDING":
            ending.draw_ending(self.canvas, self)
        else:
            shake_scale = {"full": 1.0, "reduced": 0.4, "off": 0.0}.get(self.settings.screen_shake, 1.0)
            eff_shake = self.shake_mag * shake_scale
            shake_x = random.uniform(-eff_shake, eff_shake) if eff_shake > 0.2 else 0.0
            shake_y = random.uniform(-eff_shake, eff_shake) if eff_shake > 0.2 else 0.0
            cx, cy = self.cam_x + shake_x, self.cam_y + shake_y

            self._draw_background(cx, cy)
            banner_rect = (
                pygame.Rect(0, 20, VIRTUAL_WIDTH, 54)
                if (self.banner_timer > 0.0 or self.state != "PLAYING" or any(r.engaged and r.alive for r in self.level.rats))
                else None
            )
            draw_level_tiles(
                self.canvas,
                self.level,
                self.solid_tile_coords,
                self.activated_checkpoints,
                self.font_sm,
                cx,
                cy,
                self.global_time,
                hide_hint_rect=banner_rect,
            )

            boss = self._emperor_boss()
            if boss is not None and boss.boss_phase >= 2:
                for ow in self._active_one_ways():
                    if ow not in self.level.one_way_rects:
                        rx, ry = int(round(ow.x - cx)), int(round(ow.y - cy))
                        pygame.draw.rect(self.canvas, COL_RAT_PLASMA, (rx, ry, ow.w, ow.h))
                        pygame.draw.line(self.canvas, (235, 250, 255), (rx, ry), (rx + ow.w - 1, ry), 1)

            for ap in self.level.ambient_props:
                ap.draw(self.canvas, cx, cy)
            for gf in self.level.gravity_fields:
                gf.draw(self.canvas, cx, cy)
            for cb in self.level.crumble_blocks:
                cb.draw(self.canvas, cx, cy, biome=self.level.biome)
            for bw in self.level.breakables:
                bw.draw(self.canvas, cx, cy, biome=self.level.biome)
            for entity_list in (
                self.level.winds,
                self.level.conveyors,
                self.level.switches,
                self.level.lasers,
                self.level.moving_platforms,
                self.level.crystals,
                self.level.bounce_orbs,
                self.level.knock_props,
                self.level.collectibles,
                self.level.rats,
                self.projectiles,
                self.afterimages,
            ):
                for ent in entity_list:
                    ent.draw(self.canvas, cx, cy)
            if self.state != "LEVEL_TRANSITION":
                self.player.draw(self.canvas, cx, cy)
            for part in self.particles:
                part.draw(self.canvas, cx, cy)
            for ft in self.floating_texts:
                draw_text_outlined(
                    self.canvas,
                    ft.text,
                    self.font_sm,
                    ft.color,
                    int(round(ft.x - cx)),
                    int(round(ft.y - cy)),
                    shadow_offset=1,
                )

            if self.state != "LEVEL_TRANSITION":
                draw_hud(self.canvas, self, NUM_LEVELS)

            if self.state == "PLAYING" and self.narrator.caption:
                caption = self.narrator.caption
                x = VIRTUAL_WIDTH // 2
                y = self.caption_y
                width = self.font_sm.size(caption)[0] + 16
                self.canvas.fill(INK, (x-width//2, y-3, width, 18))
                draw_text_pop(self.canvas, caption, self.font_sm, CREAM, x, y)
            if self.state == "PLAYING":
                for fish in self.level.collectibles:
                    if (not fish.collected and not fish.following
                            and abs(fish.x - self.player.x) < 85 and abs(fish.y - self.player.y) < 80):
                        label = "BITE"
                        if not self.touch.should_show(self.settings.touch_mode):
                            label += " " + self.settings.format_binding("attack")
                        label_y = fish.y-cy-23 if fish.y-cy > 65 else fish.y-cy+12
                        draw_text_pop(self.canvas, label, self.font_sm, COL_GOLD,
                                      round(fish.x-cx), round(label_y), shadow_offset=1)
            if self.state == "PLAYING" and self.touch.should_show(self.settings.touch_mode):
                self.touch.draw(self.canvas, self.font_sm, self.player.has_dash)

            if self.state == "LEVEL_TRANSITION":
                draw_level_transition(self.canvas, self, NUM_LEVELS)
            elif self.state == "PAUSED":
                sfx_label = "OFF" if self.settings.muted else "ON"
                draw_overlay(
                    self.canvas,
                    self.font_lg,
                    self.font_md,
                    "PAUSED",
                    [
                        ("Resume Game (ESC/P)", COL_UI_TEXT),
                        ("Settings / Keybinds (S)", COL_DASH_READY),
                        ("Restart Stage (R)", COL_UI_TEXT),
                        (f"Sound Effects: {sfx_label} (M)", COL_GOLD),
                        ("Save & Quit to Title (Q)", COL_CAT_WHITE),
                        ("Stage Select (1-15)", (170, 230, 255)),
                    ],
                    selected_idx=self.pause_menu_index,
                    button_mode=True,
                )
            elif self.state == "VICTORY":
                ending.draw_ending(self.canvas, self, still=True)
                mins = int(self.run_time // 60)
                secs = self.run_time % 60
                fish_n = len(self.collected_fish_ids)
                rank = "S" if fish_n == NUM_LEVELS and self.deaths <= 5 else ("A" if fish_n >= 10 else "B")
                draw_overlay(
                    self.canvas,
                    self.font_lg,
                    self.font_md,
                    "RAT EMPEROR DEFEATED!",
                    [
                        ("Sewers -> Subway -> City -> Launch -> Space", COL_DASH_READY),
                        (f"Clear Time : {mins:02d}:{secs:04.1f}   |   Hunter Rank: {rank}", COL_UI_TEXT),
                        (f"Rats Hunted: {self.rats_hunted}   |   Fish Treats: {fish_n} / {NUM_LEVELS}", COL_GOLD),
                        (f"Deaths     : {self.deaths}   |   Journey Complete!", COL_RAT_MUTANT),
                        ("Press SPACE or ENTER to Play Again", COL_UI_TEXT),
                    ],
                )
        if not self.headless:
            scaled = pygame.transform.scale(self.canvas, self.screen.get_size())
            self.screen.blit(scaled, (0, 0))
            pygame.display.flip()

    def _open_settings(self, return_state: str) -> None:
        self.settings_return_state = return_state
        self.settings_index = 0
        self.settings_listening = False
        self.state = "SETTINGS"

    def _toggle_mute(self) -> None:
        self.settings.muted = not self.settings.muted
        self.sound.sync_muted(self.settings.muted)
        self.settings.save()

    def _activate_title_option(self, opt_id: str) -> None:
        if opt_id != "delete_save":
            self.sound.play("confirm")
        if opt_id == "continue":
            self.continue_saved_game()
        elif opt_id == "new_game":
            self.start_new_game()
        elif opt_id == "settings":
            self.confirm_delete_save = False
            self._open_settings("TITLE")
        elif opt_id == "delete_save":
            if self.confirm_delete_save:
                self._delete_save()
                self.sound.play("rat_hit")
            else:
                self.confirm_delete_save = True
                self.sound.play("cursor")

    def _handle_title_key(self, key: int) -> bool:
        options = self._title_menu_options()
        n_opts = len(options)
        if key in (pygame.K_UP, pygame.K_w):
            self.title_menu_index = (self.title_menu_index - 1) % n_opts
            self.confirm_delete_save = False
            self.sound.play("cursor")
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.title_menu_index = (self.title_menu_index + 1) % n_opts
            self.confirm_delete_save = False
            self.sound.play("cursor")
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_z):
            opt_id, _ = options[self.title_menu_index]
            self._activate_title_option(opt_id)
        elif key == pygame.K_ESCAPE:
            if self.confirm_delete_save:
                self.confirm_delete_save = False
            else:
                return False
        return True

    def _activate_settings_row(self, idx: int) -> None:
        num_actions = len(ACTION_LABELS)
        if idx < num_actions:
            self.settings_listening = True
        elif idx == num_actions:
            self._toggle_mute()
        elif idx == num_actions + 1:
            self.settings.cycle_touch_mode()
            self.sound.play("cursor")
        elif idx == num_actions + 2:
            self.settings.reset_defaults()
            self.sound.play("checkpoint")
        elif idx == num_actions + 3:
            self._cycle_skin()
            self.sound.play("crystal")
        elif idx == num_actions + 4:
            self.settings.cycle_screen_shake()
            self.sound.play("cursor")
        elif idx == num_actions + 5:
            self.settings.toggle_assist_mode()
            self.player.max_health = 5 if self.settings.assist_mode else MAX_HEALTH
            self.player.health = min(self.player.max_health, self.player.health)
            self.sound.play("checkpoint")
        else:
            self.state = self.settings_return_state

    def _handle_settings_key(self, key: int) -> None:
        num_actions = len(ACTION_LABELS)
        total_rows = num_actions + 7
        if self.settings_listening:
            if key != pygame.K_ESCAPE:
                action, _ = ACTION_LABELS[self.settings_index]
                self.settings.rebind(action, key)
                self.sound.play("crystal")
            self.settings_listening = False
            return

        if key in (pygame.K_UP, pygame.K_w):
            self.settings_index = (self.settings_index - 1) % total_rows
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.settings_index = (self.settings_index + 1) % total_rows
        elif key == pygame.K_ESCAPE:
            self.state = self.settings_return_state
        elif key in (pygame.K_SPACE, pygame.K_RETURN):
            self._activate_settings_row(self.settings_index)

    def _handle_tap(self, pos: tuple[float, float]) -> None:
        tx, ty = pos
        if self.state == "TITLE":
            options = self._title_menu_options()
            for idx, (opt_id, _) in enumerate(options):
                rect = option_rect(idx, len(options))
                if rect.collidepoint(tx, ty):
                    self.touch.clear()
                    self.title_menu_index = idx
                    self._activate_title_option(opt_id)
                    return
        elif self.state == "SETTINGS":
            panel_x, panel_y, panel_w, panel_h, start_y, row_h = self._settings_layout()
            panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
            if self._settings_back_rect().collidepoint(tx, ty) or not panel_rect.collidepoint(tx, ty):
                self.touch.clear()
                self.settings_listening = False
                self.state = self.settings_return_state
                return
            total_rows = len(ACTION_LABELS) + 7
            for idx in range(total_rows):
                rect = pygame.Rect(panel_x + 10, start_y + idx * row_h, panel_w - 20, row_h)
                if rect.collidepoint(tx, ty):
                    self.settings_index = idx
                    self.settings_listening = False
                    self._activate_settings_row(idx)
                    return
        elif self.state == "STAGE_SELECT":
            panel_rect = pygame.Rect(30, 12, 420, 244)
            if self._stage_select_back_rect().collidepoint(tx, ty) or not panel_rect.collidepoint(tx, ty):
                self.touch.clear()
                self.state = self.stage_select_return
                return
            for i in range(NUM_LEVELS):
                col_i, row_i = i // 5, i % 5
                rect = pygame.Rect(44 + col_i * 134, 46 + row_i * 34, 126, 28)
                if rect.collidepoint(tx, ty):
                    self.stage_select_index = i
                    if i <= self.unlocked_level:
                        self.load_stage(i)
                        self.state = "PLAYING"
                    return
        elif self.state == "PLAYING" and self.touch.should_show(self.settings.touch_mode):
            if RECT_PAUSE.collidepoint(tx, ty):
                self.touch.clear()
                self.pause_menu_index = 0
                self.narrator.stop(self.sound)
                self.state = "PAUSED"
            elif RECT_RESTART.collidepoint(tx, ty):
                self.touch.clear()
                self.restart_current_stage()
        elif self.state == "PAUSED":
            for idx in range(6):
                if overlay_button_rect(idx).collidepoint(tx, ty):
                    self.pause_menu_index = idx
                    self._activate_pause_option(idx)
                    return
        elif self.state == "LEVEL_TRANSITION":
            self._finish_level_transition()
        elif self.state == "ENDING":
            self._finish_ending()
        elif self.state == "VICTORY":
            self.start_new_game()

    def _activate_pause_option(self, idx: int) -> None:
        if idx == 0:
            self.state = "PLAYING"
        elif idx == 1:
            self._open_settings("PAUSED")
        elif idx == 2:
            self.state = "PLAYING"
            self.restart_current_stage()
        elif idx == 3:
            self._toggle_mute()
        elif idx == 4:
            self._write_save()
            self.title_menu_index = 0
            self.confirm_delete_save = False
            self.state = "TITLE"
            self.title_time = 0.0
            self.sound.set_act(TITLE_THEME)
        elif idx == 5:
            self.stage_select_index = self.level_index
            self.stage_select_return = "PAUSED"
            self.state = "STAGE_SELECT"

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle a single pygame event. Returns False if the game should quit."""
        if event.type == pygame.QUIT:
            if self.state in ("PLAYING", "PAUSED", "LEVEL_TRANSITION"):
                self._write_save()
            return False

        is_tap, tap_pos = self.touch.handle_event(event, self.screen.get_size())
        if is_tap or event.type == pygame.KEYDOWN:
            self.sound.ensure_initialized()

        if is_tap and tap_pos is not None:
            self._handle_tap(tap_pos)
            return True

        if event.type != pygame.KEYDOWN:
            return True

        if self.state == "TITLE":
            if event.key == pygame.K_TAB:
                self.stage_select_index = min(self.unlocked_level, self.level_index)
                self.stage_select_return = "TITLE"
                self.state = "STAGE_SELECT"
                return True
            return self._handle_title_key(event.key)
        if self.state == "SETTINGS":
            self._handle_settings_key(event.key)
        elif self.state == "STAGE_SELECT":
            if event.key == pygame.K_ESCAPE:
                self.state = self.stage_select_return
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.stage_select_index = (self.stage_select_index - 1) % NUM_LEVELS
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.stage_select_index = (self.stage_select_index + 1) % NUM_LEVELS
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.stage_select_index = (self.stage_select_index - 5) % NUM_LEVELS
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.stage_select_index = (self.stage_select_index + 5) % NUM_LEVELS
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.stage_select_index <= self.unlocked_level:
                self.load_stage(self.stage_select_index)
                self.state = "PLAYING"
        elif self.state == "PLAYING":
            if self.settings.matches_event_key(event.key, "pause") or event.key == pygame.K_ESCAPE:
                self.touch.clear()
                self.pause_menu_index = 0
                self.narrator.stop(self.sound)
                self.state = "PAUSED"
            elif self.settings.matches_event_key(event.key, "restart"):
                self.restart_current_stage()
            elif event.key == pygame.K_m:
                self._toggle_mute()
        elif self.state == "PAUSED":
            if event.key == pygame.K_UP:
                self.pause_menu_index = (self.pause_menu_index - 1) % 6
            elif event.key == pygame.K_DOWN:
                self.pause_menu_index = (self.pause_menu_index + 1) % 6
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_pause_option(self.pause_menu_index)
            elif self.settings.matches_event_key(event.key, "pause") or event.key in (pygame.K_ESCAPE, pygame.K_p):
                self._activate_pause_option(0)
            elif event.key == pygame.K_s:
                self._activate_pause_option(1)
            elif self.settings.matches_event_key(event.key, "restart") or event.key == pygame.K_r:
                self._activate_pause_option(2)
            elif event.key == pygame.K_m:
                self._activate_pause_option(3)
            elif event.key == pygame.K_q:
                self._activate_pause_option(4)
        elif self.state == "LEVEL_TRANSITION" and event.key in (pygame.K_SPACE, pygame.K_RETURN):
            self._finish_level_transition()
        elif self.state == "ENDING":
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                self._finish_ending()
            elif event.key == pygame.K_m:
                self._toggle_mute()
        elif self.state == "VICTORY":
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self.start_new_game()
            elif event.key == pygame.K_ESCAPE:
                return False
        return True

    async def run_async(self) -> None:
        """Asynchronous main loop compatible with desktop Python and browser Pygbag."""
        running = True
        web_signaled = False
        while running:
            dt = min(0.033, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if not self.handle_event(event):
                    running = False

            inp = self._gather_input() if self.state == "PLAYING" else InputState()
            self.step(dt, inp)
            self.render()
            if not web_signaled and sys.platform == "emscripten":
                web_signaled = True
                try:
                    import platform
                    # Avoid Python mangling a double-underscore attribute inside Game.
                    setattr(platform.window, "__cathunter_ready", True)
                except Exception:
                    print("CH: first frame")
            await asyncio.sleep(0)

        pygame.quit()

    def run(self) -> None:
        asyncio.run(self.run_async())


def main() -> None:
    game = Game(headless=False)
    game.run()
