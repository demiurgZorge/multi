"""20 независимых вариаций кадра 20_last_look. Python 3.9+, без новых пакетов.
python acting20.py --url http://192.168.1.71:8188
Можно указать --ref путь, --start 9 --end 14, --seed 2040 или --dry-run.
"""
import argparse
import csv
import json
import logging
import shutil
import time
from datetime import datetime
from pathlib import Path

from comfy_client import Comfy, URL, build_graph

ROOT = Path(__file__).resolve().parent
# Имя, проверяемая реакция, инструкция для редактирования.
TAKES = [
    ("neutral", "Нейтральное лицо", "Erase the smile. Relax his brows and leave a level, closed mouth."),
    ("faint", "Едва заметная улыбка", "Reduce his smile to a barely perceptible lift at both corners of his closed mouth."),
    ("contempt", "Презрение", "Raise only the mouth corner on screen left into a contemptuous sneer. Slightly wrinkle the nose."),
    ("suspicion", "Подозрение", "Lift the eyebrow on screen right, lower the other, narrow his eyes and flatten his lips suspiciously."),
    ("fear", "Внезапный испуг", "Widen both eyes, raise and pull together the inner brows, part the lips in a startled breath."),
    ("laugh", "Сдерживает смех", "He stifles a laugh. Cheeks lift, eyes crease, lips press together in a broad suppressed grin."),
    ("resolve", "Холодная решимость", "Lower both brows, focus his eyes forward and press the lips into a firm straight line. Cold resolve."),
    ("relief", "Облегчение", "Show quiet relief. Soften the eyelids, relax the brow and open the lips slightly as he exhales."),
    ("left", "Взгляд влево по экрану", "Move both irises toward the LEFT edge of the image."),
    ("right", "Взгляд вправо по экрану", "Move both irises toward the RIGHT edge of the image."),
    ("up", "Взгляд вверх", "Shift both irises upward toward the top edge of the image."),
    ("down", "Взгляд вниз", "Shift both irises downward toward the bottom edge of the image."),
    ("half", "Веки полуприкрыты", "Lower both upper eyelids halfway, covering the upper half of each amber iris."),
    ("closed", "Глаза закрыты", "Close both eyes completely in a natural blink. Show two closed eyelid lines with no iris visible."),
    ("m", "М / Б / П", "Press the upper and lower lips together in a soft closed seal for the M sound."),
    ("a", "А", "Drop the jaw and open the mouth vertically in a broad relaxed oval for the AH sound."),
    ("i", "И", "Stretch the lips sideways with a narrow horizontal opening and a fine strip of teeth for the EE sound."),
    ("o", "О", "Round the lips into a clearly open medium-sized circle for the OH sound."),
    ("u", "У", "Purse the lips forward into a tiny rounded opening for the OO sound."),
    ("f", "Ф / В", "Touch the upper front teeth to the lower lip for the F sound. Keep the mouth slightly open."),
]


class Portrait(Comfy):
    @staticmethod
    def prepare_graph(template, prompt, names, seed):
        graph = build_graph(template, prompt, names, seed)
        # Размер результата остаётся привязан к размеру первого референса.
        graph["92:111"] = dict(class_type="ImageScale", inputs=dict(
            image=["76", 0], width=448, height=288, upscale_method="area", crop="disabled"))
        return graph


def instruction(index, edit):
    lock = ("Edit only the facial expression." if index <= 8 else
            "Edit only the eyes. Keep the mouth and brows unchanged." if index <= 14 else
            "Edit only the speaking mouth and jaw. Keep eyes and eyebrows unchanged.")
    return (f"{edit} {lock} Use reference_image1 as the original frame. Preserve the same "
            "adult man's identity, head tilt, hair, shoulders, straps, framing, lighting, "
            "background and anime linework. One single portrait, no lettering.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--ref", type=Path)
    parser.add_argument("--seed", type=int, default=2040)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=len(TAKES))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.start <= args.end <= len(TAKES):
        parser.error("Требуется 1 <= start <= end <= 20")
    ref = args.ref
    if ref is None:
        refs = [p for p in (ROOT/"results").glob("shots20_*/20_last_look.*")
                if p.is_file() and p.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg")]
        ref = max(refs, key=lambda p: p.stat().st_mtime_ns, default=None)
    if not ref or not ref.is_file():
        parser.error("Не найден кадр 20_last_look. Укажите --ref с путём к файлу.")
    print("Исходник", ref, flush=True)
    client = Portrait(args.url)
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    jobs = []
    for i in range(args.start, args.end+1):
        key, title, edit = TAKES[i-1]
        prompt = instruction(i, edit)
        client.prepare_graph(template, prompt, [ref.name], args.seed)
        jobs.append((f"{i:02}_{key}", f"{i:02} · {title}", prompt))
        if args.dry_run:
            print(jobs[-1][1])
    if args.dry_run:
        return
    out = ROOT / "results" / datetime.now().strftime("acting20_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    original = shutil.copyfile(ref, out / ("00_original" + ref.suffix.lower()))
    logging.info("Исходник %s", ref.resolve())
    gallery = out / "compare.html"
    gallery.write_text(f"""<!doctype html><meta charset="utf-8"><title>Мимика</title>
<style>body{{background:#191919;color:#eee;font:16px system-ui;margin:2em}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:24px}}
figure{{margin:0;background:url('{original.name}') center top/100% auto no-repeat}}
img{{display:block;width:100%}}figure:hover img,figure:focus img{{opacity:0}}
figcaption{{padding:6px 0;background:#191919}}</style>
<h2>Мимика · 448 × 288</h2><p>Наведите курсор на кадр, чтобы увидеть исходник. Подписи обозначают задания.</p><main>
""", encoding="utf-8")
    start = time.perf_counter()
    done = 0
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["file", "task", "seed", "seconds", "prompt_id", "prompt"])
            for tag, title, prompt in jobs:
                logging.info("%s", title)
                tick = time.perf_counter()
                result = Path(client.generate(prompt, [original], args.seed, out)[0])
                target = result.rename(out / (tag + result.suffix))
                seconds = time.perf_counter() - tick
                writer.writerow([target.name, title, args.seed, round(seconds, 3), result.name.split("_")[0], prompt])
                stream.flush()
                with gallery.open("a", encoding="utf-8") as page:
                    page.write(f'<figure tabindex="0"><img src="{target.name}" alt="{title}"><figcaption>{title} · {seconds:.1f} с</figcaption></figure>\n')
                done += 1
    finally:
        elapsed = time.perf_counter() - start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %d мин %.2f с", done, len(jobs), int(elapsed//60), elapsed%60)
        if done == len(jobs):
            logging.info("Среднее на кадр %.2f с", elapsed/done)
        with gallery.open("a", encoding="utf-8") as page:
            page.write(f"</main><p>Готово {done} из {len(jobs)} за {elapsed:.1f} с</p>")


if __name__ == "__main__":
    main()
