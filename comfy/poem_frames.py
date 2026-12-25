"""Межзвёздное кино. Одна строка — один кадр. Запуск из comfy, Python 3.9+.
python poem_frames.py --url http://192.168.1.71:8188
python poem_frames.py --mode both --only 2 7 9 --steps 5 --url http://192.168.1.71:8188
python poem_frames.py --dry-run
"""
import argparse
import json
from datetime import datetime
from html import escape
from pathlib import Path

from comfy_client import Comfy, URL, build_graph

ROOT = Path(__file__).resolve().parent
STYLE = (" Vertical poetic book illustration, expressive hand-printed linocut with gouache washes. "
         "Midnight blue, warm ivory, vermilion and muted gold. Bold shapes, visible paper grain. "
         "One full-bleed scene. No lettering, captions or borders.")
LABELS = {"image": "Метафора", "verse": "Стихи"}


def read_poem():
    count = 0
    section = ""
    for line in (ROOT/"poem_frames.md").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("## "):
            section = line[3:]
        if not line.partition("|")[0].strip().isdigit():
            continue
        number, original, verse, image = (part.strip() for part in line.split("|"))
        count += 1
        if int(number) != count or not all((original, verse, image, section)):
            raise ValueError(f"Проверьте строку {count} в poem_frames.md")
        yield dict(number=count, title=f"{count:02} · {original}", original=original,
                   section=section, verse=verse, image=image)
    if count != 84:
        raise ValueError(f"Вместо 84 строк в poem_frames.md найдено {count}")


class Print(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        g = build_graph(template, prompt, [], seed)
        # Native 3:4, both sides divisible by 16. Resize after VAE decoding.
        for key in ("92:102", "92:113"):
            g[key]["inputs"].update(width=336, height=448)
        g["92:102"]["inputs"]["steps"] = self.steps
        save = g["94"]["inputs"]
        g["poem_scale"] = dict(class_type="ImageScale", inputs=dict(
            image=save["images"], upscale_method="area", width=300, height=400, crop="disabled"))
        save["images"] = ["poem_scale", 0]
        return g


def gallery(folder, jobs, steps, title="Межзвёздное кино"):
    page = ['''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Межзвёздное кино</title>
<style>body{background:#101e30;color:#f6edda;margin:4vw auto;padding:0 4vw;max-width:1160px}
h1,h2{font-weight:normal}h1{font-size:clamp(32px,5vw,64px);margin:0}
section{border-top:1px solid #51606c;margin:2em 0}main,aside{display:flex;flex-wrap:wrap;gap:16px}
figure{margin:0;max-width:100%}img{width:300px;max-width:100%;display:block}article{flex:1 1 315px}
p{white-space:pre-line;font:18px/1.45 Georgia,serif;margin:0 0 1em}
figcaption,summary,header{color:#edb874;font:15px/2 system-ui}summary{cursor:pointer}
details{max-width:540px;font:15px/1.55 system-ui;margin:8px 0}</style>
<h1>Межзвёздное кино</h1>''', f'<header>300 × 400 · {steps} шаг. · seed {jobs[0]["seed"]}</header>']
    page[0] = page[0].replace("Межзвёздное кино", escape(title))
    for i in sorted({j["number"] for j in jobs}):
        group = [j for j in jobs if j["number"] == i]
        s = group[0]
        page.append(f'<section><h2>{escape(s["title"])}</h2><main><aside>')
        for j in group:
            if "file" in j:
                page.append(f'<figure><img loading="lazy" src="{j["file"]}" alt="{i}"><figcaption>{LABELS[j["mode"]]}</figcaption></figure>')
        page.append(f'</aside><article><p lang="en">{escape(s["verse"])}</p>'
                    f'<small>{escape(s["section"])}</small>')
        for j in group:
            page.append(f'<details><summary>Промпт · {LABELS[j["mode"]]}</summary>{escape(j["prompt"])}</details>')
        page.append('</article></main></section>')
    (folder/"index.html").write_text("".join(page)+"</html>", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--steps", type=int, default=5)
    p.add_argument("--seed", type=int, default=2040)
    p.add_argument("--mode", choices=["image", "verse", "both"], default="image",
                   help="image — метафоры, verse — английские стихи, both — сравнение")
    p.add_argument("--only", type=int, nargs="+", choices=range(1,85))
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.steps < 1 or not 0 <= args.seed < 2**64:
        p.error("Проверьте шаги и seed")
    client = Print(args.url)
    client.steps = args.steps
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    modes = list(LABELS) if args.mode=="both" else [args.mode]
    jobs = []
    for line in read_poem():
        if args.only and line["number"] not in args.only:
            continue
        for mode in modes:
            text = line[mode] + STYLE
            client.prepare_graph(template, text, [], args.seed)
            jobs.append(dict(line, mode=mode, prompt=text, seed=args.seed, steps=args.steps))
    if args.dry_run:
        print(json.dumps(jobs, indent=2, ensure_ascii=False))
        return
    out = ROOT/"results"/datetime.now().strftime("poem_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out/"index.html", flush=True)
    (out/"plan.json").write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Всего кадров: {len(jobs)}", flush=True)
    for k, j in enumerate(jobs, 1):
        print(f"{k}/{len(jobs)} · {j['title']} · {LABELS[j['mode']]}", flush=True)
        src = Path(client.generate(j["prompt"], [], args.seed, out)[0])
        j["file"] = src.rename(out/f"{j['number']:02}_{j['mode']}{src.suffix}").name
        gallery(out, jobs[:k], args.steps)


if __name__ == "__main__":
    main()
