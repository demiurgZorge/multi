"""python eyes8.py --url http://192.168.1.71:8188
--ref PATH задаёт исходник. --start 5 --end 8 запускает часть серии в новой папке.
--dry-run проверяет параметры без подключения к серверу.
"""
import argparse
import csv
import json
import logging
import shutil
import time
from datetime import datetime
from pathlib import Path

from acting20 import Portrait, ROOT, URL

PROMPT = "Close both eyes completely. The man is sleeping with his eyes shut."
SEED = 2040
# CFG, steps, output width, output height. Reference stays at 448 x 288.
TESTS = [
    (1.7, 18, 448, 288),
    (3.0, 18, 448, 288),
    (4.0, 18, 448, 288),
    (6.0, 18, 448, 288),
    (4.0, 30, 448, 288),
    (4.0, 50, 448, 288),
    (4.0, 30, 896, 576),
    (4.0, 50, 896, 576),
]


class EyeTest(Portrait):
    def prepare_graph(self, template, prompt, names, seed):
        g = super().prepare_graph(template, prompt, names, seed)
        cfg, steps, width, height = self.params
        g["92:103"]["inputs"]["cfg"] = cfg
        g["92:102"]["inputs"]["steps"] = steps
        del g["92:114"]
        for node in ("92:102", "92:113"):
            g[node]["inputs"].update(width=width, height=height)
        return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--ref", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=len(TESTS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.start <= args.end <= len(TESTS):
        parser.error("1 <= start <= end <= 8")
    ref = args.ref
    if ref is None:
        choices = (p for p in (ROOT/"results").glob("shots20_*/20_last_look.*")
                   if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
        ref = max(choices, key=lambda p: p.stat().st_mtime_ns, default=None)
    if not ref or not ref.is_file():
        parser.error("Нет кадра 20_last_look. Укажите путь через --ref.")
    print("Исходник", ref.resolve(), flush=True)
    client = EyeTest(args.url)
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    indices = range(args.start, args.end + 1)
    for i in indices:
        client.params = TESTS[i-1]
        client.prepare_graph(template, PROMPT, [ref.name], SEED)
        if args.dry_run:
            print(i, client.params)
    if args.dry_run:
        return
    out = ROOT/"results"/datetime.now().strftime("eyes8_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    original = shutil.copyfile(ref, out/("00_original" + ref.suffix.lower()))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    logging.info("Исходник %s | seed=%s | %s", ref.resolve(), SEED, PROMPT)
    gallery = out/"compare.html"
    gallery.write_text(f"""<!doctype html><meta charset="utf-8"><title>Глаза · 8 тестов</title>
<style>body{{font:16px system-ui;background:#202226;color:white;margin:24px}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,448px),448px));gap:20px}}
figure{{margin:0;background:url('{original.name}') top left/100% auto no-repeat}}
img{{display:block;width:100%}}figure:hover img,figure:focus img{{opacity:0}}
figcaption{{padding:8px 0;background:#202226}}</style>
<h2>Закрыты ли оба глаза?</h2><p>Наведите курсор для сравнения с исходником. Нажмите для полного размера.</p><main>
""", encoding="utf-8")
    start = time.perf_counter()
    done = 0
    try:
        with (out/"summary.csv").open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["file", "cfg", "steps", "width", "height", "seed", "seconds", "prompt_id", "prompt"])
            for i in indices:
                client.params = TESTS[i-1]
                cfg, steps, w, h = client.params
                tag = f"{i:02}_cfg{cfg:g}_{steps}steps_{w}x{h}"
                logging.info(tag)
                tick = time.perf_counter()
                result = Path(client.generate(PROMPT, [original], SEED, out)[0])
                target = result.rename(out/(tag + result.suffix))
                seconds = time.perf_counter() - tick
                writer.writerow([target.name, cfg, steps, w, h, SEED, round(seconds, 3), result.name.split("_")[0], PROMPT])
                stream.flush()
                with gallery.open("a", encoding="utf-8") as page:
                    page.write(f'<figure tabindex="0"><a href="{target.name}"><img src="{target.name}" alt="{tag}"></a>'
                               f'<figcaption>{i:02} · CFG {cfg:g} · {steps} шагов · {w}×{h} · {seconds:.1f} с</figcaption></figure>\n')
                done += 1
    finally:
        elapsed = time.perf_counter() - start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %.2f с", done, len(indices), elapsed)
        with gallery.open("a", encoding="utf-8") as page:
            page.write(f"</main><p>Готово {done} из {len(indices)} за {elapsed:.1f} с</p>")


if __name__ == "__main__":
    main()
