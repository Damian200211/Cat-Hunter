"""Unit tests for CatHunter mechanics, enemies, 15 levels, transitions, and rendering."""

from __future__ import annotations

from collections import deque
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter.constants import MAX_STAMINA
from cathunter.entities import BounceOrb, InputState, MutatedRat, Player, Projectile
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, _RAW_LEVELS, load_level
from cathunter.settings import SettingsManager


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
        self.assertEqual(load_level(13).biome, "clouds")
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

    def test_rat_combat_stomp_vs_spiked_hulk_vs_dash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            game = self._make_game(tmp)
            game.start_new_game()
            game.banner_timer = 0.0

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

            game.hitstop_timer = 0.0
            game.player.invuln_timer = 0.0
            game.player.has_dash = True
            game.player.x = hulk.x - game.player.w + 2
            game.player.y = hulk.y
            game.step(1 / 60, InputState(move_x=1, dash_pressed=True))
            self.assertEqual(hulk.hp, 1)
            self.assertTrue(game.player.has_dash)
            self.assertLess(game.player.vy, -100.0)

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
            for _ in range(90):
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
            self.assertTrue(game.level.requires_boss_clear)
            game.player.x = float(game.level.exit_rect.x)
            game.player.y = float(game.level.exit_rect.y)
            game.step(1 / 60, InputState())
            self.assertEqual(game.state, "PLAYING")
            boss.alive = False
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

            # Reset defaults and go Back
            game.settings_index = 10  # Reset to Defaults
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertIn(pygame.K_LEFT, game.settings.keybinds["move_left"])
            self.assertIn(pygame.K_SPACE, game.settings.keybinds["jump"])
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
                    if r.kind not in ("winged", "rat_king", "rat_overlord"):
                        self.assertLessEqual(
                            r.y,
                            initial_y[id(r)] + 1.0,
                            f"Level {idx + 1} {r.kind} fell below platform!",
                        )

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

            # Touch balloon with spent dash -> launches skyward & refills dash
            game.player.has_dash = False
            game.player.x = 94.0
            game.player.y = 174.0
            game.step(1 / 60, InputState())
            self.assertFalse(balloon.active)
            self.assertTrue(game.player.has_dash)
            self.assertLess(game.player.vy, -250.0)

            # Touch Celeste bounce orb -> launches skyward & refills dash
            game.hitstop_timer = 0.0
            game.player.has_dash = False
            game.player.x = 174.0
            game.player.y = 174.0
            game.step(1 / 60, InputState())
            self.assertFalse(orb.active)
            self.assertTrue(game.player.has_dash)
            self.assertLess(game.player.vy, -260.0)

    def test_all_15_levels_uniform_rows_and_reachable(self) -> None:
        # Later levels include balloons (Towers/Clouds) and Celeste bounce orbs (Clouds/Space)
        self.assertGreater(len(load_level(6).bounce_orbs), 0)
        self.assertGreater(len(load_level(14).bounce_orbs), 0)

        for idx, spec in enumerate(_RAW_LEVELS):
            g = spec["map"]
            lens = {len(r) for r in g}
            self.assertEqual(len(lens), 1, f"Level {idx + 1} has inconsistent row widths: {lens}")

            h, w = len(g), len(g[0])
            nodes: set[tuple[int, int]] = set()
            walkable: set[tuple[int, int]] = set()
            boosters: set[tuple[int, int]] = set()
            walls: set[tuple[int, int]] = set()
            start = None
            targets: list[tuple[str, int, int]] = []

            for y in range(1, h):
                for x in range(1, w - 1):
                    ch = g[y][x]
                    if ch == "#":
                        walls.add((x, y))
                    if ch in "#C" and g[y - 1][x] != "#":
                        walkable.add((x, y - 1))
                        nodes.add((x, y - 1))
                    if ch in "DJQ":
                        boosters.add((x, y))
                        nodes.add((x, y))
                    if ch == "P":
                        start = (x, y)
                    if ch in "KFE":
                        targets.append((ch, x, y))

            for mx0, my0, mw, _, mx1, my1, _ in spec["moving"]:
                for mx, my in ((mx0, my0), (mx1, my1)):
                    gx0 = int(mx // 16)
                    gx1 = int((mx + mw - 1) // 16)
                    gy = int(my // 16) - 1
                    for gx in range(gx0, gx1 + 1):
                        walkable.add((gx, gy))
                        nodes.add((gx, gy))

            self.assertIsNotNone(start, f"Level {idx + 1} missing P spawn")
            q = deque([start])
            visited = {start}
            while q:
                cx, cy = q.popleft()
                is_booster = (cx, cy) in boosters
                is_walk = (cx, cy) in walkable
                for nx, ny in list(nodes):
                    if (nx, ny) in visited:
                        continue
                    dx = abs(nx - cx)
                    dy = cy - ny
                    if is_walk and ny == cy and dx <= 1:
                        visited.add((nx, ny))
                        q.append((nx, ny))
                        continue
                    has_wall = any((cx + ox, cy) in walls or (cx + ox, cy - 1) in walls for ox in (-1, 1))
                    if has_wall and dx <= 6 and -6 <= dy <= 5:
                        visited.add((nx, ny))
                        q.append((nx, ny))
                        continue
                    max_up = 6 if is_booster else 4
                    max_dx = 8 if is_booster else 7
                    if dx <= max_dx and dy <= max_up and (dy >= -10 or dx <= 6):
                        visited.add((nx, ny))
                        q.append((nx, ny))

            for ch, tx, ty in targets:
                reachable = any(abs(vx - tx) <= 2 and abs(vy - ty) <= 2 for (vx, vy) in visited)
                self.assertTrue(reachable, f"Level {idx + 1} target {ch} at ({tx},{ty}) unreachable!")

    def test_reduced_stamina_and_land_climb_dash_animations(self) -> None:
        self.assertLessEqual(MAX_STAMINA, 70.0)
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

        # 2. Active climbing uses climb_move and depletes reduced stamina faster (~1.5s)
        p2 = Player(88, 120)
        for _ in range(5):
            p2.update(1 / 60, InputState(move_x=1, move_y=-1, grab_held=True), solids, particles, afterimages)
        self.assertEqual(p2._current_anim_state(), "climb_move")
        for _ in range(100):
            p2.update(1 / 60, InputState(move_x=1, move_y=-1, grab_held=True), solids, particles, afterimages)
        self.assertEqual(p2.stamina, 0.0)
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


if __name__ == "__main__":
    unittest.main()
