"""Second experiment: propagate a new centre (A) or an excursion/return (B)."""
import re
from copy import deepcopy
import json

from extend import DEFAULT, LABELS, name, pitch, read

OUT = DEFAULT.parent / "influence"
NOTE = re.compile(r"[A-G][#b]?-?\d+")


def change(bar, transform):
    for voice in ("melody", "triplets", "bass"):
        if voice in bar:
            bar[voice] = NOTE.sub(lambda m: name(transform(pitch(m[0]))), bar[voice])


def shift(bar, steps):
    if not steps:
        return
    change(bar, lambda p: p+steps)


def nearest(a, b):
    return (b-a+6) % 12 - 6


def echo(dest, src, steps=0):
    copy = dict(src, bar=dest["bar"])
    shift(copy, steps)
    dest.clear()
    dest.update(copy)


def build(original, study, label):
    score = deepcopy(original)
    score["title"] = study["title"].replace("Moonlight", "Moonlight / II")
    score["bars"][:8] = deepcopy(study["bars"])
    b = {bar["bar"]:bar for bar in score["bars"]}
    root = pitch(b[5]["bass"].split("+")[0])
    delta = nearest(pitch("C#2"), root)
    major = any((pitch(n)-root) % 12 == 4 for n in b[5]["triplets"].split())
    home = label.endswith("a")

    def region(first, last, amount):
        for i in range(first, last+1):
            shift(b[i], amount)

    def mode(i, third):
        # The source in these bars is minor. Change only its third.
        if third:
            change(b[i], lambda p: p+1 if (p-root) % 12 == 3 else p)

    if home:
        # Bar 9 states the new tonic, then the inner phrase travels to iv.
        region(9, 12, nearest(pitch("E2"), root))
        if not major:
            change(b[9], lambda p: p-1 if (p-root) % 12 == 4 else p)
        region(13, 41, delta)
        # At 12 the leading tone should lead to the new analogue of B minor.
        shift(b[12], delta-nearest(pitch("E2"), root))
        region(46, 69, delta)
        if major:
            # The cadence at 45 resolves to the new major tonic.
            region(46, 48, nearest(pitch("E2"), root)-delta)
            for i in (27, 30, 31, 33, 49, 59, 62, 64, 66, 67, 68, 69):
                mode(i, True)
    else:
        # Each excursion starts and ends at an existing phrase boundary.
        region(19, 22, nearest(pitch("F#2"), root))
        region(34, 41, delta)
        region(56, 64, delta)
        if major:
            for i in (59, 62, 64):
                mode(i, True)

    # The entry at 23 is a transposed, higher answer to the opening.
    # A moves to IV. B revisits the actual foreign key, then comes home.
    up = 5 if home else 0
    for dst, src in ((23,5),(24,6),(25,7)):
        echo(b[dst], b[src], up)
    bass23 = pitch(b[23]["bass"].split("+")[0])
    b[23]["melody"] = name(bass23+12)+":12 "+b[23]["melody"]
    # Keep the three attacks and bass durations of the old turn in 25.
    a, z = [s.split(":")[0] for s in b[25]["melody"].split()]
    first, second = [s.split(":")[0] for s in b[25]["bass"].split()]
    # Last attack takes its harmony from the first beat of the eighth bar.
    tail = deepcopy(b[8])
    shift(tail, up)
    b[25]["triplets"] = " ".join(b[25]["triplets"].split()[:9]+tail["triplets"].split()[:3])
    low = tail["bass"].split(":")[0]
    b[25]["bass"] = f"{first}:24 {second}:12 {low}:12"
    top = tail.get("melody", "G#4").split(":")[0]
    b[25]["melody"] = f"{a}:24 {z}:12 {top}:12"

    if not home:
        # In the octave echoes, replace the two stationary inner notes
        # by those of the returning pivot and of bar 8. Preserve the contour.
        for dst, src, offset in ((28,7,6),(29,7,6),(30,8,0),(31,8,0)):
            chord = b[src]["triplets"].split()[offset:offset+3]
            tokens = b[dst]["triplets"].split()
            for k in range(4):
                for j in (1,2):
                    idx = 3*k+j
                    old = pitch(tokens[idx])
                    tokens[idx] = name(old + nearest(old, pitch(chord[j])))
            b[dst]["triplets"] = " ".join(tokens)

    for i in range(42,46):
        echo(b[i],b[i-37])

    if home:
        # Reuse the distinctive turn in 7–8 before the final cadence.
        # Two separate octave attacks per half bar, no added pulse.
        for dst, src in ((57,7),(58,8)):
            b[dst]["triplets"] = b[src]["triplets"]
            halves = [s.split(":")[0] for s in b[src]["bass"].split()]
            b[dst]["bass"] = (f"{halves[0]}:24 {halves[1]}:12 {halves[1]}:12" if dst == 58
                              else " ".join(f"{v}:12" for v in halves for _ in range(2)))
            line = [v.split(":")[0] for v in b[src]["melody"].split()]
            if dst == 57:
                b[dst]["melody"] = " ".join(f"{v}:12" for v in line for _ in range(2))
            else:
                b[dst]["melody"] = b[src]["melody"]
        if label == "2a":
            change(b[55], lambda p: p-1 if (p-root)%12 == 4 else p)

    # These phrases share a 60-unit bass tie and a question/answer contour.
    # Project 5 -> 7 -> 5 -> 8 onto their rhythm, keeping the tied roots.
    for start, offset in ((15, -2 if home else nearest(root, pitch("B1"))), (51,0)):
        for k, source in enumerate((5,7,5,8)):
            dst = b[start+k]
            template = deepcopy(b[source])
            shift(template, offset)
            pattern = template["triplets"].split()
            roots = [pitch(t.split("+")[0]) for t in template["bass"].split()]
            if len(roots)==1:
                roots *= 2
            def snap(old, beat):
                members = [pitch(t) for t in pattern[3*beat:3*beat+3]]+[roots[beat//2]]
                return min((old+nearest(old,p) for p in members), key=lambda n:abs(n-old))
            # Revoice the triads near the original right hand.
            revised = []
            for beat in range(4):
                old = pitch(dst["triplets"].split()[3*beat])
                pcs = {pitch(t)%12 for t in pattern[3*beat:3*beat+3]}
                low = min((old+nearest(old,p) for p in sorted(pcs)),key=lambda n:abs(n-old))
                revised.extend(name(low+n) for n in sorted((p-low)%12 for p in pcs))
            dst["triplets"] = " ".join(revised)
            def octave(n):
                key = 29+(n-29)%12
                return name(key)+"+"+name(key+12)
            if k%2:
                dst["bass"] = "@12 "+ " ".join(octave(roots[j])+":12" for j in (0,1,1))
            else:
                dst["bass"] = octave(roots[0])+":60"
            tokens = dst["melody"].split()
            for idx,beat in ((0,0),(-1,3)):
                old, duration = tokens[idx].split(":")
                tokens[idx] = name(snap(pitch(old),beat))+":"+duration
            dst["melody"] = " ".join(tokens)

    # The coda transfers the opening's dotted voice to the left hand.
    for dst, src in ((60,5),(61,6)):
        b[dst]["triplets"] = b[src]["triplets"]
        bass = b[src]["bass"].split("+")[0]
        note = name(pitch(b[src]["melody"].split()[-1].split(":")[0])-24)
        if pitch(note) <= pitch(bass):
            bass = name(pitch(bass)-12)
        b[dst]["bass"] = f"{note}:36 @0 {bass}:48 @36 {note}:9 {note}:3"
    if not home:
        # Restore the original dominant in 65. Resolve to the original ending.
        # The synthesis of the two keys is deliberately left audible.
        assert b[65] == original["bars"][64]
    return score


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for label in LABELS:
        f = f"variant_{label}.json"
        data = build(read(DEFAULT), read(DEFAULT.with_name(f)), label)
        (OUT/f).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
