"""Сравнение числа шагов на кадрах 09, 17 и 15 из story20.
python steps24.py --url http://192.168.1.71:8188
--dry-run проверяет 24 графа без сети. --start N продолжает с задания N в новой папке.
"""
import argparse
import csv
import json
import logging
import time
from datetime import datetime
from pathlib import Path

from story20 import CUTS, EXTRA, LABELS, PARTS, ROOT, SHOTS, Story, URL

STEPS = (2, 3, 4, 5, 6, 8, 12, 18)
SEED = 2040
CASES = (
    (9, "Портрет", "Видно ли тревогу в глазах и поворот к двери?"),
    (17, "Движение", "Идёт ли герой вправо, естественны ли ноги и руки?"),
    (15, "Ключ", "Чашка накрывает головку ключа, а зубцы видны справа?"),
)


class Benchmark(Story):
    server_seconds = None

    def request(self, route, *args, **kwargs):
        reply = super().request(route, *args, **kwargs)
        if route.startswith("/history/"):
            record = reply.get(route.rsplit("/", 1)[1], {})
            events = record.get("status", {}).get("messages") or []
            stamps = {}
            for ev in events:
                if isinstance(ev, (list, tuple)) and len(ev) == 2 and isinstance(ev[1], dict):
                    value = ev[1].get("timestamp")
                    if isinstance(value, (int, float)):
                        stamps[ev[0]] = value
            a, b = stamps.get("execution_start"), stamps.get("execution_success")
            if a is not None and b is not None and b >= a:
                self.server_seconds = (b - a) / 1000
        return reply


def plan(client):
    PARTS.update(CUTS)
    PARTS.update(EXTRA)
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    jobs = []
    for number, title, question in CASES:
        name, _, keys, action = SHOTS[number-1]
        parts = keys.split()
        roles = " ".join(f"Use reference_image{j} for {LABELS[k]}." for j,k in enumerate(parts, 1))
        prompt = f"{action} Single Japanese hand-drawn anime film still, crisp ink lines, warm morning sunlight, no text. {roles}"
        refs = [ROOT/"inputs"/f"REF-{PARTS[p][0]}.png" for p in parts]
        for ref in refs:
            if not ref.is_file():
                raise SystemExit(f"Нет файла {ref}")
        client.parts = parts
        baseline = None
        for steps in STEPS:
            client.steps = steps
            g = client.prepare_graph(template, prompt, [p.name for p in refs], SEED)
            if g["92:102"]["inputs"].pop("steps") != steps or (baseline is not None and baseline != g):
                raise RuntimeError(f"Нарушены условия сравнения для {name}")
            baseline = g
            jobs.append((number, name, title, question, parts, refs, prompt, steps))
    return jobs, template["92:103"]["inputs"]["cfg"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    client = Benchmark(args.url)
    jobs, cfg = plan(client)
    if not 1 <= args.start <= len(jobs):
        parser.error("Номер задания должен быть от 1 до 24")
    selected = jobs[args.start-1:]
    if args.dry_run:
        for i, job in enumerate(selected, args.start):
            print(i, job[2], job[-1], job[4])
        return
    out = ROOT/"results"/datetime.now().strftime("steps24_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    start = time.perf_counter()
    done = 0
    previous = None
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"compare.html").open("w", encoding="utf-8") as page:
            writer = csv.writer(stream)
            writer.writerow(["job","file","story_frame","steps","cfg","seed","server_s","total_s","parts","prompt_id","prompt"])
            page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>24 кадра · Klein</title>
<style>body{{font:16px system-ui;background:#191b1f;color:#faf5e9;margin:3%}}
section{{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem}}
@media(max-width:1050px){{section{{grid-template-columns:repeat(2,1fr)}}}}
@media(max-width:550px){{section{{grid-template-columns:1fr}}}}
figure{{margin:0}}img{{width:100%;display:block}}figcaption{{padding:8px 0;color:#ffca85}}
p{{color:#ccd0da}}h2{{margin-top:2em}}</style>
<h1>Сравнение числа шагов</h1><p>448 × 288 · CFG {cfg} · seed {SEED} · Нажмите на кадр для просмотра оригинала.</p>""")
            for i, (number, name, title, question, parts, refs, prompt, steps) in enumerate(selected, args.start):
                if previous != number:
                    if previous is not None:
                        page.write("</section>")
                    page.write(f"<h2>{title} · кадр {number:02}</h2><p>{question}</p><section>")
                    previous = number
                tag = f"{i:02}_{name}_{steps:02}steps"
                logging.info("%s | %d/%d | CFG %s | seed %d", tag, i, len(jobs), cfg, SEED)
                client.steps, client.parts, client.server_seconds = steps, parts, None
                tick = time.perf_counter()
                result = Path(client.generate(prompt, refs, SEED, out)[0])
                target = result.rename(out/(tag+result.suffix))
                elapsed = time.perf_counter()-tick
                server = client.server_seconds
                writer.writerow([i,target.name,number,steps,cfg,SEED,server,round(elapsed,3),
                                 "+".join(parts),result.name.split("_")[0],prompt])
                stream.flush()
                timing = f"ComfyUI {server:.2f} с · " if server is not None else ""
                page.write(f'<figure><a href="{target.name}"><img src="{target.name}" alt="{tag}"></a>'
                           f'<figcaption>Шагов {steps} · {timing}всего {elapsed:.2f} с</figcaption></figure>')
                page.flush()
                done += 1
            page.write(f"</section><p>Вся серия за {time.perf_counter()-start:.1f} с</p></html>")
    finally:
        total = time.perf_counter()-start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %d мин %.2f с", done, len(selected), int(total//60), total%60)


if __name__ == "__main__":
    main()
