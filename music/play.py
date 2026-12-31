"""Play a JSON piano score or export a selected bar range."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import wave

import mido
import numpy as np

BAR, QUARTER, RATE = 48, 12, 44100
DEFAULT = Path(__file__).with_name("moonlight.json")


def pitch(name):
    match = re.fullmatch(r"([A-G])([#b]?)(-?\d+)", name)
    if match:
        key, accidental, octave = match.groups()
        n = 12 * (int(octave) + 1) + "C D EF G A B".index(key)
        n += {"#": 1, "b": -1, "": 0}[accidental]
        if 0 <= n <= 127:
            return n
    raise ValueError(f"Invalid pitch {name!r}")


def notes(score, first, last, solo=None):
    """Yield (start, end, channel, pitch, velocity), clipping sustained notes."""
    voices = score["voices"]
    if not 1 <= first <= last <= len(score["bars"]):
        raise ValueError("Invalid bar range")
    if not 1 <= len(voices) <= 9 or solo and solo not in voices:
        raise ValueError("Expected 1–9 voices and a known solo voice")
    left, right = (first - 1) * BAR, last * BAR
    for i, bar in enumerate(score["bars"]):
        if bar["bar"] != i + 1 or bar.keys() - voices.keys() - {"bar"}:
            raise ValueError(f"Check number and voice names at bar {i+1}")
        for channel, (voice, velocity) in enumerate(voices.items()):
            if solo and voice != solo:
                continue
            cursor = 0
            for token in bar.get(voice, "").split():
                try:
                    if token.startswith("@"):
                        cursor = int(token[1:])
                        if not 0 <= cursor < BAR:
                            raise ValueError("Offset outside bar")
                        continue
                    chord, sep, length = token.partition(":")
                    duration = int(length) if sep else 4
                    if cursor >= BAR or duration <= 0 or not 1 <= velocity <= 127:
                        raise ValueError("Invalid onset, duration or velocity")
                    start = i * BAR + cursor
                    end = start + duration
                    if end > len(score["bars"]) * BAR:
                        raise ValueError("Note exceeds score")
                    for name in chord.split("+"):
                        key = pitch(name)
                        if start < right and end > left:
                            yield max(start-left, 0), min(end, right)-left, channel, key, velocity
                    cursor += duration
                except ValueError as exc:
                    raise ValueError(f"Bar {i+1}, {voice}, {token}: {exc}") from exc


def midi(events, length, bpm, path):
    file = mido.MidiFile(ticks_per_beat=480)
    track = file.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    track.append(mido.MetaMessage("time_signature", numerator=2, denominator=2))
    changes = []
    for start, end, channel, key, velocity in events:
        changes.extend([(start, velocity, channel, key), (end, 0, channel, key)])
    prev = 0
    for pos, vel, channel, key in sorted(changes):  # release before restrike
        track.append(mido.Message("note_on" if vel else "note_off", channel=channel,
                                  note=key, velocity=vel, time=(pos-prev)*40))
        prev = pos
    track.append(mido.MetaMessage("end_of_track", time=(length-prev)*40))
    file.save(path)


def synthesize(events, length, bpm, cache=None):
    """Return unnormalized mono samples. Cache may be shared between scores."""
    samples = RATE * 60 / (QUARTER * bpm)
    release = int(0.65 * RATE)
    mix = np.zeros(round(length * samples) + release, dtype=np.float32)
    if cache is None:
        cache = {}
    for start, end, _, key, velocity in events:
        size = round((end-start) * samples)
        if (key, size) not in cache:
            t = np.arange(size + release) / RATE
            freq = 440 * 2 ** ((key - 69) / 12)
            tone = np.zeros_like(t)
            for h, weight in enumerate((1, .48, .22, .12, .065, .035), 1):
                if h * freq >= RATE / 2:
                    break
                phase = 2 * np.pi * freq * h * t
                tone += weight * np.sin(phase) * np.exp(-t * (.48 + .15*h + freq/1600))
            tone *= np.minimum(1, t / .005)
            tone[size:] *= np.linspace(1, 0, release) ** 3
            cache[key, size] = tone.astype(np.float32)
        offset = int(start * samples)
        mix[offset:offset+size+release] += cache[key, size] * (velocity/127)
    return mix


def render(events, length, bpm, path):
    mix = synthesize(events, length, bpm)
    peak = max(float(mix.max()), -float(mix.min()), .001)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        out.writeframes((mix * (29000 / peak)).astype("<i2").tobytes())


def play(path):
    if sys.platform == "win32":
        import msvcrt
        import winsound

        with wave.open(str(path), "rb") as wav:
            duration = wav.getnframes() / wav.getframerate()
        print("Stop: Esc or Ctrl+C", flush=True)
        try:
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
            end = time.monotonic() + duration + 0.1
            while time.monotonic() < end:
                if sys.stdin.isatty() and msvcrt.kbhit() and msvcrt.getwch() == "\x1b":
                    print("Stopped.")
                    break
                time.sleep(0.04)
        finally:
            winsound.PlaySound(None, 0)
    elif shutil.which("afplay"):
        subprocess.run(["afplay", path], check=True)
    elif shutil.which("aplay"):
        subprocess.run(["aplay", path], check=True)
    elif shutil.which("ffplay"):
        subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", path], check=True)
    else:
        print(f"Open {path} in your audio player.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--bars", metavar="FIRST-LAST")
    parser.add_argument("--solo")
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--no-play", action="store_true")
    args = parser.parse_args(argv)
    try:
        score = json.loads(args.script.read_text(encoding="utf-8"))
        first, last = map(int, args.bars.split("-")) if args.bars else (1, len(score["bars"]))
        bpm = score["bpm"] if args.bpm is None else args.bpm
        if not 10 <= bpm <= 400:
            raise ValueError("BPM must be between 10 and 400")
        events = sorted(notes(score, first, last, args.solo))
        length = (last-first+1)*BAR
        args.out.mkdir(parents=True, exist_ok=True)
        name = f"{args.script.stem}_{first}-{last}_{bpm}_{args.solo or 'all'}"
        audio = args.out / (name + ".wav")
        midi(events, length, bpm, args.out / (name + ".mid"))
        render(events, length, bpm, audio)
        print(f"{len(events)} notes: {audio} + MIDI")
        if not args.no_play:
            if sys.platform != "win32":
                print("Stop: Ctrl+C", flush=True)
            play(audio)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
