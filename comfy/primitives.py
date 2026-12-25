"""Проверка простых мотивов и миниатюры «Красная точка» на FLUX.2 Klein Base.
python primitives.py --url http://192.168.1.71:8188
python primitives.py --steps 3 12 --seeds 2040 2041 --only 1 6 9 14
python primitives.py --dry-run
"""
import argparse
import csv
import json
import time
from datetime import datetime
from html import escape
from pathlib import Path

from comfy_client import Comfy, URL, build_graph

# Первая колонка служит подсказкой для оценки и не передаётся в модель.
CASES = [
    ("Красная точка в центре", "One small solid red dot in the center of a large empty white field."),
    ("Чёрная волна", "A single thick black wavy line running horizontally across the white field."),
    ("Красная птица", "A red silhouette of a flying bird in side view, wings raised, facing right."),
    ("Чёрная ель", "A single black fir tree silhouette made of stacked triangles and a short trunk."),
    ("Красный домик", "A tiny solid red house with a pointed roof and a white square window."),
    ("Кольца на воде", "Evenly spaced concentric black circles around a small solid red dot in the center."),
    ("Ромбовидный орнамент", "A repeating band of red diamonds alternating with small black diamonds across the middle."),
    ("Плетёнка", "Two ribbons, one black and one red, weaving over and under each other in a repeating braid."),
    ("Веточки", "A repeating pattern of black twigs with paired oval leaves and round red berries."),
    ("Розетка", "A round radial rosette of red teardrops radiating from a small black center."),
    ("Цветок", "One large red daisy with broad round petals and a solid black center."),
    ("Взлёт", "A red bird rises from a red daisy. The wings echo the shape of the petals."),
    ("Над водой", "A red bird flying to the right above three bold black waves."),
    ("Над горами", "A red bird flying to the right above a row of triangular black mountain peaks."),
    ("У солнца", "A little red bird flying toward a large red sun above black mountain peaks."),
    ("Солнце", "A single huge solid red disk in the center, nearly filling the white field."),
]
STORY = [1, 6, 10, 11, 12, 13, 14, 15, 16, 1]
STYLE = " Minimal flat paper cutout. Only red and black on pure white. No text, shadows or border."
ROOT = Path(__file__).resolve().parent


class Sketch(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        graph = build_graph(template, prompt, [], seed)
        for key in ("92:102", "92:113"):
            graph[key]["inputs"].update(width=self.size, height=self.size)
        graph["92:102"]["inputs"]["steps"] = self.steps
        return graph


def gallery(out, rows, info):
    groups = {}
    for row in rows:
        groups.setdefault((row["seed"], row["steps"]), {})[row["id"]] = row["file"]
    movies = []
    for (seed, steps), files in groups.items():
        if all(i in files for i in STORY):
            movies.append([f"Seed {seed} · {steps} шаг.", [files[i] for i in STORY]])
    parts = ['''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Красная точка</title>
<style>body{margin:3% auto;padding:0 4%;max-width:1250px;background:#171718;color:#fcf8ef;font:16px system-ui}
h1:before{content:"● ";color:#ee493c}main{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(235px,100%),1fr))}
img{width:100%;display:block;background:white}article{line-height:1.6}small{color:#bfbcb8}
button,select{font:inherit;padding:6px;border-radius:6px;cursor:pointer}#film{max-width:min(500px,65vh);margin:10px auto}
section{text-align:center}#blind:checked~main strong{visibility:hidden}</style>
<h1>Красная точка</h1><p>''', escape(info), '</p>']
    if movies:
        parts.append('''<section><select id="choice"></select> <button id="play">Смотреть</button>
        <img id="film" alt="Красная точка"></section><script>
        const movies=''' + json.dumps(movies, ensure_ascii=False) + ''';
        const choice=document.getElementById("choice"), play=document.getElementById("play"), film=document.getElementById("film");
        movies.forEach(([title],i)=>choice.add(new Option(title,i)));
        let timer, pos=0;
        function draw(){film.src=movies[choice.selectedIndex][1][pos]}
        function pause(){clearInterval(timer);timer=null;play.textContent="Смотреть"}
        choice.onchange=()=>{pause();pos=0;draw()};
        play.onclick=()=>{if(timer){pause();return}
          pos=0;draw();play.textContent="Остановить";
          timer=setInterval(()=>{pos++;draw();if(pos===movies[choice.selectedIndex][1].length-1)pause()},950)};
        draw()</script>''')
    parts.append('<p>Откройте кадр для просмотра в полном размере.</p>'
                 '<input type="checkbox" id="blind"><label for="blind">Скрыть задания</label><hr><main>')
    for r in sorted(rows, key=lambda r:(r["id"], r["seed"], r["steps"])):
        parts.append(f"""<article><a href="{r['file']}"><img src="{r['file']}" alt="{r['id']}"></a>
        № {r['id']:02} · <strong>{escape(r['title'])}</strong><br>
        <small>{r['steps']} шаг. · seed {r['seed']} · {r['seconds']} с</small></article>""")
    (out/"index.html").write_text("".join(parts)+"</main></html>", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--steps", nargs="+", type=int, default=[3])
    p.add_argument("--seeds", "--seed", nargs="+", type=int, default=[2040])
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--only", type=int, nargs="+", choices=range(1, len(CASES)+1))
    p.add_argument("--story", action="store_true", help="Только 9 уникальных кадров сюжета")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.size < 64 or a.size % 32 or min(a.steps) < 1 or any(not 0 <= s < 2**64 for s in a.seeds):
        p.error("Размер от 64 кратный 32, шаги от 1, seed от 0 до 2**64-1")
    if a.story and a.only:
        p.error("Выберите --story или --only")
    ids = STORY if a.story else (a.only or range(1, len(CASES)+1))
    client = Sketch(a.url)
    client.size = a.size
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    model = template["92:107"]["inputs"]["unet_name"]
    cfg = template["92:103"]["inputs"]["cfg"]
    info = f"{model} · CFG {cfg} · {a.size}×{a.size}"
    jobs = []
    for seed in dict.fromkeys(a.seeds):
        for steps in dict.fromkeys(a.steps):
            client.steps = steps
            for i in dict.fromkeys(ids):
                title, prompt = CASES[i-1]
                client.prepare_graph(template, prompt+STYLE, [], seed)
                jobs.append(dict(id=i, title=title, steps=steps, seed=seed, size=a.size,
                                 model=model, cfg=cfg, prompt=prompt+STYLE))
    print(info, "· генераций", len(jobs))
    if a.dry_run:
        for job in jobs:
            print(json.dumps(job, ensure_ascii=False))
        return
    out = ROOT/"results"/datetime.now().strftime("primitives_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    rows = []
    with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[*jobs[0], "file", "seconds"])
        writer.writeheader()
        for k, j in enumerate(jobs, 1):
            client.steps = j["steps"]
            print(f"{k}/{len(jobs)} · {j['title']} · {client.steps} шаг. · seed {j['seed']}", flush=True)
            start = time.perf_counter()
            image = Path(client.generate(j["prompt"], [], j["seed"], out)[0])
            dest = image.rename(out/f"{j['id']:02}_s{client.steps}_{j['seed']}{image.suffix}")
            row = dict(j, file=dest.name, seconds=round(time.perf_counter()-start, 2))
            writer.writerow(row)
            stream.flush()
            rows.append(row)
            gallery(out, rows, info)


if __name__ == "__main__":
    main()
