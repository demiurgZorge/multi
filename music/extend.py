"""Build the ten full scores from the fixed studies and the original."""
from copy import deepcopy
from itertools import product
from pathlib import Path
from random import Random
import json

from play import DEFAULT, pitch

FULL = DEFAULT.parent / "full"
LABELS = [f"{i}{suffix}" for i in range(1, 6) for suffix in "ab"]
NAMES = "C C# D D# E F F# G G# A A# B".split()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def name(key):
    return NAMES[key % 12] + str(key // 12 - 1)


def pcs(text):
    return {pitch(note) % 12 for note in text.split()}


def closest(pattern, chord, rng):
    """Retain note positions first, minimize displacement second."""
    source = list(map(pitch, pattern))
    choices = [[n for n in range(s-7, s+8) if n % 12 in chord] for s in source]
    candidates = {}
    for tri in product(*choices):
        if not tri[0] < tri[1] < tri[2] or tri[-1]-tri[0] > 12:
            continue
        if len({n % 12 for n in tri}) != 3:
            continue
        dist = [abs(x-y) for x, y in zip(source, tri)]
        candidates[tri] = (sum(d != 0 for d in dist), sum(dist), max(dist))
    best = min(candidates.values())
    tied = [tri for tri in candidates if candidates[tri] == best]
    return list(map(name, rng.choice(tied) if len(tied) > 1 else tied[0]))


def prepare(bar, target, rng):
    # Bar 41 ends V -> V7, root in octaves, third on top in the source.
    tonic = pitch(target["bass"].split("+")[0])
    root = (tonic+7) % 12
    low = min(range(24+root, 49, 12), key=lambda n: abs(n-pitch("G#1")))
    chord = [(root+i) % 12 for i in (0, 4, 7, 10)]
    pattern = bar["triplets"].split()
    pattern[6:9] = closest(pattern[6:9], set(chord[:3]), rng)
    pattern[9:] = closest(pattern[9:], set(chord[1:]), rng)
    bar["triplets"] = " ".join(pattern)
    bar["bass"] = bar["bass"].split()[0] + f" {name(low)}+{name(low+12)}:24"


def resolve(before, after, rng):
    # Resolve an exposed dominant seventh for one pulse over the existing E.
    last = before["triplets"].split()[-3:]
    root = pitch(before["bass"].split()[-1].split("+")[0]) % 12
    sounding = pcs(" ".join(last)) | {root}
    intervals = {(n-root) % 12 for n in sounding}
    if intervals not in ({0, 4, 10}, {0, 4, 7, 10}):
        return
    target = {(root+i) % 12 for i in (5, 9, 0)}
    notes = after["triplets"].split()
    if pcs(" ".join(notes[:3])) != target:
        assert pitch("E4") % 12 in target
        notes[:3] = closest(notes[:3], target, rng)
        after["triplets"] = " ".join(notes)


def build(original, study, label):
    score = deepcopy(original)
    score["title"] = study["title"].replace("Moonlight", "Moonlight 69 bars")
    bars = score["bars"]
    bars[:8] = deepcopy(study["bars"])
    rng = Random("moonlight-v1-" + label)
    for number in range(9, len(bars)+1):
        bar = bars[number-1]
        if number in (9, 46):
            resolve(bars[number-2], bar, rng)
        elif number == 41:
            prepare(bar, bars[4], rng)
        elif 42 <= number <= 45:
            source = number-37
            assert bar == dict(original["bars"][source-1], bar=number)
            bars[number-1] = dict(bars[source-1], bar=number)
    return score


def main():
    original = read(DEFAULT)
    FULL.mkdir(exist_ok=True)
    for label in LABELS:
        path = DEFAULT.with_name(f"variant_{label}.json")
        score = build(original, read(path), label)
        (FULL / path.name).write_text(json.dumps(score, ensure_ascii=False, indent=2)+"\n",
                                      encoding="utf-8")
        for i in (9, 41, 46):
            print(label, i, score["bars"][i-1]["triplets"])


if __name__ == "__main__":
    main()
