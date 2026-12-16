"""Análisis local, selección de pistas y presupuesto decimal de bits."""
import json
import math
import os
from pathlib import Path
import re
import subprocess as sp
from fractions import Fraction
from .acceleration import quick_budget, probe_android, route
from functools import lru_cache

VIDEO = {"libx264": "h264", "libx265": "hevc", "libaom-av1": "av1", "libvpx-vp9": "vp9"}
AUDIO = {"aac": "aac", "libopus": "opus", "libmp3lame": "mp3", "ac3": "ac3", "flac": "flac"}
FORMATS = {
    "mp4": ("h264 hevc av1 vp9", "aac mp3 ac3 opus alac eac3", "mov_text"),
    "mov": ("h264 hevc prores", "aac mp3 ac3 alac pcm_s16le pcm_s24le", "mov_text"),
    "mkv": ("h264 hevc av1 vp9 vp8 mpeg4 mpeg2video prores ffv1",
            "aac opus vorbis flac mp3 ac3 eac3 dts truehd pcm_s16le pcm_s24le", "mkv"),
    "webm": ("vp9 av1 vp8", "opus vorbis", "webvtt"),
    "avi": ("h264 mpeg4 mjpeg", "mp3 ac3 pcm_s16le", ""),
}
TEXT = "subrip ass ssa webvtt mov_text text".split()
MEDIA = set("mp4 mov mkv webm avi m4v mts m2ts ts mpg mpeg wmv flv 3gp ogv vob mp3 m4a wav aac ac3 flac opus ogg srt vtt ass ssa pdf txt docx epub".split())
FFMPEG = os.environ.get("CINE_FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("CINE_FFPROBE", "ffprobe")
BASE = [FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error"]
LOCAL = [
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "avi,mpegts,mpeg,mpegvideo,ogg,mp3,aac,ac3,wav,flac,ass,srt,webvtt,flv,asf,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2"]
CPUS = os.cpu_count() or 2
try:
    quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
    CPUS = min(CPUS, max(1, int(quota) // int(period)))
except (OSError, ValueError):
    pass


def run(args, timeout=60, cwd=None):
    p = sp.run(list(map(str, args)), cwd=cwd, timeout=timeout, capture_output=True)
    if p.returncode:
        raise ValueError(p.stderr.decode(errors="replace")[-1400:] or "FFmpeg no pudo leer el archivo")
    return p.stdout


def require(test, msg):
    if not test:
        raise ValueError(msg)


def _software_features():
    names = set(re.findall(r"^ [VA.S][A-Z.]{5} (\S+)",
                run([FFMPEG, "-hide_banner", "-encoders"]).decode(), re.M))
    filters = run([FFMPEG, "-hide_banner", "-filters"]).decode()
    enc = {}
    options = dict(VIDEO)
    for platform in ("nvenc", "qsv", "amf"):
        for codec in ("h264", "hevc", "av1"):
            options[codec + "_" + platform] = codec
    # Android loads many native libraries on each process launch. Probe all CPU
    # profiles at once and fall back to individual checks on any failure.
    if "CINE_FFMPEG" in os.environ:
        cpu = {k:v for k,v in VIDEO.items() if k in names}
        cmd = BASE + ["-xerror", "-filter_threads", "1", "-f", "lavfi", "-i", "color=s=128x128:d=0.04"]
        for encoder in cpu:
            for fmt in ("yuv420p", "yuv420p10le"):
                cmd += ["-map", "0:v", "-c:v", encoder, "-threads", "1", "-pix_fmt", "+" + fmt,
                        "-vf", "scale=128:128,format=" + fmt, "-frames:v", "1", "-f", "null", "-"]
        if cpu:
            try:
                run(cmd, timeout=180)
                enc.update({k: dict(codec=v, depths=[8,10], cpu=True) for k,v in cpu.items()})
            except (ValueError, sp.TimeoutExpired):
                pass
    for name, codec in options.items():
        if name in enc or name not in names:
            continue
        depths = []
        for depth, fmt in [(8, "yuv420p"), (10, "yuv420p10le" if name in VIDEO else "p010le")]:
            try:
                run(BASE + ["-f", "lavfi", "-i", "color=s=320x240:d=0.08", "-c:v", name,
                            "-threads", "2", "-pix_fmt", "+" + fmt, "-vf", "scale=320:240,format=" + fmt,
                            "-f", "null", "-"], 45 if "CINE_FFMPEG" in os.environ else 8)
                depths.append(depth)
            except (ValueError, sp.TimeoutExpired):
                continue
        if depths:
            enc[name] = dict(codec=codec, depths=depths, cpu=name in VIDEO)
    return dict(enc=enc, avc_compiled="h264_mediacodec" in names, audio=[a for a in AUDIO if a in names], cpu=CPUS, pause=os.name == "posix",
                metrics=[x for x in ("ssim", "psnr", "libvmaf") if re.search(r"\s" + x + r"\s", filters)],
                burn=" subtitles " in filters, formats=list(FORMATS))


@lru_cache
def capabilities():
    # Cache only the embedded software build. A device encoder still has to
    # produce six readable frames in this process before it is advertised.
    cache = None
    if os.environ.get("CINE_ANDROID"):
        cache = Path(os.environ["XDG_CACHE_HOME"]) / "software-v1.json"
        identity = [FFMPEG, Path(FFMPEG).stat().st_mtime_ns, os.environ.get("CINE_BUILD")]
        try:
            data = json.loads(cache.read_text())
            if data.get("identity") == identity and data.get("cap", {}).get("enc", {}).get("libx264"):
                cap = data["cap"]
            else:
                cap = None
        except (OSError, ValueError, AttributeError):
            cap = None
    else:
        cap = None
    if cap is None:
        cap = _software_features()
        if cache and all(cap["enc"].get(k) for k in ("libx264", "libx265")):
            try:
                temp = cache.with_suffix(".tmp")
                temp.write_text(json.dumps(dict(identity=identity, cap=cap)))
                temp.replace(cache)
            except OSError:
                pass
    cap["cpu"] = CPUS
    device = None
    if 8 in cap["enc"].get("libx264", {}).get("depths", []):
        if cap["avc_compiled"]:
            device = probe_android({"h264_mediacodec"}, run, BASE, FFPROBE)
        cap["enc"]["h264_auto"] = dict(codec="h264", depths=[8], cpu=not device)
    cap["android_avc"] = device
    return cap


def probe(path, image=False):
    p = Path(path).expanduser().resolve(strict=True)
    require(p.is_file(), "Selecciona un archivo local")
    stat = p.stat()
    if p.suffix.lower() in (".pdf", ".txt", ".docx", ".epub"):
        return dict(path=str(p), name=p.name, size=stat.st_size, stamp=stat.st_mtime_ns,
                    duration=0, kb=0, streams=[], video=None, document=True)
    try:
        raw = json.loads(run([FFPROBE, "-v", "error", *([] if image else LOCAL),
                              "-show_format", "-show_streams", "-of", "json", p],
                             timeout=240 if "CINE_FFPROBE" in os.environ else 60))
    except sp.TimeoutExpired as exc:
        raise ValueError(f"Se agotó el tiempo de análisis de {p.name}. Reintenta con el equipo en reposo.") from exc
    fmt = raw["format"]
    streams = []
    for s in raw["streams"]:
        kind = s.get("codec_type")
        if kind not in ("video", "audio", "subtitle") or s.get("disposition", {}).get("attached_pic"):
            continue
        tags = {k.lower(): v for k, v in s.get("tags", {}).items()}
        t = dict(
            i=s["index"], kind=kind, codec=s.get(
                "codec_name", "?"), kb=int(
                s.get(
                    "bit_rate", tags.get(
                        "bps", 0)) or 0) // 1000 if str(
                s.get(
                    "bit_rate", tags.get(
                        "bps", 0))).isdigit() else 0, title=tags.get(
                "title", ""), lang=tags.get(
                "language", ""), channels=s.get("channels"), default=s.get(
                "disposition", {}).get(
                "default", 0))
        if kind == "video":
            w, h = s["width"], s["height"]
            if any(int(x.get("rotation", 0)) % 180 for x in s.get("side_data_list", [])):
                w, h = h, w
            rate = s.get("avg_frame_rate", "0/0")
            t.update(w=w, h=h, fps=round(float(Fraction(rate)), 4) if rate != "0/0" else 0,
                     pix=s.get("pix_fmt"), color=s.get("color_transfer"), sar=s.get("sample_aspect_ratio"))
        streams.append(t)
    require(streams, "No hay pistas multimedia válidas")
    return dict(path=str(p), name=p.name, size=stat.st_size, stamp=stat.st_mtime_ns,
                duration=float(fmt.get("duration", 0)), kb=int(fmt.get("bit_rate", 0)) // 1000,
                streams=streams, video=next((s for s in streams if s["kind"] == "video"), None))


def tracks(m, kind, chosen=None):
    return [s for s in m["streams"] if s["kind"] == kind and (chosen is None or s["i"] in chosen)]


def current(m):
    st = Path(m["path"]).stat()
    require(not Path(m["path"]).is_symlink() and st.st_size == m["size"]
            and st.st_mtime_ns == m["stamp"], "El archivo cambió. Vuelve a importarlo.")


def plan(m, c):
    v = m["video"]
    require(v and m["duration"] > 0, "Hace falta un vídeo con duración conocida")
    fmt = c["format"]
    vc, ac, sc = FORMATS[fmt]
    enc = c["encoder"]
    copy = enc == "copy"
    cap = capabilities()
    info = cap["enc"].get(enc)
    require(copy or info, "Codificador no disponible")
    codec = v["codec"] if copy else info["codec"]
    require(codec in vc.split(), "Vídeo incompatible con " + fmt.upper())
    depth = int(c["depth"])
    require(copy or depth in info["depths"], "Profundidad no admitida")
    audio = tracks(m, "audio", c.get("audioIds"))
    if c.get("lang"):
        audio.sort(key=lambda s: s["lang"] != c["lang"])
    a = c["audio"]
    require(not audio or a == "copy" or a in cap["audio"], "Codificador de audio no disponible")
    require(all((s["codec"] if a == "copy" else AUDIO[a]) in ac.split() for s in audio),
            "Audio incompatible. Cambia el formato o el códec de audio.")
    subs = tracks(m, "subtitle", c.get("subIds"))[:]
    if c.get("external"):
        ext = tracks(c["external"], "subtitle")
        require(ext, "Selecciona un archivo de subtítulos")
        subs.append(dict(ext[0], i=-1, lang=c.get("extLang", "")))
    burn = c.get("burn")
    if burn is not None:
        burned = next((s for s in subs if s["i"] == burn), None)
        require(not copy and cap["burn"] and burned and burned["codec"] in TEXT,
                "Para incrustar, selecciona una pista de texto y recodifica el vídeo con libass")
        subs.remove(burned)
    if c.get("defaultSub") is not None:
        require(any(s["i"] == c["defaultSub"] for s in subs),
                "La pista predeterminada debe conservarse como subtítulo seleccionable.")
    for s in subs:
        require(
            sc and (
                s["codec"] in TEXT or (
                    sc == "mkv" and s["codec"] in (
                        "hdmv_pgs_subtitle",
                        "dvd_subtitle",
                        "dvb_subtitle"))),
            "Subtítulos incompatibles. Usa MKV o desmarca la pista.")
    h = int(c["height"] or v["h"])
    if copy or (h > v["h"] and not c.get("upscale")):
        h = v["h"]
    require(2 <= h <= 16384, "Altura fuera de rango")
    w = v["w"] if copy else max(2, round(v["w"] * (h // 2 * 2) / v["h"] / 2) * 2)
    if not copy and not c.get("upscale"):
        w = min(w, v["w"] // 2 * 2)
    require(2 <= w <= 16384 and w * h <= 68000000, "Dimensiones fuera de rango")
    h = h if copy else h // 2 * 2
    fps = float(c["fps"] or v["fps"] or 25)
    require(0 < fps <= 240, "FPS fuera de rango")
    ab = int(c["ab"])
    require(8 <= ab <= 1536, "Bitrate de audio fuera de rango")
    overhead = sum((s["kb"] or 256) if a == "copy" else (1000 if a == "flac" else ab) for s in audio)
    overhead += sum(s["kb"] or (4 if s["codec"] in TEXT else 128) for s in subs)
    crf = int(c["crf"])
    require(1 <= crf <= 51, "Calidad fuera de rango")
    mode = c["mode"]
    require(mode in ("size", "percent", "smart"), "Modo inválido")
    if mode == "percent":
        require(0 < float(c["percent"]) < 100, "La reducción debe estar entre 0 y 100 %")
    budget = 0
    if not copy and mode in ("size", "percent"):
        target = float(c["mb"]) * 1e6 if mode == "size" else m["size"] * (1 - float(c["percent"]) / 100)
        budget = math.floor(target * .975 * 8 / m["duration"] / 1000 - overhead)
        require(budget >= 32, "Tamaño insuficiente para las pistas y duración elegidas")
        require(budget <= 500000, "El objetivo requiere más de 500 Mb/s. Reduce el tamaño solicitado.")
    elif not copy:
        budget = int(c["bitrate"])
        require(0 <= budget <= 500000, "Bitrate fuera de rango")
    quick = enc == "h264_auto"
    if quick and not budget:
        budget = quick_budget(m, w, h, fps, overhead)
    device = route(cap.get("android_avc"), w, h, fps, budget, c) if quick else None
    rate = budget or w * h * fps * (.095 if codec == "h264" else .065) * 2**((25 - crf) / 6) / 1000
    estimate = m["size"] if copy else int((rate + overhead) * 1000 * m["duration"] / 8 / .975)
    warnings = []
    if not copy and budget and budget * 1000 / (w * h * fps) < (.05 if codec == "h264" else .03):
        warnings.append("Pocos bits por píxel. Reduce la resolución o aumenta el tamaño.")
    if not copy and estimate >= m["size"]:
        warnings.append("El resultado podría ser mayor que el original.")
    if a != "copy" and any(s["channels"] and s["channels"] > 2 for s in audio) and c.get("stereo"):
        warnings.append("El perfil mezclará el audio multicanal a estéreo.")
    if v["color"] in ("smpte2084", "arib-std-b67") and not copy:
        warnings.append("Material HDR. Comprueba el color con una muestra. No se aplica mapeo de tonos.")
    if subs and fmt != "mkv":
        warnings.append("Se convertirá el texto de subtítulos. Puede perder estilos.")
    if len(tracks(m, "video")) > 1:
        warnings.append("Solo se procesa el primer vídeo.")
    return dict(w=w, h=h, codec=codec, crf=crf, device=device,
                engine=("MediaCodec" if device else "CPU · x264") if quick else enc, audio=audio, subs=subs, budget=budget, estimate=estimate,
                warnings=warnings, passes=2 if budget and enc in VIDEO else 1)


def recommend(m, encoder):
    v = m["video"]
    if not v:
        return {}
    dense = m["kb"] * 1000 / max(1, v["w"] * v["h"] * (v["fps"] or 25))
    return dict(
        height=min(
            720, v["h"]), encoder=encoder, audio="aac", stereo=True, crf=(
            23 if dense < .05 else 26 if dense > .16 else 25) - (
                2 if encoder == "libx264" else 0), mode="smart", bitrate=0, depth=10 if "10" in str(
                    v["pix"]) and 10 in capabilities()["enc"].get(
                        encoder, {}).get(
                            "depths", []) else 8)
