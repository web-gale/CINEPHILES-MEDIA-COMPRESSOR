"""Local Android adapter. No socket is created. Files are scoped to app storage."""
import json
import os
from pathlib import Path
import threading

_app = None
_lock = threading.RLock()


def init(root, native, libraries, devices="[]", build=""):
    global _app
    with _lock:
        if _app is not None:
            return
        home = Path(root)
        native = Path(native)
        links = home / "linker"
        links.mkdir(exist_ok=True)
        for name, binary in json.loads(libraries).items():
            target = native / binary
            if not target.is_file():
                raise RuntimeError(f"Falta la biblioteca {name}")
            alias = links / name
            if alias.is_symlink():
                alias.unlink()
            alias.symlink_to(target)
        fonts = home / "fonts.conf"
        fonts.write_text('<fontconfig><dir>/system/fonts</dir><cachedir>' +
                         str(home) + '/fontcache</cachedir></fontconfig>')
        os.environ.update(
            LD_LIBRARY_PATH=str(links) + ":" + str(native),
            CINE_ANDROID="1",
            CINE_AVC_DEVICES=str(devices),
            CINE_BUILD=str(build),
            CINE_FFMPEG=str(native / "libcm_ffmpeg.so"),
            CINE_FFPROBE=str(native / "libcm_ffprobe.so"),
            FONTCONFIG_FILE=str(fonts),
            XDG_CACHE_HOME=str(home),
        )
        from cinephiles.server import App
        _app = App(home / "Cine")
        if not _app.s.cfg["profiles"]["HD"]["encoder"]:
            raise RuntimeError("FFmpeg sin codificador de vídeo")


def inside(path):
    p = Path(path).resolve()
    if not p.is_relative_to(_app.s.root):
        raise ValueError("Ruta ajena al espacio privado")
    return p


def media_path(key):
    return str(inside(_app.s.get(key)["path"]))


def register(path):
    from cinephiles.media import probe
    src = inside(path)
    if not src.is_relative_to(_app.s.root / "Importados"):
        raise ValueError("Ruta de importación inválida")
    return _app.s.register(probe(src))["id"]


def extensions():
    from cinephiles.media import MEDIA
    return ",".join(sorted(MEDIA))


def request(route, payload):
    if route not in ("state", "settings", "prepare", "enqueue", "action",
                     "rename", "report", "deliver", "frame", "clip", "metrics"):
        raise ValueError("Operación no permitida")
    data = json.loads(payload)
    if route == "settings" and data.get("cfg") is not None:
        data["cfg"]["output"] = str(_app.s.root / "Salidas")
    result = _app.api(route, data)
    return result if isinstance(result, bytes) else json.dumps(result, ensure_ascii=False)


def status():
    with _app.s.lock:
        q = _app.q
        live = [q.jobs[i] for i in q.live]
        if not live:
            return ""
        job = live[0]
        progress = job.get("progress", {})
        parts = [job["name"]]
        if job["plan"].get("engine"):
            parts.append(job["plan"]["engine"])
        if "percent" in progress:
            parts.append(f'{progress["percent"]} %')
        if progress.get("speed"):
            parts.append(f'{progress["speed"]:.2f}×')
        if progress.get("eta") is not None:
            remaining = max(0, int(progress["eta"]))
            parts.append(f'Restan ≈ {remaining//3600}:{remaining//60%60:02}:{remaining%60:02}')
        return " · ".join(parts)


def notify():
    return _app.s.cfg["notify"]


def interrupt():
    with _app.s.lock:
        _app.q.action("hold")
        for key in list(_app.q.live):
            if _app.q.jobs[key]["status"] in ("running", "paused"):
                _app.q.action("cancel", key)
