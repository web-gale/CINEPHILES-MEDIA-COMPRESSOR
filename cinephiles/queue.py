"""El único planificador de la instancia controla los procesos FFmpeg."""
from pathlib import Path
import os
import shutil
import signal
import subprocess as sp
import tempfile
import threading
import time
from .naming import video_name
from .store import uid, now
from .media import current, require, CPUS, probe, recommend
from .engine import describe, command, validate, publish


class Queue:
    def __init__(self, store):
        self.s = store
        self.jobs = store.items["jobs"]
        self.live = {}
        self.enabled = False

    def inputs(self, j):
        files = [self.s.get(i) for i in j["ids"]]
        c = j["config"].copy()
        c.pop("external", None)
        if c.get("externalId"):
            c["external"] = self.s.get(c["externalId"])
            current(c["external"])
        for x in files:
            current(x)
        return files, c

    def prepare(self, ids, config, enqueue=False):
        with self.s.lock:
            require(ids, "Selecciona archivos")
            configs = [ids] if config["tool"] == "join" else [[i] for i in ids]
            batch = []
            for index, group in enumerate(configs, 1):
                options = config.copy()
                if (options.get("autoQuality") and options.get("mode") == "smart" and
                        not options.get("bitrate") and options.get("encoder") in ("libx264", "libx265")):
                    suggestion = recommend(self.s.get(group[0]), options["encoder"])
                    if suggestion:
                        options["crf"] = suggestion["crf"]
                j = dict(id=uid(),
                         ids=group,
                         config=options,
                         date=now(),
                         status="waiting",
                         folder=self.s.cfg["output"],
                         order=max([x["order"] for x in self.jobs.values()] + [0]) + 1 + len(batch))
                files, c = self.inputs(j)
                p = describe(files, c)
                if c["tool"] == "video":
                    p["outputName"] = video_name(files[0], p, c, self.s.cfg["signature"], index, len(configs))
                j.update(name=files[0]["name"], size=sum(x["size"] for x in files), plan=p,
                         stamps=[x["stamp"] for x in files])
                batch.append(j)
            if enqueue:
                for j in batch:
                    self.s.save("jobs", j)
                self.schedule()
            return [j["plan"] for j in batch]

    def schedule(self):
        with self.s.lock:
            for j in sorted(self.jobs.values(), key=lambda x: x["order"]):
                if not self.enabled or len(self.live) >= self.s.cfg["workers"]:
                    return
                if j["status"] != "waiting":
                    continue
                j.update(status="running", error="", progress={}, log="")
                self.s.save("jobs", j)
                self.live[j["id"]] = None
                threading.Thread(target=self.process, args=(j,), daemon=True).start()
            if not self.live:
                self.enabled = False

    def action(self, op, i=None):
        with self.s.lock:
            if op in ("start", "hold"):
                self.enabled = op == "start"
                self.s.revision += 1
            else:
                j = self.jobs[i]
                state = j["status"]
                if op in ("up", "down"):
                    waiting = sorted([x for x in self.jobs.values() if x["status"]
                                     == "waiting"], key=lambda x: x["order"])
                    n = waiting.index(j) + (1 if op == "down" else -1)
                    if 0 <= n < len(waiting):
                        other = waiting[n]
                        other["order"], j["order"] = j["order"], other["order"]
                        self.s.save("jobs", other)
                elif op == "remove" and state in ("waiting", "failed", "cancelled"):
                    self.s.delete("jobs", i)
                    return
                elif op == "retry" and state in ("failed", "cancelled"):
                    j.update(status="waiting", error="", progress={})
                elif op == "cancel" and state in ("waiting", "running", "paused"):
                    proc = self.live.get(i)
                    j["status"] = "stopping" if i in self.live else "cancelled"
                    if proc and proc.poll() is None:
                        proc.kill()
                elif op in ("pause", "resume") and os.name == "posix" and self.live.get(i) and state in ("running", "paused"):
                    self.live[i].send_signal(signal.SIGSTOP if op == "pause" else signal.SIGCONT)
                    j["status"] = "paused" if op == "pause" else "running"
                else:
                    raise ValueError("Acción no disponible en este momento")
                self.s.save("jobs", j)
            self.schedule()

    def encode(self, j, args, tmp, step, started):
        with (tmp / "stderr").open("wb") as err:
            with self.s.lock:
                require(j["status"] != "stopping", "Cancelada")
                opts = {}
                low = self.s.cfg["priority"] == "low"
                if os.name == "nt" and low:
                    opts["creationflags"] = sp.BELOW_NORMAL_PRIORITY_CLASS
                elif low and shutil.which("nice"):
                    args = ["nice", "-n", "10"] + args
                j["log"] += repr(args) + "\n"
                proc = sp.Popen(args, cwd=tmp, stdout=sp.PIPE, stderr=err, text=True, **opts)
                self.live[j["id"]] = proc
            values = {}
            p = j["plan"]
            try:
                for line in proc.stdout:
                    k, _, v = line.strip().partition("=")
                    values[k] = v
                    if k != "progress":
                        continue
                    us = values.get("out_time_us", "")
                    sec = max(0, int(us) / 1e6) if us.lstrip("-").isdigit() else 0
                    speed = values.get("speed", "").strip().rstrip("x")
                    rate = float(speed) if speed.replace(".", "", 1).isdigit() else 0
                    size = values.get("total_size", "")
                    duration = p["duration"] or 1
                    fraction = (step - 1 + sec / duration) / p["passes"]
                    j["progress"] = dict(percent=min(99.9,
                                                     round(100 * fraction,
                                                           1)),
                                         step=step,
                                         elapsed=int(time.monotonic() - started),
                                         speed=rate,
                                         bytes=int(size) if size.isdigit() else None,
                                         eta=int(max(0,
                                                     (1 - fraction) * duration * p["passes"]) / rate) if rate else None)
            except BaseException:
                proc.kill()
                raise
            finally:
                proc.stdout.close()
                if proc.poll() is None and j["status"] == "stopping":
                    proc.kill()
                proc.wait()
                with self.s.lock:
                    self.live[j["id"]] = None
        log = (tmp / "stderr").read_text(errors="replace")[-4000:]
        j["log"] += log
        require(proc.returncode == 0, log[-1200:] or "El codificador se interrumpió")

    def process(self, j):
        start = time.monotonic()
        try:
            files, c = self.inputs(j)
            require(j["stamps"] == [x["stamp"] for x in files], "Origen modificado. Vuelve a crear la tarea.")
            p = j["plan"]
            folder = Path(j["folder"]).expanduser().resolve()
            folder.mkdir(parents=True, exist_ok=True)
            require(
                shutil.disk_usage(folder).free > p["estimate"] + 16 * 1024**2,
                "Espacio insuficiente en la carpeta de salida")
            cfg = self.s.cfg
            threads = max(1, {"save": 1, "balanced": max(1, CPUS - 1),
                          "max": CPUS}[cfg["power"]] // cfg["workers"])
            with tempfile.TemporaryDirectory(prefix=".cine-", dir=folder) as temp:
                tmp = Path(temp)
                # Each attempt has its own directory. A failed hardware output
                # cannot be published or be mistaken for a valid CPU result.
                while True:
                    work = tmp / ("hardware" if p.get("device") else "cpu")
                    work.mkdir()
                    try:
                        for step in range(1, p["passes"] + 1):
                            args = command(files, c, p, work, step, threads)
                            self.encode(j, args, work, step, start)
                        paths = sorted(work.glob("result*"))
                        results = [probe(x, c["tool"] in ("frame", "thumb")) for x in paths]
                        validate(results, c, p)
                        break
                    except ValueError as exc:
                        with self.s.lock:
                            if not p.get("device") or j["status"] != "running":
                                raise
                            require(shutil.disk_usage(folder).free > p["estimate"] + 16 * 1024**2,
                                    "Espacio insuficiente para reintentar por CPU")
                            p.update(device=None, engine="CPU · x264")
                            j["log"] += f"\nMediaCodec no completó la tarea ({exc}). Reintento por CPU.\n"
                            j["progress"] = {}
                            self.s.save("jobs", j)
                for m in files:
                    current(m)
                with self.s.lock:
                    require(j["status"] != "stopping", "Cancelada")
                    label = "muestra" if c.get("sample") else c["tool"]
                    j["outputs"] = []
                    for path, x in zip(paths, results):
                        name = p.get("outputName") or (Path(j["name"]).stem + " - " + label + path.name[6:])
                        require(name == Path(name).name and name not in (".", ".."), "Nombre de salida inválido")
                        dest = folder / name
                        out = publish(path, dest)
                        x.update(path=str(out), name=out.name, stamp=out.stat().st_mtime_ns)
                        j["outputs"].append(self.s.register(x)["id"])
                    j.update(status="done", finished=now(), resultSize=sum(x["size"] for x in results))
                    j["progress"].update(
                        percent=100,
                        elapsed=round(
                            time.monotonic() -
                            start,
                            1),
                        bytes=j["resultSize"],
                        eta=0)
        except Exception as exc:
            with self.s.lock:
                j.update(status="cancelled" if j["status"] == "stopping" else "failed", error=str(exc))
        finally:
            with self.s.lock:
                try:
                    self.s.save("jobs", j)
                finally:
                    self.live.pop(j["id"])
                    self.schedule()
