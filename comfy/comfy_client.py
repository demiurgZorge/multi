"""Python 3.9+. Положите рядом исходный API JSON. Установка пакетов не нужна.
python comfy_client.py --check
python comfy_client.py --prompt "Use reference_image1 for the outfit" a.jpg
python comfy_client.py --jobs jobs.json
jobs.json — массив объектов [{"prompt":"A forest","refs":[],"seed":42}].
Пути в jobs.json считаются от папки этого файла. Обработка последовательная.
Результаты остаются в output ComfyUI. --out DIR сохраняет ещё одну копию.
"""
import argparse
import hashlib
import json
import mimetypes
import secrets
import time
from copy import deepcopy
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

TEMPLATE = Path(__file__).with_name("image_flux2_klein_image_edit_4b_distilled1.json")
URL = "http://127.0.0.1:8188"


def build_graph(template, prompt, names, seed):
    """names — имена уже загруженных файлов относительно ComfyUI/input."""
    g = deepcopy(template)
    if not prompt.strip() or type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("Нужны непустой prompt и целочисленный seed от 0 до 2**64-1")
    g["92:109"]["inputs"]["text"] = prompt
    g["92:106"]["inputs"]["noise_seed"] = seed
    first = ("76", "92:111", "92:112:116", "92:112:117", "92:112:115")
    second = ("81", "92:85", "92:84:119", "92:84:120", "92:84:118")
    for key in first + second:
        del g[key]
    pos, neg = "92:109", "92:86"
    for i, name in enumerate(names):
        ids = (first, second)[i] if i < 2 else tuple(str(1000 + 5*i+j) for j in range(5))
        for key, source in zip(ids, first):
            g[key] = deepcopy(template[source])
        load, scale, enc, p, n = ids
        g[load]["inputs"]["image"] = name
        g[scale]["inputs"]["image"] = [load, 0]
        g[enc]["inputs"]["pixels"] = [scale, 0]
        for key, prev in ((p, pos), (n, neg)):
            g[key]["inputs"].update(conditioning=[prev, 0], latent=[enc, 0])
        pos, neg = p, n
    g["92:103"]["inputs"].update(positive=[pos, 0], negative=[neg, 0])
    if not names:
        del g["92:114"]
        for key in ("92:102", "92:113"):
            g[key]["inputs"].update(width=1024, height=1024)
    return g


class Comfy:
    def __init__(self, url=URL, workflow=TEMPLATE):
        self.url = url.rstrip("/")
        self.workflow = Path(workflow)
        self.uploaded = {}

    def request(self, route, data=None, mime="application/json", raw=False):
        req = Request(self.url + route, data=data, headers={"Content-Type": mime} if data else {})
        try:
            with urlopen(req, timeout=120) as response:
                body = response.read()
        except HTTPError as e:
            raise RuntimeError(f"{route} HTTP {e.code} {e.read().decode(errors='replace')[:2000]}") from e
        except URLError as e:
            raise RuntimeError(f"Проверьте адрес ComfyUI {self.url} ({e.reason})") from e
        return body if raw else json.loads(body)

    def upload(self, path):
        path = Path(path)
        data = path.read_bytes()
        name = hashlib.sha256(data).hexdigest() + path.suffix.lower()
        if name in self.uploaded:
            return self.uploaded[name]
        boundary = secrets.token_hex(16)
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                f'Content-Type: {mime}\r\n\r\n').encode() + data + f'\r\n--{boundary}--\r\n'.encode()
        info = self.request("/upload/image", body, "multipart/form-data; boundary=" + boundary)
        remote = "/".join(filter(None, (info.get("subfolder"), info["name"])))
        self.uploaded[name] = remote
        return remote

    def generate(self, prompt, refs=(), seed=None, out=None, timeout=1800):
        template = json.loads(self.workflow.read_text(encoding="utf-8-sig"))
        seed = secrets.randbits(48) if seed is None else seed
        if not isinstance(refs, (list, tuple)):
            raise ValueError("refs должен быть списком путей")
        graph = build_graph(template, prompt, [self.upload(p) for p in refs], seed)
        pid = self.request("/prompt", json.dumps({"prompt": graph}).encode())["prompt_id"]
        print(f"prompt_id={pid} seed={seed}", flush=True)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            record = self.request("/history/" + pid).get(pid)
            if not record:
                time.sleep(1)
                continue
            status = record.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(str(status.get("messages"))[-1800:])
            images = record.get("outputs", {}).get("94", {}).get("images", [])
            if not images:
                raise RuntimeError(f"Нет результата SaveImage для {pid}. Проверьте консоль ComfyUI.")
            results = []
            for im in images:
                link = "/view?" + urlencode({k: im[k] for k in ("filename", "subfolder", "type")})
                if out:
                    Path(out).mkdir(exist_ok=True, parents=True)
                    dest = Path(out) / (pid + "_" + Path(im["filename"]).name)
                    dest.write_bytes(self.request(link, raw=True))
                    results.append(str(dest))
                else:
                    results.append(self.url + link)
            return results
        raise TimeoutError(f"Истекло время ожидания. Задание {pid} не отменено.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--workflow", type=Path, default=TEMPLATE)
    parser.add_argument("--out")
    parser.add_argument("--seed", type=int)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--jobs", type=Path)
    group.add_argument("--prompt")
    parser.add_argument("refs", nargs="*")
    args = parser.parse_args()
    client = Comfy(args.url, args.workflow)
    if args.check:
        print("ComfyUI OK", client.request("/system_stats").get("system", {}).get("comfyui_version", ""))
        print("Workflow", args.workflow, "OK" if args.workflow.is_file() else "файл не найден")
        return
    if args.jobs:
        jobs = json.loads(args.jobs.read_text(encoding="utf-8-sig"))
        if not isinstance(jobs, list):
            parser.error("В jobs.json нужен массив задач")
        for job in jobs:
            refs = job.get("refs", [])
            if not isinstance(refs, list):
                parser.error("refs должен быть массивом")
            job["refs"] = [args.jobs.parent / p for p in refs]
    else:
        jobs = [dict(prompt=args.prompt, refs=args.refs, seed=args.seed)]
    for job in jobs:
        print(*client.generate(job["prompt"], job.get("refs", []), job.get("seed"), args.out), sep="\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
