import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import studio


class EditorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        copies = patch.object(studio, "COPIES", Path(temp.name))
        self.addCleanup(copies.stop)
        copies.start()

    def test_member_of_chord_and_numbering(self):
        initial, events = studio.load("minor/3d", {})
        idx = next(i for i,e in enumerate(events) if e[2] == 2)
        edited, changed = studio.load("minor/3d", {str(idx):"D2"})
        self.assertEqual(edited["bars"][0]["bass"], "D2+C#3:48")
        self.assertEqual([i for i, pair in enumerate(zip(events, changed)) if pair[0]!=pair[1]], [idx])
        first = studio.save("minor/3d", edited)
        self.assertEqual(first, "copies/3d_001")
        self.assertEqual(studio.load(first, {})[0], edited)
        self.assertEqual(studio.load("minor/3d", {})[0], initial)
        studio.catalog()[first].rename(studio.COPIES/"variant_3d_011.json")
        self.assertEqual(studio.save("copies/3d_011", edited), "copies/3d_012")

    def test_all_scores(self):
        for key in studio.catalog():
            score, events = studio.load(key, {})
            self.assertTrue(events)
            self.assertIn(len(score["bars"]), (5,8,69))

    def test_reject_bad_input(self):
        for patch_data in ({"0":"C20"}, {"-1":"C4"}, {"1":"C4:48"}):
            with self.assertRaises(ValueError):
                studio.load("minor/3d", patch_data)
        with self.assertRaises(KeyError):
            studio.load("../../etc/passwd", {})
        with self.assertRaises(ValueError):
            studio.save("original", {})
