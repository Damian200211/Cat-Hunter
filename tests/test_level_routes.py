"""Play the tutorial routes with real inputs, collisions, lifts and fish banking.

Enemies are covered by test_mechanics; these runs isolate traversal so a combat
change cannot hide an impossible jump, unreachable reward or unsafe retry.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter.entities import InputState
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, load_level


class TestLevelRoutes(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.game = Game(
            headless=True,
            settings_path=Path(self.tmp.name) / "settings.json",
            save_path=Path(self.tmp.name) / "save.json",
        )
        self.game.start_new_game()

    def _stage(self, index: int) -> None:
        self.game.load_stage(index)
        self.game.level.rats = []
        self.game.level.requires_boss_clear = False
        self._wait(2)

    def _step(self, inp: InputState) -> None:
        self.game.step(1 / 60, inp)
        self.assertEqual(self.game.player.health, 3, "Traversal route took hazard damage")
        self.assertEqual(self.game.deaths, 0)

    def _wait(self, frames: int) -> None:
        for _ in range(frames):
            self._step(InputState())

    def _go(self, x: float, feet_y: int, jump: bool = False, dash: int | None = None, bite: bool = False) -> None:
        """Steer toward a landing, with one held jump and an optional air dash."""
        player = self.game.player
        if jump:
            self.assertTrue(player.on_ground, "Jump route must start on a landing")
        for frame in range(240):
            dx = x - player.x
            self._step(InputState(
                move_x=1 if dx > 3 else -1 if dx < -3 else 0,
                jump_pressed=jump and frame == 0,
                jump_held=jump and frame < 45,
                dash_pressed=dash is not None and frame == dash,
                attack_pressed=bite and frame % 15 == 0,
            ))
            if self.game.state == "LEVEL_TRANSITION":
                return
            if abs(player.x - x) < 4 and player.on_ground and abs(player.rect.bottom - feet_y) < 2:
                return
        self.fail(f"Could not reach landing {(x, feet_y)}; stopped at {(player.x, player.rect.bottom)}")

    def test_first_level_fish_and_exit_with_basic_jumps_then_dash(self) -> None:
        self._stage(0)
        # Reach the perch with basic jumps, then jump and bite to hook the treat.
        for x, feet, jump in (
            (135, 240, False), (190, 224, True), (220, 224, False),
            (290, 208, True), (350, 208, False), (418, 192, True),
            (494, 192, False), (560, 192, True), (615, 176, True),
            (638, 176, False), (724, 160, True),
        ):
            self._go(x, feet, jump)
        self.assertFalse(self.game.collected_fish_ids)
        self._go(724, 160, True, bite=True)
        self.assertEqual(len(self.game.collected_fish_ids), 1)
        self._go(748, 160)
        self._go(816, 224, True)
        self._go(920, 224, bite=True)
        self.assertTrue(self.game.level.breakables[0].broken)
        self._go(1040, 208, True, 10)
        self._go(1068, 208)
        self._go(1168, 192, True, 10)
        self._go(1212, 192)
        self._go(1344, 176, True, 10)
        self.assertEqual(self.game.state, "LEVEL_TRANSITION")

    def test_pump_room_air_bite_and_valve_bridge(self) -> None:
        self._stage(1)
        self._go(92, 256)
        self._go(140, 240, True)
        # Wait on solid ground, board the nearby crate, then ride toward the bank.
        crate = self.game.level.moving_platforms[0]
        for _ in range(600):
            if crate.x <= 190:
                break
            self._step(InputState())
        player = self.game.player
        for frame in range(180):
            dx = crate.rect.centerx - player.rect.centerx
            self._step(InputState(
                move_x=1 if dx > 3 else -1 if dx < -3 else 0,
                jump_pressed=frame == 0,
                jump_held=True,
            ))
            if player.on_ground and player.rect.bottom == 224:
                break
        else:
            self.fail("Could not board the tutorial crate")
        for _ in range(600):
            if crate.x >= 228:
                break
            self._step(InputState())
        self._go(342, 208, True, 10)
        for x, feet, jump in (
            (380, 208, False), (430, 192, True), (474, 176, True),
            (492, 176, False), (580, 160, True),
        ):
            self._go(x, feet, jump)
        self.assertFalse(self.game.collected_fish_ids)
        self._go(602, 160, True, bite=True)
        self.assertEqual(len(self.game.collected_fish_ids), 1)
        self._go(607, 160)
        self._go(695, 192, True)
        self._go(792, 208, True, 10)
        self._go(810, 208)
        self._go(897, 224, True)
        self._go(938, 224)
        self._go(1056, 224, True, 10)
        self._go(1105, 224)
        self.assertIn(1, self.game.activated_checkpoints)
        self.assertTrue(self.game.level.switches[0].activated)
        self._go(1180, 224)
        self._go(1232, 240)
        self._wait(600)
        self.assertEqual(player.rect.bottom, 240)
        self._go(1258, 240)
        self._go(1340, 224, True)
        self._go(1370, 224)
        self._go(1464, 208, True)
        self._go(1482, 208)
        self._go(1560, 192, True)
        self.assertEqual(self.game.state, "LEVEL_TRANSITION")
        self.assertEqual(len(self.game.collected_fish_ids), 1)

    def test_wall_kick_lesson_has_resting_shelves_and_a_return_from_the_fish(self) -> None:
        self._stage(2)
        self._go(335, 256)
        player = self.game.player
        # Reach and rest on every shelf, without grabbing or dashing up the shaft.
        for shelf_y in (208, 160, 112):
            aim, last_jump, above = 1, -30, False
            for frame in range(360):
                above = above or player.rect.bottom < shelf_y - 2
                jump = False
                if above:
                    dx = 314 - player.rect.centerx
                    aim = 1 if dx > 3 else -1 if dx < -3 else 0
                elif frame - last_jump >= 12 and (player.on_ground or player.wall_dir):
                    jump = True
                    last_jump = frame
                    if player.wall_dir:
                        aim = -player.wall_dir
                self._step(InputState(move_x=aim, jump_pressed=jump, jump_held=True))
                if player.on_ground and player.rect.bottom == shelf_y:
                    break
            else:
                self.fail(f"Could not rest on wall-jump shelf at {shelf_y}")
            self._wait(60)
            self.assertEqual(player.rect.bottom, shelf_y)
            self.assertTrue(player.has_dash)
        self._go(402, 96, True)
        self._go(424, 96)
        self._go(504, 80, True)
        self._go(565, 80, bite=True)
        self.assertEqual(len(self.game.collected_fish_ids), 1)
        self._go(468, 192)
        self._go(502, 192)
        self.assertIn(0, self.game.activated_checkpoints)
        # Static recovery ledges keep the wall-kick lesson free of moving timers.
        self._go(534, 192)
        self._go(600, 224, True)
        self._go(628, 224)
        self._go(696, 208, True)
        self._go(712, 208)
        self._go(774, 192, True)
        self._go(800, 192)
        self._go(912, 208, True, 10)
        self._go(934, 208)
        self._go(1040, 240, True, 10)
        self._go(1400, 240)
        self.assertEqual(self.game.state, "LEVEL_TRANSITION")

    def test_remaining_stages_bank_fish_and_reach_exit(self) -> None:
        """Replay held controls at 60 Hz. Each run contains a frame count and held keys.

        L/R/U/D aim, J jumps, X dashes, B bites and - releases all keys.
        Contact hazards, gates, movers and collectibles stay live during playback.
        """
        routes = json.loads(Path(__file__).with_name("campaign_inputs.json").read_text())
        for stage in range(4, NUM_LEVELS + 1):
            with self.subTest(stage=stage):
                game = self.game
                game.start_new_game()
                game.load_stage(stage - 1)
                game.level.rats.clear()
                previous = ""
                for run in routes[str(stage)].split():
                    count, held = re.fullmatch(r"(\d+)([LRUDJXB-]+)", run).groups()
                    for _ in range(int(count)):
                        self._step(InputState(
                            move_x=int("R" in held) - int("L" in held),
                            move_y=int("D" in held) - int("U" in held),
                            jump_held="J" in held,
                            jump_pressed="J" in held and "J" not in previous,
                            dash_pressed="X" in held and "X" not in previous,
                            attack_pressed="B" in held and "B" not in previous,
                        ))
                        previous = held
                self.assertTrue(all(s.activated for s in game.level.switches))
                self.assertIn(game.level.collectibles[0].id, game.collected_fish_ids)
                self.assertEqual(game.state, "ENDING" if stage == NUM_LEVELS else "LEVEL_TRANSITION")

    def test_boss_approaches_and_warnings(self) -> None:
        for i in range(NUM_LEVELS):
            level = load_level(i)
            if not level.requires_boss_clear:
                continue
            with self.subTest(level=i + 1):
                boss = next(r for r in level.rats if r.kind in ("rat_king", "rat_overlord"))
                approach = max((cp for cp in level.checkpoints if cp.centerx < boss.arena_start),
                               key=lambda cp: cp.centerx)
                shots = []
                origin = boss.rect
                for _ in range(240):
                    boss.update(1/60, level.solid_rects, approach, shots)
                self.assertFalse(boss.engaged)
                self.assertEqual(boss.rect, origin)
                self.assertFalse(shots)
                player = pygame.Rect(boss.arena_start, approach.y, 12, 14)
                for _ in range(57):
                    boss.update(1/60, level.solid_rects, player, shots)
                self.assertTrue(boss.engaged)
                self.assertGreater(boss.telegraph_timer, 0)
                self.assertFalse(shots)
                for _ in range(18):
                    boss.update(1/60, level.solid_rects, player, shots)
                self.assertEqual(boss.telegraph_timer, 0)

    def test_all_ascents_and_skip_before_and_after_stage_swap(self) -> None:
        game = self.game
        for index in range(NUM_LEVELS-1):
            with self.subTest(level=index+1):
                game.load_stage(index)
                game.level.rats.clear()
                game.player.x, game.player.y = game.level.exit_rect.topleft
                game.step(1/60, InputState())
                self.assertEqual(game.state, "LEVEL_TRANSITION")
                elapsed = game.run_time
                for progress in (.20, .47, .51, .74, .96, 1.01):
                    game.step(progress*game.transition_duration - game.transition_timer, InputState())
                    game.render()
                    self.assertEqual(game.run_time, elapsed)
                self.assertEqual(game.state, "PLAYING")
                self.assertEqual(game.level_index, index+1)
                self.assertEqual((game.player.x, game.player.y), game.level.player_spawn)
                self.assertNotEqual(game.player.rect.move(0, 1).collidelist(game.level.solid_rects), -1)
        for progress in (.15, .80):
            game.load_stage(2)
            game._begin_level_transition(3)
            game.step(progress*game.transition_duration, InputState())
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
            self.assertEqual((game.state, game.level_index), ("PLAYING", 3))
            self.assertEqual(game.saved_run.level_index, 3)

    def test_fish_requires_a_bite_and_survives_save_coordinate_changes(self) -> None:
        self._stage(0)
        g = self.game
        fish = g.level.collectibles[0]
        g.player.x, g.player.y = fish.x-6, fish.y-7
        self._step(InputState())
        self.assertFalse(fish.following)
        self._step(InputState(attack_pressed=True))
        self.assertTrue(fish.following)
        self.assertFalse(fish.collected)
        g._return_to_checkpoint(False)
        self.assertFalse(fish.following)
        self.assertEqual((fish.x, fish.y), (fish.home_x, fish.home_y))
        g.collected_fish_ids.add("fish_0_45_9")
        g.load_stage(0)
        self.assertTrue(g.level.collectibles[0].collected)
        self.assertEqual(len(g.collected_fish_ids), 1)

    def test_elevators_hold_cat_through_both_turnarounds(self) -> None:
        for index in range(NUM_LEVELS):
            for idx, deck in enumerate(load_level(index).moving_platforms):
                if deck.start_y == deck.end_y:
                    continue
                for fps in (30, 60):
                    with self.subTest(stage=index+1, lift=idx, fps=fps):
                        self._stage(index)
                        game = self.game
                        lift = game.level.moving_platforms[idx]
                        cat = game.player
                        cat.x = lift.rect.centerx - cat.w/2
                        cat.y = lift.rect.top - cat.h
                        cat.on_ground = True
                        turns = 0
                        for _ in range(fps*6):
                            direction = lift.direction
                            game.step(1/fps, InputState())
                            turns += lift.direction != direction
                            self.assertEqual(cat.rect.bottom, lift.rect.top)
                            self.assertTrue(cat.on_ground)
                            self.assertEqual(cat.land_timer, 0)
                        self.assertGreaterEqual(turns, 2)
                        game.step(1/fps, InputState(jump_pressed=True, jump_held=True))
                        self.assertLess(cat.rect.bottom, lift.rect.top)
                        self.assertFalse(cat.on_ground)

    def test_lifts_and_crates_have_clear_paths_in_every_stage(self) -> None:
        for index in range(NUM_LEVELS):
            level = load_level(index)
            obstacles = (level.solid_rects + level.one_way_rects
                         + [b.rect for b in level.breakables + level.crumble_blocks + level.conveyors])
            for platform in level.moving_platforms:
                end = pygame.Rect(platform.end_x, platform.end_y, platform.w, platform.h)
                # All authored movers follow horizontal or vertical tracks.
                sweep = platform.rect.union(end)
                self.assertFalse(
                    any(sweep.colliderect(solid) for solid in obstacles),
                    f"Level {index + 1}: moving platform track crosses terrain",
                )


if __name__ == "__main__":
    unittest.main()
