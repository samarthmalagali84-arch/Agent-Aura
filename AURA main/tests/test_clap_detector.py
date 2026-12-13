"""Regression tests for local clap-to-wake signal detection."""

import unittest

import numpy as np

from core.clap_detector import ClapDetector


class TestClapDetector(unittest.TestCase):
    def test_impulse_triggers_once_and_cooldown_suppresses_duplicate(self):
        hits = []
        detector = ClapDetector(lambda: hits.append(True), cooldown=3.0)
        rng = np.random.default_rng(11)
        noise = rng.normal(0, 0.002, 1024).astype(np.float32)
        for _ in range(20):
            detector.process(noise)

        clap = rng.normal(0, 0.12, 1024).astype(np.float32)
        clap[:160] *= np.linspace(2.5, 0.1, 160)
        clap[160:] *= 0.2

        self.assertTrue(detector.process(clap))
        self.assertFalse(detector.process(clap))
        self.assertEqual(len(hits), 1)

    def test_periodic_speech_is_rejected(self):
        hits = []
        detector = ClapDetector(lambda: hits.append(True))
        speech = (
            0.08 * np.sin(2 * np.pi * 180 * np.arange(1024) / 16000)
        ).astype(np.float32)

        self.assertFalse(detector.process(speech))
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
