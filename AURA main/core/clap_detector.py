"""Local, lightweight clap detector for the existing microphone stream."""
from __future__ import annotations

import math
import threading
import time

import numpy as np


class ClapDetector:
    """Detect short, impulsive broadband sounds without storing audio."""

    def __init__(
        self,
        on_detect,
        threshold: float = 0.18,
        cooldown: float = 3.0,
        logger=print,
    ):
        self._on_detect = on_detect
        self._threshold = max(0.03, min(1.0, float(threshold)))
        self._cooldown = max(0.5, float(cooldown))
        self._logger = logger
        self._noise_rms = 0.008
        self._last_detected = 0.0
        self._recent_impulses = 0
        self._lock = threading.Lock()

    @property
    def threshold(self) -> float:
        return self._threshold

    def set_threshold(self, value: float) -> None:
        self._threshold = max(0.03, min(1.0, float(value)))

    def process(self, frame) -> bool:
        """Process one int16/float frame and return whether it triggered."""
        try:
            samples = np.asarray(frame, dtype=np.float32).reshape(-1)
            if samples.size < 32:
                return False
            if np.issubdtype(np.asarray(frame).dtype, np.integer):
                samples /= 32768.0
            samples = np.clip(samples, -1.0, 1.0)
            rms = float(np.sqrt(np.mean(samples * samples)))
            peak = float(np.max(np.abs(samples)))
            if rms < 1e-5 or peak < 1e-4:
                self._noise_rms *= 0.995
                return False

            centered = samples - float(np.mean(samples))
            zcr = float(np.count_nonzero(centered[:-1] * centered[1:] < 0) / max(1, samples.size - 1))
            crest = peak / max(rms, 1e-5)
            spectrum = np.abs(np.fft.rfft(centered))
            high_band = float(np.sum(spectrum[int(len(spectrum) * 0.35):]))
            total_band = float(np.sum(spectrum)) or 1.0
            high_ratio = high_band / total_band

            with self._lock:
                now = time.monotonic()
                if rms < self._noise_rms * 2.2:
                    self._noise_rms = self._noise_rms * 0.98 + rms * 0.02
                excess = rms / max(self._noise_rms, 0.001)
                impulse = (
                    excess >= 3.2
                    and crest >= 2.8
                    and zcr >= 0.04
                    and high_ratio >= 0.18
                )
                if impulse:
                    self._recent_impulses += 1
                else:
                    self._recent_impulses = max(0, self._recent_impulses - 1)

                score = min(
                    1.0,
                    0.25 * min(1.0, excess / 8.0)
                    + 0.25 * min(1.0, crest / 8.0)
                    + 0.25 * min(1.0, zcr / 0.25)
                    + 0.25 * min(1.0, high_ratio / 0.65),
                )
                if (
                    not impulse
                    or score < self._threshold
                    or self._recent_impulses < 1
                    or now - self._last_detected < self._cooldown
                ):
                    return False
                self._last_detected = now
                self._recent_impulses = 0

            try:
                self._on_detect()
            except Exception as exc:
                self._logger(f"Clap detector callback failed: {exc}")
            return True
        except Exception as exc:
            self._logger(f"Clap detector frame rejected: {exc}")
            return False
