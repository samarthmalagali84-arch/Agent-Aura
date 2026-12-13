"""Unit tests for AURA voice and audio subsystem resilience."""

import asyncio
import unittest
from unittest.mock import MagicMock, patch
import numpy as np


class TestVoiceSubsystem(unittest.IsolatedAsyncioTestCase):
    """Test voice input/output pipelines and state transitions."""

    def test_audio_device_resolve_fallback(self):
        """Resolving a non-existent audio device falls back to None (system default)."""
        from core import audio_devices

        # Asking for a non-existent device name must return None without raising
        res = audio_devices.resolve("NonExistentDevice12345", "input")
        self.assertIsNone(res)

        res_out = audio_devices.resolve("NonExistentSpeaker12345", "output")
        self.assertIsNone(res_out)

    def test_mute_state_preservation(self):
        """Muting the UI sets HUD state to MUTED, and unmuting restores the previous state."""
        import sys
        from PyQt6.QtWidgets import QApplication
        from ui import MainWindow

        app = QApplication.instance() or QApplication(sys.argv)
        win = MainWindow(face_path="")

        # Initial state should be LISTENING
        win._apply_state("LISTENING")
        self.assertEqual(win.hud.state, "LISTENING")

        # Mute
        win._set_muted(True)
        self.assertTrue(win._muted)
        self.assertEqual(win.hud.state, "MUTED")

        # State change while muted should update _unmuted_state without overwriting MUTED display
        win._apply_state("SLEEPING")
        self.assertEqual(win.hud.state, "MUTED")
        self.assertEqual(win._unmuted_state, "SLEEPING")

        # Unmute should restore SLEEPING
        win._set_muted(False)
        self.assertFalse(win._muted)
        self.assertEqual(win.hud.state, "SLEEPING")

        win.close()

    @patch("sounddevice.InputStream")
    async def test_listen_audio_retries_on_mic_error(self, mock_stream):
        """_listen_audio catches mic errors and retries without raising or killing TaskGroup."""
        import main as main_mod

        # Simulate mic failing to open with an OSError/PortAudioError
        mock_stream.side_effect = OSError("No input device available")

        # Instantiate AURA shell
        mock_ui = MagicMock()
        mock_ui.muted = False
        aura = main_mod.AURALive(ui=mock_ui)
        aura.out_queue = asyncio.Queue()

        task = asyncio.create_task(aura._listen_audio())
        await asyncio.sleep(0.15)

        # Task should still be running in retry loop, not aborted
        self.assertFalse(task.done())
        aura.ui.write_log.assert_called()
        log_msg = aura.ui.write_log.call_args[0][0]
        self.assertIn("Microphone unavailable", log_msg)

        # Cancel cleanly
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @patch("sounddevice.RawOutputStream")
    async def test_play_audio_handles_speaker_failure(self, mock_spk):
        """_play_audio handles speaker initialization failure gracefully without raising."""
        import main as main_mod

        # Simulate output device failing to open
        mock_spk.side_effect = OSError("Audio output locked by another app")

        mock_ui = MagicMock()
        aura = main_mod.AURALive(ui=mock_ui)
        aura.audio_in_queue = asyncio.Queue()
        aura._turn_done_event = asyncio.Event()

        task = asyncio.create_task(aura._play_audio())
        await asyncio.sleep(0.15)

        # Task should still be running and awaiting audio queue
        self.assertFalse(task.done())
        aura.ui.write_log.assert_called()

        # Feed a dummy chunk to audio_in_queue
        dummy_pcm = np.zeros(2400, dtype=np.int16).tobytes()
        await aura.audio_in_queue.put(dummy_pcm)
        await asyncio.sleep(0.4)

        # After queue drains, speaking state must reliably reset to False (no deadlock)
        self.assertFalse(aura._is_speaking)

        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    async def test_speaking_state_recovers_after_queue_starvation(self):
        """Audio playback starvation recovery resets _is_speaking to False so mic is never gated."""
        import main as main_mod

        mock_ui = MagicMock()
        aura = main_mod.AURALive(ui=mock_ui)
        aura.audio_in_queue = asyncio.Queue()
        aura._turn_done_event = asyncio.Event()

        task = asyncio.create_task(aura._play_audio())
        dummy_pcm = np.zeros(2400, dtype=np.int16).tobytes()

        # Turn complete was cleared or never set (e.g. streaming glitch)
        await aura.audio_in_queue.put(dummy_pcm)
        await asyncio.sleep(0.7)

        self.assertFalse(aura._is_speaking)
        self.assertTrue(aura.audio_in_queue.empty())

        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    def test_pcm_level_sensitivity(self):
        """Verify _pcm_level sensitivity for quiet speech and silence floor."""
        from main import _pcm_level

        # Silence under 20 RMS should return 0.0
        silence = np.full(1024, 10, dtype=np.int16)
        self.assertEqual(_pcm_level(silence), 0.0)

        # Normal/quiet human voice (e.g. 50-100 RMS) should register > 0.0
        quiet_speech = np.full(1024, 75, dtype=np.int16)
        level = _pcm_level(quiet_speech)
        self.assertGreater(level, 0.0)
        self.assertLessEqual(level, 1.0)


if __name__ == "__main__":
    unittest.main()
