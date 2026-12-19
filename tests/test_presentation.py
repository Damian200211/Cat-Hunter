"""Animation, patrol stability and soundtrack regressions."""

from copy import copy
import os
from pathlib import Path
import tempfile
import unittest
import wave
from unittest.mock import Mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from cathunter.constants import BITE_DURATION, LAND_DURATION
from cathunter.entities import InputState, Player
from cathunter.game import Game
from cathunter.levels import NUM_LEVELS, load_level
from cathunter.narration import LINES, TIMES, Narrator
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

    def test_narration_waits_for_a_landing_and_cycles_before_repeating(self):
        narrator = Narrator()
        sound = Mock()
        narrator.update(60, sound)
        sound.speak.assert_not_called()
        heard = set()
        for _ in range(len(LINES)-1):
            narrator.update(60, sound, can_start=True)
            key = narrator.key
            self.assertNotIn(key, heard)
            self.assertEqual(narrator.caption, LINES[key][0])
            heard.add(key)
            narrator.update(TIMES[key][0], sound)
            self.assertEqual(narrator.caption, LINES[key][1])
            narrator.update(10, sound)
            self.assertIsNone(narrator.caption)
        self.assertEqual(heard, set(LINES)-{"home"})

    def test_voice_mix_and_mute(self):
        manager = SoundManager()
        if not manager.enabled:
            self.skipTest("No SDL audio device")
        for key in LINES:
            clip = pygame.mixer.Sound(str(AUDIO / f"voice_{key}.mp3"))
            self.assertAlmostEqual(clip.get_length(), TIMES[key][1], delta=.2)
        manager.speak("home")
        self.assertTrue(manager._voice.get_busy())
        self.assertLess(pygame.mixer.music.get_volume(), .5)
        manager.sync_muted(True)
        manager.speak("height")
        self.assertFalse(manager._voice.get_busy())
        self.assertEqual(pygame.mixer.music.get_volume(), 1)

    def test_finale_plays_then_skips_without_starting_a_new_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(True, Path(tmp)/"settings", Path(tmp)/"save")
            for tap in (False, True):
                g.start_new_game()
                g.load_stage(14)
                g.level.rats.clear()
                g.player.x, g.player.y = g.level.exit_rect.topleft
                g.step(1/60, InputState())
                self.assertEqual(g.state, "ENDING")
                for i in range(420):
                    g.step(1/60, InputState())
                    if i % 15 == 0:
                        g.render()
                self.assertEqual(g.narrator.key, "home")
                if tap:
                    g._handle_tap((230, 140))
                else:
                    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
                self.assertEqual(g.state, "VICTORY")
                self.assertIsNone(g.narrator.caption)
                self.assertIn(14, g.saved_run.cleared_levels)
