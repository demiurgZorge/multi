"""Play one five-bar study: python play_variant.py 1"""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int, choices=range(1, 6))
    parser.add_argument("--no-play", action="store_true", help="Export MIDI and WAV only")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    score = root / f"variant_{args.number}.json"
    command = [sys.executable, str(root / "play.py"), str(score)]
    if args.no_play:
        command.append("--no-play")
    return subprocess.call(command)


if __name__ == "__main__":
    sys.exit(main())
