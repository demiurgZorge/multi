"""20 портретов без референсов. Из каталога comfy:
python faces20.py --url http://192.168.1.71:8188
python faces20.py --dry-run
python faces20.py --url http://192.168.1.71:8188 --only 2 7 15 --seed 9000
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

# Age, casting note, distinctive facial anatomy. No names or real identities.
FACES = [
    (22, "Круглое лицо, короткий нос, веснушки",
     "A round face with full apple cheeks and a short rounded chin. Widely spaced gray eyes under pale horizontal brows, a short upturned nose, small curved lips. Fair freckled skin and flaxen hair."),
    (28, "Узкое лицо, высокий нос, тонкие губы",
     "A long narrow face with a high forehead, lean cheeks and a long tapered jaw. Close-set deep brown eyes, dark gently angled brows, a prominent aquiline nose and a wide thin-lipped mouth. Chestnut hair."),
    (25, "Квадратная челюсть, низкие брови",
     "A compact square face with a broad jaw, defined jaw corners and a shallow cleft chin. Low thick straight brows over hooded green eyes, a broad straight nose and a full lower lip. Light olive skin, dark brown hair."),
    (21, "Сердцевидное лицо, острый подбородок",
     "A heart-shaped face with a broad brow, widow's peak and a very small pointed chin. Large round hazel eyes, high fine arches, a tiny nose with a rounded tip and pronounced cupid's bow. Copper hair, light skin."),
    (26, "Ромбовидное лицо, выступающие скулы",
     "A diamond-shaped face, narrow temples, striking high angular cheekbones and a short angular chin. Long narrow blue eyes with raised outer corners. Slim straight nose, wide mouth with level lips. Ash brown hair."),
    (29, "Широкая нижняя часть лица, мягкая линия скул",
     "A pear-shaped face with narrow forehead, gentle low cheekbones and a substantial rounded lower jaw. Small warm brown eyes, fine curved brows, short broad nose, wide lips and a dimple on the left cheek. Dark blonde hair."),
    (24, "Длинный овал, тяжёлые веки, крупный рот",
     "An elongated soft oval, tall forehead and long smooth chin. Heavy upper lids over widely spaced deep blue eyes, narrow arched eyebrows. A slim nose with a slightly downturned tip, generous full lips, a tiny mole above the lip. Light brown hair."),
    (27, "Прямоугольное лицо, прямой нос, ямочка",
     "A rectangular face with parallel sides, broad temples, long midface and a square chin with one central dimple. Round gray-green eyes beneath strong curved brows, long straight nose and a compact mouth. Sandy blonde hair."),
    (23, "Короткое лицо, широкая переносица, тёмные глаза",
     "A short broad face with high rounded cheeks, a very short lower third and a softly squared chin. Large dark brown eyes far apart, a low broad nasal bridge and a button tip. Thick lips, bold black brows and nearly black hair."),
    (28, "Впалые щёки, ломаные брови, тонкая переносица",
     "A lean sculptural face with hollow cheeks, pronounced cheek arches, narrow forehead and projecting chin. Deep-set pale gray eyes, sharply bent eyebrows and a high narrow nose with a subtle bump. Small thin lips. Auburn hair."),
    (22, "Мягкий овал, опущенные уголки глаз",
     "A soft egg-shaped face with smooth tapering cheeks, high curved forehead and a tiny rounded jaw. Very large downturned blue eyes under delicate blonde brows. Small straight nose, short upper lip and a plush lower lip. Pale blonde hair."),
    (26, "Низкий лоб, широкие скулы, асимметрия губ",
     "A wide hexagonal face with a low forehead, pronounced lateral cheekbones and a distinct flat chin. Narrow hazel eyes, one dark brow slightly higher, a strong nose with a broad tip. Wide mouth with subtly uneven corners. Medium brown hair."),
    (24, "Вытянутое лицо, вздёрнутый нос, высокие брови",
     "A long face with a tall lower third, softly rounded jaw and flat cheeks. Large close-set green eyes and high expressive red brows. Short turned-up nose, long philtrum and a small bow-shaped mouth. Ginger hair, abundant fine freckles."),
    (29, "Полное лицо, маленькие глаза, длинный нос",
     "A full circular face with a soft jawline and plump lower cheeks. Small deep-set gray eyes under thin dark curved eyebrows. A long prominent convex nose, broad mouth and fine upper lip. Fair rosy skin, dark hair with a few silver strands."),
    (25, "Треугольное лицо, тонкий подбородок, густые брови",
     "A broad high forehead tapering sharply through flat cheek planes to a slender chin. Very thick almost meeting brows over amber eyes. A medium straight nose, full defined lips, a small beauty mark below one eye. Dark chestnut hair."),
    (27, "Широкий подбородок, светлые ресницы, узкий рот",
     "A strongly built face with a narrow brow, long lower jaw and broad blunt chin. Light gray hooded eyes, nearly invisible fair eyebrows and pale lashes. A narrow nose with a blunt tip and a small compressed mouth. Wheat blonde hair."),
    (21, "Небольшое лицо, высокие щёки, щель между резцами",
     "A small oval face with high rounded cheek pads and a recessed rounded chin. Dark almond eyes beneath softly feathered brows. A short concave nose and a wide mouth, lips just parted to reveal a subtle gap between the top front teeth. Dark blonde hair."),
    (28, "Угловатое лицо, нос с горбинкой, светлые глаза",
     "A broad angular face with a strong lower jaw and sloping forehead. Pale blue eyes close together under thick dark eyebrows. A long slightly crooked nose with a distinct high bridge, narrow lips and a deep chin crease. Very dark brown hair."),
    (23, "Высокий лоб, узкие скулы, округлый нос",
     "A narrow face with a high domed forehead, delicate cheekbones and a short lower jaw. Wide-set round green eyes under sparse softly curved brows. A prominent fleshy rounded nose tip, broad full lips and paired cheek dimples. Honey brown hair."),
    (26, "Широкий овал, нависающие веки, длинный разрез глаз",
     "A broad oval face with gently defined low cheekbones, a long smooth jawline and a rounded projecting chin. Elongated gray-blue eyes with strongly hooded lids, level brows, a short straight nose and a wide mouth with thin lips. Cool ash blonde hair."),
]


def portrait(age, features, expression="neutral resting expression"):
    return (f"Realistic unretouched casting photograph of one fictional {age}-year-old adult woman "
            f"of Slavic appearance. {features} Straight-on head and shoulders, full head centered, "
            f"eyes looking directly into the lens, {expression}. Hair pulled back behind "
            "both ears, forehead visible. Plain charcoal crew-neck shirt, bare face without cosmetics, "
            "natural skin pores. Soft diffuse frontal daylight, neutral light gray backdrop, "
            "eye-level 85mm portrait lens. A single candid individual, no text or accessories.")


class Portraits(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        graph = build_graph(template, prompt, [], seed)
        for key in ("92:102", "92:113"):
            graph[key]["inputs"].update(width=self.width, height=self.height)
        graph["92:102"]["inputs"]["steps"] = self.steps
        return graph


def main(faces=FACES, make_prompt=portrait, series="faces20", title="Кастинг · портреты", description=__doc__, argv=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--width", type=int, default=768)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=2040, help="Seed первого портрета")
    parser.add_argument("--same-seed", action="store_true", help="Один seed на все лица для контроля")
    parser.add_argument("--only", nargs="+", type=int, choices=range(1, len(faces)+1))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.steps < 1 or any(n < 32 or n % 32 for n in (args.width,args.height)):
        parser.error("Шагов минимум 1, размеры должны быть положительными и кратными 32")
    client = Portraits(args.url)
    client.steps, client.width, client.height = args.steps, args.width, args.height
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    cfg = template["92:103"]["inputs"]["cfg"]
    jobs = []
    for i in sorted(set(args.only or range(1, len(faces)+1))):
        age, note, details = faces[i-1]
        prompt = make_prompt(age, details)
        seed = args.seed if args.same_seed else args.seed+i-1
        client.prepare_graph(template, prompt, [], seed)
        jobs.append((i, age, note, prompt, seed))
        if args.dry_run:
            print(f"{i:02} · seed {seed} · {note}\n{prompt}\n")
    if args.dry_run:
        return
    out = ROOT/"results"/datetime.now().strftime(f"{series}_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    info = f"{args.width}×{args.height} · CFG {cfg} · шагов {args.steps}"
    start = time.perf_counter()
    done = 0
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"gallery.html").open("w", encoding="utf-8") as page:
            writer = csv.writer(stream)
            writer.writerow(["file","age","brief","steps","cfg","seed","width","height","seconds","prompt_id","prompt"])
            page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Кастинг</title>
<style>body{{background:#18191c;color:#f4f1ea;font:16px system-ui;margin:3%}}main{{display:grid;gap:24px 12px;grid-template-columns:repeat(5,minmax(0,1fr))}}
@media(max-width:900px){{main{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
img{{display:block;width:100%}}#mono:checked~main img{{filter:grayscale(1)}}summary,label{{color:#ffce89;cursor:pointer}}p{{line-height:1.4}}details{{font-size:14px}}</style>
<h1>{escape(title)}</h1><p>{info}</p><input type="checkbox" id="mono"><label for="mono">Сравнить без цвета</label><hr><main>""")
            page.flush()
            for i, age, note, prompt, seed in jobs:
                logging.info("%02d · %s",i,note)
                tick = time.perf_counter()
                source = Path(client.generate(prompt, [], seed, out)[0])
                target = source.rename(out/f"{i:02}_face{source.suffix}")
                elapsed = time.perf_counter()-tick
                writer.writerow([target.name,age,note,args.steps,cfg,seed,args.width,args.height,
                                 round(elapsed,3),source.name.split("_")[0],prompt])
                stream.flush()
                page.write(f'<article><a href="{target.name}"><img src="{target.name}" alt="{i:02}"></a>'
                           f'<p><b>№ {i:02}</b> · {age} · seed {seed}</p><details><summary>Задание · {elapsed:.2f} с</summary>'
                           f'<p>{escape(note)}</p><p lang="en">{escape(prompt)}</p></details></article>')
                page.flush()
                done += 1
            page.write(f"</main><p>Всего {time.perf_counter()-start:.1f} с</p></html>")
    finally:
        logging.info("ВСЯ СЕРИЯ | %d/%d | %.2f с",done,len(jobs),time.perf_counter()-start)


if __name__ == "__main__":
    main()
