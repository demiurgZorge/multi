"""Convert one or more local 16-bit WAV files to MP3 beside the originals."""
import argparse
from pathlib import Path
import wave


def convert(source, bitrate=128):
    try:
        import lameenc
    except ImportError as exc:
        raise ValueError("Для MP3 выполните python -m pip install lameenc") from exc
    dest = source.with_suffix(".mp3")
    with wave.open(str(source), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getnchannels() not in (1, 2):
            raise ValueError("Expected 16-bit mono or stereo WAV")
        encoder = lameenc.Encoder()
        encoder.set_bit_rate(bitrate)
        encoder.set_in_sample_rate(wav.getframerate())
        encoder.set_channels(wav.getnchannels())
        encoder.set_quality(2)
        with dest.open("xb") as out:
            try:
                while frame := wav.readframes(32768):
                    out.write(encoder.encode(frame))
                out.write(encoder.flush())
            except BaseException:
                out.close()
                dest.unlink(missing_ok=True)
                raise
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--bitrate", type=int, choices=(64, 96, 128, 192), default=128)
    args = parser.parse_args()
    for path in args.files:
        try:
            print(convert(path, args.bitrate))
        except FileExistsError:
            print("Already exists:", path.with_suffix(".mp3"))
        except (ValueError, OSError, wave.Error) as exc:
            parser.error(str(exc))
