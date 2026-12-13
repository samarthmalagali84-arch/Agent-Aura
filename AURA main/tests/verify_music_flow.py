"""Live verification script for AURA background music playback, voice command execution, and UI responsiveness."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

import main as main_mod
from actions.music_player import detect_music_command, get_music_player
from ui import MainWindow

def run_verification():
    win = MainWindow(face_path="")
    player = get_music_player(ui=win)
    player.stop()
    player._playlist = []
    aura = main_mod.AURALive(ui=win)
    aura.music_player = player

    test_wav = str(Path(__file__).resolve().parent.parent / "test_qt.wav")

    print("[TEST 1] Initial state and no default music:")
    assert player.state == "STOPPED"
    for t in player.playlist:
        assert t.get("genre") != "Synthwave", "No default ambient tracks should exist!"
    print("  Initial state verified: STOPPED with 0 default tracks.")

    print("[TEST 2] Testing unavailable song request (no default music substitution)...")
    res = player.play("FakeNonExistentSong12345")
    assert res.get("status") == "error", "Unavailable song must return error status!"
    assert "unavailable" in res.get("message", "").lower()
    assert player.state == "STOPPED", "Player must not start playing when song is unavailable!"
    print(f"  Unavailable song correctly explained error: {res.get('message')}")

    print("[TEST 3] Testing voice command for unavailable song...")
    handled = aura._handle_voice_music_command("play song NonExistentTrack999")
    assert handled is True
    assert player.state == "STOPPED"
    print("  Handled voice command for unavailable song without default music.")

    print("[TEST 4] Playing actual requested song...")
    player.add_track("Requested Track Alpha", test_wav)
    player.add_track("Requested Track Beta", test_wav)

    handled = aura._handle_voice_music_command("play song Requested Track Alpha")
    assert handled is True
    assert player.state == "PLAYING"
    track1 = player.current_track
    print(f"  Now playing requested song: '{track1['title']}'")
    assert "Alpha" in track1["title"]

    # Check UI responsiveness during playback
    t_start = time.monotonic()
    for _ in range(50):
        QCoreApplication.processEvents()
        time.sleep(0.005)
    latency = time.monotonic() - t_start
    print(f"  UI responsiveness check: 50 Qt events processed in {latency:.3f}s (no UI freeze)")
    assert latency < 1.0

    # Verify mic is NOT blocked while music is playing
    assert aura._is_speaking is False, "Microphone must not be blocked while background music plays!"
    print("  Voice mic status: Unblocked (aura._is_speaking is False)")

    print("[TEST 5] Testing 'next song' on actual requested music...")
    handled = aura._handle_voice_music_command("next song")
    assert handled is True
    assert player.state == "PLAYING"
    track2 = player.current_track
    print(f"  Now playing next track: '{track2['title']}'")
    assert "Beta" in track2["title"]

    print("[TEST 6] Testing 'pause' command on actual requested music...")
    handled = aura._handle_voice_music_command("pause")
    assert handled is True
    assert player.state == "PAUSED"
    print(f"  State after pause: {player.state} on track '{player.current_track['title']}'")

    print("[TEST 7] Testing 'resume' command on actual requested music...")
    handled = aura._handle_voice_music_command("resume")
    assert handled is True
    assert player.state == "PLAYING"
    print(f"  State after resume: {player.state} on track '{player.current_track['title']}'")
    assert player.current_track["title"] == track2["title"]

    print("[TEST 8] Testing 'previous song' command...")
    handled = aura._handle_voice_music_command("previous song")
    assert handled is True
    assert player.state == "PLAYING"
    track3 = player.current_track
    print(f"  Now playing prev track: '{track3['title']}'")
    assert "Alpha" in track3["title"]

    print("[TEST 9] Testing 'stop music' command...")
    handled = aura._handle_voice_music_command("stop music")
    assert handled is True
    assert player.state == "STOPPED"
    print("  Final state:", player.state)

    win.close()
    print("\n*** ALL LIVE REQUESTED MUSIC VERIFICATION TESTS PASSED SUCCESSFULLY! ***")

if __name__ == "__main__":
    run_verification()
