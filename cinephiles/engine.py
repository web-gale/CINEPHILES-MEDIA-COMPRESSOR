"""Comandos sin shell y validación previa a la publicación."""
from pathlib import Path
import os
import shutil
import subprocess
from .acceleration import codec_args
from .media import BASE, LOCAL, VIDEO, AUDIO, capabilities, plan, require, tracks, run, current

AUDIO_EXT = {"aac": "m4a", "libopus": "opus", "libmp3lame": "mp3", "flac": "flac", "ac3": "ac3"}
TOOLS = ("video", "cut", "join", "split", "frame", "thumb", "audio", "sub")


def publish(src, dest):
    """Reserva exclusiva incluso si otro trabajador elige el mismo nombre."""
    for i in range(10000):
        candidate = dest if not i else dest.with_name(f"{dest.stem} ({i}){dest.suffix}")
        try:
            os.link(src, candidate)
        except FileExistsError:
            continue
        except OSError:
            try:
                out = candidate.open("xb")
            except FileExistsError:
                continue
            try:
                with out, src.open("rb") as data:
                    shutil.copyfileobj(data, out, 1024 * 1024)
            except BaseException:
                candidate.unlink(missing_ok=True)
                raise
        return candidate
    raise FileExistsError("Demasiados nombres duplicados")


def audio_args(c):
    a = c["audio"]
    args = ["-c:a", a]
    if a != "copy":
        if a != "flac":
            args += ["-b:a", f"{int(c['ab'])}k"]
        if c["stereo"]:
            args += ["-ac", "2"]
        if c.get("normalize"):
            args += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"]
    return args


def video_args(m, c, p, tmp, step, threads):
    enc = c["encoder"]
    quick = enc == "h264_auto"
    hardware = quick and p.get("device")
    if quick:
        enc = "h264_mediacodec" if hardware else "libx264"
    args = codec_args(hardware) if hardware else ["-c:v", enc]
    if enc == "copy":
        return args
    filters = []
    if c.get("burn") is not None:
        k = c["burn"]
        src = c["external"] if k == -1 else m
        index = tracks(src, "subtitle")[0]["i"] if k == -1 else k
        if step == 1:
            run(BASE + LOCAL + ["-i", src["path"], "-map", f"0:{index}", "burn.ass"], cwd=tmp, timeout=180)
        filters.append("subtitles=burn.ass")
    scaling = "bilinear" if quick else "lanczos"
    if (m["video"]["w"], m["video"]["h"]) != (p["w"], p["h"]):
        filters.append(f"scale={p['w']}:{p['h']}:flags={scaling}")
    if c.get("fps"):
        filters.append(f"fps={float(c['fps'])}")
    fmt = "yuv420p" if c["depth"] == 8 else ("yuv420p10le" if enc in VIDEO else "p010le")
    if filters:
        args += ["-vf", ",".join(filters)]
    if hardware:
        return args + ["-b:v", str(p["budget"]) + "k"]
    args += ["-pix_fmt", fmt, "-threads:v", str(threads)]
    speed = c["speed"]
    if speed == "veryfast" and enc not in ("libx264", "libx265"):
        speed = "fast"
    require(speed in ("veryfast", "fast", "medium", "slow"), "Velocidad desconocida")
    if enc in ("libx264", "libx265"):
        args += ["-preset", speed]
        if c.get("anime") and enc == "libx264":
            args += ["-tune", "animation"]
    elif enc in VIDEO:
        args += ["-cpu-used", str({"fast": 6 if enc == "libaom-av1" else 5,
                                  "medium": 4, "slow": 2}[speed]), "-row-mt", "1"]
    elif enc.endswith("nvenc"):
        args += ["-preset", {"fast": "p2", "medium": "p4", "slow": "p6"}[speed]]
    elif enc.endswith("qsv"):
        args += ["-preset", speed]
    else:
        args += ["-quality", {"fast": "speed", "medium": "balanced", "slow": "quality"}[speed]]
    if p["budget"]:
        args += ["-b:v", str(p["budget"]) + "k"]
    elif enc in VIDEO:
        args += ["-crf", str(int(c["crf"]))]
        if enc in ("libvpx-vp9", "libaom-av1"):
            args += ["-b:v", "0"]
    elif enc.endswith("amf"):
        args += ["-rc", "cqp", "-qp_i", str(int(c["crf"])), "-qp_p", str(int(c["crf"]))]
    else:
        args += ["-cq" if enc.endswith("nvenc") else "-global_quality", str(int(c["crf"]))]
    if enc == "libx265":
        params = f"log-level=error:pools={threads}:frame-threads=1"
        if p["passes"] == 2:
            params += f":pass={step}:stats=x265stats"
        args += ["-x265-params", params]
    elif p["passes"] == 2:
        args += ["-pass", str(step), "-passlogfile", "pass"]
    if p["codec"] == "hevc" and c["format"] in ("mov", "mp4"):
        args += ["-tag:v", "hvc1"]
    return args


def describe(files, c):
    m = files[0]
    tool = c["tool"]
    require(tool in TOOLS, "Herramienta desconocida")
    dur = m["duration"]
    result = dict(passes=1, estimate=m["size"], warnings=[], budget=0)
    ext = c["format"]
    if tool in ("video", "cut", "join", "split"):
        require(tool != "cut" or c["encoder"] != "copy", "Para cortar selecciona un codificador")
        if tool == "join":
            require(c["mode"] == "smart" or c["encoder"] == "copy",
                    "Para unir, usa calidad constante o copia de vídeo")
        result = plan(m, c)
        if tool == "join":
            def signature(x):
                return [[s.get(k) for k in ("i", "kind", "codec", "w", "h", "fps", "pix", "channels")]
                        for s in x["streams"]]
            require(len(files) > 1 and all(signature(x) == signature(m) for x in files),
                    "Usa al menos dos vídeos con iguales pistas, códecs, FPS y dimensiones.")
            dur = sum(x["duration"] for x in files)
            result["estimate"] = sum(x["size"] for x in files)
        if tool == "split":
            require(float(c["length"]) >= 1 and dur / float(c["length"])
                    <= 5000, "Revisa la duración de los segmentos")
        if tool == "cut" or c.get("sample"):
            t = float(c["sample"] or c["length"])
            start = 0 if c["sample"] else float(c["start"])
            require(t > 0 and 0 <= start < dur, "Rango de tiempo inválido")
            dur = min(t, dur - start)
            result["estimate"] = int(result["estimate"] * dur / m["duration"])
    elif tool == "audio":
        require(tracks(m, "audio", [c["track"]]), "Elige una pista de audio")
        require(c["audio"] in capabilities()["audio"], "Elige un códec de audio disponible")
        require(8 <= int(c["ab"]) <= 1536, "Bitrate de audio fuera de rango")
        ext = AUDIO_EXT[c["audio"]]
        result["estimate"] = int(dur * int(c["ab"]) * 130) if ext != "flac" else m["size"]
    elif tool == "sub":
        sub = tracks(m, "subtitle", [c["track"]])
        require(
            sub and sub[0]["codec"] in (
                "ass",
                "ssa",
                "subrip",
                "webvtt",
                "mov_text",
                "text"),
            "Selecciona un subtítulo de texto")
        ext = c["subformat"]
        require(ext in ("srt", "ass", "vtt"), "Formato de subtítulos desconocido")
        result["estimate"] = 1000000
    else:
        require(m["video"] and 0 <= float(c["start"]) < dur, "Elige un instante dentro del vídeo")
        ext = "jpg" if tool == "thumb" else "png"
        result["estimate"] = m["video"]["w"] * m["video"]["h"] * 4
    return dict(result, duration=dur, ext=ext)


def command(files, c, p, tmp, step, threads):
    m = files[0]
    tool = c["tool"]
    args = BASE + ["-xerror", "-progress", "pipe:1", "-nostats",
                   "-filter_threads", str(threads), "-threads", str(threads)]
    if tool == "join":
        paths = [x["path"] for x in files]
        require(all("\n" not in x and "\r" not in x for x in paths), "Ruta no admitida al unir")
        lines = ["file '" + Path(x).as_posix().replace("'", "'\\''") + "'" for x in paths]
        (tmp / "inputs.txt").write_text("\n".join(lines), encoding="utf8")
        args += ["-protocol_whitelist", "file", "-f", "concat", "-safe", "0", "-i", "inputs.txt"]
    else:
        if tool in ("thumb", "frame"):
            args += ["-ss", str(float(c["start"]))]
        args += LOCAL + ["-i", m["path"]]
    if tool in ("thumb", "frame"):
        args += ["-map", f"0:{m['video']['i']}", "-frames:v", "1"]
        if tool == "thumb":
            args += ["-vf", "scale=min(480\\,iw):-2", "-q:v", "3"]
    elif tool in ("audio", "sub"):
        args += ["-map", f"0:{int(c['track'])}"]
        if tool == "audio":
            args += audio_args(c)
    else:
        if c.get("external"):
            args += LOCAL + ["-i", c["external"]["path"]]
        if tool == "cut":
            args += ["-ss", str(float(c["start"]))]
        if tool == "cut" or c.get("sample"):
            args += ["-t", str(p["duration"])]
        args += ["-map", f"0:{m['video']['i']}"] + video_args(m, c, p, tmp, step, threads)
        if step < p["passes"]:
            return args + ["-an", "-sn", "-f", "null", "-"]
        for s in p["audio"]:
            args += ["-map", f"0:{s['i']}"]
        if p["audio"]:
            args += audio_args(c)
            if c.get("lang") and p["audio"][0]["lang"] == c["lang"]:
                for i in range(len(p["audio"])):
                    args += [f"-disposition:a:{i}", "default" if i == 0 else "0"]
        for i, s in enumerate(p["subs"]):
            subcodec = {"mp4": "mov_text", "mov": "mov_text", "webm": "webvtt"}.get(
                c["format"], "srt" if s["codec"] in ("mov_text", "text") else "copy")
            args += ["-map", "1:s:0" if s["i"] == -1 else f"0:{s['i']}", f"-c:s:{i}", subcodec]
            if s["i"] == -1 and s["lang"]:
                args += [f"-metadata:s:s:{i}", "language=" + s["lang"]]
            if c.get("defaultSub") is not None:
                args += [f"-disposition:s:{i}", "default" if s["i"] == c["defaultSub"] else "0"]
        if tool == "split":
            args += ["-f", "segment", "-segment_time", str(float(c["length"])), "-reset_timestamps", "1"]
            if c["encoder"] != "copy":
                args += ["-force_key_frames", f"expr:gte(t,n_forced*{float(c['length'])})"]
            return args + ["result-%04d." + p["ext"]]
    return args + ["result." + p["ext"]]


def validate(outputs, c, p):
    require(outputs, "No se generó salida")
    tool = c["tool"]
    for x in outputs:
        require(x["size"] > 0, "Salida vacía")
        if tool in ("frame", "thumb"):
            require(x["video"], "Imagen inválida")
        elif tool == "sub":
            require(tracks(x, "subtitle"), "Subtítulo inválido")
        elif tool == "audio":
            require(len(tracks(x, "audio")) == 1, "Audio inválido")
        else:
            v = x["video"]
            require(
                v and (
                    v["w"],
                    v["h"],
                    v["codec"]) == (
                    p["w"],
                    p["h"],
                    p["codec"]),
                "Vídeo de salida inesperado")
            require(len(tracks(x, "audio")) == len(p["audio"]), "Faltan pistas de audio")
            for source, actual in zip(p["audio"], tracks(x, "audio")):
                expected = source["codec"] if c["audio"] == "copy" else AUDIO[c["audio"]]
                require(
                    actual["codec"] == expected and actual["channels"],
                    "Códec o canales de audio inesperados")
                if c["audio"] == "copy":
                    require(
                        source["channels"] == actual["channels"],
                        "Cambió el número de canales de una pista copiada")
            require(len(tracks(x, "subtitle")) == len(p["subs"]), "Faltan subtítulos")
    if tool not in ("sub", "frame", "thumb"):
        duration = sum(x["duration"] for x in outputs)
        require(duration > 0 and abs(duration - p["duration"]) <= max(.6 * len(outputs), p["duration"] * .01),
                f"Duración inesperada ({duration:.2f} s frente a {p['duration']:.2f} s)")


def preview(m, t, clip=False):
    current(m)
    require(0 <= float(t) < m["duration"], "Instante fuera de rango")
    args = BASE + ["-ss", str(max(0, float(t)))] + LOCAL + ["-i", m["path"], "-map", "0:V:0", "-threads", "2"]
    if clip:
        args += ["-map",
                 "0:a:0?",
                 "-t",
                 "8",
                 "-vf",
                 "scale=min(854\\,iw):-2",
                 "-c:v",
                 "libx264",
                 "-preset",
                 "veryfast",
                 "-pix_fmt",
                 "yuv420p",
                 "-c:a",
                 "aac",
                 "-ac",
                 "2",
                 "-movflags",
                 "frag_keyframe+empty_moov",
                 "-f",
                 "mp4"]
    else:
        args += ["-frames:v", "1", "-q:v", "2", "-f", "image2pipe", "-vcodec", "mjpeg"]
    data = run(args + ["pipe:1"])
    require(data, "No se obtuvo un fotograma en ese instante")
    return data


def metrics(a, b, t, available):
    import re
    result = {}
    for m in (a, b):
        current(m)
        require(0 <= float(t) < m["duration"], "Instante fuera de rango")
    for metric in available:
        args = [BASE[0], "-hide_banner", "-filter_complex_threads", "2"]
        for m in (b, a):
            args += ["-ss", str(max(0, float(t))), "-t", "5"] + LOCAL + ["-i", m["path"]]
        v = b["video"]
        rate = v["fps"] or 25
        graph = "".join(
            f"[{i}:V:0]setpts=PTS-STARTPTS,scale={v['w']}:{v['h']},fps={rate},format=yuv420p[v{i}];" for i in (0, 1))
        proc = subprocess.run(args + ["-filter_complex", graph + "[v0][v1]" +
                              metric, "-an", "-f", "null", "-"], capture_output=True, timeout=180)
        log = proc.stderr.decode(errors="replace")
        key = {"ssim": "All:", "psnr": "average:", "libvmaf": "VMAF score: "}[metric]
        match = re.search(key + r"([\d.]+|inf)", log)
        require(not proc.returncode and match, log[-600:])
        result[metric] = match[1]
    return result
