"""Play Moonlight and a variant in sync. Left = original, right = variant."""
import argparse
import json
from pathlib import Path
import sys
import wave

import numpy as np

from play import BAR, DEFAULT, RATE, notes, play, synthesize


def compare(original, variant, first, last, bpm, solo, mono, path):
    cache = {}
    def track(score):
        events = sorted(notes(score, first, last, solo))
        return synthesize(events, (last-first+1)*BAR, bpm, cache)

    left, right = track(original), track(variant)
    # One gain for the entire pair keeps identical passages sample-identical.
    peak = max(.001, *(float(np.max(np.abs(x))) for x in (left, right)))
    gain = 29000 / peak
    with wave.open(str(path), "wb") as out:
        out.setparams((1 if mono else 2, 2, RATE, 0, "NONE", "NONE"))
        for start in range(0, len(left), RATE):
            a, b = left[start:start+RATE], right[start:start+RATE]
            block = (a+b)*.5 if mono else np.column_stack((a,b))
            out.writeframesraw((block*gain).astype("<i2").tobytes())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", type=str.lower,
                        choices=[f"{n}{s}" for n in range(1,6) for s in ("","a","b","c","d")])
    versions = parser.add_mutually_exclusive_group()
    for flag in ("full","influence","short"):
        versions.add_argument("--"+flag, dest="version", action="store_const", const=flag)
    parser.add_argument("--mono", action="store_true", help="Mix the two parts equally")
    parser.add_argument("--bars", metavar="FIRST-LAST")
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--solo", choices=("melody","bass","triplets"))
    parser.add_argument("--no-play", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("output/compare"))
    args = parser.parse_args(argv)
    version = args.version or ("short" if len(args.variant)==1 else "influence")
    if args.variant.endswith(("c","d")):
        if args.version:
            parser.error("C/D already contain all 69 bars. Use --bars for an excerpt.")
        version = "minor"
    if version != "short" and len(args.variant)==1:
        parser.error("Choose a branch such as 1a or 1b")
    directory = DEFAULT.parent if version == "short" else DEFAULT.parent/version
    try:
        original = json.loads(DEFAULT.read_text(encoding="utf-8"))
        target = directory / f"variant_{args.variant}.json"
        variant = json.loads(target.read_text(encoding="utf-8"))
        first, last = map(int, args.bars.split("-")) if args.bars else (1,len(variant["bars"]))
        bpm = original["bpm"] if args.bpm is None else args.bpm
        if not 10 <= bpm <= 400:
            parser.error("BPM must be between 10 and 400")
        mode = "mono" if args.mono else "stereo"
        args.out.mkdir(parents=True,exist_ok=True)
        path = args.out / (f"{version}_{args.variant}_{first}-{last}_{bpm}_"
                           f"{args.solo or 'all'}_{mode}.wav")
        print("Mono: 50/50" if args.mono else "Left: original | Right: variant", flush=True)
        compare(original, variant, first, last, bpm, args.solo, args.mono, path)
        print(path, flush=True)
        if not args.no_play:
            if sys.platform != "win32":
                print("Stop: Ctrl+C", flush=True)
            play(path)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (KeyError, OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
