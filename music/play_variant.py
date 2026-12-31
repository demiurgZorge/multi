"""Play a study: 1 (original study), 1a (development), 1b (return), through 5b."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=str.lower, choices=[f"{i}{suffix}" for i in range(1, 6) for suffix in ("", "a", "b")])
    parser.add_argument("--no-play", action="store_true", help="Export MIDI and WAV only")
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--influence", action="store_true", help="Play the second 69-bar experiment")
    versions.add_argument("--full", action="store_true", help="Play all 69 bars (1a through 5b)")
    parser.add_argument("--bars", metavar="FIRST-LAST")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    score = root / f"variant_{args.number}.json"
    if args.full or args.influence:
        if len(args.number) == 1:
            parser.error("This version requires a branch, e.g. 1a or 1b")
        score = root / ("influence" if args.influence else "full") / score.name
    command = [sys.executable, str(root / "play.py"), str(score)]
    if args.influence:
        command.extend(["--out", "output/influence"])
    if args.bars:
        command.extend(["--bars", args.bars])
    if args.no_play:
        command.append("--no-play")
    return subprocess.call(command)


if __name__ == "__main__":
    sys.exit(main())
