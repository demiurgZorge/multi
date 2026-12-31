import unittest
from collections import Counter

from influence import LABELS, OUT, build, read, DEFAULT
from play import notes, pitch


def profile(score):
    return Counter((a,b,c,v) for a,b,c,n,v in notes(score,1,69))


class InfluenceTest(unittest.TestCase):
    def test_branches(self):
        original = read(DEFAULT)
        for label in LABELS:
            with self.subTest(label=label):
                file = f"variant_{label}.json"
                study = read(DEFAULT.with_name(file))
                score = read(OUT/file)
                self.assertEqual(score, build(original, study, label))
                self.assertEqual(len(score["bars"]),69)
                b = score["bars"]
                self.assertEqual(b[:8],study["bars"])
                self.assertEqual(profile(score),profile(read(DEFAULT.parent/"full"/file)))
                for i in range(4):
                    self.assertEqual(b[41+i],dict(b[4+i],bar=42+i))
                for i in (0,1):
                    self.assertEqual(b[59+i]["triplets"],b[4+i]["triplets"])
                if label.endswith("b"):
                    self.assertEqual(b[64:],original["bars"][64:])
                else:
                    pcs = {pitch(n)%12 for n in b[4]["triplets"].split()}
                    self.assertEqual(pcs,{pitch(n)%12 for n in b[-1]["melody"].split(":")[0].split("+")})
                self.assertEqual(max(end for _,end,_,_ in profile(score)),69*48)
