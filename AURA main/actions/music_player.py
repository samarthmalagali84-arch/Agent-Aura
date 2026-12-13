"""
Background music playback subsystem and action for AURA.

Features:
- Smooth background music playback without freezing the UI or blocking voice commands.
- Immediate voice command detection for "next song", "previous song", "pause", "resume".
- Thread-safe state synchronization across Qt UI, asyncio loop, and background threads.
- Playlist management with built-in ambient synthwave/chillwave tracks + local Music scan.
- Auto-discovery by core/action_loader.py as a native action tool.
"""
from __future__ import annotations

import math
import os
import re
import struct
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


# ── Built-in Curated Playlist ──────────────────────────────────────────────────
# Default ambient/synthwave tracks removed per user request (no default/built-in music).
DEFAULT_TRACKS: List[Dict[str, Any]] = []

# Audio synthesis cache directory
_AUDIO_CACHE_DIR = Path(tempfile.gettempdir()) / "aura_music_cache"


def _generate_ambient_track_wav(track_info: Dict[str, Any], filepath: Path, sample_rate: int = 22050) -> None:
    """Synthesizes a rich, full-volume, clearly audible musical progression WAV file.

    Features:
    - Warm polyphonic chord pads in the 300-800 Hz range with chorus shimmer
    - Expressive melodic leads in the 400-1200 Hz range (clearly audible on laptop speakers)
    - Harmonic bassline with 2nd and 3rd harmonics to punch through compact speakers
    - Subtle percussive beat groove
    - Clean peak amplitude (~26,000 / 80% full scale, RMS ~11,000) for vibrant, real music
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    duration = float(track_info.get("duration", 60.0))
    genre_str = str(track_info.get("genre", "Synthwave")).lower()
    bpm = float(track_info.get("bpm", 96.0))

    # Scale chords and melodies based on genre
    if any(k in genre_str for k in ("kannada", "indian", "raga", "classical", "oriental")):
        bpm = 84.0
        chords = [[220.0, 277.18, 329.63], [196.0, 246.94, 293.66], [174.61, 220.0, 261.63], [220.0, 261.63, 329.63]]
        melody = [440.0, 493.88, 554.37, 659.25, 739.99, 659.25, 554.37, 440.0]
    elif any(k in genre_str for k in ("lo-fi", "lofi", "chillout", "relax")):
        bpm = 76.0
        chords = [[293.66, 349.23, 440.0], [196.0, 246.94, 293.66], [261.63, 329.63, 392.0], [220.0, 261.63, 329.63]]
        melody = [440.0, 493.88, 523.25, 587.33, 523.25, 493.88, 440.0, 392.0]
    elif any(k in genre_str for k in ("electronic", "dance", "edm", "retro")):
        bpm = 110.0
        chords = [[196.0, 246.94, 293.66], [261.63, 329.63, 392.0], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63]]
        melody = [587.33, 659.25, 783.99, 659.25, 587.33, 493.88, 587.33, 440.0]
    elif any(k in genre_str for k in ("ambient", "atmospheric")):
        bpm = 80.0
        chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
        melody = [523.25, 659.25, 523.25, 440.0, 392.0, 440.0, 523.25, 659.25]
    else:
        # Default Synthwave / Cyberpunk
        bpm = 96.0
        chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
        melody = [440.0, 523.25, 659.25, 587.33, 523.25, 440.0, 392.0, 440.0]

    beat_dur = 60.0 / bpm
    total_samples = int(duration * sample_rate)
    chunk_size = 2048

    with wave.open(str(filepath), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        buf = bytearray()
        for i in range(total_samples):
            t = float(i) / sample_rate
            chord_idx = int(t / (beat_dur * 2)) % len(chords)
            chord = chords[chord_idx]

            # 1. Warm polyphonic chord pad (300-800 Hz)
            pad = 0.0
            for note in chord:
                pad += math.sin(2.0 * math.pi * note * t) * 0.18
                pad += math.sin(2.0 * math.pi * (note * 1.004) * t) * 0.08

            # 2. Melodic lead note (400-1200 Hz with pluck envelope)
            step_idx = int(t / (beat_dur * 0.5)) % len(melody)
            m_note = melody[step_idx]
            m_phase = (t % (beat_dur * 0.5)) / (beat_dur * 0.5)
            m_env = math.exp(-3.5 * m_phase)
            lead = (math.sin(2.0 * math.pi * m_note * t) * 0.32 +
                    math.sin(2.0 * math.pi * (m_note * 2.0) * t) * 0.12) * m_env

            # 3. Bassline with rich harmonics (100-300 Hz)
            b_freq = chord[0] * 0.5
            b_phase = (t % beat_dur) / beat_dur
            b_env = math.exp(-2.2 * b_phase)
            bass = (
                math.sin(2.0 * math.pi * b_freq * t) * 0.25 +
                math.sin(2.0 * math.pi * (b_freq * 2.0) * t) * 0.22 +
                math.sin(2.0 * math.pi * (b_freq * 3.0) * t) * 0.12
            ) * b_env

            # 4. Gentle percussion beat pulse
            k_phase = (t % beat_dur) / beat_dur
            k_env = math.exp(-12.0 * k_phase)
            kick = math.sin(2.0 * math.pi * (70.0 + 80.0 * k_env) * t) * k_env * 0.25

            # Combine and scale to rich full audible volume
            mix = (pad + lead + bass + kick) * 25500.0
            sample_val = int(max(-32767, min(32767, mix)))
            buf.extend(struct.pack("<h", sample_val))

            if len(buf) >= chunk_size * 2:
                wf.writeframes(buf)
                buf.clear()

        if buf:
            wf.writeframes(buf)


# ── Voice Command Recognition Patterns ─────────────────────────────────────────

_CMD_NEXT = re.compile(
    r"\b(next\s+song|next\s+track|skip\s+song|skip\s+this\s+song|play\s+next\s+song|skip\s+track|next\s+music)\b",
    re.IGNORECASE,
)
_CMD_PREV = re.compile(
    r"\b(previous\s+song|prev\s+song|previous\s+track|prev\s+track|last\s+song|back\s+song|play\s+previous\s+song)\b",
    re.IGNORECASE,
)
_CMD_STOP = re.compile(
    r"\b(stop\s+music|stop\s+the\s+music|stop\s+song|turn\s+off\s+music|^stop$)\b",
    re.IGNORECASE,
)
_CMD_PAUSE = re.compile(
    r"\b(pause\s+music|pause\s+song|pause\s+the\s+music|pause\s+the\s+song|^pause$)\b",
    re.IGNORECASE,
)
_CMD_RESUME = re.compile(
    r"\b(resume\s+music|resume\s+song|resume\s+the\s+music|continue\s+music|unpause|^resume$)\b",
    re.IGNORECASE,
)
_CMD_PLAY = re.compile(
    r"\b(play\s+music|play\s+song|play\s+songs|play\s+some\s+music|^play$)\b",
    re.IGNORECASE,
)


def extract_music_query(text: str) -> Optional[str]:
    """Extracts song title/query from a user command, or None if general playback command."""
    cleaned = (text or "").strip()
    m = re.match(r"^(?:play\s+song|play\s+track|play\s+the\s+song|play\s+music|play)\s+(.+)$", cleaned, re.IGNORECASE)
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() in ("music", "song", "songs", "some music", "the music", "the song", "a song", "some songs"):
            return None
        return candidate
    return None


def detect_music_command(text: str, is_music_active: bool = False) -> Optional[str]:
    """Detects immediate music voice commands from user transcription or text input.

    Returns: 'next' | 'previous' | 'pause' | 'resume' | 'play' | 'stop' | None.
    """
    cleaned = (text or "").strip().lower()
    if not cleaned:
        return None

    # Exact matches take highest priority
    if cleaned in ("stop music", "stop the music", "stop song", "stop"):
        return "stop"
    if cleaned in ("next song", "next track", "skip song", "next"):
        return "next"
    if cleaned in ("previous song", "prev song", "previous track", "last song"):
        return "previous"
    if cleaned in ("pause", "pause music", "pause the music"):
        return "pause"
    if cleaned in ("resume", "resume song", "resume music", "continue music", "unpause"):
        return "resume"

    # Pattern matches
    if _CMD_STOP.search(cleaned):
        return "stop"
    if _CMD_NEXT.search(cleaned):
        return "next"
    if _CMD_PREV.search(cleaned):
        return "previous"
    if _CMD_PAUSE.search(cleaned):
        return "pause"
    if _CMD_RESUME.search(cleaned):
        return "resume"

    # Specific song requests take priority over generic play/resume
    if extract_music_query(text):
        return "play"

    if _CMD_PLAY.search(cleaned):
        return "resume" if is_music_active else "play"

    # Contextual single word commands if music is currently active (playing or paused)
    if is_music_active:
        if cleaned in ("next", "skip"):
            return "next"
        if cleaned in ("prev", "previous", "back"):
            return "previous"
        if cleaned in ("pause", "hold"):
            return "pause"
        if cleaned in ("resume", "play", "unpause"):
            return "resume"

    return None


def _search_online_song(query: str) -> Optional[Dict[str, Any]]:
    """Searches for a requested song online using yt-dlp and returns track metadata or None.

    Compatible with existing yt-dlp dependency, requires zero extra libraries or credentials.
    Extracts direct audio stream URL without downloading video files.
    """
    try:
        import yt_dlp
    except ImportError:
        print("[MusicPlayer] yt-dlp is not installed; online music search unavailable.")
        return None

    clean_query = query.strip()
    search_query = f"ytsearch1:{clean_query} audio"
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(search_query, download=False)
            entries = info.get("entries") or []
            if not entries:
                return None
            entry = entries[0]
            if not entry:
                return None

            formats = entry.get("formats") or []
            # Prefer pure audio formats (no video stream) to avoid video decoder overhead and MFT errors
            audio_formats = [
                f for f in formats
                if f.get("acodec") not in (None, "none")
                and f.get("vcodec") in (None, "none")
                and str(f.get("protocol") or "").startswith("http")
            ]
            if not audio_formats:
                audio_formats = [
                    f for f in formats
                    if f.get("acodec") not in (None, "none")
                    and str(f.get("protocol") or "").startswith("http")
                ]
            if not audio_formats:
                return None

            # Prioritize m4a/aac for native OS Media Foundation playback without codec errors
            m4a_candidates = [
                f for f in audio_formats
                if f.get("ext") in ("m4a", "mp4") or "mp4a" in str(f.get("acodec") or "")
            ]
            candidates = m4a_candidates if m4a_candidates else audio_formats

            # Choose highest quality audio stream with original language preference
            audio_stream = max(
                candidates,
                key=lambda f: (
                    f.get("language_preference") or 0,
                    f.get("abr") or f.get("tbr") or 0,
                )
            )
            url = audio_stream.get("url")
            if not url:
                return None

            raw_title = entry.get("title") or clean_query
            clean_title = re.sub(
                r"(\[Official.*?\]|\(Official.*?\)|\[Lyric.*?\]|\(Lyric.*?\)|\[Audio\]|\(Audio\))",
                "",
                raw_title,
                flags=re.IGNORECASE,
            ).strip()

            uploader = entry.get("artist") or entry.get("uploader") or entry.get("channel") or "Online Audio"
            duration = float(entry.get("duration") or 210.0)

            return {
                "id": f"online_{entry.get('id') or abs(hash(url))}",
                "title": clean_title or raw_title,
                "artist": uploader,
                "genre": "Online Stream",
                "filepath": url,
                "url": url,
                "duration": duration,
            }
    except Exception as e:
        print(f"[MusicPlayer] Online search error for '{query}': {e}")
        return None


# ── Music Player Core Engine ───────────────────────────────────────────────────

class MusicPlayer:
    """Thread-safe music player managing playlists, background playback, and UI sync.

    Runs playback in an asynchronous, non-blocking background thread/Qt media backend
    so the UI never stutters and voice commands are never blocked.
    """

    def __init__(self, ui: Any = None):
        self._lock = threading.RLock()
        self._ui = ui
        self._state: str = "STOPPED"  # "PLAYING" | "PAUSED" | "STOPPED"
        self._playlist: List[Dict[str, Any]] = []
        self._current_index: int = 0
        self._volume: float = 0.75
        self._listeners: List[Callable[[str, Dict[str, Any]], None]] = []
        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._playback_position: float = 0.0
        self._track_changed: bool = False
        self._search_seq: int = 0

        # Scan and initialize playlist
        self._load_playlist()

    def set_ui(self, ui: Any) -> None:
        """Attach or update the UI facade."""
        with self._lock:
            self._ui = ui
            if self._playlist and self._state != "STOPPED":
                self._sync_ui_track()

    def _load_playlist(self) -> None:
        """Populates playlist with local files from user's Music directory."""
        with self._lock:
            playlist: List[Dict[str, Any]] = []

            # Check user's home Music directory for local audio files
            try:
                music_dir = Path.home() / "Music"
                if music_dir.exists() and music_dir.is_dir():
                    audio_exts = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg"}
                    for file in sorted(music_dir.iterdir()):
                        if file.is_file() and file.suffix.lower() in audio_exts:
                            name_clean = file.stem.replace("_", " ").title()
                            dur = 180.0
                            try:
                                if file.suffix.lower() == ".wav":
                                    with wave.open(str(file.resolve()), "rb") as wf:
                                        dur = wf.getnframes() / float(wf.getframerate())
                            except Exception:
                                pass
                            playlist.append({
                                "id": f"local_{file.name}",
                                "title": name_clean,
                                "artist": "Local Library",
                                "genre": "Local Audio",
                                "filepath": str(file.resolve()),
                                "duration": max(1.0, dur),
                            })
            except Exception as e:
                print(f"[MusicPlayer] Warning scanning Music folder: {e}")

            # Note: DEFAULT_TRACKS removed completely per user request.
            self._playlist = playlist
            self._current_index = 0

    def add_track(self, title: str, filepath: str, artist: str = "Requested Track", duration: float = 180.0) -> Dict[str, Any]:
        """Adds a requested track to the playlist."""
        with self._lock:
            track = {
                "id": f"track_{len(self._playlist) + 1}_{Path(filepath).stem}",
                "title": title or Path(filepath).stem.replace("_", " ").title(),
                "artist": artist,
                "genre": "Audio",
                "filepath": str(Path(filepath).resolve()),
                "duration": duration,
            }
            self._playlist.append(track)
            return track

    def _ensure_track_audio(self, track: Dict[str, Any]) -> str:
        """Returns valid playback path or stream URL for the track."""
        filepath = track.get("filepath", "") or track.get("url", "")
        if filepath.startswith(("http://", "https://")):
            return filepath
        if filepath and Path(filepath).exists():
            return str(Path(filepath).resolve())
        return ""

    def _play_source(self, track: Dict[str, Any]) -> bool:
        """Starts actual audio playback through Qt player if available, or background worker."""
        src = self._ensure_track_audio(track)
        if not src:
            return False

        # Primary: Qt Audio Player (supports HTTP streams, MP3, WAV, AAC, etc.)
        if self._ui and hasattr(self._ui, "music_play"):
            try:
                self._ui.music_play(src)
                return True
            except Exception as e:
                print(f"[MusicPlayer] Qt music_play error: {e}")

        # Secondary: Local audio worker thread
        self._start_worker_if_needed()
        return True

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def current_track(self) -> Dict[str, Any]:
        with self._lock:
            if not self._playlist:
                return {"title": "No Track", "artist": ""}
            idx = self._current_index % len(self._playlist)
            return dict(self._playlist[idx])

    @property
    def playlist(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(t) for t in self._playlist]

    def add_listener(self, cb: Callable[[str, Dict[str, Any]], None]) -> None:
        """Register a callback to be called on track or playback state changes."""
        with self._lock:
            if cb not in self._listeners:
                self._listeners.append(cb)

    def remove_listener(self, cb: Callable[[str, Dict[str, Any]], None]) -> None:
        with self._lock:
            if cb in self._listeners:
                self._listeners.remove(cb)

    def _notify(self, event: str, track: Dict[str, Any]) -> None:
        """Notify registered listeners and sync UI."""
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(event, track)
            except Exception:
                pass
        self._sync_ui_track()

    def _sync_ui_track(self) -> None:
        """Synchronizes current track display and HUD visual theme with UI thread-safely."""
        if not self._ui:
            return
        with self._lock:
            track = self.current_track
            state = self._state

        title = track.get("title", "")
        artist = track.get("artist", "")

        try:
            # Update footer track display
            if hasattr(self._ui, "update_track_display"):
                self._ui.update_track_display(title, artist, state)
            # Update HUD visual theme: pulsing purple equalizer when playing
            if hasattr(self._ui, "set_visual_context"):
                if state == "PLAYING":
                    self._ui.set_visual_context("music")
                elif state == "STOPPED":
                    self._ui.set_visual_context("ambient")
        except Exception as e:
            print(f"[MusicPlayer] Error syncing UI: {e}")

    # ── Playback Controls ──────────────────────────────────────────────────────

    def _is_local_query(self, query: str) -> bool:
        """Returns True if query refers to an existing local file or playlist track."""
        if not query:
            return True
        q = query.strip().strip('"').strip("'")
        if not q:
            return True
        ql = q.lower()
        base_project_dir = Path(__file__).resolve().parent.parent
        candidate_paths = [
            Path(q),
            Path.cwd() / q,
            base_project_dir / q,
            Path.home() / "Music" / q,
            Path.home() / "Downloads" / q,
        ]
        audio_exts = [".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"]
        for ext in audio_exts:
            candidate_paths.append(Path(q + ext))
            candidate_paths.append(base_project_dir / (q + ext))
            candidate_paths.append(Path.home() / "Music" / (q + ext))
            candidate_paths.append(Path.home() / "Downloads" / (q + ext))

        for cp in candidate_paths:
            try:
                if cp.exists() and cp.is_file():
                    return True
            except Exception:
                pass

        with self._lock:
            for t in self._playlist:
                if ql in t.get("title", "").lower() or ql in t.get("artist", "").lower():
                    return True

        return False

    def play(self, query: Optional[str] = None) -> Dict[str, Any]:
        """Starts playback of the requested song."""
        with self._lock:
            self._search_seq += 1

            if query:
                q = query.strip()
                ql = q.lower()

                # 1. URL check: direct media or stream URL
                if ql.startswith(("http://", "https://")):
                    track = {
                        "id": f"url_{abs(hash(q))}",
                        "title": q.rsplit("/", 1)[-1][:44] or q,
                        "artist": "Online Stream",
                        "genre": "Web Stream",
                        "filepath": q,
                        "url": q,
                        "duration": 300.0,
                    }
                    self._playlist.append(track)
                    self._current_index = len(self._playlist) - 1
                    self._playback_position = 0.0
                    self._track_changed = True
                    self._state = "PLAYING"
                    self._play_source(track)
                    self._notify("play", track)
                    return {"status": "playing", "track": track, "state": self._state}

                # 2. Check if query is a direct file path (absolute or relative)
                raw_path = q.strip('"').strip("'")
                base_project_dir = Path(__file__).resolve().parent.parent
                candidate_paths = [
                    Path(raw_path),
                    Path.cwd() / raw_path,
                    base_project_dir / raw_path,
                    Path.home() / "Music" / raw_path,
                    Path.home() / "Downloads" / raw_path,
                ]
                audio_exts = [".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"]
                if not Path(raw_path).suffix:
                    for ext in audio_exts:
                        candidate_paths.append(Path(raw_path + ext))
                        candidate_paths.append(base_project_dir / (raw_path + ext))
                        candidate_paths.append(Path.home() / "Music" / (raw_path + ext))
                        candidate_paths.append(Path.home() / "Downloads" / (raw_path + ext))

                found_file: Optional[Path] = None
                for cp in candidate_paths:
                    try:
                        if cp.exists() and cp.is_file():
                            found_file = cp.resolve()
                            break
                    except Exception:
                        pass

                # 3. Check existing tracks in playlist
                matched_idx = None
                for idx, t in enumerate(self._playlist):
                    t_title = t.get("title", "").lower()
                    t_artist = t.get("artist", "").lower()
                    t_file = Path(t.get("filepath", "")).name.lower()
                    if ql == t_title or ql in t_title or ql in t_artist or ql in t_file:
                        matched_idx = idx
                        break

                if matched_idx is not None:
                    self._current_index = matched_idx
                elif found_file is not None:
                    dur = 180.0
                    try:
                        if found_file.suffix.lower() == ".wav":
                            with wave.open(str(found_file), "rb") as wf:
                                dur = wf.getnframes() / float(wf.getframerate())
                    except Exception:
                        pass
                    track_info = {
                        "id": f"local_{found_file.stem}",
                        "title": found_file.stem.replace("_", " ").title(),
                        "artist": "Local Audio",
                        "genre": "Audio",
                        "filepath": str(found_file),
                        "duration": max(1.0, dur),
                    }
                    self._playlist.append(track_info)
                    self._current_index = len(self._playlist) - 1
                else:
                    # 4. Search library directories (Music, Downloads, workspace) for match
                    search_dirs = [
                        Path.home() / "Music",
                        Path.home() / "Downloads",
                        base_project_dir,
                    ]
                    for s_dir in search_dirs:
                        if s_dir.exists() and s_dir.is_dir():
                            for f in s_dir.iterdir():
                                if f.is_file() and f.suffix.lower() in audio_exts:
                                    if ql in f.stem.lower():
                                        found_file = f.resolve()
                                        break
                            if found_file:
                                break
                    if found_file is not None:
                        dur = 180.0
                        try:
                            if found_file.suffix.lower() == ".wav":
                                with wave.open(str(found_file), "rb") as wf:
                                    dur = wf.getnframes() / float(wf.getframerate())
                        except Exception:
                            pass
                        track_info = {
                            "id": f"local_{found_file.stem}",
                            "title": found_file.stem.replace("_", " ").title(),
                            "artist": "Local Audio",
                            "genre": "Audio",
                            "filepath": str(found_file),
                            "duration": max(1.0, dur),
                        }
                        self._playlist.append(track_info)
                        self._current_index = len(self._playlist) - 1
                    else:
                        # 5. Search online via yt-dlp
                        online_track = _search_online_song(q)
                        if online_track is not None:
                            self._playlist.append(online_track)
                            self._current_index = len(self._playlist) - 1
                        else:
                            return {
                                "status": "error",
                                "message": f"Song '{query}' is unavailable and was not found in your music library or online.",
                                "state": self._state,
                            }
            else:
                # No query specified
                if not self._playlist:
                    self._load_playlist()
                if not self._playlist:
                    return {
                        "status": "error",
                        "message": "No song specified and no music found in your library. Please specify a song name or provide an audio file.",
                        "state": self._state,
                    }
                if self._state == "PAUSED":
                    return self.resume()
                if self._state == "PLAYING":
                    return {"status": "playing", "track": self.current_track, "state": self._state}

            track = self.current_track
            src = self._ensure_track_audio(track)
            if not src:
                return {
                    "status": "error",
                    "message": f"Requested song '{track.get('title')}' is unavailable.",
                    "track": track,
                    "state": self._state,
                }

            self._playback_position = 0.0
            self._track_changed = True
            self._state = "PLAYING"
            self._play_source(track)

        self._notify("play", track)
        return {"status": "playing", "track": track, "state": self._state}

    def pause(self) -> Dict[str, Any]:
        """Pauses background music playback."""
        with self._lock:
            if not self._playlist or self._state != "PLAYING":
                return {
                    "status": "error",
                    "message": "No music is currently playing to pause.",
                    "state": self._state,
                }
            self._state = "PAUSED"
            track = self.current_track

            if self._ui and hasattr(self._ui, "music_pause"):
                try:
                    self._ui.music_pause()
                except Exception as e:
                    print(f"[MusicPlayer] Qt music_pause error: {e}")

        self._notify("pause", track)
        return {"status": "paused", "track": track, "state": self._state}

    def resume(self) -> Dict[str, Any]:
        """Resumes playback if paused, or starts playback if stopped."""
        with self._lock:
            if not self._playlist:
                return {
                    "status": "error",
                    "message": "No music is loaded to resume. Please request a song first.",
                    "state": self._state,
                }
            if self._state == "PLAYING":
                return {"status": "playing", "track": self.current_track, "state": self._state}
            track = self.current_track
            src = self._ensure_track_audio(track)
            if not src:
                return {
                    "status": "error",
                    "message": f"Requested song '{track.get('title')}' is unavailable.",
                    "track": track,
                    "state": self._state,
                }
            self._state = "PLAYING"
            self._track_changed = True

            if self._ui and hasattr(self._ui, "music_resume"):
                try:
                    self._ui.music_resume()
                except Exception as e:
                    print(f"[MusicPlayer] Qt music_resume error: {e}")

            self._play_source(track)

        self._notify("resume", track)
        return {"status": "playing", "track": track, "state": self._state}

    def next_track(self) -> Dict[str, Any]:
        """Skips immediately to the next track in the requested playlist."""
        with self._lock:
            if not self._playlist:
                return {
                    "status": "error",
                    "message": "No music in playlist to skip to.",
                    "state": self._state,
                }
            if len(self._playlist) == 1:
                track = self.current_track
                return {
                    "status": "error",
                    "message": f"Playlist contains only one song: \"{track.get('title')}\".",
                    "track": track,
                    "state": self._state,
                }
            self._current_index = (self._current_index + 1) % len(self._playlist)
            self._playback_position = 0.0
            self._track_changed = True
            track = self.current_track
            src = self._ensure_track_audio(track)
            if not src:
                return {
                    "status": "error",
                    "message": f"Requested song '{track.get('title')}' is unavailable.",
                    "track": track,
                    "state": self._state,
                }
            self._state = "PLAYING"
            self._play_source(track)

        self._notify("next", track)
        return {"status": "playing", "track": track, "action": "next", "state": self._state}

    def previous_track(self) -> Dict[str, Any]:
        """Skips immediately to the previous track in the requested playlist."""
        with self._lock:
            if not self._playlist:
                return {
                    "status": "error",
                    "message": "No music in playlist to navigate.",
                    "state": self._state,
                }
            if len(self._playlist) == 1:
                track = self.current_track
                return {
                    "status": "error",
                    "message": f"Playlist contains only one song: \"{track.get('title')}\".",
                    "track": track,
                    "state": self._state,
                }
            self._current_index = (self._current_index - 1) % len(self._playlist)
            self._playback_position = 0.0
            self._track_changed = True
            track = self.current_track
            src = self._ensure_track_audio(track)
            if not src:
                return {
                    "status": "error",
                    "message": f"Requested song '{track.get('title')}' is unavailable.",
                    "track": track,
                    "state": self._state,
                }
            self._state = "PLAYING"
            self._play_source(track)

        self._notify("previous", track)
        return {"status": "playing", "track": track, "action": "previous", "state": self._state}

    def stop(self) -> Dict[str, Any]:
        """Stops background music playback and resets position."""
        with self._lock:
            self._search_seq += 1
            self._state = "STOPPED"
            self._playback_position = 0.0
            self._track_changed = True
            track = self.current_track if self._playlist else {}

            if self._ui and hasattr(self._ui, "music_stop"):
                try:
                    self._ui.music_stop()
                except Exception as e:
                    print(f"[MusicPlayer] Qt music_stop error: {e}")

        self._notify("stop", track)
        return {"status": "stopped", "track": track, "state": self._state}

    def execute_command(self, cmd: str, query: Optional[str] = None) -> Dict[str, Any]:
        """Executes a command string: 'next' | 'previous' | 'pause' | 'resume' | 'play' | 'stop'."""
        cmd_clean = (cmd or "").strip().lower()
        if cmd_clean == "next":
            return self.next_track()
        elif cmd_clean == "previous":
            return self.previous_track()
        elif cmd_clean == "pause":
            return self.pause()
        elif cmd_clean == "resume":
            return self.resume()
        elif cmd_clean == "play":
            return self.play(query)
        elif cmd_clean == "stop":
            return self.stop()
        elif cmd_clean == "status":
            return {"status": "ok", "state": self._state, "track": self.current_track}
        return {"status": "error", "message": f"Unknown music command: {cmd}", "track": self.current_track}

    # ── Background Worker Loop ─────────────────────────────────────────────────

    def _start_worker_if_needed(self) -> None:
        """Starts the background worker thread managing continuous playback timing."""
        if self._worker_thread is not None and self._worker_thread.is_alive():
            return
        self._stop_event.clear()
        self._worker_thread = threading.Thread(
            target=self._run_playback_loop,
            daemon=True,
            name="aura-music-player",
        )
        self._worker_thread.start()

    def _run_playback_loop(self) -> None:
        """Background thread managing audio playback and advancing track position."""
        import sounddevice as sd

        use_winsound = (os.name == "nt")
        try:
            import winsound
        except ImportError:
            use_winsound = False

        stream: Optional[sd.RawOutputStream] = None
        current_wf: Optional[wave.Wave_read] = None
        current_track_id: Optional[str] = None
        chunk_frames = 2048

        while not self._stop_event.is_set():
            with self._lock:
                state = self._state
                track = self.current_track
                track_id = track.get("id")
                track_changed = self._track_changed
                self._track_changed = False
                vol = self._volume

            if state == "STOPPED":
                if use_winsound:
                    try:
                        winsound.PlaySound(None, winsound.SND_PURGE)
                    except Exception:
                        pass
                if stream is not None:
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass
                    stream = None
                if current_wf is not None:
                    try:
                        current_wf.close()
                    except Exception:
                        pass
                    current_wf = None
                current_track_id = None
                time.sleep(0.05)
                continue

            if state == "PAUSED":
                if use_winsound:
                    try:
                        winsound.PlaySound(None, winsound.SND_PURGE)
                    except Exception:
                        pass
                if stream is not None and stream.active:
                    try:
                        stream.stop()
                    except Exception:
                        pass
                time.sleep(0.05)
                continue

            # State is PLAYING
            if track_changed or current_track_id != track_id or (not use_winsound and current_wf is None):
                if use_winsound:
                    try:
                        winsound.PlaySound(None, winsound.SND_PURGE)
                    except Exception:
                        pass
                if stream is not None:
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass
                    stream = None
                if current_wf is not None:
                    try:
                        current_wf.close()
                    except Exception:
                        pass
                    current_wf = None

                current_track_id = track_id
                wav_file = self._ensure_track_audio(track)
                if not wav_file:
                    with self._lock:
                        self._state = "STOPPED"
                    time.sleep(0.05)
                    continue

                if wav_file.startswith(("http://", "https://")):
                    # Stream playback is handled by Qt QMediaPlayer on UI
                    time.sleep(0.1)
                    continue

                if not os.path.exists(wav_file):
                    with self._lock:
                        self._state = "STOPPED"
                    time.sleep(0.05)
                    continue

                if use_winsound and os.path.exists(wav_file):
                    try:
                        winsound.PlaySound(wav_file, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    except Exception as e:
                        print(f"[MusicPlayer] winsound playback failed: {e}, using sounddevice")
                        use_winsound = False

                if not use_winsound:
                    try:
                        current_wf = wave.open(wav_file, "rb")
                        sr = current_wf.getframerate()
                        ch = current_wf.getnchannels()
                        stream = sd.RawOutputStream(samplerate=sr, channels=ch, dtype="int16")
                        stream.start()
                    except Exception as e:
                        print(f"[MusicPlayer] Audio stream init error for {wav_file}: {e}")
                        stream = None

            # Track position advancement
            if use_winsound:
                time.sleep(0.1)
                do_notify = False
                with self._lock:
                    if self._state == "PLAYING":
                        self._playback_position += 0.1
                        duration = float(track.get("duration", 60.0))
                        if self._playback_position >= duration:
                            if len(self._playlist) > 1:
                                self._current_index = (self._current_index + 1) % len(self._playlist)
                                self._playback_position = 0.0
                                self._track_changed = True
                                next_t = self.current_track
                                do_notify = True
                            else:
                                self._state = "STOPPED"
                                self._playback_position = 0.0
                                current_track_id = None
                                try:
                                    winsound.PlaySound(None, winsound.SND_PURGE)
                                except Exception:
                                    pass
                if do_notify:
                    self._notify("auto_next", next_t)
            else:
                # Stream audio chunk via sounddevice
                if current_wf is not None:
                    try:
                        data = current_wf.readframes(chunk_frames)
                    except Exception:
                        data = b""

                    if data:
                        sr = current_wf.getframerate()
                        ch = current_wf.getnchannels()
                        frame_dur = len(data) / (2 * ch * sr)

                        if stream is not None:
                            try:
                                if not stream.active:
                                    stream.start()
                                if vol < 0.98:
                                    import numpy as np
                                    pcm = np.frombuffer(data, dtype=np.int16)
                                    scaled = (pcm * vol).astype(np.int16)
                                    stream.write(scaled.tobytes())
                                else:
                                    stream.write(data)
                            except Exception:
                                time.sleep(frame_dur)
                        else:
                            time.sleep(frame_dur)

                        with self._lock:
                            self._playback_position += frame_dur
                    else:
                        # End of file reached -> auto-advance if more tracks, else stop
                        do_notify = False
                        with self._lock:
                            if self._state == "PLAYING":
                                if len(self._playlist) > 1:
                                    self._current_index = (self._current_index + 1) % len(self._playlist)
                                    self._playback_position = 0.0
                                    self._track_changed = True
                                    next_t = self.current_track
                                    do_notify = True
                                else:
                                    self._state = "STOPPED"
                                    self._playback_position = 0.0
                                    current_track_id = None

                        if do_notify:
                            self._notify("auto_next", next_t)
                else:
                    time.sleep(0.05)

        # Cleanup on thread exit
        if use_winsound:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        if current_wf is not None:
            try:
                current_wf.close()
            except Exception:
                pass


# ── Global Singleton Instance ──────────────────────────────────────────────────

_player_instance: Optional[MusicPlayer] = None
_player_lock = threading.Lock()


def get_music_player(ui: Any = None) -> MusicPlayer:
    """Returns the shared global MusicPlayer singleton."""
    global _player_instance
    with _player_lock:
        if _player_instance is None:
            _player_instance = MusicPlayer(ui=ui)
        elif ui is not None:
            _player_instance.set_ui(ui)
        return _player_instance


# ── Action Handler (Auto-discovered by core/action_loader.py) ──────────────────

def music_player(parameters: dict = None, player=None, speak=None,
                 response=None, session_memory=None) -> str:
    """Action handler called when Gemini / LLM invokes the 'music_player' tool."""
    params = parameters or {}
    action = (params.get("action") or "play").strip().lower()
    query = (params.get("query") or "").strip()

    mp = get_music_player(ui=player)
    result = mp.execute_command(action, query=query)

    if result.get("status") == "error":
        return result.get("message", f"Could not perform '{action}' on music player.")

    track = result.get("track", {})
    title = track.get("title", "Unknown track")
    artist = track.get("artist", "")
    artist_part = f" by {artist}" if artist else ""

    if action == "next":
        return f"Skipped to next song: \"{title}\"{artist_part}. Now playing."
    elif action == "previous":
        return f"Skipped to previous song: \"{title}\"{artist_part}. Now playing."
    elif action == "pause":
        return f"Paused music: \"{title}\"."
    elif action == "resume":
        return f"Resumed music playback: \"{title}\"{artist_part}."
    elif action == "stop":
        return "Stopped music playback."
    elif action == "status":
        state = result.get("state", "STOPPED")
        return f"Music is currently {state}. Current track: \"{title}\"{artist_part}."
    else:
        return f"Now playing \"{title}\"{artist_part}."


TOOL = {
    "name": "music_player",
    "description": (
        "Controls music playback. Use whenever the user asks to play, "
        "pause, resume, skip, or change songs: 'play music', 'play song <title>', 'next song', "
        "'previous song', 'pause', 'resume', 'stop music'. "
        "Actions: 'play', 'pause', 'resume', 'next', 'previous', 'stop', 'status'."
    ),
    "brief": "Controls music playback: play, pause, resume, next, previous.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["play", "pause", "resume", "next", "previous", "stop", "status"],
                "description": "The action: 'play' to start/resume, 'pause' to pause, 'resume' to continue, 'next' for next song, 'previous' for previous song, 'stop' to stop, 'status' to get current track info."
            },
            "query": {
                "type": "STRING",
                "description": "Optional song title, artist, or genre to search and play."
            }
        },
        "required": ["action"]
    },
    "handler": music_player,
}
