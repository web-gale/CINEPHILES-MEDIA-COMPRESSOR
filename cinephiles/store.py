import ctypes
import datetime as dt
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
import uuid
from .media import current, require, recommend, capabilities

SIGN = "by 🎬 𝐜ĮｎєƤђĮ𝓁𝔼ѕ 🎞🐐"
CREDITS = """*{tipo} · {titulo}*
Alvaro G. Presenta...
🎞 {aportador} · {fecha}
{cantidad} archivos · {peso} · {formato}
{peliculas} películas · {episodios} episodios · {documentos} documentos

{lista}

Recopilación y organización · {organiza}
Identidad gráfica · CINEPHILES ORIGINALS
{origen}
{firma}

No solo compartimos cine.
Compartimos experiencias.
*THE CINEMA GOAT.*"""
PROFILES = {
    "Rápido": ("h264_auto", 720, 25, 128),
    "Ultra Lite": ("libx265", 480, 30, 96),
    "HD": ("libx265", 720, 25, 128),
    "Premium": ("libx265", 1080, 21, 192),
    "WhatsApp": ("libx264", 720, 24, 128),
    "Anime": ("libx264", 720, 20, 160),
    "4K": ("libx265", 2160, 20, 224),
    "Original Quality": ("libx265", 0, 17, 256),
    "Personalizado": ("libx264", 0, 23, 128)
}


def defaults(root):
    profiles = {}
    enc = capabilities()["enc"]
    for name, (encoder, h, crf, ab) in PROFILES.items():
        profiles[name] = dict(
            encoder=encoder if encoder in enc else next(
                iter(enc),
                "copy"),
            height=h,
            crf=crf,
            ab=ab,
            format="mp4" if name == "WhatsApp" else "mkv",
            depth=8,
            speed="veryfast" if name == "Rápido" else "medium",
            audio="aac",
            stereo=True,
            normalize=False,
            anime=name == "Anime",
            autoQuality=name == "HD",
            mode="smart",
            mb=700,
            percent=50,
            fps=0,
            upscale=False,
            bitrate=0)
    return dict(
        profiles=profiles,
        profile="Rápido" if os.environ.get("CINE_ANDROID") and "h264_auto" in enc else "HD",
        lang="",
        subs="all",
        theme="dark",
        signature=SIGN,
        rename="{titulo} ({año}) [{res}] [{codec}] [{idioma}] -{firma}",
        credits=CREDITS,
        gb=6,
        docs=30,
        workers=1,
        power="balanced",
        priority="low",
        notify=False,
        output=str(
            (Path.home() /
             "storage" /
             "shared" /
             "Movies" /
             "Cinephiles") if os.environ.get("TERMUX_VERSION") and (
                Path.home() /
                "storage" /
                "shared").is_dir() else root /
            "Salidas"))


def uid():
    return uuid.uuid4().hex


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def fill(template, fields):
    return re.sub(r"\{(\w+)\}", lambda m: str(fields.get(m[1], "")), template)


def safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(". ")


def move_exclusive(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        src.rename(dest)
    elif os.name == "posix" and hasattr(ctypes.CDLL(None), "renameat2"):
        # Android y Linux permiten un cambio atómico sin reemplazar el destino,
        # incluso en almacenamientos compartidos que no admiten enlaces duros.
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.renameat2(-100, os.fsencode(src), -100, os.fsencode(dest), 1) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), str(dest))
    else:
        os.link(src, dest)
        src.unlink()


class Store:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.root / "cine.sqlite", check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT,id TEXT PRIMARY KEY,data TEXT)")
        self.revision = 0
        self.items = {k: {} for k in ("files", "jobs", "reports", "moves", "prefs")}
        for k, i, data in self.db.execute("SELECT * FROM records ORDER BY rowid"):
            self.items[k][i] = json.loads(data)
        fresh = defaults(self.root)
        self.cfg = self.items["prefs"].get("settings", fresh)
        self.upgrade_profiles(self.cfg, fresh)
        for j in self.items["jobs"].values():
            if j["status"] in ("running", "paused", "stopping"):
                j.update(status="waiting", error="Interrumpida. Se reiniciará desde el principio.")
                self.save("jobs", j)

    def save(self, k, obj):
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO records VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (k,
                 obj["id"],
                    json.dumps(obj)))
            self.items[k][obj["id"]] = obj
            self.revision += 1
        return obj

    def delete(self, k, i):
        with self.lock, self.db:
            self.db.execute("DELETE FROM records WHERE id=? AND kind=?", (i, k))
            self.items[k].pop(i)
            self.revision += 1

    @staticmethod
    def upgrade_profiles(cfg, fresh):
        # Keep user-edited profiles, active choices and every queued job intact.
        profiles = cfg.get("profiles")
        if isinstance(profiles, dict) and set(profiles) == set(PROFILES) - {"Rápido"}:
            profiles["Rápido"] = fresh["profiles"]["Rápido"].copy()
            if cfg.get("profile") == "HD" and profiles["HD"] == fresh["profiles"]["HD"]:
                cfg["profile"] = fresh["profile"]

    def settings(self, data):
        cfg = defaults(self.root)
        if data is not None:
            self.upgrade_profiles(data, cfg)
            for k, v in cfg.items():
                require(
                    type(
                        data.get(k)) == type(v) or (
                        k == "gb" and isinstance(
                            data.get(k),
                            float)),
                    f"Ajuste no válido · {k}")
                cfg[k] = data[k]
            require(1 <= cfg["workers"] <= 4 and cfg["gb"] > 0 and cfg["docs"] > 0 and Path(
                cfg["output"]).expanduser().is_absolute(), "Comprueba ruta absoluta, metas y concurrencia")
            require(cfg["profile"] in cfg["profiles"] and cfg["power"] in (
                "save", "balanced", "max"), "Perfil o rendimiento no válido")
            require(set(cfg["profiles"]) == set(PROFILES), "Faltan perfiles")
            for profile in cfg["profiles"].values():
                require(
                    isinstance(
                        profile,
                        dict) and defaults(
                        self.root)["profiles"]["HD"].keys() == profile.keys(),
                    "Perfil incompleto")
        self.cfg = self.save("prefs", dict(cfg, id="settings"))
        return self.cfg

    def register(self, m):
        with self.lock:
            existing = next((x for x in self.items["files"].values() if x["path"] == m["path"]), None)
            m.update(id=existing["id"] if existing else uid(), added=now(),
                     recommended=recommend(m, defaults(self.root)["profiles"]["HD"]["encoder"]))
            return self.save("files", m)

    def get(self, i):
        return self.items["files"][i]

    def rename(self, d):
        with self.lock:
            undo = d.get("undo")
            if undo:
                moves = [x for x in self.items["moves"].values() if not x.get("undone")]
                require(moves, "No hay cambios que revertir")
                paths = [dict(id=x["file"], src=x["dest"], dest=x["src"], move=x["idMove"])
                         for x in moves if x["batch"] == moves[-1]["batch"]]
            else:
                paths = []
                for n, i in enumerate(d["ids"], 1):
                    m = self.get(i)
                    src = Path(m["path"])
                    v = m["video"] or {}
                    title = d["title"] or src.stem
                    fields = dict(titulo=title,
                                  año=d["year"],
                                  idioma=d["lang"],
                                  firma=self.cfg["signature"],
                                  res=str(v["h"]) + "p" if v else "",
                                  codec=v.get("codec",
                                              "").upper(),
                                  formato=src.suffix[1:].upper(),
                                  n=f"{n:02}",
                                  serie=d["series"],
                                  temporada=d["season"])
                    name = safe(fill(d["template"], fields).replace("()", "").replace("[]", ""))
                    name = " ".join(name.split())
                    require(name, "El nombre quedó vacío")
                    folder = src.parent
                    for part in d["folder"].split("/"):
                        sub = safe(fill(part, fields))
                        if sub:
                            folder = folder / sub
                            require(not folder.is_symlink(), "Carpeta enlazada no admitida")
                    dest = folder / (name + src.suffix)
                    if src != dest:
                        paths.append(dict(id=i, src=str(src), dest=str(dest)))
            targets = set()
            for x in paths:
                m = self.get(x["id"])
                current(m)
                require(
                    m["path"] == x["src"] and not Path(
                        x["dest"]).exists() and x["dest"].casefold() not in targets,
                    "Destino ocupado o archivo modificado · " + x["dest"])
                targets.add(x["dest"].casefold())
                for j in self.items["jobs"].values():
                    if j["status"] in ("waiting", "running", "paused", "stopping"):
                        require(x["id"] not in j["ids"] +
                                [j["config"].get("externalId")], "Hay tareas activas con este archivo")
            if not d.get("apply"):
                return paths
            require(paths == d["apply"], "Cambió la vista previa")
            batch = uid()
            for x in paths:
                src, dest = Path(x["src"]), Path(x["dest"])
                move_exclusive(src, dest)
                self.save("files", dict(self.get(x["id"]), name=dest.name, path=str(dest)))
                if undo:
                    self.save("moves", dict(self.items["moves"][x["move"]], undone=True))
                else:
                    key = uid()
                    self.save(
                        "moves",
                        dict(
                            id=key,
                            idMove=key,
                            file=x["id"],
                            src=x["src"],
                            dest=x["dest"],
                            batch=batch))
            return paths

    def report(self, d):
        files = [self.get(i) for i in dict.fromkeys(d["ids"])]
        require(files and d["author"].strip(), "Selecciona archivos e indica aportador")
        require(
            not d["forward"] or (
                d["original"].strip() and d["credit"].strip()),
            "Indica aportador y créditos de origen")
        for x in files:
            current(x)
        size = sum(x["size"] for x in files)
        date = now()
        source = " · ".join(x for x in (d["original"], d["credit"]) if x)
        counts = [int(d[k]) for k in ("movies", "episodes", "docs")]
        require(min(counts) >= 0, "Revisa las cantidades")
        fields = dict(tipo="APORTE REENVIADO" if d["forward"] else "APORTE PROPIO",
                      titulo=d["title"],
                      aportador=d["author"],
                      fecha=date.replace("T",
                                         " "),
                      cantidad=len(files),
                      peso=f"{size / 1e6:.2f} MB",
                      formato=", ".join(sorted({Path(x["name"]).suffix[1:].upper() for x in files})),
                      peliculas=counts[0],
                      episodios=counts[1],
                      documentos=counts[2],
                      lista="\n".join("• " + x["name"] for x in files),
                      organiza=d["organizer"] or "—",
                      origen=("Créditos de origen · " + source if source else ""),
                      firma=self.cfg["signature"])
        msg = fill(self.cfg["credits"], fields)
        if d["forward"]:
            if fields["tipo"] not in msg:
                msg = fields["tipo"] + "\n" + msg
            if fields["origen"] not in msg:
                msg += "\n" + fields["origen"]
        return self.save(
            "reports",
            dict(
                d,
                id=uid(),
                date=date,
                size=size,
                count=len(files),
                message=msg,
                delivered=None))
