"""Play a study: 1 (original study), 1a (development), 1b (return), through 5b. 1c through 5d play full minor studies."""
import argparse
from pathlib import Path
from play import main as run_player
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=str.lower, choices=[f"{i}{suffix}" for i in range(1, 6) for suffix in ("", "a", "b", "c", "d")])
    parser.add_argument("--no-play", action="store_true", help="Export MIDI and WAV only")
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--influence", action="store_true", help="Play the second 69-bar experiment")
    versions.add_argument("--full", action="store_true", help="Play all 69 bars (1a through 5b)")
    parser.add_argument("--bars", metavar="FIRST-LAST")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    score = root / f"variant_{args.number}.json"
    minor = args.number.endswith(("c", "d"))
    if minor:
        if args.full or args.influence:
            parser.error("C/D already contain all 69 bars. Omit --full and --influence.")
        score = root / "minor" / score.name
    elif args.full or args.influence:
        if len(args.number) == 1:
            parser.error("This version requires a branch, e.g. 1a or 1b")
        score = root / ("influence" if args.influence else "full") / score.name
    command = [str(score)]
    if minor:
        command.extend(["--out", "output/minor"])
    elif args.influence:
        command.extend(["--out", "output/influence"])
    if args.bars:
        command.extend(["--bars", args.bars])
    if args.no_play:
        command.append("--no-play")
    return run_player(command)


if __name__ == "__main__":
    sys.exit(main())
