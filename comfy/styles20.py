"""Чистая генерация FLUX.2 Klein без референсов. Python 3.9+.
python styles20.py --url http://192.168.1.71:8188
python styles20.py --dry-run
python styles20.py --only 3 7 15 --size 1024 --steps 12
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
    ("potter", "Документальное фото", "Гончар за работой", "Пальцы касаются края сосуда, глина влажная",
     "Candid color documentary photograph of a 68-year-old woman potter in a faded blue work apron shaping a wet terracotta bowl on a spinning wheel. One hand inside the bowl, the other supporting its outer wall. She looks down in concentration. Soft north window light reveals fine wrinkles, clay on her knuckles and concentric ridges. Intimate waist-up 50mm photograph."),
    ("bee", "Макрофотография", "Шмель в цветке", "Видны отдельные волоски, пыльца и капли",
     "Extreme macro field photograph of a single fat bumblebee clinging upside down to the lip of a purple foxglove flower. Golden pollen grains caught in black hairs, one bead of dew on a translucent wing. Sharp compound eye in profile, creamy green garden bokeh, cool early morning light."),
    ("noir", "Чёрно-белый нуар", "Тень на лестнице", "Видна тень второго человека, сам он за кадром",
     "Black and white 1940s film noir still, high angle down a narrow spiral staircase. A middle-aged woman in a belted raincoat pauses on the landing and looks back. The enormous shadow of a second person in a fedora stretches across the curved plaster wall, its owner out of frame. Hard light, deep blacks, silver gelatin grain."),
    ("rally", "Спортивное фото", "Ралли вброд", "Кузов резкий, вода и лес передают скорость",
     "Panning motorsport photograph at ground level. A mud-spattered orange vintage rally coupe with two round headlights slides sideways through a shallow forest ford. A high fan of water sweeps behind the rear wheels. Sharp car body, spinning wheels, horizontal streaks of dark pine trees, overcast daylight."),
    ("glass", "Предметная реклама", "Флакон на чёрном стекле", "Отражение совпадает с флаконом, стекло пропускает свет",
     "Luxury studio product photograph of a single unlabelled rectangular emerald glass perfume bottle with a spherical brushed brass cap. It stands on glossy black glass, with its complete inverted reflection visible beneath it. Two narrow white strip lights define the thick transparent edges. Dark teal gradient background, restrained symmetrical composition."),
    ("library", "Архитектурная визуализация", "Библиотека в скале", "Лестницы соединяют этажи, человек задаёт масштаб",
     "Photoreal architectural interior of a public library carved into pale limestone cliffs. Three levels of oak shelves wrap around a circular atrium. A continuous helical concrete staircase connects the floors. A lone adult reader in a red coat gives scale. A round skylight casts a bright ellipse onto the floor. Wide tilt-shift lens, straight verticals."),
    ("lemons", "Барочная живопись маслом", "Лимон и серебряный кубок", "Кожура свисает за край стола, металл отражает лимон",
     "Seventeenth-century Dutch oil still life on a dark oak table. A half-peeled lemon trails a single long spiral of yellow rind over the near edge. A tarnished silver goblet reflects the lemon. A folded white linen cloth catches a narrow shaft of light from the left. Deep umber background, luminous glazes, small impasto highlights."),
    ("lake", "Пленэрный импрессионизм", "Утро на белорусском озере", "Вода складывается из отдельных цветных мазков",
     "Impressionist plein-air oil painting of a quiet Belarusian lakeside village in May. A weathered blue rowing boat lies among reeds, white birches frame distant wooden houses. Rose and lavender reflections broken into short visible strokes of paint on the lake. Pale mist lifting in warm sunlight, coarse canvas showing through."),
    ("rain", "Акварель", "Трамвай после дождя", "Белые блики бумаги и растекающиеся края краски",
     "Loose transparent watercolor on textured cotton paper. A red tram turns around a cobbled street corner in an old European city after rain. Two umbrella silhouettes on the pavement. Wet-on-wet indigo washes bloom into ochre facades, red pigment bleeding into puddles. Leave the paper white for glints on the rails."),
    ("heron", "Китайская живопись тушью", "Цапля в тумане", "Большая часть листа остаётся пустой",
     "Traditional Chinese ink wash painting on absorbent rice paper. A solitary heron balances on one leg in the lower right among three bent reeds. A distant mountain dissolves into mist at the upper left. Vast untouched paper between them. Sparse calligraphic black strokes, pale gray washes, a single vermilion square seal."),
    ("whale", "Линогравюра", "Кит и маяк", "Только два цвета, фактура резца",
     "Bold hand-pulled linocut print in black ink on ivory paper. A gigantic whale tail rises out of rough water beside a tiny island lighthouse. Curved white gouge marks carve foam out of solid black waves. Dense parallel cuts in the sky. Strictly two tones, graphic silhouette, irregular hand-printed edges."),
    ("orchard", "Сюрреализм", "Сад внутри груши", "Разрез плода и миниатюрный пейзаж образуют единое целое",
     "Surrealist oil painting with precise dreamlike realism. A giant green pear cut lengthwise stands upright in a dry salt desert. Inside the cut surface, where seeds should be, a tiny orchard stretches to a blue horizon. A winding path runs from the desert through the pear into the orchard. Long evening shadows, clear still air."),
    ("station", "Мягкая научная фантастика", "Орбитальная верфь", "Масштаб станции читается по маленькому буксиру",
     "Wide cinematic science-fiction concept painting viewed from a small tugboat cockpit. A colossal unfinished rotating ring habitat hangs above the cloud bands of a pale gas giant. The open section exposes trusses and stacked decks. A tiny yellow service tug crosses the gap. Cold sunlight, warm work lights, industrial detail and atmospheric depth."),
    ("repair", "Европейский комикс", "Механик чинит робота", "Ключ в руке касается конкретной гайки",
     "One clear-line European adventure comic panel. A female mechanic in green coveralls kneels in a cluttered repair shop, tightening a nut on the raised knee of a seated red delivery robot with a steel wrench. The robot holds a flashlight aimed at the nut. Crisp even ink outlines, flat solid colors, readable silhouettes, wordless scene."),
    ("bread", "Пластилиновая миниатюра", "Барсук-пекарь", "Видны следы пальцев и масштаб декорации",
     "A photographed handmade clay stop-motion set. A plump badger baker in a flour-dusted apron pulls a tiny golden loaf from a brick oven on a long wooden peel. Fingerprints and sculpting seams visible in the clay. Warm orange oven glow, miniature copper pans, shallow focus, low camera at counter height."),
    ("fox", "Бумажная аппликация", "Лисица под снегом", "Различимы бумажные слои и их тени",
     "Hand-cut layered paper diorama viewed straight on. A rust-red fox leaps across a midnight blue stream between snow-covered pine trees under a white disk moon. Seven distinct layers of matte colored cardstock, crisp cut edges and tiny cast shadows between the layers. Simple geometric shapes and visible paper fibers."),
    ("pump", "Техническая иллюстрация", "Ручной велосипедный насос", "Можно проследить связь рукоятки, штока и поршня",
     "Vintage engineering textbook illustration of a floor bicycle pump in a clean longitudinal cutaway. A T-shaped wooden handle joins a straight steel rod down the center of a brass cylinder. A black rubber piston sits at its lower end. Flexible hose exits at the broad foot plate. Precise ink hatching on sectioned metal, restrained color, white background, unlabeled."),
    ("market", "Изометрический пиксель-арт", "Ночной рынок на крыше", "Крупная пиксельная сетка, ровно три киоска",
     "Isometric pixel art game environment on a single square rooftop at night. Exactly three small food stalls with red, yellow and blue awnings around a central water tank. A narrow stairway climbs the outside wall. Tiny customers, glowing lanterns, distant city lights. Hard square pixels, limited 16-color palette, stepped diagonal edges."),
    ("poster", "Швейцарский плакат", "Джазовый фестиваль", "Точная надпись JAZZ 2040 без лишних символов",
     'Swiss modernist music poster printed in red and black on cream paper. The only lettering reads exactly "JAZZ 2040" in very large bold black sans-serif capitals across the top. Below, a black saxophone silhouette intersects a single red circle. Asymmetric grid, generous empty margins, flat screen-printed ink.'),
    ("winter", "Вышивка по льну", "Ночной поезд", "Рельефные стежки формируют свет и дым",
     "Close photograph of a handmade embroidered winter landscape on dark navy linen stretched in a circular wooden hoop. A small steam train with glowing yellow windows crosses a snowy viaduct. Pearl-gray smoke curls into a starry sky. Raised satin stitches form snow, tiny French knots form stars. Visible thread twist and woven linen lit from the side."),
]


class Styles(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        if names:
            raise ValueError("Для этой серии референсы не используются")
        graph = build_graph(template, prompt, [], seed)
        for key in ("92:102", "92:113"):
            graph[key]["inputs"].update(width=self.size, height=self.size)
        graph["92:102"]["inputs"]["steps"] = self.steps
        return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--seed", type=int, default=2040)
    parser.add_argument("--only", nargs="+", type=int, choices=range(1, len(SCENES)+1))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.steps < 1 or args.size < 32 or args.size % 32:
        parser.error("Нужно хотя бы 1 шаг и положительный размер, кратный 32")
    client = Styles(args.url)
    client.steps, client.size = args.steps, args.size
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
    out = ROOT/"results"/datetime.now().strftime("styles20_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    info = f"{args.size}×{args.size} · CFG {cfg} · шагов {args.steps} · seed {args.seed}"
    logging.info(info)
    start = time.perf_counter()
    done = 0
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"gallery.html").open("w", encoding="utf-8") as page:
            writer = csv.writer(stream)
            writer.writerow(["file","style","subject","check","steps","cfg","seed","size","seconds","prompt_id","prompt"])
            page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Атлас стилей</title>
<style>body{{background:#161819;color:#eee;font:16px system-ui;margin:4%}}main{{display:grid;gap:2em 1em;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}}
img{{width:100%;display:block}}h2{{font-size:18px;margin-bottom:.4em}}summary{{color:#ffce89;cursor:pointer}}p{{line-height:1.45;color:#cbd1d4}}</style>
<h1>Атлас стилей</h1><p>{info} · Без референсов</p><main>""")
            for i in indices:
                slug, style, subject, check, prompt = SCENES[i-1]
                tag = f"{i:02}_{slug}"
                logging.info("%s · %s", tag, style)
                tick = time.perf_counter()
                source = Path(client.generate(prompt, [], args.seed, out)[0])
                target = source.rename(out/(tag+source.suffix))
                elapsed = time.perf_counter()-tick
                writer.writerow([target.name,style,subject,check,args.steps,cfg,args.seed,args.size,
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
