import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from compare import main
from play import RATE


class ComparisonTest(unittest.TestCase):
    def audio(self, *args):
        with tempfile.TemporaryDirectory() as directory:
            main([*args, "--no-play", "--out", directory, "--bpm", "240"])
            with wave.open(str(next(Path(directory).glob("*.wav")))) as f:
                self.assertEqual(f.getframerate(), RATE)
                samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
                return samples.reshape(-1, f.getnchannels())

    def test_stereo_and_mix(self):
        stereo = self.audio("4A", "--bars", "1-3")
        self.assertEqual(stereo.shape, (3*RATE + int(.65*RATE), 2))
        np.testing.assert_array_equal(stereo[:2*RATE,0], stereo[:2*RATE,1])
        self.assertTrue(np.any(stereo[2*RATE:,0] != stereo[2*RATE:,1]))
        mono = self.audio("4a", "--bars", "1-3", "--mono")
        np.testing.assert_allclose(mono[:,0], stereo.mean(axis=1), atol=1)

    def test_original_returns(self):
        data = self.audio("5b", "--full", "--bars", "47-48")
        np.testing.assert_array_equal(data[:,0], data[:,1])
        self.assertTrue(np.any(data))
