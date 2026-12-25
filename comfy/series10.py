"""python series10.py --url http://192.168.1.71:8188 [--start 5] [--dry-run]"""
import argparse
import csv
import logging
import time
from pathlib import Path
from comfy_client import Comfy, build_graph, URL

ROOT = Path(__file__).resolve().parent
# Source number, crop x/y/w/h on the original sheet, scaled width/height.
PARTS = {
    "room": ("06", (10, 14, 752, 492), (384, 256)),
    "man": ("01", (16, 0, 352, 992), (192, 544)),
    "sheet": ("01", None, (384, 256)),
    "kit": ("07", None, (384, 256)),
    "suit": ("07", (4, 0, 224, 672), (192, 544)),
    "cup": ("07", (8, 706, 328, 208), (384, 256)),
}
BASE = ("Single continuous anime film frame, wide shot. Use reference_image1 as the room. "
        "Window and bench with one open black case on the left, closed door on the right. "
        "Use reference_image2 for the only adult man, his face, dark hair and black shorts. "
        "Show him barefoot from head to toe, between the bench and the door. ")
STAND = BASE + "He stands facing the camera, arms relaxed."
POSE = BASE + "He kneels on one knee facing left, reaching toward the open case."
SUIT = STAND + " He wears the black shoulder straps, wrist cuffs and leg bands from reference_image3."
CUP = STAND + " He holds one white coffee cup on a saucer from reference_image3 with both hands at chest height."
# Label, text, reference parts, output multiplier, reference multiplier, seed.
PAIR = ("room", "man")
JOBS = [
    ("baseline", STAND, PAIR, 1, 1, 2040),
    ("large", STAND, PAIR, 2, 1, 2040),
    ("larger_refs", STAND, PAIR, 1, 1.5, 2040),
    ("large_both", STAND, PAIR, 2, 1.5, 2040),
    ("whole_man_sheet", STAND, ("room", "sheet"), 1, 1, 2040),
    ("kneel", POSE, PAIR, 1, 1, 2040),
    ("whole_kit", SUIT, PAIR + ("kit",), 1, 1, 2040),
    ("suit_only", SUIT, PAIR + ("suit",), 1, 1, 2040),
    ("cup", CUP, PAIR + ("cup",), 1, 1, 2040),
    ("kneel_repeat", POSE, PAIR, 1, 1, 2041),
]


class Trial(Comfy):
    def prepare_graph(self, template, prompt, names, seed):
        g = build_graph(template, prompt, names, seed)
        del g["92:114"]
        for key in ("92:102", "92:113"):
            g[key]["inputs"].update(width=self.width, height=self.height)
        for key, part in zip(("92:111", "92:85", "1011"), self.parts):
            image = g[key]["inputs"]["image"]
            _, crop, (w, h) = PARTS[part]
            if crop:
                x, y, cw, ch = crop
                node = "crop_" + part
                g[node] = dict(class_type="ImageCrop", inputs=dict(
                    image=image, x=x, y=y, width=cw, height=ch))
                image = [node, 0]
            g[key] = dict(class_type="ImageScale", inputs=dict(
                image=image, width=int(w*self.scale), height=int(h*self.scale),
                upscale_method="area", crop="disabled"))
        return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--start", type=int, choices=range(1, 11), default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    client = Trial(args.url)
    if args.dry_run:
        import json
        template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    else:
        for node in ("ImageCrop", "ImageScale"):
            if node not in client.request("/object_info/" + node):
                raise SystemExit("В ComfyUI отсутствует " + node)
        out = ROOT / "results" / time.strftime("series_%Y%m%d_%H%M%S")
        out.mkdir(parents=True)
        print(out, flush=True)
        logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                            handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    for i, (label, prompt, parts, size, scale, seed) in enumerate(JOBS, 1):
        if i < args.start:
            continue
        client.width, client.height = 448*size, 288*size
        client.parts, client.scale = parts, scale
        refs = [ROOT / "inputs" / ("REF-" + PARTS[p][0] + ".png") for p in parts]
        for ref in refs:
            if not ref.is_file():
                raise SystemExit(f"Нет файла {ref}")
        tag = f"{i:02}_{label}"
        resolution = f"{client.width}x{client.height}"
        if args.dry_run:
            client.prepare_graph(template, prompt, [p.name for p in refs], seed)
            print(tag, resolution, parts, scale)
            continue
        logging.info("%s | %s | %s x%s", tag, resolution, parts, scale)
        started = time.perf_counter()
        result = Path(client.generate(prompt, refs, seed, out)[0])
        elapsed = time.perf_counter() - started
        target = out / (tag + result.suffix)
        result.rename(target)
        with (out/"summary.csv").open("a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if i == args.start:
                writer.writerow(["file", "size", "refs", "ref_scale", "seed", "seconds", "prompt_id", "prompt"])
            writer.writerow([target.name, resolution, "+".join(parts), scale, seed,
                             round(elapsed, 3), result.name.split("_")[0], prompt])


if __name__ == "__main__":
    main()
