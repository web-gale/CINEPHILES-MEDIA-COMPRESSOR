"""Servidor exclusivamente local. Solo la interfaz del mismo origen accede a la API."""
import argparse
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import threading
import webbrowser
import subprocess
from .store import Store, uid, now, safe
from .queue import Queue
from .media import capabilities, probe, MEDIA, require
from .engine import preview, metrics
try:
    import psutil
except ImportError:
    psutil = None

WEB = Path(__file__).parent / "web"


class App:
    def __init__(self, root):
        self.s = Store(root)
        self.q = Queue(self.s)
        self.token = secrets.token_urlsafe()
        self.media_slots = threading.Semaphore(2)

    def upload(self, body, size, name):
        require(0 < size < shutil.disk_usage(self.s.root).free - 16 *
                1024**2, "Espacio insuficiente para importar una copia")
        directory = self.s.root / "Importados" / uid()
        directory.mkdir(parents=True)
        file = directory / safe(Path(name).name)
        try:
            with file.open("xb") as f:
                while size:
                    chunk = body.read(min(size, 1024**2))
                    require(chunk, "Importación interrumpida")
                    f.write(chunk)
                    size -= len(chunk)
            return self.s.register(probe(file))
        except Exception:
            shutil.rmtree(directory, ignore_errors=True)
            raise

    def api(self, route, d):
        s, q = self.s, self.q
        if route == "state":
            path = Path(s.cfg["output"]).expanduser()
            while not path.exists() and path != path.parent:
                path = path.parent
            cpu = ram = None
            if psutil:
                try:
                    cpu = psutil.cpu_percent(interval=.08)
                    ram = psutil.virtual_memory().percent
                except (OSError, RuntimeError):
                    pass
            with s.lock:
                if d.get("revision") == s.revision:
                    return dict(
                        changes={
                            k: q.jobs[k].get(
                                "progress",
                                {}) for k in q.live},
                        cpu=cpu,
                        ram=ram,
                        free=shutil.disk_usage(
                            path if path.exists() else s.root).free)
                return dict(
                    revision=s.revision, cfg=s.cfg, cap=capabilities(),
                    free=shutil.disk_usage(path if path.exists() else s.root).free,
                    cpu=cpu, ram=ram, enabled=q.enabled,
                    files=list(s.items["files"].values()),
                    jobs=copy.deepcopy(sorted(q.jobs.values(), key=lambda x: x["order"])),
                    reports=list(s.items["reports"].values()))
        if route == "list":
            folder = Path(d["path"] or "~").expanduser().resolve(strict=True)
            entries = []
            for p in folder.iterdir():
                if not p.name.startswith(".") and (p.is_dir() or p.suffix[1:].lower() in MEDIA):
                    entries.append(dict(path=str(p), name=p.name, folder=p.is_dir()))
            return dict(
                path=str(folder), parent=str(
                    folder.parent), entries=sorted(
                    entries, key=lambda x: (
                        not x["folder"], x["name"].lower())))
        if route == "import":
            paths = []
            for src in d["paths"]:
                path = Path(src).expanduser().resolve(strict=True)
                if path.is_dir():
                    paths.extend(sorted(x for x in path.rglob("*") if x.suffix[1:].lower() in MEDIA and x.is_file(
                    ) and not x.is_symlink() and not any(n.startswith(".cine-") for n in x.parts)))
                else:
                    paths.append(path)
            ids, errors = [], []
            for path in paths:
                try:
                    ids.append(s.register(probe(path))["id"])
                except Exception as ex:
                    errors.append(path.name + " · " + str(ex))
            return dict(ids=ids, errors=errors)
        if route == "settings":
            with s.lock:
                return s.settings(d["cfg"])
        if route in ("prepare", "enqueue"):
            return q.prepare(d["ids"], d["config"], route == "enqueue")
        if route == "action":
            return q.action(d["op"], d.get("id"))
        if route == "rename":
            return s.rename(d)
        if route == "report":
            return s.report(d)
        if route == "deliver":
            r = s.items["reports"][d["id"]]
            require(not r["delivered"], "Ya confirmado")
            return s.save("reports", dict(r, delivered=now()))
        if route == "metrics":
            with self.media_slots:
                return metrics(s.get(d["a"]), s.get(d["b"]), d["t"], capabilities()["metrics"])
        if route in ("frame", "clip"):
            with self.media_slots:
                return preview(s.get(d["id"]), d["t"], route == "clip")
        raise ValueError("Ruta inválida")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, body, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob:; media-src blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.headers.get("Host") == self.server.host

    def do_GET(self):
        name = self.path.split("?")[0][1:] or "index.html"
        if not self.allowed() or name not in ("index.html", "style.css", "app.js", "icon.svg", "reel.webp", "icons.js"):
            return self.send_error(404)
        data = (WEB / name).read_bytes()
        if name == "index.html":
            data = data.replace(b"__TOKEN__", self.server.app.token.encode())
        self.respond(200, data, mimetypes.guess_type(name)[0] or "application/octet-stream")

    def do_POST(self):
        from urllib.parse import unquote
        app = self.server.app
        if not self.allowed() or self.headers.get("X-Cine") != app.token or self.headers.get("Origin",
                                                                                             "http://" + self.server.host) != "http://" + self.server.host:
            return self.send_error(403)
        try:
            size = int(self.headers["Content-Length"])
            route = self.path.removeprefix("/api/")
            if route == "upload":
                result = app.upload(self.rfile, size, unquote(self.headers["X-Name"]))
            else:
                require(0 <= size <= 4 * 1024**2, "Solicitud demasiado grande")
                result = app.api(route, json.loads(self.rfile.read(size)))
        except Exception as e:
            return self.respond(400, json.dumps({"error": str(e)}).encode(), "application/json")
        if isinstance(result, bytes):
            return self.respond(200, result, "video/mp4" if route == "clip" else "image/jpeg")
        self.respond(200, json.dumps(result).encode(), "application/json")


def main():
    for binary in ("ffmpeg", "ffprobe"):
        if not shutil.which(binary):
            raise SystemExit("Falta " + binary + " en PATH. Consulta README.md.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=os.environ.get("CINEPHILES_DATA", "~/.cinephiles"))
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.host = "127.0.0.1:" + str(server.server_port)
        print("Verificando FFmpeg y codificadores…", flush=True)
        server.app = App(args.data)
        url = "http://" + server.host
        print("CINEPHILES MEDIA COMPRESSOR · " + url, flush=True)
        if not args.no_browser:
            if shutil.which("termux-open-url"):
                subprocess.run(["termux-open-url", url], check=False)
            else:
                webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            q = server.app.q
            q.action("hold")
            for i in list(q.live):
                if q.jobs[i]["status"] in ("running", "paused"):
                    q.action("cancel", i)
            import time
            while q.live:
                time.sleep(.1)
