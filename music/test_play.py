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


class VariantTest(unittest.TestCase):
    def test_continuations(self):
        def read(label):
            path = DEFAULT.with_name(f"variant_{label}.json")
            return json.loads(path.read_text(encoding="utf-8"))

        def rhythm(score):
            return sorted((a, b, c, v) for a, b, c, _, v in notes(score, 1, 8))

        original = json.loads(DEFAULT.read_text(encoding="utf-8"))
        for i in range(1, 6):
            study = read(i)
            for suffix in ("a", "b"):
                with self.subTest(study=i, suffix=suffix):
                    score = read(f"{i}{suffix}")
                    self.assertEqual(len(score["bars"]), 8)
                    self.assertEqual(score["bars"][:5], study["bars"])
                    reference = original["bars"][:8]
                    if suffix == "b":
                        reference[-1] = dict(reference[1], bar=8)
                        self.assertEqual(score["bars"][-1], reference[-1])
                    self.assertEqual(rhythm(score), rhythm(dict(original, bars=reference)))
