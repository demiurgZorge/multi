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


class FullScoreTest(unittest.TestCase):
    def test_full_scores(self):
        from extend import FULL, LABELS, build, read
        original = read(DEFAULT)
        for label in LABELS:
            with self.subTest(label=label):
                filename = f"variant_{label}.json"
                study = read(DEFAULT.with_name(filename))
                score = read(FULL / filename)
                bars = score["bars"]
                self.assertEqual(len(bars), 69)
                self.assertEqual(bars[:8], study["bars"])
                self.assertEqual(score, build(original, study, label))
                for i in range(4):
                    self.assertEqual(bars[41+i], dict(bars[4+i], bar=42+i))
                edits = {i for i in range(9, 70) if bars[i-1] != original["bars"][i-1]}
                self.assertEqual(edits, {41, 42, 43, 44, 45} |
                                 ({9, 46} if label in ("4a", "5a") else set()))
                def rhythm(s):
                    return sorted((a, b, c, v) for a, b, c, _, v in notes(s, 1, 69))
                reference = dict(original, bars=study["bars"] + original["bars"][8:])
                if label.endswith("b"):
                    reference["bars"][44] = dict(study["bars"][7], bar=45)
                self.assertEqual(rhythm(score), rhythm(reference))
                self.assertEqual(max(end for _, end, *_ in rhythm(score)), 69*48)
