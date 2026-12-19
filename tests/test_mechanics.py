"""Unit tests for CatHunter mechanics, enemies, 15 levels, transitions, and rendering."""

from __future__ import annotations

from collections import deque
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter import storage
from cathunter.constants import COL_CAT_COLLAR, MAX_STAMINA, VIRTUAL_HEIGHT, VIRTUAL_WIDTH
from cathunter.entities import BounceOrb, InputState, MutatedRat, Player, Projectile, RAT_SPECS
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, _RAW_LEVELS, load_level
from cathunter.settings import SettingsManager
from cathunter.sound import SoundManager
from cathunter.sprites import draw_tuxedo_cat
from cathunter.touch import (
    BTN_CLIMB,
    BTN_DASH,
    BTN_JUMP,
    DPAD_CENTER,
    RECT_PAUSE,
    RECT_RESTART,
    TouchController,
)


class TestCatHunterMechanics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_all_15_levels_load_validly(self) -> None:
        self.assertEqual(NUM_LEVELS, 15)
        total_fish = 0
        prev_alt = -1.0
        for i in range(NUM_LEVELS):
            lvl = load_level(i)
            self.assertGreater(lvl.width, 480)
            self.assertGreater(lvl.altitude, prev_alt)
            prev_alt = lvl.altitude
            self.assertIsNotNone(lvl.exit_rect, f"Level {i + 1} missing exit")
            self.assertGreater(len(lvl.rats), 0, f"Level {i + 1} has no mutated rats")
            total_fish += len(lvl.collectibles)
            for mp in lvl.moving_platforms:
                self.assertFalse(
                    any(mp.rect.colliderect(s) for s in lvl.solid_rects),
                    f"Level {i + 1} moving platform overlaps solid wall",
                )
        self.assertEqual(total_fish, 15)
        self.assertEqual(load_level(0).biome, "sewer")
        self.assertEqual(load_level(3).biome, "industrial")
        self.assertEqual(load_level(6).biome, "city")
        self.assertEqual(load_level(9).biome, "aerospace")
        self.assertEqual(load_level(10).biome, "clouds")
        self.assertEqual(load_level(13).biome, "space")
        self.assertEqual(load_level(14).biome, "space")

    def test_coyote_time_and_jump_buffer(self) -> None:
        floor = [pygame.Rect(0, 100, 80, 16)]
        player = Player(70, 86)
        particles = []
        afterimages = []

        player.update(1 / 60, InputState(), floor, particles, afterimages)
        self.assertTrue(player.on_ground)

        for _ in range(12):
            player.update(1 / 60, InputState(move_x=1), floor, particles, afterimages)
        self.assertFalse(player.on_ground)
        self.assertGreater(player.coyote_timer, 0.0)

        ev = player.update(1 / 60, InputState(move_x=1, jump_pressed=True, jump_held=True), floor, particles, afterimages)
        self.assertTrue(ev.get("jump"))
        self.assertLess(player.vy, -150.0)

    def test_eight_dir_dash_and_refill(self) -> None:
        floor = [pygame.Rect(0, 200, 400, 16)]
        player = Player(100, 150)
        particles = []
        afterimages = []

        ev = player.update(
            1 / 60,
            InputState(move_x=1, move_y=-1, dash_pressed=True),
            floor,
            particles,
            afterimages,
        )
        self.assertTrue(ev.get("dash"))
        self.assertTrue(player.is_dashing)
        self.assertFalse(player.has_dash)
        self.assertGreater(player.vx, 150.0)
        self.assertLess(player.vy, -150.0)

        self.assertTrue(player.refill_dash())
        self.assertTrue(player.has_dash)
        self.assertEqual(player.stamina, MAX_STAMINA)

    def test_wall_jump_and_climb(self) -> None:
        wall = [pygame.Rect(100, 0, 16, 240)]
        player = Player(88, 120)
        particles = []
        afterimages = []

        start_y = player.y
        for _ in range(10):
            player.update(1 / 60, InputState(move_x=1, move_y=-1, grab_held=True), wall, particles, afterimages)
        self.assertTrue(player.climbing)
        self.assertLess(player.y, start_y)
        self.assertLess(player.stamina, MAX_STAMINA)

        ev = player.update(1 / 60, InputState(jump_pressed=True, jump_held=True), wall, particles, afterimages)
        self.assertTrue(ev.get("walljump"))
        self.assertLess(player.vx, 0.0)
        self.assertLess(player.vy, -150.0)

    def _make_game(self, tmp: str) -> Game:
        return Game(
            headless=True,
            settings_path=Path(tmp) / "settings.json",
            save_path=Path(tmp) / "save.json",
        )

    def test_rat_combat_stomp_vs_spiked_hulk_vs_bite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0
            # Combat behavior is independent of the tutorial's platform layout.
            game.level.solid_rects = [pygame.Rect(0, 240, 480, 16)]
            game.level.spikes = []
            game.level.acid_rects = []
            game.level.breakables = []
            game.level.knock_props = []

            stalker = MutatedRat(100, 240, kind="stalker")
            game.level.rats = [stalker]
            game.player.x = 100.0
            game.player.vy = 90.0
            game.player.on_ground = False
            game.player.y = stalker.y - game.player.h + 2
            game.step(1 / 60, InputState())
            self.assertFalse(stalker.alive)
            self.assertEqual(game.rats_hunted, 1)
            self.assertLess(game.player.vy, -150.0)

            hulk = MutatedRat(100, 240, kind="hulk")
            game.level.rats = [hulk]
            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.health = 3
            game.player.dash_timer = 0.0
            game.player.x = 100.0
            game.player.vy = 90.0
            game.player.y = hulk.y - game.player.h + 2
            game.step(1 / 60, InputState())
            self.assertTrue(hulk.alive)
            self.assertEqual(game.player.health, 2)

            # Dedicated Bite Attack kills spiked Hulk
            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.bite_cooldown_timer = 0.0
            game.player.x = hulk.x - game.player.w - 2
            game.player.y = hulk.y
            game.step(1 / 60, InputState(move_x=1, attack_pressed=True))
            self.assertTrue(game.player.is_biting)
            self.assertEqual(game.player._current_anim_state(), "bite")
            self.assertEqual(hulk.hp, 0)
            self.assertFalse(hulk.alive)

            # Dashing alone does not defeat spiked rats anymore
            astro = MutatedRat(140, 240, kind="astro_rat")
            game.level.rats = [astro]
            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.combat_invuln_timer = 0.0
            game.player.bite_timer = 0.0
            game.player.has_dash = True
            game.player.x = astro.x - game.player.w + 2
            game.player.y = astro.y
            game.step(1 / 60, InputState(move_x=1, dash_pressed=True))
            self.assertTrue(astro.alive)

            # Only bosses take multiple bites (7 for rat_king, 10 for final rat_overlord); regular rats die in 1 hit
            for kind, spec in RAT_SPECS.items():
                if kind == "rat_king":
                    self.assertEqual(spec[2], 7)
                elif kind == "rat_overlord":
                    self.assertEqual(spec[2], 10)
                else:
                    self.assertEqual(spec[2], 1)

    def test_elevation_rat_variants_and_abilities(self) -> None:
        solids = [pygame.Rect(0, 200, 400, 16)]
        player_rect = pygame.Rect(220, 186, 12, 14)

        # Winged rat hovers without falling
        winged = MutatedRat(140, 120, kind="winged")
        start_y = winged.y
        projs: list[Projectile] = []
        for _ in range(15):
            winged.update(1 / 60, solids, player_rect, projs)
        self.assertLess(abs(winged.y - start_y), 25.0)

        # Storm rat fires twin lightning projectiles
        storm = MutatedRat(140, 200, kind="storm_rat")
        storm.action_timer = 0.02
        projs.clear()
        storm.update(1 / 30, solids, player_rect, projs)
        self.assertEqual(len(projs), 2)

        # Astro rat has spiked top and fires zero-gravity plasma bolt
        astro = MutatedRat(140, 200, kind="astro_rat")
        self.assertTrue(astro.spiked_top)
        astro.action_timer = 0.02
        projs.clear()
        astro.update(1 / 30, solids, player_rect, projs)
        self.assertEqual(len(projs), 1)
        self.assertEqual(projs[0].gravity, 0.0)

    def test_level_transition_animation_and_cat_bowl_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            # Activate cat food bowl checkpoint
            cp = game.level.checkpoints[0]
            game.player.x = float(cp.x)
            game.player.y = float(cp.y)
            game.step(1 / 60, InputState())
            self.assertIn(0, game.activated_checkpoints)

            # Enter exit portal -> triggers LEVEL_TRANSITION animation, then loads stage 2
            game.player.x = float(game.level.exit_rect.x)
            game.player.y = float(game.level.exit_rect.y)
            game.step(1 / 60, InputState())
            self.assertEqual(game.state, "LEVEL_TRANSITION")
            game.render()

            # Advance through full transition animation
            for _ in range(int(game.transition_duration * 60) + 2):
                game.step(1 / 60, InputState())
                game.render()
            self.assertEqual(game.state, "PLAYING")
            self.assertEqual(game.level_index, 1)

    def test_stage_15_space_overlord_unlocks_victory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.load_stage(14)
            self.assertEqual(game.level.biome, "space")
            boss = next(r for r in game.level.rats if r.kind == "rat_overlord")
            self.assertEqual(boss.max_hp, 10)
            self.assertTrue(game.level.requires_boss_clear)
            game.player.x = float(game.level.exit_rect.x)
            game.player.y = float(game.level.exit_rect.y)
            game.step(1 / 60, InputState())
            self.assertEqual(game.state, "PLAYING")
            for _ in range(9):
                boss.invuln_timer = 0.0
                self.assertFalse(boss.take_damage(1))
            boss.invuln_timer = 0.0
            self.assertTrue(boss.take_damage(1))
            game.player.x = float(game.level.exit_rect.x)
            game.player.y = float(game.level.exit_rect.y)
            game.step(1 / 60, InputState())
            self.assertEqual(game.state, "VICTORY")

    def test_headless_render_all_states_and_biomes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            for state in ("TITLE", "SETTINGS", "PLAYING", "PAUSED", "VICTORY"):
                game.state = state
                if state == "PLAYING":
                    for idx in (0, 3, 6, 10, 14):
                        game.load_stage(idx)
                        game.step(1 / 60, InputState(move_x=1))
                        game.render()
                else:
                    game.render()

    def test_main_menu_settings_keybinds_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "settings.json"
            game = Game(headless=True, settings_path=cfg, save_path=Path(tmp) / "save.json")
            self.assertEqual(game.state, "TITLE")
            self.assertEqual(game.title_menu_index, 0)

            # Move down to SETTINGS and open it
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
            self.assertEqual(game.title_menu_index, 1)
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.state, "SETTINGS")

            # Rebind Move Left (index 0) to K_q
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertTrue(game.settings_listening)
            game.render()
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q))
            self.assertFalse(game.settings_listening)
            self.assertEqual(game.settings.keybinds["move_left"], [pygame.K_q])
            self.assertTrue(cfg.exists())

            # Reload from disk and verify persistence
            reloaded = SettingsManager(path=cfg)
            self.assertEqual(reloaded.keybinds["move_left"], [pygame.K_q])

            # Conflict resolution: binding Jump (index 4) to K_q removes K_q from Move Left (swapping old jump key)
            game.settings_index = 4
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q))
            self.assertEqual(game.settings.keybinds["jump"], [pygame.K_q])
            self.assertNotIn(pygame.K_q, game.settings.keybinds["move_left"])

            # Toggle Touch Controls mode and Reset defaults, then go Back
            game.settings_index = 11  # Touch Controls
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.settings.touch_mode, "on")
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.settings.touch_mode, "off")

            game.settings_index = 12  # Reset to Defaults
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertIn(pygame.K_LEFT, game.settings.keybinds["move_left"])
            self.assertIn(pygame.K_SPACE, game.settings.keybinds["jump"])
            self.assertIn(pygame.K_c, game.settings.keybinds["attack"])
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            self.assertEqual(game.state, "TITLE")

    def test_rats_follow_predetermined_route_and_never_fall_in_cracks(self) -> None:
        # 1. Every rat in all 15 levels has predetermined patrol bounds and stays on its route
        for idx in range(NUM_LEVELS):
            lvl = load_level(idx)
            initial_y = {}
            for r in lvl.rats:
                self.assertIsNotNone(r.patrol_min_x, f"Level {idx + 1} rat missing patrol_min_x")
                self.assertIsNotNone(r.patrol_max_x, f"Level {idx + 1} rat missing patrol_max_x")
                self.assertLessEqual(r.patrol_min_x, r.patrol_max_x)
                initial_y[id(r)] = r.y

            projs: list[Projectile] = []
            # Simulate 5 seconds while placing a lure target near each platform
            for frame in range(300):
                for r in lvl.rats:
                    lure_rect = pygame.Rect(int(r.x + 48), int(r.y), 12, 14)
                    r.update(1 / 60, lvl.solid_rects, lure_rect, projs)
                    self.assertGreaterEqual(r.x, r.patrol_min_x - 0.01)
                    self.assertLessEqual(r.x, r.patrol_max_x + 0.01)
                    if r.kind not in ("winged", "wall_crawler", "zero_g", "rat_king", "rat_overlord"):
                        self.assertLessEqual(
                            r.y,
                            initial_y[id(r)] + 1.0,
                            f"Level {idx + 1} {r.kind} fell below platform!",
                        )
                    elif r.kind in ("winged", "wall_crawler", "zero_g"):
                        self.assertLessEqual(abs(r.y - initial_y[id(r)]), 30.0)

        # 2. Luring a blink rat and stalker rat from across a 2-tile crack keeps them on their ledge
        solids = [
            pygame.Rect(0, 160, 80, 16),   # Left ledge (x: 0..80)
            pygame.Rect(112, 160, 80, 16), # Right ledge across 32px crack
        ]
        stalker = MutatedRat(40, 160, kind="stalker", facing=1)
        stalker.set_patrol_bounds(2.0, 80 - stalker.w - 2.0)
        blink = MutatedRat(40, 160, kind="blink", facing=1)
        blink.set_patrol_bounds(2.0, 80 - blink.w - 2.0)
        blink.action_timer = 0.05

        lure_across_crack = pygame.Rect(120, 146, 12, 14)
        projs = []
        for _ in range(240):
            stalker.update(1 / 60, solids, lure_across_crack, projs)
            blink.update(1 / 60, solids, lure_across_crack, projs)
            self.assertLessEqual(stalker.y, 160 - stalker.h + 1.0)
            self.assertLessEqual(blink.y, 160 - blink.h + 1.0)
            self.assertLessEqual(stalker.x, stalker.patrol_max_x + 0.01)
            self.assertLessEqual(blink.x, blink.patrol_max_x + 0.01)

    def test_balloon_and_celeste_orb_launch_and_refill_dash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0

            balloon = BounceOrb(100.0, 180.0, kind="balloon")
            orb = BounceOrb(180.0, 180.0, kind="orb")
            game.level.bounce_orbs = [balloon, orb]

            # Touch balloon with spent dash -> launches high skyward & refills dash
            game.player.has_dash = False
            game.player.x = 94.0
            game.player.y = 174.0
            game.step(1 / 60, InputState())
            self.assertFalse(balloon.active)
            self.assertTrue(game.player.has_dash)
            balloon_vy = game.player.vy
            self.assertLess(balloon_vy, -320.0)

            # Touch Celeste bounce orb -> refills dash and launches, though less than a balloon
            game.hitstop_timer = 0.0
            game.player.has_dash = False
            game.player.x = 174.0
            game.player.y = 174.0
            game.step(1 / 60, InputState())
            self.assertFalse(orb.active)
            self.assertTrue(game.player.has_dash)
            orb_vy = game.player.vy
            self.assertLess(orb_vy, -255.0)
            self.assertLess(balloon_vy, orb_vy)  # More negative vy = higher bounce from balloons
            peak_y = game.player.y
            for _ in range(25):
                game.step(1 / 60, InputState())
                peak_y = min(peak_y, game.player.y)
            self.assertLess(peak_y, 145.0)

    def test_level_14_balloon_orb_chain_is_playable(self) -> None:
        lvl = load_level(13)
        solids = list(lvl.solid_rects)
        p = Player(57 * 16, 178.0)
        p.on_ground = True
        p.has_dash = True

        balloon = next(o for o in lvl.bounce_orbs if int(o.x // 16) == 59)
        orb = next(o for o in lvl.bounce_orbs if int(o.x // 16) == 62)

        hit_balloon = False
        for f in range(45):
            p.update(1 / 60, InputState(move_x=1, jump_pressed=(f < 10)), solids, [], [])
            if p.rect.colliderect(balloon.rect):
                hit_balloon = True
                break
        self.assertTrue(hit_balloon)

        p.bounce(-335.0, refill=True)
        hit_orb = False
        for _ in range(60):
            p.update(1 / 60, InputState(move_x=1), solids, [], [])
            if p.rect.colliderect(orb.rect):
                hit_orb = True
                break
        self.assertTrue(hit_orb)

        p.bounce(-268.0, refill=True)
        landed_right = False
        for f in range(70):
            p.update(1 / 60, InputState(move_x=1, dash_pressed=(f == 18)), solids, [], [])
            if p.on_ground and 68 * 16 <= p.x <= 73 * 16:
                landed_right = True
                break
        self.assertTrue(landed_right)

    def test_all_15_levels_uniform_rows_and_reachable(self) -> None:
        # Later levels include balloons (Towers/Clouds) and Celeste bounce orbs (Clouds/Space)
        self.assertGreater(len(load_level(6).bounce_orbs), 0)
        self.assertGreater(len(load_level(14).bounce_orbs), 0)

        for idx, spec in enumerate(_RAW_LEVELS):
            g = spec["map"]
            lens = {len(r) for r in g}
            self.assertEqual(len(lens), 1, f"Level {idx + 1} has inconsistent row widths: {lens}")

            h, w = len(g), len(g[0])
            solids = {(x, y) for y in range(h) for x in range(w) if g[y][x] == "#"}
            oneways = {(x, y) for y in range(h) for x in range(w) if g[y][x] == "-"}
            crumble = {(x, y) for y in range(h) for x in range(w) if g[y][x] == "C"}
            hazards = {(x, y) for y in range(h) for x in range(w) if g[y][x] in "^~"}
            standable = solids | oneways | crumble
            boosters = {(x, y) for y in range(h) for x in range(w) if g[y][x] in "DJQX"}

            # Every TideWater must sit inside left/right solid basin walls (no floating water!)
            for td in spec.get("tides", ()):
                gx0 = int(td[0] // 16)
                gx1 = int((td[0] + td[1]) // 16) - 1
                rim_y = int(td[2] // 16) - 1
                self.assertIn((gx0 - 1, rim_y), solids, f"Level {idx + 1} tide lacks left basin wall at col {gx0 - 1}")
                self.assertIn((gx1 + 1, rim_y), solids, f"Level {idx + 1} tide lacks right basin wall at col {gx1 + 1}")

            for sw in spec.get("switches", ()):
                for bx, by, bw, _bh in sw[4]:
                    for gx in range(int(bx // 16), int((bx + bw - 1) // 16) + 1):
                        standable.add((gx, int(by // 16)))

            for wx, wy, ww, wh, _fx, fy in spec.get("winds", ()):
                if fy < -500:
                    for gx in range(int(wx // 16), int((wx + ww - 1) // 16) + 1):
                        for gy in range(max(1, int(wy // 16)), min(h - 1, int((wy + wh) // 16) + 1)):
                            boosters.add((gx, gy))

            for mp in spec["moving"]:
                mx0, my0, mw, _, mx1, my1 = mp[:6]
                for mx, my in ((mx0, my0), (mx1, my1)):
                    for gx in range(int(mx // 16), int((mx + mw - 1) // 16) + 1):
                        standable.add((gx, int(my // 16)))

            start = None
            targets: list[tuple[str, int, int]] = []
            for y in range(h):
                for x in range(w):
                    if g[y][x] == "P":
                        start = (x, y)
                    if g[y][x] in "KFE":
                        targets.append((g[y][x], x, y))

            self.assertIsNotNone(start, f"Level {idx + 1} missing P spawn")
            visited = {start}
            q = deque([start])

            def _free(cx: int, cy: int) -> bool:
                return 0 < cx < w - 1 and 0 < cy < h - 1 and (cx, cy) not in solids and (cx, cy) not in hazards

            while q:
                cx, cy = q.popleft()
                grounded = (cx, cy + 1) in standable
                on_wall = any((cx + d, cy) in solids for d in (-1, 1))
                in_b = (cx, cy) in boosters
                if _free(cx, cy + 1) and (cx, cy + 1) not in visited:
                    visited.add((cx, cy + 1))
                    q.append((cx, cy + 1))
                for dx in (-1, 1):
                    nx = cx + dx
                    if _free(nx, cy) and (grounded or in_b or _free(nx, cy + 1) or (nx, cy + 1) in standable):
                        if (nx, cy) not in visited:
                            visited.add((nx, cy))
                            q.append((nx, cy))
                if on_wall or in_b:
                    for dy in (1, 2):
                        if all(_free(cx, cy - k) for k in range(1, dy + 1)) and (cx, cy - dy) not in visited:
                            visited.add((cx, cy - dy))
                            q.append((cx, cy - dy))
                if grounded or in_b or on_wall:
                    max_up = 4 if in_b else (3 if on_wall else 2)
                    max_h = 5 if in_b else 4
                    for sgn in (-1, 1):
                        for up in range(1, max_up + 1):
                            if not all(_free(cx, cy - k) for k in range(1, up + 1)):
                                break
                            if (cx, cy - up) not in visited:
                                visited.add((cx, cy - up))
                                q.append((cx, cy - up))
                            for step_x in range(1, max_h + 1):
                                nx = cx + sgn * step_x
                                if not _free(nx, cy - up):
                                    break
                                if (nx, cy - up) not in visited:
                                    visited.add((nx, cy - up))
                                    q.append((nx, cy - up))
                        for step_x in range(1, max_h + 1):
                            nx = cx + sgn * step_x
                            if not _free(nx, cy):
                                break
                            if (nx, cy) not in visited:
                                visited.add((nx, cy))
                                q.append((nx, cy))

            for ch, tx, ty in targets:
                self.assertIn((tx, ty), visited, f"Level {idx + 1} target {ch} at ({tx},{ty}) unreachable!")

    def test_reduced_stamina_and_land_climb_dash_animations(self) -> None:
        self.assertLessEqual(MAX_STAMINA, 18.0)
        floor = [pygame.Rect(0, 160, 200, 16)]
        wall = [pygame.Rect(100, 0, 16, 160)]
        solids = floor + wall
        particles = []
        afterimages = []

        # 1. Landing animation triggers on touchdown
        p = Player(40, 110)
        while not p.on_ground:
            p.update(1 / 60, InputState(), solids, particles, afterimages)
        self.assertGreater(p.land_timer, 0.0)
        self.assertEqual(p._current_anim_state(), "land")

        # 2. Active climbing uses climb_move and depletes halved stamina quickly (~0.35s)
        p2 = Player(88, 120)
        for _ in range(5):
            p2.update(1 / 60, InputState(move_x=1, move_y=-1, grab_held=True), solids, particles, afterimages)
        self.assertEqual(p2._current_anim_state(), "climb_move")
        depleted = False
        for _ in range(30):
            p2.update(1 / 60, InputState(move_x=1, move_y=-1, grab_held=True), solids, particles, afterimages)
            if p2.stamina == 0.0:
                depleted = True
                break
        self.assertTrue(depleted)
        self.assertFalse(p2.climbing)

        # 3. Directional dash states
        p3 = Player(40, 100)
        p3.update(1 / 60, InputState(move_x=0, move_y=-1, dash_pressed=True), solids, particles, afterimages)
        self.assertEqual(p3._current_anim_state(), "dash_up")
        p3.refill_dash()
        p3.dash_cooldown_timer = 0.0
        p3.dash_timer = 0.0
        p3.update(1 / 60, InputState(move_x=1, move_y=-1, dash_pressed=True), solids, particles, afterimages)
        self.assertEqual(p3._current_anim_state(), "dash_diag_up")
        p3.refill_dash()
        p3.dash_cooldown_timer = 0.0
        p3.dash_timer = 0.0
        p3.update(1 / 60, InputState(move_x=0, move_y=1, dash_pressed=True), solids, particles, afterimages)
        self.assertEqual(p3._current_anim_state(), "dash_down")

    def test_save_continue_new_game_delete_and_title_biome(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "settings.json"
            save_file = Path(tmp) / "save.json"

            # 1. Fresh launch with no save: 2 options, default sewer preview
            g1 = Game(headless=True, settings_path=cfg, save_path=save_file)
            self.assertIsNone(g1.saved_run)
            self.assertEqual([o[0] for o in g1._title_menu_options()], ["new_game", "settings"])
            self.assertEqual(g1._preview_level.biome, "sewer")

            # 2. Start game, advance to Stage 11 (Clouds), bank fish, save persists to disk
            g1.start_new_game()
            g1.load_stage(10)
            g1.collected_fish_ids.add("fish_10_49_3")
            g1._write_save()
            self.assertTrue(save_file.exists())

            # 3. Relaunch in a fresh Game instance -> loads Stage 11 & shows Clouds background on Title
            g2 = Game(headless=True, settings_path=cfg, save_path=save_file)
            self.assertIsNotNone(g2.saved_run)
            self.assertEqual(g2.saved_run.level_index, 10)
            self.assertEqual(g2._preview_level.biome, "clouds")
            self.assertEqual(
                [o[0] for o in g2._title_menu_options()],
                ["continue", "new_game", "settings", "delete_save"],
            )
            g2.render()

            # 4. Continue restores Stage 11 and collected fish
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(g2.state, "PLAYING")
            self.assertEqual(g2.level_index, 10)
            self.assertIn("fish_10_49_3", g2.collected_fish_ids)

            # 5. Return to Title and delete save (with 2-step confirmation)
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q))
            self.assertEqual(g2.state, "TITLE")
            g2.title_menu_index = 3  # DELETE SAVE
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertTrue(g2.confirm_delete_save)
            self.assertTrue(save_file.exists())
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertFalse(save_file.exists())
            self.assertIsNone(g2.saved_run)
            self.assertEqual(g2._preview_level.biome, "sewer")
            self.assertEqual([o[0] for o in g2._title_menu_options()], ["new_game", "settings"])

            # 6. New Game after save exists starts fresh at Stage 1
            g2.start_new_game()
            g2.load_stage(14)
            g2._write_save()
            g2.state = "TITLE"
            g2.title_menu_index = 1  # NEW GAME
            g2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(g2.level_index, 0)
            self.assertEqual(g2.saved_run.level_index, 0)

    def test_touch_controls_multitouch_and_hud_taps(self) -> None:
        tc = TouchController()
        screen = (VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
        self.assertFalse(tc.should_show("auto"))
        self.assertTrue(tc.should_show("on"))
        self.assertFalse(tc.should_show("off"))

        # Multi-touch: spawn floating D-pad anywhere on left side (finger 1), drag right+up, hold Jump (2) + Dash (3)
        anchor_x, anchor_y = 80.0, 190.0
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERDOWN,
                finger_id=1,
                x=anchor_x / VIRTUAL_WIDTH,
                y=anchor_y / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertEqual(tc.dpad_anchor, (anchor_x, anchor_y))
        self.assertEqual((tc.move_x, tc.move_y), (0, 0))
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERMOTION,
                finger_id=1,
                x=(anchor_x + 24) / VIRTUAL_WIDTH,
                y=(anchor_y - 20) / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERDOWN,
                finger_id=2,
                x=BTN_JUMP[0] / VIRTUAL_WIDTH,
                y=BTN_JUMP[1] / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERDOWN,
                finger_id=3,
                x=BTN_DASH[0] / VIRTUAL_WIDTH,
                y=BTN_DASH[1] / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertTrue(tc.should_show("auto"))
        self.assertEqual((tc.move_x, tc.move_y), (1, -1))
        self.assertTrue(tc.jump_held)
        self.assertTrue(tc.dash_held)
        self.assertFalse(tc.grab_held)

        # Slide finger 2 up to Climb button
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERMOTION,
                finger_id=2,
                x=BTN_CLIMB[0] / VIRTUAL_WIDTH,
                y=BTN_CLIMB[1] / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertFalse(tc.jump_held)
        self.assertTrue(tc.grab_held)

        # Release all fingers
        for fid in (1, 2, 3):
            tc.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=fid), screen)
        self.assertEqual((tc.move_x, tc.move_y), (0, 0))
        self.assertIsNone(tc.dpad_anchor)
        self.assertFalse(tc.dash_held)
        self.assertFalse(tc.grab_held)

        # Verify floating D-pad locks & hides immediately on touch-down, keeps movement active, and reappears on release
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERDOWN,
                finger_id=4,
                x=40.0 / VIRTUAL_WIDTH,
                y=230.0 / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertEqual(tc.dpad_visibility, 0.0)
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERMOTION,
                finger_id=4,
                x=68.0 / VIRTUAL_WIDTH,
                y=230.0 / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertEqual(tc.move_x, 1)
        tc.update(1 / 60)
        self.assertEqual(tc.dpad_visibility, 0.0)
        self.assertEqual(tc.move_x, 1)
        tc.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=4), screen)
        self.assertEqual(tc.move_x, 0)
        self.assertIsNone(tc.dpad_anchor)
        for _ in range(30):
            tc.update(1 / 60)
        self.assertEqual(tc.dpad_visibility, 1.0)

        # Spawning at far top-left below HUD also works cleanly
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERDOWN,
                finger_id=5,
                x=30.0 / VIRTUAL_WIDTH,
                y=50.0 / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        tc.handle_event(
            pygame.event.Event(
                pygame.FINGERMOTION,
                finger_id=5,
                x=10.0 / VIRTUAL_WIDTH,
                y=72.0 / VIRTUAL_HEIGHT,
            ),
            screen,
        )
        self.assertEqual((tc.move_x, tc.move_y), (-1, 1))
        tc.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=5), screen)

        # Anchor locks in place while held even when sliding far past the circle, then unlocks on release
        tc.handle_event(
            pygame.event.Event(pygame.FINGERDOWN, finger_id=6, x=80.0 / VIRTUAL_WIDTH, y=170.0 / VIRTUAL_HEIGHT),
            screen,
        )
        tc.handle_event(
            pygame.event.Event(pygame.FINGERMOTION, finger_id=6, x=260.0 / VIRTUAL_WIDTH, y=170.0 / VIRTUAL_HEIGHT),
            screen,
        )
        self.assertEqual(tc.move_x, 1)
        self.assertEqual(tc.dpad_anchor, (80.0, 170.0))
        tc.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=6), screen)
        self.assertIsNone(tc.dpad_anchor)
        # Re-touching elsewhere on the left side spawns at the new location
        tc.handle_event(
            pygame.event.Event(pygame.FINGERDOWN, finger_id=7, x=150.0 / VIRTUAL_WIDTH, y=110.0 / VIRTUAL_HEIGHT),
            screen,
        )
        self.assertEqual(tc.dpad_anchor, (150.0, 110.0))
        tc.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=7), screen)

        # Verify in-game HUD touch buttons (Restart & Pause) and touch overlay render
        with tempfile.TemporaryDirectory() as tmp:
            game = Game(
                headless=True,
                settings_path=Path(tmp) / "settings.json",
                save_path=Path(tmp) / "save.json",
            )
            game.start_new_game()
            game.touch.touch_seen = True
            game.render()

            # Tap Restart pill
            game.player.x = 123.0
            game.handle_event(
                pygame.event.Event(
                    pygame.FINGERDOWN,
                    finger_id=10,
                    x=RECT_RESTART.centerx / VIRTUAL_WIDTH,
                    y=RECT_RESTART.centery / VIRTUAL_HEIGHT,
                )
            )
            game.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=10))
            self.assertEqual(game.deaths, 1)

            # Tap Pause pill
            game.handle_event(
                pygame.event.Event(
                    pygame.FINGERDOWN,
                    finger_id=11,
                    x=RECT_PAUSE.centerx / VIRTUAL_WIDTH,
                    y=RECT_PAUSE.centery / VIRTUAL_HEIGHT,
                )
            )
            game.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=11))
            self.assertEqual(game.state, "PAUSED")

    def test_storage_web_localstorage_and_sound_unlock(self) -> None:
        fake_store: dict[str, str] = {}

        class FakeLocalStorage:
            def getItem(self, key: str) -> str | None:
                return fake_store.get(key)

            def setItem(self, key: str, value: str) -> None:
                fake_store[key] = value

            def removeItem(self, key: str) -> None:
                fake_store.pop(key, None)

        with tempfile.TemporaryDirectory() as tmp:
            dummy_path = Path(tmp) / "unused.json"
            with (
                mock.patch.object(storage, "is_web_runtime", return_value=True),
                mock.patch.object(storage, "_get_local_storage", return_value=FakeLocalStorage()),
            ):
                self.assertIsNone(storage.read_text("k1", dummy_path))
                storage.write_text("k1", dummy_path, '{"ok":true}')
                self.assertEqual(storage.read_text("k1", dummy_path), '{"ok":true}')
                self.assertFalse(dummy_path.exists())
                self.assertTrue(storage.delete_entry("k1", dummy_path))
                self.assertIsNone(storage.read_text("k1", dummy_path))
                self.assertFalse(storage.delete_entry("k1", dummy_path))

        snd = SoundManager(enabled=False)
        snd.ensure_initialized()
        self.assertFalse(snd.enabled)

        # In Emscripten browser runtime, mixer init is deferred until first user gesture
        with mock.patch("cathunter.sound.sys.platform", "emscripten"):
            web_snd = SoundManager(enabled=True)
            self.assertFalse(web_snd.enabled)
        with mock.patch("cathunter.game.sys.platform", "emscripten"):
            web_font = Game._make_font(13)
            self.assertIsInstance(web_font, pygame.font.Font)

    def test_polish_web_html_injects_loading_screen(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "polish_web_html",
            Path(__file__).resolve().parent.parent / "scripts" / "polish_web_html.py",
        )
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)

        sample = (
            '<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">'
            '<meta name="viewport" content="height=device-height, initial-scale=1.0">'
            '<style>body { color: red; }</style></head>'
            '<body><div id="infobox">Loading</div><canvas id="canvas"></canvas></body></html>'
        )
        result = mod.polish_html(sample)
        self.assertIn('id="cathunter-loader"', result)
        self.assertIn("CAT HUNTER", result)
        self.assertIn("--cat: url(data:image/png;base64,", result)
        self.assertIn("--logo: url(data:image/png;base64,", result)
        self.assertIn("prefers-reduced-motion", result)
        self.assertIn('role="progressbar"', result)
        self.assertNotIn("Downloading Python", result)
        self.assertIn("touch-action: none;", result)
        self.assertIn("viewport-fit=cover", result)
        self.assertIn("orientation.lock", result)
        self.assertIn("orientationchange", result)
        self.assertIn("fitCanvas", result)
        self.assertNotIn("(vw / vh) > 2.6", result)
        self.assertNotIn("Tap for Fullscreen", result)
        self.assertIn("Rotate horizontally for fullscreen", result)
        self.assertIn("chUnlockAudio", result)
        self.assertIn("chPlaySfx", result)
        self.assertIn("audioSession", result)
        self.assertIn("capture: true", result)
        self.assertIn('id="infobox"', result)
        # Ensure canvas/infobox are queried dynamically inside callbacks (never null before body parses)
        tick_idx = result.index("setInterval(")
        self.assertGreater(result.index('document.getElementById("canvas")', tick_idx), tick_idx)
        self.assertGreater(result.index('document.getElementById("infobox")', tick_idx), tick_idx)
        # Idempotent if invoked twice
        self.assertEqual(result.count('id="cathunter-loader"'), 1)
        self.assertEqual(mod.polish_html(result), result)

    def test_web_loader_receives_first_render_signal(self) -> None:
        import asyncio
        import types

        window = types.SimpleNamespace()
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            frames = []
            with (
                mock.patch("cathunter.game.sys.platform", "emscripten"),
                mock.patch.dict("sys.modules", {"platform": types.SimpleNamespace(window=window)}),
                mock.patch("pygame.event.get", return_value=[pygame.event.Event(pygame.QUIT)]),
                mock.patch.object(game, "render", side_effect=lambda: frames.append(vars(window).copy())),
                mock.patch("pygame.quit"),
            ):
                asyncio.run(game.run_async())
            self.assertEqual(frames, [{}])
            self.assertTrue(getattr(window, "__cathunter_ready"))

    def test_level_hints_do_not_cover_platforms_or_each_other(self) -> None:
        font_sm = Game._make_font(10)
        for idx in range(NUM_LEVELS):
            lvl = load_level(idx)
            obstacles = [pygame.Rect(gx * 16, gy * 16, 16, 16) for gx, gy, ch in lvl.tiles if ch in ("#", "^", "~")]
            obstacles.extend(pygame.Rect(mp.x, mp.y, mp.w, mp.h) for mp in lvl.moving_platforms)
            obstacles.extend(pygame.Rect(cb.x, cb.y, cb.w, cb.h) for cb in lvl.crumble_blocks)
            obstacles.extend(o.rect for o in lvl.bounce_orbs)
            obstacles.extend(c.rect for c in lvl.crystals)
            hint_rects: list[pygame.Rect] = []
            for hx, hy, text in lvl.hints:
                tw, th = font_sm.size(text)
                hr = pygame.Rect(int(hx) - 5, int(hy) - 3, tw + 10, th + 6)
                for obs in obstacles:
                    self.assertFalse(
                        hr.colliderect(obs),
                        f"Level {idx + 1} hint {text!r} overlaps obstacle {obs}",
                    )
                for prev in hint_rects:
                    self.assertFalse(
                        hr.colliderect(prev),
                        f"Level {idx + 1} hints overlap each other",
                    )
                hint_rects.append(hr)

    def test_red_cat_collar_and_level_15_playability(self) -> None:
        cat_surf = pygame.Surface((32, 32), pygame.SRCALPHA)
        draw_tuxedo_cat(cat_surf, 4, 4, 1, True, "idle", 0.0)
        self.assertTrue(
            any(cat_surf.get_at((x, y))[:3] == COL_CAT_COLLAR for x in range(32) for y in range(32)),
            "Expected red collar pixels on tuxedo cat sprite",
        )
        self.assertGreater(COL_CAT_COLLAR[0], 200)
        self.assertLess(COL_CAT_COLLAR[1], 80)

        lvl = load_level(14)
        solids = list(lvl.solid_rects) + [pygame.Rect(31 * 16, 11 * 16, 36, 8)]
        boss = next(r for r in lvl.rats if r.kind == "rat_overlord")
        self.assertGreaterEqual(boss.patrol_max_x - boss.patrol_min_x, 12 * 16)

        # Phase-2 Overlord fires 4-way plasma burst when enraged (hp <= 3)
        boss.hp = 3
        boss.action_timer = 0.01
        projs: list[Projectile] = []
        for _ in range(10):
            boss.update(1 / 60, solids, pygame.Rect(64 * 16, 180, 12, 14), projs)
            if projs:
                break
        if projs:
            self.assertIn(len(projs), (3, 4))

        # Orb chain from moving platform -> col 39..42
        p = Player(32.0 * 16, 11 * 16 - 14)
        o1 = next(o for o in lvl.bounce_orbs if int(o.x // 16) == 34)
        o2 = next(o for o in lvl.bounce_orbs if int(o.x // 16) == 36)
        hit_o1 = False
        for f in range(45):
            p.update(1 / 60, InputState(move_x=1, jump_pressed=(f < 10)), solids, [], [])
            if p.rect.colliderect(o1.rect):
                hit_o1 = True
                break
        self.assertTrue(hit_o1)

        p.bounce(-268.0, refill=True)
        hit_o2 = False
        for _ in range(45):
            p.update(1 / 60, InputState(move_x=1), solids, [], [])
            if p.rect.colliderect(o2.rect):
                hit_o2 = True
                break
        self.assertTrue(hit_o2)

        p.bounce(-268.0, refill=True)
        landed = False
        for _ in range(60):
            p.update(1 / 60, InputState(move_x=1), solids, [], [])
            if p.on_ground and 39 * 16 <= p.x <= 43 * 16:
                landed = True
                break
        self.assertTrue(landed)

        # Exit portal is cleanly reachable after boss defeat
        p_end = Player(80 * 16, 7 * 16 - 14)
        reached_exit = False
        for f in range(50):
            p_end.update(1 / 60, InputState(move_x=1, jump_pressed=(f < 8)), solids, [], [])
            if p_end.rect.colliderect(lvl.exit_rect):
                reached_exit = True
                break
        self.assertTrue(reached_exit)

    def test_wall_jump_shafts_require_left_right_kicks(self) -> None:
        cases = [(8, 28, 24, 29, 4, 6), (12, 33, 29, 34, 4, 6)]
        for idx, rw_col, lw_col, exit_col, exit_row, rw_top in cases:
            lvl = load_level(idx)
            solids = list(lvl.solid_rects)

            # Both shaft dividers enforce kicks: left sealed to top row, right too tall (rw_top <= 6) to single-wall climb+dash
            top_tiles = {gx for gx, gy, ch in lvl.tiles if ch == "#" and gy in (0, 1, 2)}
            self.assertIn(lw_col, top_tiles, f"Level {idx + 1} left shaft wall is not sealed to top")
            rw_tiles = {gy for gx, gy, ch in lvl.tiles if ch == "#" and gx == rw_col}
            self.assertLessEqual(min(rw_tiles), 6, f"Level {idx + 1} right shaft wall must reach row 6 or higher")

            # Climbing + climb-jumping + upward dashing on the right wall alone cannot clear or stand on rw_col
            cheesed = False
            for grab_t in (10, 14, 18):
                for dash_t in (32, 40, 48):
                    p_right = Player((rw_col - 1) * 16 + 4, 15 * 16 - 14)
                    for f in range(110):
                        jp = (f == 0) or (f == grab_t + 16)
                        jh = (f < grab_t) or (grab_t + 16 <= f < grab_t + 34)
                        dp = (f == dash_t)
                        inp = InputState(
                            move_x=1,
                            move_y=-1,
                            grab_held=(f >= grab_t and not dp),
                            jump_pressed=jp,
                            jump_held=jh,
                            dash_pressed=dp,
                        )
                        p_right.update(1 / 60, inp, solids, [], [], gravity_scale=lvl.gravity_scale)
                        if p_right.on_ground and p_right.y + p_right.h <= rw_top * 16 + 1 and p_right.x >= rw_col * 16 - 8:
                            cheesed = True
            self.assertFalse(cheesed, f"Level {idx + 1} right shaft wall was climbable on right side alone")

            # Alternating right <-> left wall kicks clears the shaft cleanly
            p2 = Player((rw_col - 1) * 16 + 4, (rw_top + 2) * 16)
            phase = "kick_left"
            hit_left = False
            reached_exit = False
            t = 0
            for _ in range(300):
                t += 1
                if phase == "kick_left":
                    p2.update(1 / 60, InputState(move_x=-1, jump_pressed=(t <= 2), jump_held=(t <= 16)), solids, [], [], gravity_scale=lvl.gravity_scale)
                    if p2.wall_dir == -1 and p2.x <= (lw_col + 1) * 16 + 2:
                        hit_left = True
                        phase, t = "kick_right", 0
                else:
                    mx = 1 if p2.x < (exit_col + 1.5) * 16 else 0
                    p2.update(1 / 60, InputState(move_x=mx, jump_pressed=(t <= 2), jump_held=(t <= 16)), solids, [], [], gravity_scale=lvl.gravity_scale)
                    if p2.on_ground and exit_col * 16 - 4 <= p2.x <= (exit_col + 4) * 16 and p2.y <= exit_row * 16:
                        reached_exit = True
                        break
                    if t > 18 and (p2.on_ground or (p2.wall_dir == 1 and p2.x >= (rw_col - 1) * 16 - 2)):
                        phase, t = "kick_left", 0
            self.assertTrue(hit_left and reached_exit, f"Level {idx + 1} alternating wall-jump failed")

    def test_halved_rat_tracking_speeds_and_detailed_sprite_renders(self) -> None:
        from cathunter.sprites import (
            draw_bounce_balloon,
            draw_cat_bed,
            draw_cat_food_bowl,
            draw_celeste_orb,
            draw_mutated_rat,
            draw_tuxedo_cat,
        )

        solids = [pygame.Rect(0, 100, 400, 16)]
        projs: list[Projectile] = []
        player_near = pygame.Rect(160, 86, 12, 14)

        stalker = MutatedRat(80, 90, kind="stalker")
        stalker.patrol_min_x, stalker.patrol_max_x = 16.0, 320.0
        stalker.on_ground = True
        stalker.update(1 / 60, solids, player_near, projs)
        self.assertAlmostEqual(abs(stalker.vx), stalker.speed * 0.725, places=3)

        hulk = MutatedRat(80, 86, kind="hulk")
        hulk.patrol_min_x, hulk.patrol_max_x = 16.0, 320.0
        hulk.on_ground = True
        hulk.update(1 / 60, solids, player_near, projs)
        self.assertAlmostEqual(abs(hulk.vx), hulk.speed * 0.875, places=3)

        winged = MutatedRat(80, 50, kind="winged")
        winged.patrol_min_x, winged.patrol_max_x = 16.0, 320.0
        winged.update(1 / 60, solids, pygame.Rect(130, 80, 12, 14), projs)
        self.assertAlmostEqual(abs(winged.vx), winged.speed * 0.675, places=3)
        self.assertLessEqual(abs(winged.vy), 32.5)

        blink = MutatedRat(80, 89, kind="blink")
        blink.patrol_min_x, blink.patrol_max_x = 16.0, 320.0
        blink.on_ground = True
        blink.facing = 1
        blink.dash_burst_timer = 0.2
        blink.update(1 / 60, solids, player_near, projs)
        self.assertAlmostEqual(abs(blink.vx), 92.5, places=3)

        surf = pygame.Surface((160, 120), pygame.SRCALPHA)
        draw_cat_bed(surf, 10, 80)
        for st in ("idle", "run", "jump", "dash", "climb", "sleep"):
            draw_tuxedo_cat(surf, 20, 40, 1, True, st, 0.25)
        for kind in RAT_SPECS:
            w, h, *_ = RAT_SPECS[kind]
            draw_mutated_rat(surf, 40, 50, w, h, kind, -1, 0.3, telegraph=True)
        draw_cat_food_bowl(surf, 12, 12, True, 0.4)
        draw_bounce_balloon(surf, 60, 30, True, 0.4)
        draw_celeste_orb(surf, 90, 30, 0.0, 0.4)

    def test_biting_spiked_rats_and_boss_never_hurts_player(self) -> None:
        from cathunter.sprites import draw_mutated_rat, draw_tuxedo_cat
        from cathunter.touch import BTN_ATTACK, TouchController

        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0

            # 1. Biting a 7-HP spiked boss (rat_king) deals 1 dmg and rebounds safely across follow-up frames
            boss = MutatedRat(160, 226, kind="rat_king")
            game.level.rats = [boss]
            game.level.tiles = []
            game.level.solid_rects = [pygame.Rect(0, 248, 400, 16)]
            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.health = 3
            game.player.x = boss.x - game.player.w - 2
            game.player.y = boss.y + 4
            game.step(1 / 60, InputState(move_x=1, attack_pressed=True))
            for _ in range(30):
                game.step(1 / 60, InputState())
            self.assertEqual(boss.hp, 6)
            self.assertEqual(game.player.health, 3)

            # 2. Stacked spiked rats on same tile: both defeated in one bite without hurting player
            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.combat_invuln_timer = 0.0
            game.player.bite_cooldown_timer = 0.0
            game.player.health = 3
            hulk = MutatedRat(120, 234, kind="hulk")
            astro = MutatedRat(120, 234, kind="astro_rat")
            game.level.rats = [hulk, astro]
            game.player.x = hulk.x - game.player.w - 2
            game.player.y = hulk.y
            game.step(1 / 60, InputState(move_x=1, attack_pressed=True))
            for _ in range(20):
                game.step(1 / 60, InputState())
            self.assertFalse(hulk.alive)
            self.assertFalse(astro.alive)
            self.assertEqual(game.player.health, 3)

            # 3. Touch Bite button registers attack_held, and bite / detailed flash sprites render
            tc = TouchController()
            tc.handle_event(
                pygame.event.Event(
                    pygame.FINGERDOWN,
                    finger_id=21,
                    x=BTN_ATTACK[0] / VIRTUAL_WIDTH,
                    y=BTN_ATTACK[1] / VIRTUAL_HEIGHT,
                ),
                (VIRTUAL_WIDTH, VIRTUAL_HEIGHT),
            )
            self.assertTrue(tc.attack_held)

            surf = pygame.Surface((120, 80), pygame.SRCALPHA)
            draw_tuxedo_cat(surf, 16, 20, 1, True, "bite", 0.02)
            draw_tuxedo_cat(surf, 48, 20, 1, True, "bite", 0.06)
            draw_mutated_rat(surf, 80, 20, 14, 11, "blink", 1, 0.1, telegraph=True)
            draw_mutated_rat(surf, 80, 44, 18, 14, "hulk", 1, 0.1, hurt_flash=True)

    def test_platformer_feel_juice_camera_hitboxes_and_one_way_platforms(self) -> None:
        from cathunter.entities import Collectible, DashCrystal

        # 1. Asymmetric gravity: downward acceleration exceeds upward gravity
        p_rise = Player(100, 100)
        p_rise.vy = -120.0
        p_rise.update(1 / 60, InputState(jump_held=True), [], [], [])
        dv_rise = p_rise.vy - (-120.0)
        p_fall = Player(100, 100)
        p_fall.vy = 100.0
        p_fall.update(1 / 60, InputState(), [], [], [])
        dv_fall = p_fall.vy - 100.0
        self.assertGreater(dv_fall, dv_rise)

        # 2. Toe corner correction nudges player smoothly up a 2px ledge lip without stopping
        solids = [pygame.Rect(100, 112, 32, 16)]
        p_toe = Player(87.0, 100)
        p_toe.vx = 110.0
        p_toe.vy = 5.0
        p_toe.update(1 / 60, InputState(move_x=1), solids, [], [])
        self.assertGreater(p_toe.vx, 0.0)
        p_toe.update(1 / 60, InputState(move_x=1), solids, [], [])
        self.assertTrue(p_toe.on_ground)
        self.assertLessEqual(p_toe.y + p_toe.h, 112.0)

        # 3. Running footsteps, dust puffs, and hard landing micro-shake
        floor = [pygame.Rect(0, 200, 400, 16)]
        particles = []
        p_run = Player(40, 186)
        p_run.on_ground = True
        footstep_fired = False
        for _ in range(25):
            ev = p_run.update(1 / 60, InputState(move_x=1), floor, particles, [])
            if ev.get("footstep"):
                footstep_fired = True
                break
        self.assertTrue(footstep_fired)
        self.assertGreater(len(particles), 0)

        # Sound cues for step and land exist when audio builds
        snd = SoundManager(enabled=True)
        if snd.enabled:
            self.assertIn("step", snd.sounds)
            self.assertIn("land", snd.sounds)

        # 4. Generous hitboxes vs shrunken enemy hurtbox
        crys = DashCrystal(50, 50)
        fish = Collectible("f", 80, 80)
        rat = MutatedRat(120, 120, kind="stalker")
        self.assertGreaterEqual(crys.rect.w, 16)
        self.assertGreaterEqual(fish.rect.w, 16)
        self.assertLess(rat.hurt_rect.w, rat.rect.w)
        self.assertLess(rat.hurt_rect.h, rat.rect.h)

        # 5. One-way jump-through platforms: jump up through, land on top, drop through with Down+Jump
        one_ways = [pygame.Rect(40, 174, 64, 5)]
        p_ow = Player(60, 186)
        for f in range(18):
            p_ow.update(1 / 60, InputState(jump_pressed=(f == 0), jump_held=True), floor, [], [], one_ways=one_ways)
        self.assertLess(p_ow.y + p_ow.h, 174)
        landed_ow = False
        for _ in range(40):
            p_ow.update(1 / 60, InputState(), floor, [], [], one_ways=one_ways)
            if p_ow.on_ground and abs((p_ow.y + p_ow.h) - 174) <= 1:
                landed_ow = True
                break
        self.assertTrue(landed_ow)
        p_ow.update(1 / 60, InputState(move_y=1, jump_pressed=True), floor, [], [], one_ways=one_ways)
        for _ in range(15):
            p_ow.update(1 / 60, InputState(), floor, [], [], one_ways=one_ways)
        self.assertGreater(p_ow.y + p_ow.h, 180)

        # 6. Camera vertical damping resists small hop jerks inside deadzone
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0
            start_cam_y = game.cam_y
            game.step(1 / 60, InputState(jump_pressed=True))
            self.assertLess(abs(game.cam_y - start_cam_y), 3.0)

    def test_pause_menu_touch_and_keyboard_plus_web_audio_unlock(self) -> None:
        import types
        from cathunter.renderer import overlay_button_rect

        # 1. Stamina halved again to 16.25
        self.assertAlmostEqual(MAX_STAMINA, 16.25, places=3)

        # 2. WebAudio bridge unlocks and plays SFX on emscripten user gesture
        played_calls: list[tuple] = []
        unlocked_calls: list[bool] = []
        fake_win = types.SimpleNamespace(
            chUnlockAudio=lambda: unlocked_calls.append(True) or True,
            chPlaySfx=lambda *args: played_calls.append(args) or True,
        )
        fake_platform = types.SimpleNamespace(window=fake_win)
        with (
            mock.patch("cathunter.sound.sys.platform", "emscripten"),
            mock.patch.dict("sys.modules", {"platform": fake_platform}),
        ):
            web_snd = SoundManager(enabled=True)
            self.assertFalse(web_snd.enabled)
            web_snd.ensure_initialized()
            self.assertTrue(web_snd.enabled)
            self.assertEqual(len(unlocked_calls), 1)
            web_snd.play("bite")
            web_snd.play("jump")
            self.assertEqual(len(played_calls), 2)

        # 3. Every Pause Menu option works via both touch tap and keyboard
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.render()

            def tap_pt(pt: tuple[float, float]) -> None:
                game.handle_event(
                    pygame.event.Event(
                        pygame.FINGERDOWN,
                        finger_id=99,
                        x=pt[0] / VIRTUAL_WIDTH,
                        y=pt[1] / VIRTUAL_HEIGHT,
                    )
                )
                game.handle_event(pygame.event.Event(pygame.FINGERUP, finger_id=99))

            # Resume button (idx 0)
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            self.assertEqual(game.state, "PAUSED")
            tap_pt(overlay_button_rect(0).center)
            self.assertEqual(game.state, "PLAYING")

            # Settings button (idx 1) -> returns to PAUSED on Escape
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            tap_pt(overlay_button_rect(1).center)
            self.assertEqual(game.state, "SETTINGS")
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            self.assertEqual(game.state, "PAUSED")

            # Restart button (idx 2)
            prev_deaths = game.deaths
            tap_pt(overlay_button_rect(2).center)
            self.assertEqual(game.state, "PLAYING")
            self.assertEqual(game.deaths, prev_deaths + 1)

            # Mute button (idx 3) + Up/Down Enter navigation
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            was_muted = game.settings.muted
            tap_pt(overlay_button_rect(3).center)
            self.assertEqual(game.settings.muted, not was_muted)
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
            self.assertEqual(game.pause_menu_index, 4)
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.state, "TITLE")

    def test_5_acts_slam_hazards_emperor_phases_and_skins(self) -> None:
        from cathunter.entities import ConveyorBelt, LaserBarrier, WindZone

        # 1. Downward Slam attacks spiked drone_rat from above and bounces
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0
            game.level.solid_rects = [pygame.Rect(0, 240, 400, 16)]
            drone = MutatedRat(120, 240, kind="drone_rat")
            game.level.rats = [drone]
            game.player.x = drone.x
            game.player.y = drone.y - game.player.h - 24
            game.player.on_ground = False
            game.step(1 / 60, InputState(move_y=1, attack_pressed=True))
            self.assertEqual(game.player._current_anim_state(), "slam")
            for _ in range(10):
                game.step(1 / 60, InputState())
            self.assertFalse(drone.alive)
            self.assertLess(game.player.vy, -100.0)

        # 2. Environmental mechanics: WindZone, ConveyorBelt, LaserBarrier
        wz = WindZone(0, 0, 64, 128, force_x=0.0, force_y=-1400.0)
        cb = ConveyorBelt(0, 128, 64, 8, speed_x=60.0)
        ls = LaserBarrier(0, 0, 8, 64, cycle=2.4, phase=0.0)
        self.assertEqual(ls.state, "safe")
        ls.update(1.1)
        self.assertEqual(ls.state, "telegraph")
        ls.update(0.6)
        self.assertEqual(ls.state, "active")

        # 3. 3-Phase Rat Emperor in Stage 15 spawns floating debris and low-gravity in Phase 2
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.load_stage(14)
            boss = next(r for r in game.level.rats if r.kind == "rat_overlord")
            self.assertEqual(boss.boss_phase, 1)
            self.assertEqual(len(game._active_one_ways()), len(game.level.one_way_rects))
            boss.hp = 6
            self.assertEqual(boss.boss_phase, 2)
            self.assertGreater(len(game._active_one_ways()), len(game.level.one_way_rects))
            boss.hp = 3
            self.assertEqual(boss.boss_phase, 3)

            # 4. Skins, Assist Mode (5 HP), Screen Shake, Stage Select & Climb Camera Look-Ahead
            game.cleared_levels.update({2, 8, 14})
            game._cycle_skin()
            self.assertNotEqual(game.selected_skin, "tuxedo")
            game.settings.toggle_assist_mode()
            game.load_stage(5)
            self.assertEqual(game.player.max_health, 5)
            game.settings.cycle_screen_shake()
            self.assertEqual(game.settings.screen_shake, "reduced")
            game.state = "STAGE_SELECT"
            game.render()
            game.stage_select_index = 4
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.state, "PLAYING")
            self.assertEqual(game.level_index, 4)

    def test_feline_movement_animation_states_and_frames(self) -> None:
        from cathunter.sprites import _ANIM_SEQUENCES, _HEAD_VARIANTS

        # Every head and body grid row must match the 28-px sprite width cleanly
        for name, rows in _HEAD_VARIANTS.items():
            self.assertTrue(all(len(r) == 28 for r in rows), f"Head {name} row width != 28")
        for seq_name, (_fps, frames) in _ANIM_SEQUENCES.items():
            self.assertGreater(len(frames), 0, seq_name)
            for _ox, _oy, head_key, rows in frames:
                self.assertIn(head_key, _HEAD_VARIANTS)
                self.assertEqual(len(rows), 13, f"Sequence {seq_name} expected 13 rows")
                self.assertTrue(all(len(r) == 28 for r in rows), f"Sequence {seq_name} row width != 28")

        # Multi-frame sequences render distinct motion silhouettes across time
        for st, t0, t1 in (
            ("idle", 0.0, 0.55),
            ("walk", 0.0, 0.25),
            ("prowl", 0.0, 0.30),
            ("run", 0.0, 0.14),
            ("sit_trans", 0.0, 0.22),
            ("jump", 0.0, 0.12),
            ("fall", 0.0, 0.10),
        ):
            s0 = pygame.Surface((40, 32), pygame.SRCALPHA)
            s1 = pygame.Surface((40, 32), pygame.SRCALPHA)
            draw_tuxedo_cat(s0, 14, 10, 1, True, st, t0)
            draw_tuxedo_cat(s1, 14, 10, 1, True, st, t1)
            self.assertNotEqual(
                pygame.image.tobytes(s0, "RGBA"),
                pygame.image.tobytes(s1, "RGBA"),
                f"Expected animated frame change for state {st!r}",
            )

        # Player state progression: idle -> sit_trans -> sit, walk -> run, prowl/crouch, jump -> apex -> fall -> wall_slide
        solids = [pygame.Rect(0, 160, 480, 32), pygame.Rect(300, 0, 16, 192)]
        p = Player(40, 146)
        particles: list = []
        afterimages: list = []
        for _ in range(10):
            p.update(1 / 60, InputState(), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "idle")

        for _ in range(66):  # >1.10s -> sit_trans
            p.update(1 / 60, InputState(), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "sit_trans")

        for _ in range(25):  # >1.45s -> sit
            p.update(1 / 60, InputState(), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "sit")

        # Crouch & Head-Low Prowl when holding down on solid ground
        p.update(1 / 60, InputState(move_y=1), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "crouch")
        p.update(1 / 60, InputState(move_x=1, move_y=1), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "prowl")

        # Walk -> Sprint transition
        p.update(1 / 60, InputState(move_x=1), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "walk")
        for _ in range(15):
            p.update(1 / 60, InputState(move_x=1), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "run")

        # Jump rise -> apex -> fall -> wall_slide
        p.update(1 / 60, InputState(move_x=1, jump_pressed=True, jump_held=True), solids, particles, afterimages)
        self.assertEqual(p._current_anim_state(), "jump")
        saw_apex = saw_fall = False
        for _ in range(45):
            p.update(1 / 60, InputState(move_x=1, jump_held=True), solids, particles, afterimages)
            st = p._current_anim_state()
            if st == "jump_apex":
                saw_apex = True
            elif st == "fall":
                saw_fall = True
                break
        self.assertTrue(saw_apex and saw_fall)

        pw = Player(288, 60)
        pw.on_ground = False
        pw.vy = 20.0
        pw.update(1 / 60, InputState(move_x=1), solids, particles, afterimages)
        self.assertEqual(pw._current_anim_state(), "wall_slide")

    def test_carysaurus_rat_animations_and_death_collapse(self) -> None:
        from cathunter.sprites import draw_mutated_rat

        # Every rat variant renders across idle, walk, attack, hurt, and death collapse frames
        for kind, (w, h, *_rest) in RAT_SPECS.items():
            surf_a = pygame.Surface((64, 48), pygame.SRCALPHA)
            surf_b = pygame.Surface((64, 48), pygame.SRCALPHA)
            draw_mutated_rat(surf_a, 14, 14, w, h, kind, 1, 0.0, state="walk")
            draw_mutated_rat(surf_b, 14, 14, w, h, kind, 1, 0.12, state="walk")
            if kind != "wall_crawler":
                self.assertNotEqual(
                    pygame.image.tobytes(surf_a, "RGBA"),
                    pygame.image.tobytes(surf_b, "RGBA"),
                    f"Expected multi-frame walk animation for {kind}",
                )
            for st in ("idle", "attack", "hurt", "death"):
                st_surf = pygame.Surface((64, 48), pygame.SRCALPHA)
                draw_mutated_rat(
                    st_surf,
                    14,
                    14,
                    w,
                    h,
                    kind,
                    -1,
                    0.25,
                    hurt_flash=(st == "hurt"),
                    telegraph=(st == "attack"),
                    state=st,
                    state_time=0.35 if st == "death" else 0.1,
                )
                self.assertNotEqual(
                    pygame.image.tobytes(st_surf, "RGBA"),
                    b"\x00" * (64 * 48 * 4),
                    f"Blank sprite rendered for {kind} state {st}",
                )

        # MutatedRat transitions: idle/walk -> attack -> hurt -> death collapse finishing cleanly
        solids = [pygame.Rect(0, 160, 480, 32)]
        rat = MutatedRat(120, 160, kind="spitter")
        for _ in range(3):
            rat.update(1 / 60, solids, pygame.Rect(40, 146, 12, 14), [])
        self.assertEqual(rat._current_anim_state()[0], "idle")

        walker = MutatedRat(120, 160, kind="stalker")
        walker.update(1 / 60, solids, pygame.Rect(40, 146, 12, 14), [])
        self.assertEqual(walker._current_anim_state()[0], "walk")

        rat.telegraph_timer = 0.2
        self.assertEqual(rat._current_anim_state()[0], "attack")
        rat.telegraph_timer = 0.0

        hulk = MutatedRat(200, 160, kind="hulk")
        hulk.take_damage(1)
        self.assertFalse(hulk.alive)
        self.assertGreater(hulk.death_anim_timer, 0.0)
        self.assertEqual(hulk._current_anim_state()[0], "death")
        for _ in range(30):
            hulk.update(1 / 60, solids, pygame.Rect(40, 146, 12, 14), [])
        self.assertEqual(hulk.death_anim_timer, 0.0)

    def test_interactive_world_mechanics_props_switches_tides_and_gravity(self) -> None:
        from cathunter.entities import BreakableWall, GravityField, KnockProp, SwitchGate, TideWater

        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0

            # 1. Act-evolving audio state tracks current Act 1..5 cleanly
            self.assertEqual(game.sound.current_act, 1)
            game.load_stage(13)  # Stage 14 (Act 5)
            self.assertEqual(game.sound.current_act, 5)

            # 2. BreakableWall shatters on Bite & leaves active_solids
            game.load_stage(0)
            game.level.solid_rects = [pygame.Rect(0, 240, 480, 16)]
            game.level.spikes = []
            game.level.acid_rects = []
            game.level.knock_props = []
            bw = BreakableWall(120, 224)
            game.level.breakables = [bw]
            self.assertIn(bw.rect, game._active_solids())
            game.player.x = 104.0
            game.player.y = 224.0
            game.player.facing = 1
            game.player.bite_cooldown_timer = 0.0
            game.step(1 / 60, InputState(move_x=1, attack_pressed=True))
            self.assertTrue(bw.broken)
            self.assertNotIn(bw.rect, game._active_solids())

            # 3. KnockProp launches on touch/bite and bonks rats
            kp = KnockProp(140, 240, kind="barrel")
            rat = MutatedRat(176, 240, kind="stalker")
            game.level.knock_props = [kp]
            game.level.rats = [rat]
            game.player.x = 136.0
            game.player.y = 226.0
            game.player.vx = 110.0
            for _ in range(35):
                game.step(1 / 60, InputState())
                if not rat.alive:
                    break
            self.assertFalse(rat.alive)

            # 4. SwitchGate unlocks blocking barrier & deploys bridge solid
            gate = pygame.Rect(300, 180, 16, 48)
            bridge = pygame.Rect(260, 224, 48, 8)
            sw = SwitchGate(220, 226, "valve", (gate,), (bridge,), "FLOODGATE OPEN!")
            game.level.switches = [sw]
            self.assertIn(gate, game._active_solids())
            self.assertNotIn(bridge, game._active_solids())
            game.hitstop_timer = 0.0
            game.player.x = 220.0
            game.player.y = 226.0
            game.step(1 / 60, InputState())
            self.assertTrue(sw.activated)
            self.assertNotIn(gate, game._active_solids())
            self.assertIn(bridge, game._active_solids())

            # 5. TideWater rises & resets on flood escape, GravityField shifts gravity
            lvl2 = load_level(1)
            self.assertGreaterEqual(len(lvl2.tides), 2)
            escape_tide = next(t for t in lvl2.tides if t.is_escape)
            escape_tide.update(0.5, 1.0, escape_tide.trigger_x + 10.0)
            self.assertTrue(escape_tide.triggered)
            self.assertEqual(escape_tide.current_y, escape_tide.y_low)
            escape_tide.update(escape_tide.start_delay, 100.0, escape_tide.trigger_x + 10.0)
            self.assertLess(escape_tide.current_y, escape_tide.y_low)
            escape_tide.reset_escape()
            self.assertFalse(escape_tide.triggered)
            self.assertEqual(escape_tide.current_y, escape_tide.y_low)

            lvl14 = load_level(13)
            self.assertGreaterEqual(len(lvl14.gravity_fields), 1)
            gf = lvl14.gravity_fields[0]
            self.assertLess(gf.gravity_scale, lvl14.gravity_scale)

    def test_mobile_back_button_exits_settings_and_stage_select(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            self.assertEqual(game.state, "TITLE")

            # Open Settings from Title and tap top-right < BACK while listening
            game._open_settings("TITLE")
            game.settings_listening = True
            game.render()
            back_rect = game._settings_back_rect()
            game._handle_tap((back_rect.centerx, back_rect.centery))
            self.assertEqual(game.state, "TITLE")
            self.assertFalse(game.settings_listening)

            # Open Settings from Paused and tap outside the panel
            game._open_settings("PAUSED")
            game._handle_tap((5, 5))
            self.assertEqual(game.state, "PAUSED")

            # Open Stage Select from Title and tap top-right < BACK
            game.state = "STAGE_SELECT"
            game.stage_select_return = "TITLE"
            game.render()
            ss_back = game._stage_select_back_rect()
            game._handle_tap((ss_back.centerx, ss_back.centery))
            self.assertEqual(game.state, "TITLE")

            # Tap outside Stage Select panel
            game.state = "STAGE_SELECT"
            game.stage_select_return = "PAUSED"
            game._handle_tap((5, 5))
            self.assertEqual(game.state, "PAUSED")


if __name__ == "__main__":
    unittest.main()
