"""Три исходника из faces20.py, шесть независимых правок каждого.
python face_edits.py --url http://192.168.1.71:8188
python face_edits.py --source results/faces20_YYYYMMDD_HHMMSS_ffffff --faces 3 8 12 --only 1 6
python face_edits.py --dry-run
"""
import argparse
import csv
import logging
import shutil
from datetime import datetime
from html import escape
from pathlib import Path

from comfy_client import Comfy, URL, build_graph

RESULTS = Path(__file__).resolve().parent / "results"
EDITS = [
    ("Старый шрам", "Add one pale, raised, irregular healed scar running diagonally through the eyebrow on the left side of the picture and onto the cheekbone. A small gap interrupts the eyebrow. Keep the eye healthy and open."),
    ("Последствия перелома", "Reshape only the nose after a long-healed fracture. Give the bridge a prominent bony ridge and a visible sideways kink, with the tip pointing towards the right edge of the picture. Natural intact skin."),
    ("Утрата части уха", "The ear on the right side of the picture has lost its upper half in an old injury. Show a short irregular healed rim above the ear canal and an intact earlobe. Keep the opposite ear unchanged and both ears visible."),
    ("Механическая глазница", "Replace the eye on the left side of the picture with a fitted mechanical prosthesis. A dark titanium ring sits flush within the socket, surrounding an amber optical iris made of overlapping brass blades. Keep the other eye human. No straps or eyewear."),
    ("Глубоководная адаптация", "Transform her into an amphibious human. Three short parallel gill folds curve along each side of the neck below the ears. Tiny bioluminescent turquoise dots trace the cheekbones. Give both eyes vertical slit pupils but keep their original iris color."),
    ("Живой опал", "Turn the entire half of the face on the right side of the picture into translucent living opal, from hairline to chin. Preserve her exact facial relief and expression in the mineral. Show milky depth and iridescent veins under the surface. The other half remains human skin."),
]


def prompt_for(edit):
    return ("Edit reference_image1, a portrait of an adult woman. " + edit +
            " Keep her recognizable. Preserve all unaffected facial features, age, gaze, pose, "
            "hairstyle, clothing, lighting, background and framing from reference_image1. "
            "One seamless photographic portrait. No blood, open wounds, labels or split panels.")


class Editor(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        graph = build_graph(template, prompt, names, seed)
        graph["92:102"]["inputs"]["steps"] = self.steps
        # faces20 outputs already have latent-compatible dimensions. Keep native size.
        for node, key in (("92:114", "image"), ("92:112:116", "pixels")):
            graph[node]["inputs"][key] = ["76", 0]
        del graph["92:111"]
        return graph


def find_batch(source, faces):
    folders = [source] if source else sorted(RESULTS.glob("faces20_*"), reverse=True)
    for folder in folders:
        if not folder.is_dir():
            continue
        images = {}
        for i in faces:
            matches = [p for p in folder.glob(f"{i:02}_face.*")
                       if p.is_file() and p.suffix.lower() in {".webp", ".png", ".jpg", ".jpeg"}]
            if len(matches) == 1:
                images[i] = matches[0]
        if len(images) == 3:
            return folder, images
    raise SystemExit(f"Не нашёл одну серию с лицами {faces}. Проверьте --source и --faces.")


def gallery(out, refs, edits, files):
    html = ["""<!doctype html><html lang="ru"><meta charset="utf-8"><title>Три лица</title>
<style>body{background:#161719;color:#eee;font:16px system-ui;margin:2%}
table{border-spacing:8px;width:100%;table-layout:fixed;min-width:680px}th:first-child{width:16%}
thead{position:sticky;top:0;background:#161719}img{width:100%;display:block}th{text-align:left}
td{background:#252628}small{color:#eac186}</style>
<h2>Три лица</h2><p>Наведите курсор на вариант, чтобы увидеть оригинал. Нажмите для увеличения.</p>
<table><thead><tr><th>Изменение</th>"""]
    html.extend(f"<th>№ {i:02}</th>" for i in refs)
    html.append("</tr></thead><tbody>")
    for n in [0] + edits:
        title = f"{n}. {EDITS[n-1][0]}" if n else "Оригинал"
        html.append(f"<tr><th>{escape(title)}</th>")
        for i, ref in refs.items():
            name = files.get((i, n)) if n else ref.name
            html.append(f'<td><a href="{name}"><img src="{name}" alt="{i}/{n}" '
                        f'onmouseenter="this.src=\'{ref.name}\'" onmouseleave="this.src=\'{name}\'"></a></td>'
                        if name else "<td>…</td>")
        html.append("</tr>")
    html.append("</tbody></table></html>")
    (out / "gallery.html").write_text("".join(html), encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--source", type=Path, help="Папка серии faces20, по умолчанию последняя подходящая")
    p.add_argument("--faces", nargs=3, type=int, choices=range(1, 21), default=[1, 3, 10])
    p.add_argument("--only", nargs="+", type=int, choices=range(1, 7))
    p.add_argument("--seed", type=int, default=2040)
    p.add_argument("--steps", type=int, default=12)
    p.add_argument("--dry-run", action="store_true", help="Показать задания без файлов и сервера")
    args = p.parse_args()
    if len(set(args.faces)) != 3 or args.steps < 1 or not 0 <= args.seed < 2**64:
        p.error("Нужны три разных лица, положительное число шагов и seed от 0 до 2**64-1")
    edits = sorted(set(args.only or range(1, 7)))
    jobs = [(i, n, prompt_for(EDITS[n-1][1])) for n in edits for i in args.faces]
    if args.dry_run:
        for i, n, prompt in jobs:
            print(f"{i:02}_face / {n} / seed {args.seed} / {args.steps} steps\n{prompt}\n")
        return
    folder, originals = find_batch(args.source, args.faces)
    out = RESULTS / datetime.now().strftime("face_edits_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    refs = {i: Path(shutil.copyfile(path, out / path.name)) for i, path in originals.items()}
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    logging.info("Исходники %s | Галерея %s", folder, out/"gallery.html")
    client = Editor(args.url)
    client.steps = args.steps
    files = {}
    gallery(out, refs, edits, files)
    with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["original", "variant", "edit", "file", "seed", "steps", "prompt"])
        for k, (i, n, prompt) in enumerate(jobs, 1):
            title = EDITS[n-1][0]
            logging.info("%d/%d | лицо %02d | %s", k, len(jobs), i, title)
            result = Path(client.generate(prompt, [refs[i]], args.seed, out)[0])
            name = result.rename(out / f"{i:02}_edit_{n}{result.suffix}").name
            files[i, n] = name
            writer.writerow([refs[i].name, n, title, name, args.seed, args.steps, prompt])
            stream.flush()
            gallery(out, refs, edits, files)


if __name__ == "__main__":
    main()
