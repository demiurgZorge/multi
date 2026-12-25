"""20 выражений лица одной взрослой женщины. Все варианты независимы.
python face_emotions20.py --url http://192.168.1.71:8188 --steps 12
python face_emotions20.py --photo 03_face.webp --steps 18 --only 3 9 15
python face_emotions20.py --face 10 --source results/faces20_YYYYMMDD_HHMMSS_ffffff
"""
import argparse
import csv
import logging
import shutil
from datetime import datetime
from html import escape
from pathlib import Path

from comfy_client import Comfy, URL, build_graph
from face_edits import Editor, RESULTS

EMOTIONS = [
    ("Нежность", "Tender affection. Soften the gaze, gently lift the inner eyebrows and form a small warm closed-mouth smile."),
    ("Радость", "Genuine happiness. Raise both cheeks high, crinkle the outer eye corners and spread a broad smile showing the upper teeth."),
    ("Безудержный смех", "Caught in a burst of uncontrollable laughter. Squeeze the eyes almost shut, bunch up the cheeks and drop the jaw into a wide open laughing smile."),
    ("Восторг", "Delighted amazement. Raise both eyebrows into high arches, open the eyes wide and lift both mouth corners around an open joyful gasp."),
    ("Облегчение", "Deep relief after a scare. Close the eyes, release the tension between the brows and breathe out through softly parted lips with a faint smile."),
    ("Гордость", "Quiet pride. Keep the eyes steady, let the upper lids lower slightly and press the lips together into a restrained satisfied smile."),
    ("Смущение", "She is embarrassed by unexpected praise. Glance down to one side, lift the cheeks and tuck the lower lip inward to suppress a crooked smile."),
    ("Любопытство", "Keen curiosity. Lift one brow slightly, focus the eyes intently and part the lips just as she is about to ask a question."),
    ("Удивление", "Sudden pure surprise. Raise both eyebrows, show a little white above the irises and drop the jaw into a round open O with relaxed mouth corners."),
    ("Растерянность", "Bewilderment. Draw the inner brows together unevenly, one brow higher than the other. Leave the mouth half open and slightly off center."),
    ("Недоверие", "Skeptical disbelief. Arch one eyebrow, narrow the opposite eye and push the closed lips sideways into a doubtful purse."),
    ("Презрение", "Cold contempt. Tighten and lift only one corner of the mouth into a sharp unilateral sneer. Lower the eyelids and leave the opposite cheek relaxed."),
    ("Отвращение", "Strong disgust at a foul smell. Wrinkle the nose, lift the upper lip on both sides, narrow the eyes and push the lower lip forward."),
    ("Раздражение", "Barely contained irritation. Pull the brows low and close together, tighten the lower eyelids and compress the lips into a thin straight line."),
    ("Ярость", "Furious mid-shout. Drive the brows sharply down and inward, flare the nostrils, tense the jaw muscles and open the mouth wide with teeth exposed."),
    ("Тревога", "Anxious anticipation. Raise and knit the inner brows, tense the lower lids, glance sideways and press the lower lip against the upper teeth."),
    ("Ужас", "She freezes in terror. Raise and pull the brows together, open the eyes very wide, tense the lower lids and stretch the open mouth horizontally back."),
    ("Вина", "Remorse after admitting a mistake. Lower the gaze, draw the inner eyebrows upward together, tighten the chin and fold the lips inward."),
    ("Печаль", "Quiet sadness. Lift just the inner brow ends, let the upper eyelids droop and turn both corners of the closed mouth visibly downward."),
    ("Отчаяние", "Overwhelming grief mid-sob. Pinch the raised inner brows together, squeeze the eyelids shut, bunch the chin and open the mouth in a deep downward curve."),
]


def prompt(action):
    return ("Change the facial expression of the adult woman in reference_image1. " + action +
            " Let the features move naturally with the expression. Keep the same woman's identity, "
            "age, head orientation, hair, clothing, background, lighting and framing. "
            "One photorealistic photograph, natural skin texture, no illustration, no text.")


class PhotoEditor(Comfy):
    """Для произвольного размера фото оставляем масштабирование штатного графа."""
    def prepare_graph(self, template, text, names, seed):
        graph = build_graph(template, text, names, seed)
        graph["92:102"]["inputs"]["steps"] = self.steps
        graph["92:111"]["inputs"]["resolution_steps"] = 16
        return graph


def find_photo(args):
    if args.photo:
        if args.photo.is_file() and args.photo.suffix.lower() in (".webp", ".png", ".jpg", ".jpeg"):
            return args.photo
        raise SystemExit("Проверьте путь --photo. Поддерживаются WebP, PNG и JPEG.")
    folders = [args.source] if args.source else sorted(RESULTS.glob("faces20_*"), reverse=True)
    for folder in folders:
        for ext in ("webp", "png", "jpg", "jpeg"):
            path = folder / f"{args.face:02}_face.{ext}"
            if path.is_file():
                return path
    raise SystemExit(f"Нет портрета № {args.face:02}. Укажите --photo или папку --source.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--photo", type=Path, help="Свой портрет одной взрослой женщины")
    p.add_argument("--source", type=Path, help="Папка с результатами faces20.py")
    p.add_argument("--face", type=int, choices=range(1, 21), help="Номер исходника, по умолчанию 3")
    p.add_argument("--steps", type=int, default=12, help="Число шагов для каждого кадра (12)")
    p.add_argument("--seed", type=int, default=2040, help="Общий seed для всей серии")
    p.add_argument("--only", type=int, nargs="+", choices=range(1, 21))
    p.add_argument("--dry-run", action="store_true", help="Показать промпты без фото и ComfyUI")
    args = p.parse_args()
    if args.photo and (args.source or args.face):
        p.error("--photo используется отдельно от --source и --face")
    if args.steps < 1 or not 0 <= args.seed < 2**64:
        p.error("Нужно положительное число шагов и seed от 0 до 2**64-1")
    args.face = args.face or 3
    ids = list(dict.fromkeys(args.only or range(1, 21)))
    jobs = [(i, EMOTIONS[i-1][0], prompt(EMOTIONS[i-1][1])) for i in ids]
    if args.dry_run:
        for i, label, text in jobs:
            print(f"{i:02} · {label} · steps {args.steps} · seed {args.seed}\n{text}\n")
        return
    source = find_photo(args)
    out = RESULTS / datetime.now().strftime(f"emotions20_s{args.steps}_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    ref = Path(shutil.copyfile(source, out / ("original" + source.suffix.lower())))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    logging.info("Исходник %s | Галерея %s", source, out/"gallery.html")
    client = (PhotoEditor if args.photo else Editor)(args.url)
    client.steps = args.steps
    with (out/"gallery.html").open("w", encoding="utf-8") as page, (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["file", "emotion", "steps", "seed", "prompt"])
        page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Эмоции</title>
<style>body{{margin:3%;background:#151719;color:#eee;font:16px system-ui}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:20px 12px}}
img{{width:100%;display:block}}header{{display:flex;align-items:center;gap:20px}}header img{{width:110px}}
label,summary{{cursor:pointer;color:#fdc578}}#blind:checked~main .name{{display:none}}
#compare:checked~main img{{content:url('{ref.name}')}}article{{line-height:1.6}}</style>
<header><a href="{ref.name}"><img src="{ref.name}" alt="Исходник"></a><div><h1>Эмоции</h1>
<p>Шагов {args.steps} · seed {args.seed}</p></div></header><hr>
<input id="blind" type="checkbox"><label for="blind">Скрыть названия</label>
<input id="compare" type="checkbox"><label for="compare">Показать оригинал во всех кадрах</label><hr><main>""")
        page.flush()
        for i, label, text in jobs:
            logging.info("%02d · %s · шагов %d", i, label, args.steps)
            result = Path(client.generate(text, [ref], args.seed, out)[0])
            name = result.rename(out/f"{i:02}_emotion{result.suffix}").name
            writer.writerow([name, label, args.steps, args.seed, text])
            stream.flush()
            page.write(f'<article><a href="{name}"><img src="{name}" alt="{i:02}" '
                       f'onmouseenter="this.src=\'{ref.name}\'" onmouseleave="this.src=\'{name}\'"></a>'
                       f'<b>{i:02}</b> <span class="name">{escape(label)}</span>'
                       f'<details class="name"><summary>Промпт</summary>{escape(text)}</details></article>')
            page.flush()
        page.write("</main></html>")


if __name__ == "__main__":
    main()
