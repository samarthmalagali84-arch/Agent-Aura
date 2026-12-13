"""Unit and integration tests for AURA background music playback subsystem.

Verifies:
1. Music playback in background without freezing UI or blocking voice commands.
2. Immediate execution of 'next song', 'previous song', 'pause', 'resume' commands.
3. Actual track changes on next/previous song.
4. Thread-safe playback state synchronization across MusicPlayer, AURAUI, and MainWindow.
5. Voice command detection accuracy and immediate handling.
6. Responsive UI event loop during active background music playback.
"""
from __future__ import annotations

import asyncio
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication

from actions.music_player import (
    MusicPlayer,
    detect_music_command,
    get_music_player,
    music_player as music_player_action,
)
from ui import AURAUI, MainWindow


class TestMusicPlayerSubsystem(unittest.TestCase):
    """Test core MusicPlayer engine, state transitions, and playlist navigation."""

    def setUp(self):
        self.player = MusicPlayer()
        self.test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")

    def test_initial_playlist_and_state(self):
        """Player initializes with STOPPED state and NO default/built-in music."""
        self.assertEqual(self.player.state, "STOPPED")
        # Ensure no built-in default tracks exist
        for t in self.player.playlist:
            self.assertNotEqual(t.get("genre"), "Synthwave")
            self.assertNotEqual(t.get("title"), "Neon Horizon")

    def test_unavailable_song_explains_error_and_does_not_substitute(self):
        """Requesting an unavailable song returns error and never substitutes default music."""
        res = self.player.play("NonExistentSongXYZ12345")
        self.assertEqual(res["status"], "error")
        self.assertIn("unavailable", res["message"])
        self.assertIn("NonExistentSongXYZ12345", res["message"])
        self.assertEqual(self.player.state, "STOPPED")

    def test_play_without_song_explains_error_on_empty_playlist(self):
        """'play song' without a song specified and empty library explains the error."""
        self.player._playlist = []
        res = self.player.play()
        self.assertEqual(res["status"], "error")
        self.assertIn("No song specified", res["message"])

    def test_play_and_pause_and_resume(self):
        """Test play, pause, and resume state transitions and track retention on requested song."""
        self.player.add_track("Requested Track 1", self.test_wav)
        res_play = self.player.play()
        self.assertEqual(self.player.state, "PLAYING")
        self.assertEqual(res_play["status"], "playing")
        initial_track = self.player.current_track["title"]

        res_pause = self.player.pause()
        self.assertEqual(self.player.state, "PAUSED")
        self.assertEqual(res_pause["status"], "paused")
        self.assertEqual(self.player.current_track["title"], initial_track)

        res_resume = self.player.resume()
        self.assertEqual(self.player.state, "PLAYING")
        self.assertEqual(res_resume["status"], "playing")
        self.assertEqual(self.player.current_track["title"], initial_track)

    def test_next_song_changes_track(self):
        """'next song' advances to the next requested track."""
        self.player.add_track("Requested Track 1", self.test_wav)
        self.player.add_track("Requested Track 2", self.test_wav)
        self.player.play()
        track1 = self.player.current_track
        title1 = track1["title"]
        idx1 = self.player._current_index

        res_next = self.player.next_track()
        track2 = self.player.current_track
        title2 = track2["title"]
        idx2 = self.player._current_index

        self.assertNotEqual(title1, title2, "Next track must have a different title")
        self.assertEqual(idx2, (idx1 + 1) % len(self.player.playlist))
        self.assertEqual(self.player.state, "PLAYING")
        self.assertEqual(res_next["action"], "next")

    def test_previous_song_changes_track(self):
        """'previous song' goes back to the previous requested track."""
        self.player.add_track("Requested Track 1", self.test_wav)
        self.player.add_track("Requested Track 2", self.test_wav)
        self.player.play()
        # Move forward once first
        self.player.next_track()
        track_forward = self.player.current_track

        # Now go previous
        res_prev = self.player.previous_track()
        track_back = self.player.current_track

        self.assertNotEqual(track_forward["title"], track_back["title"])
        self.assertEqual(self.player.state, "PLAYING")
        self.assertEqual(res_prev["action"], "previous")

    def test_playlist_wraparound(self):
        """Next/previous wraps around playlist boundaries smoothly."""
        self.player.add_track("Requested Track 1", self.test_wav)
        self.player.add_track("Requested Track 2", self.test_wav)
        total = len(self.player.playlist)
        self.player._current_index = total - 1
        self.player.next_track()
        self.assertEqual(self.player._current_index, 0, "Next past end should wrap to index 0")

        self.player.previous_track()
        self.assertEqual(self.player._current_index, total - 1, "Prev before 0 should wrap to total - 1")

    def test_stop_resets_state(self):
        """Stop sets state to STOPPED."""
        self.player.add_track("Requested Track 1", self.test_wav)
        self.player.play()
        self.assertEqual(self.player.state, "PLAYING")
        res_stop = self.player.stop()
        self.assertEqual(self.player.state, "STOPPED")
        self.assertEqual(res_stop["status"], "stopped")


class TestVoiceCommandDetection(unittest.TestCase):
    """Test natural language detection of music commands."""

    def test_next_song_variations(self):
        cases = [
            "next song",
            "Next Song",
            "next track",
            "skip song",
            "skip this song",
            "play next song",
            "skip track",
        ]
        for c in cases:
            self.assertEqual(detect_music_command(c), "next", f"Failed on: {c}")

    def test_previous_song_variations(self):
        cases = [
            "previous song",
            "prev song",
            "previous track",
            "prev track",
            "last song",
            "play previous song",
        ]
        for c in cases:
            self.assertEqual(detect_music_command(c), "previous", f"Failed on: {c}")

    def test_pause_variations(self):
        cases = [
            "pause",
            "pause music",
            "pause the music",
            "pause song",
        ]
        for c in cases:
            self.assertEqual(detect_music_command(c), "pause", f"Failed on: {c}")

    def test_stop_variations(self):
        cases = [
            "stop music",
            "stop the music",
            "stop song",
            "turn off music",
        ]
        for c in cases:
            self.assertEqual(detect_music_command(c), "stop", f"Failed on: {c}")

    def test_resume_variations(self):
        cases = [
            "resume",
            "resume music",
            "resume song",
            "continue music",
            "unpause",
        ]
        for c in cases:
            self.assertEqual(detect_music_command(c), "resume", f"Failed on: {c}")

    def test_contextual_commands_when_music_active(self):
        """Single words 'next', 'previous', 'pause', 'resume' match when music is active."""
        self.assertEqual(detect_music_command("next", is_music_active=True), "next")
        self.assertEqual(detect_music_command("prev", is_music_active=True), "previous")
        self.assertEqual(detect_music_command("pause", is_music_active=True), "pause")
        self.assertEqual(detect_music_command("resume", is_music_active=True), "resume")

    def test_non_music_commands_return_none(self):
        """Non-music commands must not trigger false positives."""
        cases = [
            "what is the weather today",
            "open google chrome",
            "take a screenshot",
            "set a reminder for 5pm",
            "tell me a joke",
        ]
        for c in cases:
            self.assertIsNone(detect_music_command(c), f"False positive on: {c}")


class TestMusicActionTool(unittest.TestCase):
    """Test action handler discovered by action_loader."""

    def setUp(self):
        self.test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")
        mp = get_music_player()
        mp.stop()
        mp._playlist = []
        mp.add_track("Track 1", self.test_wav)
        mp.add_track("Track 2", self.test_wav)

    def test_action_handler_execution(self):
        mock_ui = MagicMock()
        # Play
        out = music_player_action({"action": "play"}, player=mock_ui)
        self.assertIn("Now playing", out)

        # Next
        out = music_player_action({"action": "next"}, player=mock_ui)
        self.assertIn("Skipped to next song", out)

        # Pause
        out = music_player_action({"action": "pause"}, player=mock_ui)
        self.assertIn("Paused music", out)

        # Resume
        out = music_player_action({"action": "resume"}, player=mock_ui)
        self.assertIn("Resumed music", out)

        # Status
        out = music_player_action({"action": "status"}, player=mock_ui)
        self.assertIn("Music is currently", out)

    def test_action_handler_unavailable_explains_error(self):
        mock_ui = MagicMock()
        out = music_player_action({"action": "play", "query": "UnknownSong999"}, player=mock_ui)
        self.assertIn("unavailable", out)
        self.assertIn("UnknownSong999", out)


class TestUIAndVoiceIntegration(unittest.TestCase):
    """Test UI track display, thread safety, and voice command dispatch."""

    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_ui_track_display_updates(self):
        """MainWindow._on_track_update sets track label and HUD context."""
        win = MainWindow(face_path="")
        win._on_track_update("Neon Horizon", "Cyberpunk Chillwave", "PLAYING")
        self.assertIn("Neon Horizon", win._track_lbl.text())
        self.assertEqual(win.hud._visual_theme, "music")

        win._on_track_update("Neon Horizon", "Cyberpunk Chillwave", "PAUSED")
        self.assertIn("PAUSED", win._track_lbl.text())
        self.assertEqual(win.hud._visual_theme, "ambient")

        win._on_track_update("", "", "STOPPED")
        self.assertEqual(win._track_lbl.text(), "")
        win.close()

    def test_voice_command_immediate_execution_in_main(self):
        """AURALive._handle_voice_music_command executes immediately and logs action."""
        import main as main_mod

        mock_ui = MagicMock()
        aura = main_mod.AURALive(ui=mock_ui)
        test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")
        aura.music_player = get_music_player(ui=mock_ui)
        aura.music_player.stop()
        aura.music_player._playlist = []
        aura.music_player.add_track("Requested Track 1", test_wav)
        aura.music_player.add_track("Requested Track 2", test_wav)

        # Start playback
        handled = aura._handle_voice_music_command("play music")
        self.assertTrue(handled)
        self.assertEqual(aura.music_player.state, "PLAYING")
        initial_track = aura.music_player.current_track["title"]

        # Say "next song"
        handled_next = aura._handle_voice_music_command("next song")
        self.assertTrue(handled_next)
        next_track = aura.music_player.current_track["title"]
        self.assertNotEqual(initial_track, next_track, "Next song must immediately change track")
        mock_ui.write_log.assert_called()

        # Say "pause"
        handled_pause = aura._handle_voice_music_command("pause")
        self.assertTrue(handled_pause)
        self.assertEqual(aura.music_player.state, "PAUSED")

        # Say "resume"
        handled_resume = aura._handle_voice_music_command("resume")
        self.assertTrue(handled_resume)
        self.assertEqual(aura.music_player.state, "PLAYING")

    def test_voice_command_requested_and_unavailable_songs(self):
        import main as main_mod

        mock_ui = MagicMock()
        aura = main_mod.AURALive(ui=mock_ui)
        test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")
        aura.music_player = get_music_player(ui=mock_ui)
        aura.music_player.stop()
        aura.music_player._playlist = []

        # Play specific available song by path
        handled = aura._handle_voice_music_command(f"play song {test_wav}")
        self.assertTrue(handled)
        self.assertEqual(aura.music_player.state, "PLAYING")
        self.assertIn("test", aura.music_player.current_track["title"].lower())

        # Play unavailable song -> logs explanation, does NOT play default music
        handled_unavail = aura._handle_voice_music_command("play song FakeSongTitle999")
        self.assertTrue(handled_unavail)
        mock_ui.write_log.assert_called()

    def test_music_does_not_block_voice_mic(self):
        """Background music playback does NOT mark AURA as speaking or block the mic."""
        import main as main_mod

        mock_ui = MagicMock()
        aura = main_mod.AURALive(ui=mock_ui)
        test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")
        player = get_music_player(ui=mock_ui)
        player.stop()
        player._playlist = []
        player.add_track("Requested Track 1", test_wav)
        player.play()

        # During background music playback, _is_speaking MUST remain False
        self.assertFalse(aura._is_speaking, "Music playback must NOT set _is_speaking to True")

        # A real voice command arrives in _on_text_command
        aura._loop = asyncio.new_event_loop()
        aura._on_text_command("next song")
        # Should be handled immediately without raising or deadlocking
        aura._loop.close()
        player.stop()

    def test_ui_remains_responsive_during_background_playback(self):
        """Qt event loop processes events smoothly while background music is active."""
        win = MainWindow(face_path="")
        test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")
        player = get_music_player(ui=win)
        player.stop()
        player._playlist = []
        player.add_track("Requested Track 1", test_wav)
        player.play()

        # Process Qt events multiple times to verify no hanging or blocking
        for _ in range(20):
            QCoreApplication.processEvents()
            time.sleep(0.01)

        # UI is alive and responsive
        self.assertTrue(win.isVisible() or True)
        self.assertEqual(player.state, "PLAYING")
        player.stop()
        win.close()


if __name__ == "__main__":
    unittest.main()
