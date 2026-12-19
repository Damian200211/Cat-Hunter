"""Animation, patrol stability and soundtrack regressions."""

from copy import copy
import os
from pathlib import Path
import tempfile
import unittest
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter.constants import BITE_DURATION, LAND_DURATION
from cathunter.entities import InputState, Player
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, load_level
from cathunter.sound import AUDIO, SoundManager
from cathunter.sprites import draw_tuxedo_cat
from cathunter.title import option_rect


class PresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_stationary_target_does_not_trigger_rapid_turns(self):
        for stage in range(NUM_LEVELS):
            level = load_level(stage)
            for enemy in level.rats:
                if enemy.kind in ("rat_king", "rat_overlord"):
                    continue
                for x in (enemy.rect.centerx, enemy.patrol_min_x-2, enemy.patrol_max_x+enemy.w+2):
                    rat = copy(enemy)
                    target = pygame.Rect(0, 0, 12, 14)
                    target.center = x, rat.rect.centery
                    turns = 0
                    for _ in range(240):
                        facing = rat.facing
                        rat.update(1/60, level.solid_rects, target, [])
                        turns += rat.facing != facing
                    self.assertLessEqual(turns, 8, (stage+1, enemy.kind, x))

    def test_animation_poses_and_ground_contact(self):
        for state, length in (("land", LAND_DURATION), ("bite", BITE_DURATION)):
            poses = set()
            for frame in range(5):
                s = pygame.Surface((56, 36), pygame.SRCALPHA)
                draw_tuxedo_cat(s, 22, 14, 1, True, state, length*(frame+.5)/5, hard_landing=True)
                poses.add(pygame.image.tobytes(s, "RGBA"))
                if state == "land":
                    self.assertEqual(s.get_bounding_rect().bottom, 28)
            self.assertEqual(len(poses), 5)

    def test_bite_starts_on_same_frame_regardless_of_idle_clock(self):
        frames = []
        for start in (.03, .18, .6):
            player = Player(30, 40)
            player.anim_time = start
            player.update(1/60, InputState(attack_pressed=True), [], [], [])
            surface = pygame.Surface((80, 80), pygame.SRCALPHA)
            player.draw(surface, 0, 0)
            frames.append(pygame.image.tobytes(surface, "RGBA"))
        self.assertEqual(len(set(frames)), 1)

    def test_title_touch_music_and_return(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(True, Path(tmp)/"settings", Path(tmp)/"save")
            g.render()
            self.assertEqual(g.sound.current_act, 0)
            g._handle_tap(option_rect(0, 2).center)
            self.assertEqual((g.state, g.sound.current_act), ("PLAYING", 1))
            g.load_stage(12)
            g._activate_pause_option(4)
            self.assertEqual((g.state, g.sound.current_act), ("TITLE", 0))
            g.render()
            g._handle_tap(option_rect(0, 4).center)
            self.assertEqual((g.state, g.sound.current_act), ("PLAYING", 5))
            seen_boss_themes = set()
            for stage_idx, expected_theme in ((2, 6), (5, 8), (8, 9), (9, 10), (11, 11), (14, 7)):
                g.load_stage(stage_idx)
                self.assertEqual(g.sound.current_act, stage_idx // 3 + 1)
                boss = next(r for r in g.level.rats if r.kind in ("rat_king", "rat_overlord"))
                g.player.x = boss.x - 40
                g.player.y = boss.y
                g.step(1 / 60, InputState())
                self.assertTrue(boss.engaged)
                self.assertEqual(g.sound.current_act, expected_theme)
                seen_boss_themes.add(g.sound.current_act)
            self.assertEqual(len(seen_boss_themes), 6)

    def test_recordings_and_mixer_playback(self):
        clips = list(AUDIO.glob("*.wav"))
        self.assertEqual(len(clips), 27)
        manager = SoundManager()
        if not manager.enabled:
            self.skipTest("No SDL audio device")
        for clip in clips:
            with wave.open(str(clip), "rb") as w:
                duration = w.getnframes()/w.getframerate()
            self.assertAlmostEqual(manager.sounds[clip.stem].get_length(), duration, delta=.003)
        for index in range(7):
            manager.set_act(index)
            self.assertTrue(pygame.mixer.music.get_busy())
        manager.sync_muted(True)
        self.assertFalse(pygame.mixer.music.get_busy())
        manager.sync_muted(False)
        self.assertTrue(pygame.mixer.music.get_busy())
        manager.sync_muted(True)
