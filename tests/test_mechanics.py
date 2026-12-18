"""Unit tests for CatHunter mechanics, enemies, 15 levels, transitions, and rendering."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter.constants import MAX_STAMINA
from cathunter.entities import InputState, MutatedRat, Player, Projectile
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, load_level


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

    def test_rat_combat_stomp_vs_spiked_hulk_vs_dash(self) -> None:
        game = Game(headless=True)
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
        game = Game(headless=True)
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
        game = Game(headless=True)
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
        game = Game(headless=True)
        for state in ("TITLE", "PLAYING", "PAUSED", "VICTORY"):
            game.state = state
            if state == "PLAYING":
                for idx in (0, 3, 6, 10, 14):
                    game.load_stage(idx)
                    game.step(1 / 60, InputState(move_x=1))
                    game.render()
            else:
                game.render()


if __name__ == "__main__":
    unittest.main()
