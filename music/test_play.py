import json
import unittest

from play import DEFAULT, notes, pitch


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.score = json.loads(DEFAULT.read_text(encoding="utf-8"))

    def test_complete(self):
        self.assertEqual(len(self.score["bars"]), 69)
        events = list(notes(self.score, 1, 69))
        self.assertEqual(len(events), 1168)
        self.assertEqual(max(e[1] for e in events), 69 * 48)

    def test_melody(self):
        events = list(notes(self.score, 5, 5, "melody"))
        self.assertEqual(events, [(36, 45, 0, 68, 64), (45, 48, 0, 68, 64)])

    def test_tie_and_reentry(self):
        bass = list(notes(self.score, 16, 16, "bass"))
        self.assertIn((0, 12, 2, 35, 46), bass)
        self.assertIn((12, 24, 2, pitch("E2"), 46), bass)

    def test_bad_pitch(self):
        with self.assertRaises(ValueError):
            pitch("H5")
