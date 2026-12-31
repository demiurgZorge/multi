from collections import Counter
import unittest

from minor import DEFAULT, LABELS, OUT, build, read
from play import BAR, QUARTER, notes, pitch


def rhythm(score):
    return Counter((a, b, c, v) for a, b, c, _, v in notes(score, 1, 69))


def major_beats(score):
    """Exact major triads in quarter-note windows, including held notes."""
    groups = [set() for _ in range(69 * BAR // QUARTER)]
    for a, b, _, key, _ in notes(score, 1, 69):
        for i in range(a // QUARTER, (b-1) // QUARTER + 1):
            groups[i].add(key % 12)
    return [i for i, pcs in enumerate(groups)
            if any({k, (k+4) % 12, (k+7) % 12} == pcs for k in pcs)]


class MinorTest(unittest.TestCase):
    def test_series(self):
        original = read(DEFAULT)
        ref = original["bars"]
        starts = set()
        for label in LABELS:
            with self.subTest(label=label):
                score = read(OUT / f"variant_{label}.json")
                bars = score["bars"]
                self.assertEqual(score, build(original, label))
                self.assertEqual(len(bars), 69)
                self.assertEqual(rhythm(score), rhythm(original))
                self.assertEqual(bars[:2], ref[:2])
                for n in (3, 4, 5):
                    self.assertNotEqual(bars[n-1], ref[n-1])
                starts.add(str(bars[2:5]))
                self.assertEqual(bars[-5:], ref[-5:])
                for k in range(4):
                    self.assertEqual(bars[41+k], dict(bars[4+k], bar=42+k))
                target = 1 if label.endswith("c") else [6,11,4,9,8][int(label[0])-1]
                self.assertEqual(pitch(bars[4]["bass"].split("+")[0]) % 12, target)
                triad = {pitch(n) % 12 for n in bars[4]["triplets"].split()[:3]}
                triad.add(target)
                self.assertIn((target+3) % 12, triad)
                self.assertIn((target+7) % 12, triad)
                major = set(major_beats(score))
                self.assertFalse(any({i,i+1,i+2} <= major for i in major))
        self.assertEqual(len(starts), 10)
