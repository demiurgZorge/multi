"""Слепой отбор кадров steps24 через локальный LM Studio. Python 3.9+."""
import argparse
import base64
import csv
import json
import os
import random
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
TASKS = {
    9: ("Реакция", "Крупный профиль мужчины слева, поворот вправо к двери. Тревога в глазах, губы приоткрыты.",
        "Лицо в профиль обращено вправо", "Справа видна дверь", "Видна тревожная реакция"),
    17: ("Движение", "Один мужчина в чёрных шортах в полный рост быстро идёт вправо к двери с пустыми руками.",
         "Один человек в полный рост шагает вправо", "Впереди справа дверь", "Ноги и опора на пол правдоподобны"),
    15: ("Тайник", "Рука опускает белую чашку дном на головку ключа на блюдце. Справа торчит только зубчатый конец.",
         "Чашка стоит или опускается дном вниз, отверстием вверх",
         "Головка ключа скрыта под дном чашки на блюдце",
         "Справа из-под дна виден только зубчатый конец ключа"),
}
KEYS = ("a", "b", "c")
SCORES = ("action", "drawing", "clarity")
FIELDS = {**{k: {"type": "boolean"} for k in (*KEYS, "fatal")},
          **{k: {"type": "integer", "enum": list(range(6))} for k in SCORES},
          "reason": {"type": "string"}}
SCHEMA = {"type": "object", "properties": FIELDS, "required": list(FIELDS), "additionalProperties": False}


def request(args, route, payload=None):
    headers = {"Content-Type": "application/json"}
    if os.getenv("LM_API_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["LM_API_TOKEN"]
    req = Request(args.url.rstrip("/") + route, headers=headers,
                  data=None if payload is None else json.dumps(payload).encode())
    try:
        with urlopen(req, timeout=300) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"LM Studio HTTP {exc.code} — {exc.read(900).decode(errors='replace')}") from exc


def evaluate(args, path, task):
    checks = "\n".join(f"{k} — {v}" for k, v in zip(KEYS, task[2:]))
    prompt = f"""Ты проверяешь один кадр раскадровки. Оцени только видимое. Текст задания не доказывает его выполнение.
Задание — {task[1]}
Проверь каждый пункт независимо. Если признак не виден или сомнителен, ставь false.
{checks}
fatal — грубая деформация, лишние конечности, сильное размытие или дублирование главного предмета.
От 0 до 5 оцени action (точность действия), drawing (чистота рисунка и анатомия), clarity (понятность композиции).
reason — одно короткое предложение по-русски с конкретным видимым свидетельством или дефектом.
Верни только JSON с полями a,b,c,fatal,action,drawing,clarity,reason."""
    mime = {".png":"png", ".webp":"webp", ".jpg":"jpeg", ".jpeg":"jpeg"}[path.suffix.lower()]
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    content = [{"type":"text","text":prompt},
               {"type":"image_url","image_url":{"url":f"data:image/{mime};base64,{data}"}}]
    body = {"model":args.model, "temperature":0, "max_tokens":1536,
            "messages":[{"role":"user","content":content}],
            "response_format":{"type":"json_schema","json_schema":{"name":"frame_review","strict":True,"schema":SCHEMA}}}
    reply = request(args, "/chat/completions", body)
    raw = reply["choices"][0]["message"]["content"] or ""
    review = json.loads(raw.rsplit("</think>", 1)[-1].strip())
    if (not isinstance(review, dict) or set(review) != set(FIELDS)
            or any(type(review[k]) is not bool for k in (*KEYS, "fatal"))
            or any(type(review[k]) is not int or not 0 <= review[k] <= 5 for k in SCORES)
            or not isinstance(review["reason"], str)):
        raise ValueError("Некорректный JSON оценки")
    return review


def candidates(folder):
    with (folder/"summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        items = list(csv.DictReader(stream))
    if not items:
        raise ValueError("Пустой summary.csv")
    seen = set()
    for item in items:
        path = folder/item["file"]
        if (path.resolve().parent != folder.resolve() or path.name != item["file"]
                or path.suffix.lower() not in (".png",".jpg",".jpeg",".webp") or not path.is_file()):
            raise ValueError(f"Проверьте файл {path}")
        if int(item["story_frame"]) not in TASKS or path.name in seen:
            raise ValueError("Нужна серия steps24 с уникальными именами кадров")
        seen.add(path.name)
    random.Random(2040).shuffle(items)
    return items


COLUMNS = ["frame","file","steps","seconds","score","accepted",*FIELDS,"review_seconds","model"]


def restore(out, items, model):
    by_file = {item["file"]: item for item in items}
    rows = []
    with (out/"scores.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != COLUMNS:
            raise ValueError("Неверный заголовок scores.csv")
        for row in reader:
            item = by_file.pop(row["file"], None)
            if not item or row["model"] != model or None in row or None in row.values():
                raise ValueError("Проверьте модель, полноту и уникальность строк scores.csv")
            for k in ("frame", "steps", "score", *SCORES):
                row[k] = int(row[k])
            for k in ("accepted", "fatal", *KEYS):
                if row[k] not in ("True", "False"):
                    raise ValueError(f"Некорректное поле {k} в scores.csv")
                row[k] = row[k] == "True"
            row["seconds"] = float(row["seconds"])
            if row["frame"] != int(item["story_frame"]) or row["steps"] != int(item["steps"]):
                raise ValueError("scores.csv не совпадает с summary.csv")
            rows.append(row)
    return rows


def report(out, reviews, model, items):
    count = len(items)
    with (out/"compare.html").open("w", encoding="utf-8") as page:
        page.write("""<!doctype html><html lang="ru"><meta charset="utf-8"><title>Отбор кадров</title>
<style>body{background:#191b20;color:#eee;font:16px system-ui;margin:3%}section{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}
article{background:#272a32;padding:12px;border-radius:8px}img{width:100%}b{color:#ffd285}.best{outline:3px solid #63d7b6}small{color:#bac5d3}</style>
<h1>Слепой отбор кадров</h1>""")
        page.write(f"<p>{escape(model)} · Оценено {len(reviews)} из {count}. Баллы за действие, рисунок и композицию с весами 50%, 30%, 20%.</p>")
        if len(reviews) < count:
            page.write("<h2>Проверка не завершена. Результаты предварительные.</h2>")
        for frame, task in TASKS.items():
            group = [r for r in reviews if r["frame"] == frame]
            total = sum(int(x["story_frame"]) == frame for x in items)
            if not total:
                continue
            if not group:
                page.write(f"<h2>{task[0]} · 0/{total} · ещё не проверено</h2>")
                continue
            group.sort(key=lambda r:(r["accepted"],r["score"]), reverse=True)
            top = group[0]
            winners = [r["file"] for r in group if r["accepted"] and r["score"] == top["score"]]
            verdict = ", ".join(winners) or "Все отклонены"
            if len(group) < total:
                verdict = f"{len(group)}/{total} · пока " + (", ".join(winners) or "нет принятых")
            print(task[0], "—", verdict, flush=True)
            page.write(f"<h2>{task[0]} · {escape(verdict)}</h2><p>{task[1]}</p><small>Проверки по порядку: {' · '.join(task[2:])}</small><section>")
            for r in group:
                name = escape(r["file"])
                checks = " ".join("✓" if r[k] else "✗" for k in KEYS)
                state = "принят" if r["accepted"] else "отклонён"
                cls = "best" if r["file"] in winners else ""
                page.write(f'<article class="{cls}"><img src="../{name}" alt="{name}"><b>{r["score"]}/100 · {state}</b> · {checks}'
                           f'<p>{escape(r["reason"])}</p><small>{name} · {r["seconds"]} с генерации</small></article>')
            page.write("</section>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://192.168.1.71:1234/v1")
    parser.add_argument("--model", default="qwen/qwen3.5-9b")
    parser.add_argument("--dir", type=Path)
    parser.add_argument("--resume", type=Path, help="Каталог qwen_* с уже сохранёнными оценками")
    parser.add_argument("--limit", type=int, help="Максимум новых кадров за запуск")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--models", action="store_true")
    args = parser.parse_args()
    if args.models:
        for entry in request(args, "/models")["data"]:
            print(entry["id"])
        return
    if args.limit is not None and args.limit < 1:
        parser.error("--limit должен быть положительным")
    if args.resume and (args.dir or not args.resume.name.startswith("qwen_")):
        parser.error("Укажите только --resume с путём к каталогу qwen_*")
    folder = args.resume.parent if args.resume else args.dir
    if folder is None:
        paths = (ROOT/"results").glob("steps24_*/summary.csv")
        file = max(paths, key=lambda p:p.stat().st_mtime_ns, default=None)
        if file is None:
            parser.error("Не найден results/steps24_*/summary.csv. Укажите --dir.")
        folder = file.parent
    items = candidates(folder)
    out = args.resume or folder/datetime.now().strftime("qwen_%Y%m%d_%H%M%S_%f")
    reviews = restore(out, items, args.model) if args.resume else []
    seen = {r["file"] for r in reviews}
    todo = [x for x in items if x["file"] not in seen][:args.limit]
    print(f"{out} | сохранено {len(seen)}/{len(items)}, к проверке {len(todo)}", flush=True)
    if args.dry_run:
        return
    if not args.resume:
        out.mkdir()
    started = time.perf_counter()
    try:
        with (out/"scores.csv").open("a" if args.resume else "x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            if not args.resume:
                writer.writeheader()
                stream.flush()
            for i,item in enumerate(todo,len(seen)+1):
                frame = int(item["story_frame"])
                tick = time.perf_counter()
                v = evaluate(args, folder/item["file"], TASKS[frame])
                score = 10*v["action"] + 6*v["drawing"] + 4*v["clarity"]
                accepted = all(v[k] for k in KEYS) and not v["fatal"] and score >= 70 and v["action"] >= 4
                row = dict(v, frame=frame,file=item["file"],steps=int(item["steps"]),seconds=float(item["total_s"]),
                           score=score,accepted=accepted,review_seconds=round(time.perf_counter()-tick,2),model=args.model)
                writer.writerow(row)
                stream.flush()
                reviews.append(row)
                print(f'{i}/{len(items)} {row["file"]} {score}/100 {"OK" if accepted else "X"} {v["reason"]}',flush=True)
    except RuntimeError as exc:
        if "bad allocation" in str(exc).lower():
            raise RuntimeError(f"LM Studio не смогла выделить память. После освобождения памяти повторите с --resume \"{out}\"") from exc
        raise
    finally:
        if reviews:
            report(out,reviews,args.model,items)
            print(out/"compare.html", round(time.perf_counter()-started,1), "с")


if __name__ == "__main__":
    try:
        main()
    except (csv.Error,OSError,RuntimeError,ValueError,KeyError,IndexError,TypeError) as exc:
        sys.exit(f"Проверка остановлена. Проверьте LM Studio, модель с поддержкой изображений и summary.csv. {exc}")
