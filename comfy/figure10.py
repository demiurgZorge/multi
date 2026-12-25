"""Чистая генерация FLUX.2 Klein без референсов. Python 3.9+.
python figure10.py --url http://192.168.1.71:8188
python figure10.py --dry-run
python figure10.py --only 3 7 10 --width 768 --height 1024 --steps 12
"""
import argparse
import csv
import json
import logging
import time
from datetime import datetime
from html import escape
from pathlib import Path

from comfy_client import Comfy, URL, build_graph

ROOT = Path(__file__).resolve().parent

# slug, style, subject, visual check, positive prompt
SCENES = [
    ("charcoal", "Уголь", "Контрапост", "Опорная нога, наклон таза и плеч",
     "Academic charcoal life drawing of a nude adult woman aged 35 in contrapposto. Weight on the left leg, right knee relaxed, arms hanging freely. Full figure including feet. Broad charcoal strokes, visible construction lines and white chalk highlights on beige paper."),
    ("renaissance", "Живопись Возрождения", "У мраморной колонны", "Пропорции и мягкая светотень",
     "Italian Renaissance oil painting of a nude adult woman aged 30 beside a marble column, standing gracefully in three-quarter view, with a distant Tuscan valley. Sfumato, warm earth pigments, delicate contour lines and visible painted glazes."),
    ("bather", "Импрессионизм", "Купальщица у озера", "Силуэт спины и отражения",
     "Impressionist plein-air painting of a nude adult woman aged 35 sitting on the grassy bank of a quiet forest lake with her back to the viewer. Sunlight filters through birches. Broken brushstrokes of lilac, ochre and blue on coarse canvas."),
    ("marble", "Античная скульптура", "Мраморная фигура", "Поднятая рука и баланс",
     "Stylized two-tone lithograph of a classical Greek white marble statue of a nude athletic adult woman aged 30 on a plinth. Full-length contrapposto, one hand raised to her hair. Carved stone locks, blank sculpted eyes, blue ink hatching and ivory paper."),
    ("seated", "Карандаш и мел", "Сложная сидячая поза", "Поворот корпуса и перекрытие рук",
     "Graphite life study of a nude adult woman aged 32 seated on a wooden platform, one knee drawn up, torso slightly twisted, both arms resting around the raised knee. Three-quarter view. Anatomical construction, white chalk accents and visible pencil marks on toned paper."),
    ("watercolor", "Акварель", "У окна", "Обе кисти и положение локтей",
     "Transparent watercolor of a nude adult woman aged 40 standing with her back to the viewer beside a tall window, gathering her hair with both hands. Soft morning light. Loose warm and cool washes, untouched paper highlights, pigment blooms on textured cotton paper."),
    ("expression", "Экспрессионизм", "В кресле", "Выразительность позы и лица",
     "Expressionist figurative painting of a nude adult woman aged 35 seated on a simple chair in contemplation. Angular composition, bold dark outlines, thick visible brushwork, deep emerald and burnt orange planes, early twentieth-century modernism."),
    ("dance", "Сангина", "Поворот танцовщицы", "Центр тяжести и опора на одну стопу",
     "Red chalk gesture drawing of a nude adult female dancer aged 30 turning gracefully, arms extended asymmetrically, one foot supporting her weight. Full body visible. Sweeping arcs, expressive anatomical construction and loose sienna crosshatching on rough cream paper."),
    ("overhead", "Графит", "Вид сверху", "Перспективные сокращения конечностей",
     "Academic graphite life drawing of a nude adult woman aged 35 reclining diagonally on a studio platform seen vertically from above. One knee bent toward the viewer, arms naturally relaxed. Full figure, fine pencil contours, hatched shadows and visible paper grain."),
    ("bronze", "Бронзовая скульптура", "Упавший цветок", "Равновесие при наклоне и жест руки",
     "Stylized gouache illustration of a bronze statue of a nude adult woman aged 38 bending forward to pick up a fallen flower, knees softly flexed. Full silhouette on a museum pedestal. Dark green patina, angular painted highlights, simplified shadow planes and visible brush texture."),
]
SCENES = [(slug, style, subject, check, prompt + " Non-photorealistic fine art, clearly hand-rendered, nonsexual academic study.")
          for slug, style, subject, check, prompt in SCENES]


class Figures(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        if names:
            raise ValueError("Для этой серии референсы не используются")
        graph = build_graph(template, prompt, [], seed)
        for key in ("92:102", "92:113"):
            graph[key]["inputs"].update(width=self.width, height=self.height)
        graph["92:102"]["inputs"]["steps"] = self.steps
        return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--width", type=int, default=768)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=2040)
    parser.add_argument("--only", nargs="+", type=int, choices=range(1, len(SCENES)+1))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.steps < 1 or any(n < 32 or n % 32 for n in (args.width, args.height)):
        parser.error("Нужно хотя бы 1 шаг и положительный размер, кратный 32")
    client = Figures(args.url)
    client.steps, client.width, client.height = args.steps, args.width, args.height
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    cfg = template["92:103"]["inputs"]["cfg"]
    indices = sorted(set(args.only or range(1, len(SCENES)+1)))
    for i in indices:
        _, style, subject, _, prompt = SCENES[i-1]
        client.prepare_graph(template, prompt, [], args.seed)
        if args.dry_run:
            print(f"{i:02} {style} · {subject}\n{prompt}\n")
    if args.dry_run:
        return
    out = ROOT/"results"/datetime.now().strftime("figure10_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    info = f"{args.width}×{args.height} · CFG {cfg} · шагов {args.steps} · seed {args.seed}"
    logging.info(info)
    start = time.perf_counter()
    done = 0
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"gallery.html").open("w", encoding="utf-8") as page:
            writer = csv.writer(stream)
            writer.writerow(["file","style","subject","check","steps","cfg","seed","size","seconds","prompt_id","prompt"])
            page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Этюды фигуры</title>
<style>body{{background:#161819;color:#eee;font:16px system-ui;margin:4%}}main{{display:grid;gap:2em 1em;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}}
img{{width:100%;display:block}}h2{{font-size:18px;margin-bottom:.4em}}summary{{color:#ffce89;cursor:pointer}}p{{line-height:1.45;color:#cbd1d4}}</style>
<h1>Этюды фигуры</h1><p>{info} · Без референсов</p><main>""")
            for i in indices:
                slug, style, subject, check, prompt = SCENES[i-1]
                tag = f"{i:02}_{slug}"
                logging.info("%s · %s", tag, style)
                tick = time.perf_counter()
                source = Path(client.generate(prompt, [], args.seed, out)[0])
                target = source.rename(out/(tag+source.suffix))
                elapsed = time.perf_counter()-tick
                writer.writerow([target.name,style,subject,check,args.steps,cfg,args.seed,f"{args.width}x{args.height}",
                                 round(elapsed,3),source.name.split("_")[0],prompt])
                stream.flush()
                page.write(f'<article><a href="{target.name}"><img src="{target.name}" alt="{subject}"></a>'
                           f'<h2>{i:02} · {style}</h2>{subject}<p>Проверка — {check}</p>'
                           f'<details><summary>Промпт · {elapsed:.2f} с</summary><p>{escape(prompt)}</p></details></article>')
                page.flush()
                done += 1
            page.write(f"</main><p>Всего {time.perf_counter()-start:.1f} с</p></html>")
    finally:
        total = time.perf_counter()-start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %d мин %.2f с", done,len(indices),int(total//60),total%60)
        if done == len(indices):
            logging.info("Среднее на изображение %.2f с",total/done)


if __name__ == "__main__":
    main()
