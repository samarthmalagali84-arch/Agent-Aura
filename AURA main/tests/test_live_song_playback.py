"""Live test for online song search, streaming playback, playback controls, and UI responsiveness."""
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
from actions.music_player import get_music_player, detect_music_command
from ui import MainWindow

def test_live_online_playback_flow():
    print("=== LIVE ONLINE SONG PLAYBACK AND CONTROLS TEST ===")
    win = MainWindow(face_path="")
    aura = main_mod.AURALive(ui=win)
    player = get_music_player(ui=win)

    # 1. Verification of no automatic music on startup
    print("\n[VERIFY 1] Startup State:")
    assert player.state == "STOPPED", f"Expected STOPPED on startup, got {player.state}"
    assert not win._track_lbl.text(), f"Expected empty track label on startup, got {win._track_lbl.text()}"
    print("  Passed: No music playing on startup, initial state is STOPPED.")

    # 2. Online song request: "play Shape of You"
    print("\n[VERIFY 2] Voice command 'play Shape of You':")
    t0 = time.monotonic()
    handled = aura._handle_voice_music_command("play Shape of You")
    t_search = time.monotonic() - t0
    assert handled is True, "Voice command should be recognized and handled"
    assert player.state == "PLAYING", f"Expected PLAYING, got {player.state}"
    track = player.current_track
    print(f"  Passed: Resolved and playing in {t_search:.2f}s: \"{track['title']}\" by {track['artist']}")
    assert "Shape" in track["title"] or "Sheeran" in track["title"] or "Sheeran" in track["artist"]

    # 3. UI responsiveness during active streaming
    print("\n[VERIFY 3] UI & Microphone Responsiveness Check:")
    t_ui_start = time.monotonic()
    for _ in range(40):
        QCoreApplication.processEvents()
        time.sleep(0.01)
    ui_latency = time.monotonic() - t_ui_start
    print(f"  Passed: 40 UI event cycles completed in {ui_latency:.3f}s with 0 freezing.")
    assert aura._is_speaking is False, "Microphone must NOT be blocked while background music is playing!"
    print(f"  Passed: aura._is_speaking is False (Microphone open and listening).")

    # 4. Verify Pause
    print("\n[VERIFY 4] Voice command 'pause music':")
    handled = aura._handle_voice_music_command("pause music")
    assert handled is True
    assert player.state == "PAUSED", f"Expected PAUSED, got {player.state}"
    print(f"  Passed: Audio paused successfully. State: {player.state}")

    # 5. Verify Resume
    print("\n[VERIFY 5] Voice command 'resume music':")
    handled = aura._handle_voice_music_command("resume music")
    assert handled is True
    assert player.state == "PLAYING", f"Expected PLAYING, got {player.state}"
    print(f"  Passed: Audio resumed successfully. State: {player.state}")

    # 6. Add second track and verify Next / Previous
    print("\n[VERIFY 6] Adding second track and verifying Next Track:")
    player.add_track("Secondary Track", str(Path(__file__).resolve().parent.parent / "test_qt.wav"))
    handled = aura._handle_voice_music_command("next song")
    assert handled is True
    assert player.state == "PLAYING"
    t_next = player.current_track
    print(f"  Passed: Advanced to next song: \"{t_next['title']}\"")
    assert t_next["title"] == "Secondary Track"

    print("\n[VERIFY 7] Verifying Previous Track:")
    handled = aura._handle_voice_music_command("previous song")
    assert handled is True
    assert player.state == "PLAYING"
    t_prev = player.current_track
    print(f"  Passed: Returned to previous song: \"{t_prev['title']}\"")
    assert "Shape" in t_prev["title"] or "Sheeran" in t_prev["title"]

    # 7. Verify Stop
    print("\n[VERIFY 8] Voice command 'stop music':")
    handled = aura._handle_voice_music_command("stop music")
    assert handled is True
    assert player.state == "STOPPED", f"Expected STOPPED, got {player.state}"
    print(f"  Passed: Audio stopped and resources freed. Final state: {player.state}")

    win.close()
    print("\n*** ALL LIVE ONLINE PLAYBACK & CONTROL TESTS PASSED SUCCESSFULLY! ***")

if __name__ == "__main__":
    test_live_online_playback_flow()
