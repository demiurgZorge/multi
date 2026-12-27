"""Локальная серия FLUX.2 Klein. Из папки comfy запустите
python naive_walk.py --url http://192.168.1.71:8188 --frames 12 --steps 12
python naive_walk.py --dry-run
"""
import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
from comfy_client import Comfy, URL, build_graph

ROOT = Path(__file__).resolve().parent
CAST = ("Use reference_image2 only for these three full-length friends. From left to right: "
        "the brunette in a green floral top, short teal skirt and striped knee socks, "
        "the woman with a huge pale blue sunhat and long wide blue trousers, "
        "the woman with a high brown ponytail, yellow dotted blouse and orange floral flares. "
        "Keep this order, clothes, colors and stylized faces. Exactly three people, separate silhouettes. ")
STYLE = ("One uninterrupted landscape painting in naive folk art, flat decorative shapes, "
         "visible brush strokes, dark teal contours, no captions, borders, interface or lettering. ")
SCENES = [
    (4, "Keep the white village cottage with the red door, fences and rooster from reference_image1. "
        "Replace the original villager with the trio. They leave the red door and walk downhill to the right. ",
     ["on the doorstep", "on the first bend just outside the house", "below the porch by the flowers",
      "halfway downhill on the ochre path", "at the little bridge", "across the bridge near the right edge"]),
    (1, "Keep the mint rolling meadows, oversized flowers and flying white birds from reference_image1. "
        "The trio walks to the right on a grassy ridge behind the nearest flowers. ",
     ["entering at the far left", "on the first low green hill", "climbing the slope on the left",
      "under the first white bird", "near the central hilltop", "crossing the crest beneath the flock",
      "walking down a turquoise slope", "beside the yellow haystack", "on the hill at the far right"]),
    (3, "Keep the striped log cabin, firs and ornamental trees of reference_image1. "
        "The trio arrives from the right and heads LEFT towards the cabin door. ",
     ["far to the right of the cabin", "at the right bend of the pale path",
      "beside the low pink bushes", "passing the cabin's right corner", "beside the tiny window",
      "together at the dark front door"]),
]


def storyboard(count):
    side = round(count * .3)
    jobs = []
    for scene, ((bg, setting, locations), size) in enumerate(zip(SCENES, (side, count-2*side, side))):
        for j in range(size):
            t = j/(size-1)
            location = locations[round(t*(len(locations)-1))]
            x = round([(54+32*t), (15+70*t), (85-50*t)][scene])
            action = ("The leader takes a long stride, the others follow with arms swinging."
                      if len(jobs)%2 == 0 else
                      "The leader brings her trailing foot forward, the other two are mid-stride.")
            if scene == 0 and j == 0:
                action = "They stand ready to leave, looking down the path."
            if scene == 2 and j == size-1:
                action = "They have stopped. The friend in the blue hat raises a hand to knock."
            text = ("Use reference_image1 as the landscape and keep its camera fixed. " + CAST +
                    setting + "Place the three friends " + location + f", group centered {x}% "
                    "of the way across the canvas from the left, feet on the ground, each figure "
                    "about one quarter of the picture height. " + action + " " + STYLE)
            jobs.append(dict(frame=len(jobs)+1, background=bg, characters=2, prompt=text))
    return jobs


class Walk(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        graph = build_graph(template, prompt, names, seed)
        for key in ("92:102", "92:113"):
            graph[key]["inputs"].update(width=1024, height=768)
        graph["92:102"]["inputs"]["steps"] = self.steps
        del graph["92:114"]
        return graph


def gallery(out, images):
    data = json.dumps(images)
    (out/"index.html").write_text("""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Через холмы</title>
<style>body{background:#102e32;color:#ffedba;font:16px system-ui;text-align:center;margin:2vh auto}
img{max-width:100%}#screen{max-height:68vh;display:block;margin:1em auto}button,select{font:inherit;color:inherit;background:#17454b;border:1px solid #56948f;border-radius:6px;padding:.4em;margin:.2em;cursor:pointer}
nav img{width:100px;cursor:pointer;margin:4px}nav{margin:auto;max-width:1100px}</style>
<b>Через холмы</b>　<button onclick="show(i-1)">←</button>
<button id="play">Пауза</button><button onclick="show(i+1)">→</button>
<select id="rate" onchange="start()"><option value="1500">1,5 с</option><option value="750">0,75 с</option><option value="333">0,33 с</option></select>
<span id="num"></span><img id="screen" alt="Кадр"><nav></nav><script>
const files=""" + data + """;
let i=0,timer;
function show(n){i=(n+files.length)%files.length; document.querySelector('#screen').src=files[i];num.textContent=files[i].slice(0,2)}
function start(){clearInterval(timer);timer=setInterval(()=>show(i+1),Number(rate.value));play.textContent='Пауза'}
function stop(){clearInterval(timer);timer=null;play.textContent='Смотреть'}
play.onclick=()=>timer?stop():start();
files.forEach((src,k)=>{let a=new Image();a.src=src;a.onclick=()=>{stop();show(k)};document.querySelector('nav').append(a)});
show(0);start()</script></html>""", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default=URL)
    p.add_argument("--refs", type=Path, default=ROOT/"refs", help="Папка с наив1.webp … наив4.webp")
    p.add_argument("--frames", type=int, choices=range(10,21), default=12)
    p.add_argument("--steps", type=int, default=12)
    p.add_argument("--seed", type=int, default=2040)
    p.add_argument("--only", type=int, nargs="+", help="Выбрать номера кадров")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.steps < 1 or not 0 <= a.seed < 2**64 or any(not 1<=n<=a.frames for n in a.only or []):
        p.error("Проверьте число шагов, seed и номера кадров")
    jobs = [j for j in storyboard(a.frames) if not a.only or j['frame'] in a.only]
    refs = {k:a.refs/f"наив{k}.webp" for k in range(1,5)}
    if a.dry_run:
        print(json.dumps(jobs,ensure_ascii=False,indent=2))
        return
    for path in refs.values():
        if not path.is_file():
            p.error(f"Нет файла {path}. Укажите папку через --refs")
    client = Walk(a.url)
    client.steps = a.steps
    out = ROOT/"results"/datetime.now().strftime("walk_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, handlers=[logging.StreamHandler(),logging.FileHandler(out/"run.log",encoding="utf-8")])
    print(out, flush=True)
    (out/"plan.json").write_text(json.dumps(dict(seed=a.seed,steps=a.steps,jobs=jobs),ensure_ascii=False,indent=2),encoding="utf-8")
    files = []
    for job in jobs:
        n = job["frame"]
        paths = [refs[job["background"]],refs[2]]
        print(f"Кадр {n}/{a.frames} · {paths[0].name} + {paths[1].name}",flush=True)
        result = Path(client.generate(job["prompt"], paths, a.seed, out)[0])
        files.append(result.rename(out/f"{n:02}_walk{result.suffix}").name)
        gallery(out,files)


if __name__ == "__main__":
    main()
