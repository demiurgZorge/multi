"""Кадрирование. Из comfy запустите python series20.py --url http://192.168.1.71:8188
--dry-run проверяет графы без сети. --start 8 --end 10 запускает часть в новой папке.
"""
import argparse
import csv
import json
import logging
import time
from datetime import datetime
from pathlib import Path

from series10 import PARTS, ROOT, Trial, URL

# Отдельные фрагменты исходных листов 1536x1024. Координаты до масштабирования.
CUTS = {
    "window": ("06", (776, 520, 750, 488), (384, 256)),
    "door": ("06", (570, 132, 176, 264), (256, 384)),
    "bench": ("06", (111, 250, 248, 170), (384, 256)),
    "profile": ("01", (380, 0, 212, 978), (128, 576)),
    "back": ("01", (614, 0, 340, 972), (192, 544)),
    "face": ("01", (968, 0, 552, 490), (352, 320)),
    "hand": ("01", (1304, 506, 208, 272), (256, 320)),
    "case": ("07", (1138, 28, 384, 374), (320, 320)),
    "strap": ("07", (2, 4, 218, 260), (288, 352)),
    "coffee": ("07", (1276, 698, 246, 295), (288, 352)),
}
ROLES = {
    "room": "room layout, window left, bench and open case left, door right",
    "window": "window wall, skyline and curtains",
    "door": "wooden door and metal lever",
    "bench": "tan bench and open black case",
    "man": "adult man, tousled dark hair, bare torso, black shorts, barefoot",
    "profile": "adult man in left profile, dark hair, black shorts, barefoot",
    "back": "adult man seen from behind, dark hair, bare back and black shorts",
    "face": "adult man's facial identity, black hair and amber eyes",
    "hand": "hand anatomy and skin tone",
    "case": "one open black case and interior",
    "strap": "thin black shoulder straps on bare skin",
    "suit": "adult man wearing black shorts, shoulder straps, wrist cuffs and leg bands",
    "cup": "white coffee cup, saucer and silver tray",
    "coffee": "white porcelain rim and dark coffee",
}
# Opening, discovery, interruption, reaction. First reference anchors the framing.
SHOTS = [
    ("establishing", "room",
     "Extreme wide establishing shot from the far corner. Empty sunlit room. One open case on the bench. A broad wedge of light crosses the bare floor toward the closed door."),
    ("door_insert", "door",
     "Tight horizontal insert. A brushed metal lever runs across the middle of the frame, perfectly level. Raking sunlight on wood grain. Only a narrow strip of beige wall at left."),
    ("doorway", "room man",
     "Full-length wide shot. One man stands at the far right by the closed door, his head and bare feet visible. He looks left across the large empty gap toward the bench."),
    ("profile_walk", "profile window",
     "Lateral tracking shot, knee-up framing. A single man in strict left profile strides left, caught mid-step. Frame him on the right with space ahead. Bright vertical curtains slip behind him."),
    ("floor_level", "bench man",
     "Floor-level close shot looking along the floorboards. Two bare feet stop beside the metal bench leg. Crop both legs at mid-calf at the top edge. Long shadows stretch toward the lens."),
    ("over_shoulder", "back bench",
     "Over-the-shoulder shot looking down. The back of his black-haired head and one bare shoulder form a large dark foreground wedge on the right. The open case on the bench is in sharp focus on the left."),
    ("case_pov", "face case",
     "Worm's-eye view from INSIDE the open case looking straight up. One man's face leans over the lens, framed by the dark case rim at the bottom corners. Ceiling behind his hair. Curious eyes looking down."),
    ("overhead", "case hand",
     "Directly overhead flat lay. The open case fills the horizontal frame on tan upholstery. A single hand enters from the bottom edge and pinches a folded black strap inside the main compartment."),
    ("pinch", "hand strap",
     "Extreme macro insert. Thumb and index finger pull a thin black strap taut on a diagonal. The fingertips fill half the image. Soft tan upholstery behind them. Only fingers and fabric visible."),
    ("kneel_side", "bench profile",
     "Medium-wide side view at bench height. One barefoot man kneels on his right knee immediately right of the bench, facing left. He lifts a black strap from the open case. Show his entire bent silhouette."),
    ("torso", "strap hand",
     "Chest-level detail, cropped from collarbones to waist. A man's fingers slide a black strap into position over his left shoulder. The other strap already lies flat against his ribs. Head outside frame."),
    ("mirrorless_back", "suit window",
     "Rear medium shot, waist up. One man faces the skyline with his back to camera. Two black straps cross his shoulder blades. His elbows lift as he adjusts the straps. Bright window behind him."),
    ("silhouette", "window suit",
     "Very wide symmetrical shot facing the glass. A single small full-body silhouette stands against the bright central window, hands lowered. Skyline and curtains dominate. Bench with case at far right."),
    ("cup_insert", "cup",
     "Tabletop close-up at rim height. One white cup of coffee on its saucer, on a silver tray resting on a tan bench. Handle facing right. A fine ribbon of steam catches the light. No people."),
    ("cup_surface", "coffee",
     "Vertical top-down extreme close-up. A circular white porcelain rim extends beyond the left and right frame edges. Two concentric ripples disturb the dark coffee. A bright rectangular window reflection breaks into waves."),
    ("eyes", "face",
     "Extreme close-up of both amber eyes, brows and the bridge of the nose. Crop out mouth and chin. Pupils snap to screen right. One eyebrow lifts. A thin stripe of sunlight cuts across his eyes."),
    ("negative_space", "face door",
     "Tight reaction shot. One man's face in three-quarter profile occupies the left third only, lips pressed together. His gaze leads right across empty beige wall to a distant soft-focus door handle."),
    ("dutch_handle", "door",
     "Dutch angle insert, camera rolled clockwise twenty degrees. The door jamb cuts diagonally across frame. The metal lever is now tilted downward. A sliver of bright light appears through the opening."),
    ("foreground_tray", "cup suit door",
     "Deep focus, low camera behind a silver tray. A single white cup and saucer loom large in the lower left foreground. In the far right background one man in black straps turns toward the wooden door."),
    ("last_look", "face strap",
     "Intimate close-up from just below eye level. Frame one man's head and the tops of his strapped shoulders. He looks just past the lens, one corner of his mouth rising into a restrained smile. Warm side light, plain shadowed background."),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--seed", type=int, default=2040)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=len(SHOTS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.start <= args.end <= len(SHOTS):
        parser.error("Требуется 1 <= start <= end <= 20")
    PARTS.update(CUTS)
    client = Trial(args.url)
    client.width, client.height, client.scale = 448, 288, 1
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    jobs = []
    for i in range(args.start, args.end + 1):
        name, keys, shot = SHOTS[i-1]
        parts = keys.split()
        roles = " ".join(f"Use reference_image{j} for {ROLES[p]}." for j, p in enumerate(parts, 1))
        prompt = f"{shot} Single cinematic Japanese hand-drawn anime frame, warm morning light, clean ink lines. {roles}"
        paths = [ROOT / "inputs" / f"REF-{PARTS[p][0]}.png" for p in parts]
        for path in paths:
            if not path.is_file():
                parser.error(f"Нет файла {path}")
        client.parts = parts
        client.prepare_graph(template, prompt, [p.name for p in paths], args.seed)
        jobs.append((f"{i:02}_{name}", parts, paths, prompt))
        if args.dry_run:
            print(i, name, keys)
    if args.dry_run:
        return
    out = ROOT / "results" / datetime.now().strftime("shots20_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    count = 0
    start = time.perf_counter()
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["file", "refs", "seed", "seconds", "elapsed_seconds", "prompt_id", "prompt"])
            for tag, parts, paths, prompt in jobs:
                logging.info("%s | 448x288 | %s", tag, parts)
                client.parts = parts
                tick = time.perf_counter()
                result = Path(client.generate(prompt, paths, args.seed, out)[0])
                target = result.rename(out / (tag + result.suffix))
                now = time.perf_counter()
                writer.writerow([target.name, "+".join(parts), args.seed, round(now-tick, 3),
                                 round(now-start, 3), result.name.split("_")[0], prompt])
                stream.flush()
                count += 1
    finally:
        elapsed = time.perf_counter() - start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %d мин %.2f с | %.2f с всего",
                     count, len(jobs), int(elapsed//60), elapsed%60, elapsed)
        if count == len(jobs):
            logging.info("Среднее на кадр %.2f с", elapsed/count)


if __name__ == "__main__":
    main()
