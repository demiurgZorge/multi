"""Под чашкой. python story20.py --url http://192.168.1.71:8188
--dry-run без сервера. --start 14 --end 14 --steps 18 для сравнения одного кадра.
"""
import argparse
import csv
import json
import logging
import time
from datetime import datetime
from html import escape
from pathlib import Path

from series10 import PARTS, ROOT, Trial, URL
from series20 import CUTS, ROLES

# Framing, action and reference order are independent for every shot.
SHOTS = [
    ("enter", "Общий · Входит с кофе", "room man cup",
     "Wide shot. On the far right a barefoot man has just stepped away from the closed door. He carries one silver tray with a white espresso cup on its saucer. Across the room on the left an open black briefcase waits on a tan bench."),
    ("cross", "Профиль · Пересекает комнату", "profile cup glass",
     "Side tracking view from hips up. He strides toward screen left past bright curtains, balancing the tray at waist height with both hands. The small cup and saucer ride on the tray. Leave space in front of him."),
    ("brake", "С пола · Резко останавливается", "bench man",
     "Floor level, only bare feet and ankles in frame. His front foot plants beside the metal leg of the tan bench, back heel still lifted. Strong diagonal shadows on the wooden floor."),
    ("set_down", "Сверху под углом · Ставит поднос", "bench cup hand",
     "High oblique close shot. A bare hand lowers the silver tray with cup and saucer onto the RIGHT end of the tan bench. The open black briefcase takes up the LEFT end. Fingers still hooked under the tray rim."),
    ("search", "Через плечо · Приподнимает ткань", "back case",
     "Over his bare shoulder, looking down. His dark head fills the right edge. His hand lifts a corner of the folded black fabric inside the open briefcase on the tan bench. A glint of brass underneath."),
    ("find", "Макро · Находит ключ", "case hand",
     "Extreme close-up inside the case. Thumb and forefinger pinch the round bow of a small flat brass key with three teeth. The key is the sharp center of attention against black fabric."),
    ("inspect", "Крупный · Проверяет ключ на свет", "face glass",
     "Tight three-quarter portrait. He holds a small flat brass key with a round bow and three teeth at eye level by its tip, examining the round hole against the bright window. His mouth is serious."),
    ("warning", "Врезка · Ручка двери опускается", "door",
     "Tight level shot of the closed wooden door. The silver lever is pressed DOWN at a steep angle, its free end much lower than its pivot. Show the entire lever and circular mount."),
    ("turn", "Крупный · Оборачивается на звук", "face door",
     "Reaction shot. His face on the left in sharp right-facing profile, eyebrows raised, lips parted. He twists his neck toward the closed door in soft focus at screen right."),
    ("hide", "Средний · Прячет ключ в кулаке", "man bench",
     "Waist-up low angle. He crouches beside the bench, right fist clenched against his bare chest, left palm urgently pulling the black case lid down. Lid halfway shut. His head remains turned to the right."),
    ("latch", "Деталь · Защёлкивает замок", "closed hand",
     "Extreme close-up at bench height. A thumb presses the small metal latch flush against the front edge of the CLOSED black briefcase lying flat on tan upholstery. Strong horizontal seam."),
    ("idea", "Субъективный · Замечает блюдце", "cup hand",
     "First-person view looking down at his own open right palm in the lower foreground. A small flat brass key with a round bow and three teeth rests on it. Just beyond his hand a white cup sits on its saucer on a silver tray."),
    ("lift", "Сбоку · Приподнимает чашку", "cup hand",
     "Side-on macro at saucer level. Left fingers lift the white coffee cup by its handle. A clearly visible air gap separates the cup base from the empty white saucer on the silver tray."),
    ("place", "Вертикально сверху · Кладёт ключ", "saucer hand",
     "Strict overhead insert. His right index finger slides a single small flat brass key with a round bow and three teeth across the center of a plain white saucer on a silver tray. Teeth point right. The cup is outside the frame."),
    ("cover", "Макро · Накрывает ключ чашкой", "cup hand",
     "Extreme close-up at the rim of the saucer. A hand lowers the white coffee cup over a flat brass key lying on the saucer. The bottom of the cup covers the round bow. A tiny toothed brass tip protrudes to the right."),
    ("rise", "Нижний ракурс · Вскакивает", "man closed glass",
     "Low-angle medium shot against the window. The man springs up from a crouch, leaning forward, pushing off a closed black briefcase on a tan bench with his palm. Tousled hair lifted by the movement."),
    ("return", "Общий · Возвращается к двери", "wall man door",
     "Wide lateral shot, full body. One man in mid-stride moving briskly RIGHT across the wooden floor toward a wooden door at the far right. Empty hands. Diagonal bars of sunlight across the wall behind him."),
    ("pause", "Через плечо · Медлит у ручки", "back door",
     "Tight rear three-quarter view at the door. His bare shoulder occupies the left foreground. His open right hand hovers one finger-width above the horizontal silver door lever. A moment of hesitation."),
    ("welcome", "Портрет · Открывает с улыбкой", "face door",
     "From the hallway through a narrow opening. Vertical wooden door edge on the right. His face appears in the gap with a perfectly calm, polite smile, warm room behind his bare shoulder. Only one person."),
    ("betrayal", "Сверхкрупный · Зубец остался на виду", "cup",
     "Extreme macro from saucer height. The bottom of the white cup fills the upper half. One tiny brass key tip with three distinct teeth sticks out from UNDER the cup base to the RIGHT across the white saucer. A ray of sunlight catches the exposed brass. Focus on the teeth."),
]

EXTRA = {
    "glass": ("06", (898, 625, 480, 256), (384, 208)),
    "wall": ("06", (848, 132, 656, 352), (384, 208)),
    "closed": ("07", (1392, 444, 140, 56), (320, 128)),
    "saucer": ("07", (1104, 834, 156, 160), (288, 288)),
}
LABELS = dict(ROLES, glass="sunlit window and skyline", wall="wall and floor lighting",
              closed="closed black case design", saucer="white saucer",
              profile="adult man, dark hair, bare torso and black shorts")


class Story(Trial):
    width, height, scale = 448, 288, 1

    def prepare_graph(self, template, prompt, names, seed):
        graph = super().prepare_graph(template, prompt, names, seed)
        graph["92:102"]["inputs"]["steps"] = self.steps
        return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2040)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=len(SHOTS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.start <= args.end <= len(SHOTS) or args.steps < 1:
        parser.error("1 <= start <= end <= 20, steps >= 1")
    PARTS.update(CUTS)
    PARTS.update(EXTRA)
    client = Story(args.url)
    client.steps = args.steps
    template = json.loads(client.workflow.read_text(encoding="utf-8-sig"))
    cfg = template["92:103"]["inputs"]["cfg"]
    jobs = []
    for i in range(args.start, args.end + 1):
        name, caption, keys, action = SHOTS[i-1]
        parts = keys.split()
        roles = " ".join(f"Use reference_image{j} for {LABELS[k]}." for j,k in enumerate(parts, 1))
        prompt = f"{action} Single Japanese hand-drawn anime film still, crisp ink lines, warm morning sunlight, no text. {roles}"
        refs = [ROOT/"inputs"/f"REF-{PARTS[k][0]}.png" for k in parts]
        for ref in refs:
            if not ref.is_file():
                parser.error(f"Нет файла {ref}")
        client.parts = parts
        client.prepare_graph(template, prompt, [p.name for p in refs], args.seed)
        jobs.append((f"{i:02}_{name}", f"{i:02} · {caption}", parts, refs, prompt))
        if args.dry_run:
            print(i, caption, keys)
    if args.dry_run:
        return
    out = ROOT/"results"/datetime.now().strftime("story20_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    print(out, flush=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out/"timing.log", encoding="utf-8")])
    logging.info("Под чашкой | 448×288 | steps=%d CFG=%s seed=%d", args.steps, cfg, args.seed)
    done = 0
    start = time.perf_counter()
    try:
        with (out/"summary.csv").open("w", encoding="utf-8-sig", newline="") as stream, (out/"story.html").open("w", encoding="utf-8") as page:
            writer = csv.writer(stream)
            writer.writerow(["file","shot","parts","steps","cfg","seed","seconds","prompt_id","prompt"])
            page.write(f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Под чашкой</title>
<style>body{{margin:4%;font:16px system-ui;background:#181818;color:#fff4e0}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:28px 16px}}
article{{min-width:0}} img{{width:100%;display:block}}h2{{font-size:16px}}
summary{{cursor:pointer;color:#edc38b}}details{{font-size:14px;line-height:1.6}}</style>
<h1>Под чашкой</h1><p>448 × 288 · {args.steps} шагов · CFG {cfg} · seed {args.seed}</p><main>""")
            for tag, title, parts, refs, prompt in jobs:
                client.parts = parts
                logging.info("%s | %s", title, parts)
                tick = time.perf_counter()
                result = Path(client.generate(prompt, refs, args.seed, out)[0])
                target = result.rename(out/(tag + result.suffix))
                seconds = time.perf_counter() - tick
                writer.writerow([target.name,title,"+".join(parts),args.steps,cfg,args.seed,
                                 round(seconds,3),result.name.split("_")[0],prompt])
                stream.flush()
                page.write(f'<article><a href="{target.name}"><img src="{target.name}" alt="{escape(title)}"></a>'
                           f'<h2>{escape(title)}</h2><details><summary>{seconds:.1f} с · Промпт и референсы</summary>'
                           f'<p>{escape(prompt)}</p>{" / ".join(parts)}</details></article>')
                page.flush()
                done += 1
            page.write(f"</main><p>Всего {time.perf_counter()-start:.1f} с</p></html>")
    finally:
        elapsed = time.perf_counter()-start
        logging.info("ВСЯ СЕРИЯ | %d/%d | %d мин %.2f с", done, len(jobs), int(elapsed//60), elapsed%60)
        if done == len(jobs):
            logging.info("Среднее на кадр %.2f с", elapsed/done)


if __name__ == "__main__":
    main()
