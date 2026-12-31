"""Five harmonic seeds, two minor destinations each. Run to rebuild minor/*.json."""
from copy import deepcopy
import json

from extend import DEFAULT, name, pitch, read
from influence import shift

OUT = DEFAULT.parent / "minor"
LABELS = [f"{i}{branch}" for i in range(1,6) for branch in "cd"]
# Each half-bar has a bass and a rising figure. Middle C is C4.
# Accidentals that sound the same on this piano share a MIDI pitch.
THIRD = [
    "F#1 A3 C#4 E4 / D#2 A3 C#4 F#4",
    "A#1 G#3 C#4 E4 / A1 G#3 C#4 E4",
    "E2 G3 B3 D4 / D#2 F#3 A3 C#4",
    "F#1 G#3 C#4 E4 / F#1 A3 C#4 E4",
    "A1 G#3 C#4 E4 / G1 G3 B3 E4",
]
FOURTH = {
    "1c":"G#1 A3 C#4 F#4 / G#1 A3 C4 F#4",
    "1d":"G#1 B3 D4 F#4 / C#2 B3 D4 E#4",
    "2c":"G#1 G#3 C#4 E4 / G#1 F#3 B#3 D#4",
    "2d":"G2 G3 B3 E4 / F#2 A#3 C#4 E4",
    "3c":"D2 F#3 A3 C4 / D2 F#3 C4 E4",
    "3d":"C2 E3 G3 B3 / B1 A3 C4 D#4",
    "4c":"G#1 F#3 B3 C#4 / G#1 F#3 B#3 E4",
    "4d":"B1 A3 D4 F4 / E2 G#3 D4 F4",
    "5c":"F#1 A3 C#4 E4 / G#1 F#3 B3 B#3",
    "5d":"A#1 G#3 C#4 E4 / D#2 G3 C#4 E4",
}
# Destination shifts from C# minor. C always stays home.
DEST = [5, -2, 3, -4, -5]
# The tonic, inner response, and turn are voiced here in C# minor.
# The last two triplets of each tonic establish its distinctive colour.
TONIC = [
    "G#3 C#4 E4 / G#3 B3 D#4",
    "G#3 C#4 E4 / G#3 B#3 E4",
    "G#3 C#4 E4 / A#3 D#4 E4",
    "G#3 C#4 E4 / F#3 G#3 E4",
    "G#3 B3 E4 / G3 C#4 E4",
]
ANSWER = [
    "D#2 A3 C#4 F#4 / G#1 A3 B#3 F#4",
    "B1 G#3 C#4 E4 / A#1 G#3 C#4 E4",
    "D#2 A3 C#4 F#4 / D2 A3 C4 F#4",
    "F#1 G#3 C#4 E4 / G#1 F#3 B#3 E4",
    "F#1 A3 C#4 E4 / G#1 F#3 B3 B#3",
]
# The upper voice keeps its repeated attack, then moves with the harmony.
TOP = ["G#4","G#4","A#4","G#4","B4"]
TURN = ["A4 G#4","G#4 G#4","A4 A4","G#4 G#4","A4 B4"]


def octave(note):
    return note + "+" + name(pitch(note)+12)


def pattern(text):
    return [part.split() for part in text.split(" / ")]


def pair(bar, text):
    halves = pattern(text)
    bar["triplets"] = " ".join(t for h in halves for t in h[1:]*2)
    bar["bass"] = " ".join(octave(h[0])+":24" for h in halves)


def tonic(index):
    a,z = pattern(TONIC[index])
    if index == 4:
        return " ".join(a+z+a+["G#3","C#4","E4"])
    return " ".join(a*2+z*2)


def line(bar, names):
    """Replace pitches only. Leave rests, ties and attack times alone."""
    it = iter(names.split())
    bar["melody"] = " ".join(t if t.startswith("@") else next(it)+":"+t.split(":")[1]
                             for t in bar["melody"].split())


def build(original, label):
    result = deepcopy(original)
    result["title"] = f"Moonlight III / {label.upper()} — after Beethoven, Mutopia #276, Stewart Holmes, CC BY-SA 2.5"
    b = {bar["bar"]:bar for bar in result["bars"]}
    i = int(label[0])-1
    delta = DEST[i] if label[1]=="d" else 0
    pair(b[3], THIRD[i])
    pair(b[4], FOURTH[label])
    b[5]["triplets"] = tonic(i)
    line(b[5], " ".join([TOP[i]]*2))
    # A held upper tone changes meaning above the leading-tone bass.
    halves = [
        "G#3 D#4 F#4 / A3 D#4 F#4",
        "G#3 C4 E4 / G#3 D#4 F#4",
        "G#3 D#4 F#4 / G#3 D#4 F#4",
        "F#3 C#4 E4 / F#3 C4 D#4",
        "G#3 B3 F#4 / G#3 C4 F#4",
    ][i].replace(" / "," ").split()
    b[6]["triplets"] = " ".join(halves[:3]*2+halves[3:]*2)
    line(b[6], " ".join([TOP[i]]*3))
    pair(b[7], ANSWER[i])
    line(b[7],TURN[i])
    for n in (5,6,7):
        shift(b[n], delta)

    # A common minor iiø–V(b9) joins all branches to E minor.
    pair(b[8],"F#1 A3 C4 E4 / B1 A3 C4 D#4")
    line(b[8],"A4 F#4 B4")
    b[9]["triplets"] = "G3 B3 E4 "*3+"G3 B3 E4"
    b[10]["triplets"] = "G3 B3 E4 G3 B3 E4 G3 B3 F#4 G3 B3 F#4"
    b[11]["triplets"] = "G3 B3 E4 G3 B3 E4 G3 B3 F#4 G3 B3 E4"

    # Two related questions. Keep the tied bass across each barline.
    for start, trans in ((15,-2),(51,0)):
        for k in (0,2):
            q,r = b[start+k],b[start+k+1]
            # Move the opening colour to the other end of the phrase.
            groups = tonic(i).split()
            if k:
                groups = groups[6:]+groups[:6]
            q["triplets"] = " ".join(name(pitch(t)+trans) for t in groups)
            response = pattern(ANSWER[i] if k==0 else FOURTH[label[0]+"c"])
            def move(t):
                return name(pitch(t)+trans)
            r["triplets"] = " ".join(move(t) for h in response for t in h[1:]*2)
            r["bass"] = "@12 "+" ".join(octave(move(response[j][0]))+":12" for j in (0,1,1))
            # Appoggiatura above the first figure, resolution on the last pulse.
            high = (["A4 C5","G#4 G#4","A4 C5","G#4 C5","A4 B4"] if k==0 else
                    ["A4 C5","G#4 B#4","A4 C5","B4 B#4","A4 B4"])[i]
            line(r, " ".join(move(t) for t in high.split()))
        b[start+4]["triplets"] = " ".join(
            [name(pitch(t)+trans) for t in ("G#3","C#4","E4")]*2
            + b[start+4]["triplets"].split()[6:])

    # Second statement of the 3–5 cadence in F# minor, preserving bass rhythm.
    for n, src in ((21,3),(22,4)):
        temp = deepcopy(b[src])
        shift(temp,5-delta if src==4 else 5)
        b[n]["triplets"] = temp["triplets"]
        b[n]["bass"] = temp["bass"]
        if n==22:
            b[n]["bass"] = " ".join(t.split("+")[0]+":24" for t in temp["bass"].split())
        a,z = (temp["triplets"].split()[j] for j in (2,8))
        line(b[n], a+" "+z if n==21 else a+" "+z+" "+z)
    for dst, src in ((23,5),(24,6)):
        temp = deepcopy(b[src])
        shift(temp,5-delta)
        b[dst]["triplets"] = temp["triplets"]
        b[dst]["melody"] = ("F#3:12 " if dst==23 else "")+temp["melody"]

    # D branches move the whole dominant pedal to the foreign minor.
    for n in range(26,41):
        shift(b[n],delta)
    # Keep the octave echo and vary the two inner voices over the pedal.
    for n in (30,31):
        tokens = b[n]["triplets"].split()
        colors = pattern(TONIC[i])[1]
        for k in (1,3):
            for j in (1,2):
                tokens[3*k+j] = name(pitch(colors[j])+delta+(0 if n==31 else 12))
        b[n]["triplets"] = " ".join(tokens)
    # The ascent answers with the characteristic extension in two registers.
    tokens = b[33]["triplets"].split()
    color = ["D#4","B#3","A#3","F#4","G4"][i]
    for idx in (4,7):
        old = pitch(tokens[idx])
        tokens[idx] = name(old+(pitch(color)+delta-old+6)%12-6)
    b[33]["triplets"] = " ".join(tokens)
    b[41].update(triplets=b[4]["triplets"],bass=b[4]["bass"])
    for n in range(42,46):
        b[n].update(dict(b[n-37],bar=n))
    b[46]["triplets"] = b[46]["triplets"].replace("G#3","G3").replace("G#4","G4")
    b[48]["triplets"] = b[48]["triplets"].replace("G#4","G4",2)
    b[56]["triplets"] = b[56]["triplets"].replace("G#4","G4")

    # Keep the bass approach to 26 in the key of the coming pedal.
    if delta:
        original25 = b[25]
        original25["triplets"] = " ".join(original25["triplets"].split()[:9]+
                                          b[26]["triplets"].split()[:3])
        last = b[26]["bass"].split("+")[0]
        original25["bass"] = " ".join(original25["bass"].split()[:2])+f" {octave(last)}:12"
        line(original25,"C#5 C5 "+b[26]["melody"].split(":")[0])

    # Last cadence recalls the opening at home, then releases all extensions.
    home4 = deepcopy(b[4])
    shift(home4,-delta)
    for dst,src in ((58,b[3]),(59,home4)):
        b[dst]["triplets"] = src["triplets"]
        x,y = src["bass"].split()
        if dst==58:
            b[dst]["bass"] = x+" "+(y.replace(":24",":12")+" ")*2
            b[dst]["bass"] = b[dst]["bass"].strip()
            a,z = (src["triplets"].split()[j] for j in (2,8))
            line(b[dst],a+" "+z+" "+z)
        else:
            b[dst]["bass"] = src["bass"]
            a,z = (src["triplets"].split()[j] for j in (2,8))
            line(b[dst],a+" "+z)
    # Keep the last cadence low even after a distant D excursion.
    for n in (22,59):
        bar = b[n]
        def lower(token):
            chord,duration = token.split(":")
            low = pitch(chord.split("+")[0])
            while low > 44:
                low -= 12
            return (octave(name(low)) if "+" in chord else name(low))+":"+duration
        bar["bass"] = " ".join(lower(token) for token in bar["bass"].split())
    for n in (60,61):
        temp = deepcopy(b[n-55])
        shift(temp,-delta)
        b[n]["triplets"] = temp["triplets"]
        note = name(pitch(TOP[i])-24)
        b[n]["bass"] = b[n]["bass"].replace("G#2",note)
    for n in (62,64):
        t = b[n]["triplets"].split()
        # Return the extension to the rising arpeggio.
        t[4] = name(pitch(color) + (12 if pitch(color)<60 else 0))
        b[n]["triplets"] = " ".join(t)
    return result


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for label in LABELS:
        data = build(read(DEFAULT),label)
        (OUT/f"variant_{label}.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
