"""Nombres de salida de vídeo compartidos por los dos paneles."""
import re
from pathlib import Path

from .media import require
from .store import safe


def video_name(source, plan, config, signature, index, count):
    template = config.get("outputName", "").strip()
    title = safe(Path(source["name"]).stem) or "Vídeo"
    suffix = " - muestra" if config.get("sample") else ""
    ext = "." + plan["ext"]
    if not template:
        suffix = suffix or " - video"
        # Dejar margen para numerar duplicados incluso con títulos UTF-8 largos.
        return title.encode()[:230].decode(errors="ignore").rstrip() + suffix + ext

    require(not re.search(r'[<>:"/\\|?*\x00-\x1f]', template),
            'Escribe solo el nombre, sin rutas ni caracteres como / \\ : * ? " < > |')
    template = re.sub(r"\.(mp4|mkv|mov|webm|avi|m4v|ts|m2ts|mpg|mpeg|flv|wmv|3gp)$", "",
                      template, flags=re.I)
    number = str(index).zfill(max(2, len(str(count))))
    languages = dict.fromkeys(t["lang"] for t in plan["audio"] if t.get("lang", "").lower() not in ("", "und"))
    fields = dict(titulo=title, n=number, res=f"{plan['h']}p",
                  codec={"hevc": "HEVC", "h264": "H.264"}.get(plan["codec"], plan["codec"].upper()),
                  idioma="-".join(languages), formato=plan["ext"].upper(), firma=signature)
    # Expandir una sola vez para que las llaves de los títulos sean literales.
    name = safe(re.sub(r"\{(\w+)\}", lambda m: fields.get(m[1], m[0]), template))
    require(name and not re.match(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)", name, re.I),
            "Elige un nombre de salida válido o deja el campo vacío.")
    if count > 1 and "{n}" not in template and "{titulo}" not in template:
        name += " - " + number
    result = name + suffix + ext
    require(len(result.encode()) <= 245, "El nombre de salida es demasiado largo. Acórtalo.")
    return result
