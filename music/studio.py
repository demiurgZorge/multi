"""Local player and non-destructive pitch editor for the Moonlight studies."""
import argparse
import json
import re
import shutil
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from to_mp3 import convert
from play import BAR, DEFAULT, notes, pitch, render

ROOT = DEFAULT.parent
COPIES = ROOT / "copies"
GROUPS = {"minor": "Минор C/D", "influence": "Влияние A/B",
          "full": "Минимум A/B", "short": "Эскизы", "copies": "Мои копии"}
NOTE = re.compile(r"[A-G][#b]?-?\d+")
LOCK = threading.Lock()


def catalog():
    files = {"original": DEFAULT}
    for group in GROUPS:
        directory = COPIES if group == "copies" else ROOT if group == "short" else ROOT/group
        rule = r"variant_[1-5][a-d]?_\d{3}" if group == "copies" else r"variant_[1-5][a-d]?"
        for path in sorted(directory.glob("variant_*.json")):
            if re.fullmatch(rule, path.stem) and not path.is_symlink():
                files[group + "/" + path.stem[8:]] = path
    return files


def load(key, edits):
    path = catalog()[key]
    score = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(edits, dict):
        raise ValueError("Invalid changes")
    # notes() yields pitches in bar, voice, token and chord-member order.
    # Using this order keeps unison notes and crossing voices independently editable.
    index = 0
    pending = dict(edits)

    def replace(match):
        nonlocal index
        note = pending.pop(str(index), match[0])
        index += 1
        if not isinstance(note, str) or not NOTE.fullmatch(note):
            raise ValueError("Invalid note")
        pitch(note)
        return note

    for bar in score["bars"]:
        for voice in score["voices"]:
            if voice in bar:
                bar[voice] = NOTE.sub(replace, bar[voice])
    if pending:
        raise ValueError("Unknown note")
    events = list(notes(score, 1, len(score["bars"])))
    if len(events) != index:
        raise ValueError("Unsupported score")
    return score, events


def save(key, score):
    if key == "original":
        raise ValueError("Read-only score")
    base = key.split("/")[1].split("_")[0]
    with LOCK:
        COPIES.mkdir(exist_ok=True)
        last = max((int(p.stem[-3:]) for p in COPIES.glob(f"variant_{base}_[0-9][0-9][0-9].json")), default=0)
        for n in range(last+1, 1000):
            label = f"{base}_{n:03d}"
            path = COPIES/f"variant_{label}.json"
            try:
                with path.open("x", encoding="utf-8") as out:
                    json.dump(score, out, ensure_ascii=False, indent=2)
                    out.write("\n")
            except FileExistsError:
                continue
            return "copies/" + label
    raise ValueError("Все номера 001–999 заняты")


class Handler(BaseHTTPRequestHandler):
    def reply(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.headers_for("application/json; charset=utf-8", len(data), status)
        self.wfile.write(data)

    def headers_for(self, mime, size, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()

    def allowed(self):
        host = self.headers.get("Host")
        return (host in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
                and self.headers.get("Origin", "http://"+host) == "http://"+host)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        url = urlsplit(self.path)
        if url.path == "/catalog":
            with LOCK:
                return self.reply({"groups": GROUPS, "files": list(catalog())[1:]})
        if url.path == "/score":
            try:
                score, events = load(parse_qs(url.query)["id"][0], {})
                return self.reply(dict(events=events, bars=len(score["bars"]),
                                       voices=list(score["voices"]), bpm=score["bpm"]))
            except (KeyError, OSError, ValueError, IndexError) as e:
                return self.reply({"error": str(e)}, 400)
        assets = {"/": ("index.html", "text/html"), "/studio.js": ("studio.js", "text/javascript"),
                  "/studio.css": ("studio.css", "text/css")}
        if url.path not in assets:
            return self.send_error(404)
        name, mime = assets[url.path]
        data = (ROOT/"web"/name).read_bytes()
        self.headers_for(mime+"; charset=utf-8", len(data))
        self.wfile.write(data)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != "application/json":
            return self.send_error(403)
        if self.path not in ("/save", "/wav", "/mp3"):
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 100000:
                raise ValueError("Invalid request size")
            req = json.loads(self.rfile.read(size))
            key = req["id"]
            score, events = load(key, req["edits"])
            if self.path == "/save":
                return self.reply({"id": save(key, score)})
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/"variation.wav"
                render(sorted(events), len(score["bars"])*BAR, score["bpm"], path)
                if self.path == "/mp3":
                    path = convert(path)
                with path.open("rb") as src:
                    self.headers_for("audio/mpeg" if self.path == "/mp3" else "audio/wav", path.stat().st_size)
                    shutil.copyfileobj(src, self.wfile)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.reply({"error": str(e)}, 400)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
