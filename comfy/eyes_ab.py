"""python eyes_ab.py --url http://192.168.1.71:8188
По умолчанию только контрольная пара. --start 3 --end 6 для расширенной проверки.
--ref PATH задаёт исходник. --dry-run проверяет графы без сети.
"""
import argparse
import csv
import json
import logging
import shutil
import time
from datetime import datetime
from pathlib import Path

from eyes8 import EyeTest, ROOT, URL, PROMPT, SEED

# Название, отрицательная ветка, шаги, ширина и высота референса.
RUNS = [
    ("01_zero_18", "zero", 18, 448, 288),
    ("02_empty_18", "empty", 18, 448, 288),
    ("03_empty_30", "empty", 30, 448, 288),
    ("04_empty_50", "empty", 50, 448, 288),
    ("05_empty_30_small", "empty", 30, 224, 144),
    ("06_empty_50_small", "empty", 50, 224, 144),
]


class BranchTest(EyeTest):
    def select(self, run):
        _, self.mode, steps, self.rw, self.rh = run
        self.params = (4.0, steps, 448, 288)

    def prepare_graph(self, template, prompt, names, seed):
        g = super().prepare_graph(template, prompt, names, seed)
        g["92:111"]["inputs"].update(width=self.rw, height=self.rh)
        if self.mode == "empty":
            # Keep the negative ReferenceLatent and its original VAE connection.
            clip = g["92:109"]["inputs"]["clip"]
            g["92:86"] = dict(class_type="CLIPTextEncode", inputs=dict(clip=clip, text=""))
        return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--ref", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    end = args.end if args.end is not None else (2 if args.start <= 2 else len(RUNS))
    if not 1 <= args.start <= end <= len(RUNS):
        parser.error("1 <= start <= end <= 6")
    runs = RUNS[args.start-1:end]
    ref = args.ref
    if ref is None:
        for pattern in ("eyes8_*/00_original.*", "shots20_*/20_last_look.*"):
            paths = (p for p in (ROOT/"results").glob(pattern)
                     if p.is_file() and p.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg"))
            ref = max(paths, key=lambda p: p.stat().st_mtime_ns, default=None)
            if ref:
                break
    if not ref or not ref.is_file():
        parser.error("Укажите --ref с путём к исходному портрету.")
    print("Исходник", ref.resolve(), flush=True)
    client = BranchTest(args.url)
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    for run in runs:
        client.select(run)
        client.prepare_graph(template, PROMPT, [ref.name], SEED)
        if args.dry_run:
            print(*run)
    if args.dry_run:
        return
    out = ROOT/"results"/datetime.now().strftime("eyes_ab_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    original = shutil.copyfile(ref, out/("00_original" + ref.suffix.lower()))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    logging.info("Исходник %s | CFG 4 | seed %s | %s", ref.resolve(), SEED, PROMPT)
    start = time.perf_counter()
    with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"compare.html").open("w", encoding="utf-8") as page:
        writer = csv.writer(stream)
        writer.writerow(["file", "negative", "cfg", "steps", "reference", "output", "seed", "seconds", "prompt_id", "prompt"])
        page.write(f"""<!doctype html><meta charset="utf-8"><title>Сравнение CFG</title>
<style>body{{background:#202226;color:white;font:16px system-ui}}
figure{{display:inline-block;margin:8px;vertical-align:top;background:url('{original.name}') top left/448px 288px no-repeat}}
img{{display:block;width:448px;height:288px}}img:hover{{opacity:0}}figcaption{{padding:8px 0}}</style>
<p>CFG 4 · Наведите курсор на результат, чтобы увидеть исходник.</p>
<figure><img src="{original.name}"><figcaption>Исходник</figcaption></figure>""")
        for run in runs:
            client.select(run)
            tag, mode, steps, w, h = run
            logging.info("%s | референс %dx%d", tag, w, h)
            tick = time.perf_counter()
            result = Path(client.generate(PROMPT, [original], SEED, out)[0])
            target = result.rename(out / (tag + result.suffix))
            seconds = time.perf_counter() - tick
            writer.writerow([target.name, mode, 4, steps, f"{w}x{h}", "448x288", SEED,
                             round(seconds, 3), result.name.split("_")[0], PROMPT])
            stream.flush()
            page.write(f'<figure><img src="{target.name}"><figcaption>{tag} · {w}×{h} · {seconds:.1f} с</figcaption></figure>')
            page.flush()
    logging.info("Вся серия %.2f с", time.perf_counter()-start)


if __name__ == "__main__":
    main()
